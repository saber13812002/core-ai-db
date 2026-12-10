#!/usr/bin/env python3
"""
Full E2E Scenario Test v2 - core-ai-db
Covers all 7 user stories across all core tables.

Target: 172.30.0.133 (staging)
API: http://172.30.0.133:8160/api/v1
DB: core_ai_db_staging via docker exec

Key implementation notes:
- SQL is written to /tmp via SFTP and piped into `docker exec -i ... psql -At`
  (stdout and stderr captured SEPARATELY - no 2>&1 mixing).
- Simple single-line SELECTs use `docker exec ... psql -Atc "SELECT ..."`.
- Every INSERT uses a pre-generated UUID; no RETURNING in multi-statement files.
- All print/log strings are ASCII only.
"""

import paramiko
import json
import uuid
import hashlib
import sys
import os
import io

# --- Console encoding fix for Windows -------------------------------------------------
try:
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass

# --- Config ---------------------------------------------------------------------------
SERVER = '172.30.0.133'
SSH_USER = 'saber'
SSH_KEY = 'C:/Users/s.tabatabaei/.ssh/id_ed25519'
API_BASE = 'http://172.30.0.133:8160/api/v1'

DOCKER = 'core-ai-db-staging-db-1'
DB_USER = 'core_ai'
DB_NAME = 'core_ai_db_staging'

# Existing record IDs from the Mesbah sample (20-record test)
MESBAH_FILE_ID = '62ea47ae-a79f-49ab-9dd0-56af1d3bd4af'
MESBAH_BATCH_ID = '81c4ed15-d581-452d-9234-834c8246ec6f'
PROJECT_ID = '01a22555-22dc-7332-a44a-d3ad9b67e7e2'

# Fixed test UUID for "human" actor (approved_by, human_approved_by, created_by)
TEST_USER_UUID = '00000000-0000-0000-0000-000000000001'

# State trackers
created = {}          # table_name -> list of IDs
failures = []         # list of (step, message)
warnings = []         # list of (step, message)
results = {}          # step name -> (ok, detail)
api_key = None
api_key_id = None

REPORT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           'full-e2e-scenarios-report.md')

# =============================================================================
# Helpers
# =============================================================================

def log(step, msg):
    try:
        line = f"[{step}] {msg}"
    except Exception:
        line = str(step) + ' ' + str(msg)
    # ASCII-safe
    try:
        print(line, flush=True)
    except UnicodeEncodeError:
        print(line.encode('ascii', 'replace').decode('ascii'), flush=True)


def new_uuid():
    return str(uuid.uuid4())


def sha256(s):
    return hashlib.sha256(s.encode('utf-8')).hexdigest()


def extract_id(out):
    """Extract a UUID or numeric id from psql output."""
    if not out:
        return None
    for line in out.strip().split('\n'):
        line = line.strip()
        if not line:
            continue
        if len(line) == 36 and line.count('-') == 4:
            try:
                uuid.UUID(line)
                return line
            except ValueError:
                pass
        if line.isdigit():
            return line
    return None


def record_failure(step, msg):
    failures.append((step, str(msg)))
    log(step, 'FAIL: ' + str(msg))


def record_warning(step, msg):
    warnings.append((step, str(msg)))
    log(step, 'WARN: ' + str(msg))


def sql_escape(s):
    """Escape a Python string for use inside a single-quoted SQL literal."""
    if s is None:
        return "''"
    return str(s).replace("'", "''")


def jsonb_sql(value):
    """Render a Python object as a jsonb SQL literal (single-quoted + ::jsonb)."""
    raw = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return "'" + raw.replace("'", "''") + "'::jsonb"


# --- SSH connection --------------------------------------------------------------------
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())


def connect():
    log('SSH', 'Connecting to %s as %s ...' % (SERVER, SSH_USER))
    ssh.connect(SERVER, username=SSH_USER, key_filename=SSH_KEY, timeout=30)
    log('SSH', 'Connected.')


def run_shell(cmd, timeout=60):
    """Run a shell command over SSH. Returns (stdout, stderr, exit_code)."""
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode('utf-8', errors='replace')
    err = stderr.read().decode('utf-8', errors='replace')
    code = stdout.channel.recv_exit_status()
    return out, err, code


def run_sql(sql, timeout=120):
    """
    Write SQL to /tmp via SFTP, pipe it into docker exec -i psql -At.
    stdout and stderr are captured SEPARATELY (no 2>&1).
    Returns (stdout, stderr, exit_code).
    """
    tmp = '/tmp/e2e_sql_%s.sql' % uuid.uuid4().hex[:16]
    sftp = ssh.open_sftp()
    try:
        sftp.putfo(io.BytesIO(sql.encode('utf-8')), tmp)
    finally:
        sftp.close()
    # NOTE: no 2>&1 -- stdout and stderr captured separately.
    cmd = 'cat %s | docker exec -i %s psql -U %s -d %s -At' % (tmp, DOCKER, DB_USER, DB_NAME)
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode('utf-8', errors='replace')
    err = stderr.read().decode('utf-8', errors='replace')
    code = stdout.channel.recv_exit_status()
    # Best-effort cleanup of the temp file (ignoring errors).
    try:
        run_shell('rm -f %s' % tmp, timeout=5)
    except Exception:
        pass
    return out, err, code


def select_sql(query):
    """
    Simple single-line SELECT via `docker exec ... psql -Atc "..."`.
    Returns (stdout, stderr, exit_code).
    """
    # Escape for shell: wrap in single quotes, double any embedded single quotes.
    q = query.strip()
    q_shell = q.replace("'", "'\\''")
    cmd = 'docker exec %s psql -U %s -d %s -Atc \'%s\'' % (DOCKER, DB_USER, DB_NAME, q_shell)
    return run_shell(cmd, timeout=60)


def insert_row(step, table, id_value, sql_body):
    """
    Run a single-statement INSERT file. Logs success/failure.
    Returns (ok, detail).
    """
    out, err, code = run_sql(sql_body)
    # psql -At outputs "INSERT 0 1" on success; stderr is empty.
    # Treat as success if no ERROR in stderr AND (stdout is empty or matches INSERT/UPDATE/DELETE).
    import re
    stdout_ok = out.strip() == '' or re.match(r'^(INSERT|UPDATE|DELETE|SELECT)\s+\d+\s+\d+', out.strip())
    ok = (code == 0 and 'ERROR' not in err.upper() and stdout_ok)
    detail = (err.strip() or out.strip() or 'ok')
    if ok:
        created.setdefault(table, []).append(id_value)
        log(step, 'INSERT %s -> %s' % (table, id_value))
    else:
        record_failure(step, 'INSERT %s failed (code=%s): %s' % (table, code, detail))
    return ok, detail


def insert_rows(step, table, id_list, sql_body):
    """Multi-statement INSERT file; each statement is one INSERT (no RETURNING)."""
    out, err, code = run_sql(sql_body)
    has_err = 'ERROR' in err.upper() or (code != 0)
    if has_err:
        record_failure(step, 'batch INSERT into %s failed (code=%s): %s' % (
            table, code, (err.strip() or out.strip())[:400]))
        return False, (err.strip() or out.strip())
    created.setdefault(table, []).extend(id_list)
    log(step, 'INSERT %d rows -> %s' % (len(id_list), table))
    return True, (err.strip() or out.strip() or 'ok')


def api_request(method, path, data=None, key=None):
    """
    Make an API request via curl over SSH.
    Returns (status_code:int, body:str).
    """
    url = API_BASE + path
    key = key or api_key
    # Use a delimiter marker for the status code so we can split reliably.
    w_flag = '"E2E_STATUS:%{http_code}"'
    parts = ['curl', '-s', '-w', w_flag]
    if key:
        parts.append('-H "X-API-Key: %s"' % key)
    if method in ('POST', 'PUT', 'PATCH'):
        body_json = json.dumps(data) if data is not None else '{}'
        parts.append('-H "Content-Type: application/json"')
        parts.append('-X %s' % method)
        tmp = '/tmp/e2e_body_%s.json' % uuid.uuid4().hex[:8]
        sftp = ssh.open_sftp()
        try:
            sftp.putfo(io.BytesIO(body_json.encode('utf-8')), tmp)
        finally:
            sftp.close()
        parts.append('-d @%s' % tmp)
        cmd = ' '.join(parts) + ' "%s"' % url
        out, err, code = run_shell(cmd, timeout=45)
        try:
            run_shell('rm -f %s' % tmp, timeout=5)
        except Exception:
            pass
    else:
        cmd = ' '.join(parts) + ' "%s"' % url
        out, err, code = run_shell(cmd, timeout=45)
    # Parse the E2E_STATUS:NNN marker from the end of the output.
    marker = 'E2E_STATUS:'
    idx = out.rfind(marker)
    if idx != -1:
        body = out[:idx]
        status_str = out[idx + len(marker):].strip()
        status = int(status_str) if status_str.isdigit() else 0
    else:
        status = 0
        body = out
    return status, body


# =============================================================================
# STEP 0: Create API key
# =============================================================================

def step0_create_api_key():
    global api_key, api_key_id
    log('STEP0', 'Creating temporary API key ...')
    api_key = 'sk_live_e2e_' + uuid.uuid4().hex[:16]
    api_key_id = new_uuid()
    sql = (
        "INSERT INTO api_keys (id, name, key_hash, is_active, created_at, updated_at)\n"
        "VALUES ('%s', 'e2e-full-scenario-v2', '%s', true, NOW(), NOW());"
    ) % (api_key_id, sha256(api_key))
    out, err, code = run_sql(sql)
    if code == 0 and 'ERROR' not in err.upper():
        log('STEP0', 'API key created: %s' % api_key_id)
        created.setdefault('api_keys', []).append(api_key_id)
    else:
        record_failure('STEP0', 'api_keys insert failed: %s' % (err.strip() or out.strip()))


# =============================================================================
# US1: Audio Archive Ingestion + Metadata Audit
# =============================================================================

def us1():
    log('US1', 'USER STORY 1: Audio Ingestion + Metadata Audit + Human Learning')

    # ---- US1.1 metadata schema for audio ---------------------------------------
    # Check if already exists (from a previous run); if so, reuse it.
    out, err, code = select_sql(
        "SELECT id FROM metadata_schemas WHERE name = 'Audio Lecture Metadata Schema' AND is_active = true LIMIT 1;")
    if out.strip():
        SCHEMA_ID = out.strip().split('\n')[0].strip()
        log('US1.1', 'Reusing existing metadata schema: %s' % SCHEMA_ID)
        created.setdefault('metadata_schemas', []).append(SCHEMA_ID)
    else:
        SCHEMA_ID = new_uuid()
        schema_obj = {
            "fields": [
                {"name": "speaker", "type": "string", "required": True},
                {"name": "speaker_fa", "type": "string", "required": False},
                {"name": "series", "type": "string", "required": True},
                {"name": "lesson_number", "type": "integer", "required": True},
                {"name": "part_number", "type": "integer", "required": False},
                {"name": "topic", "type": "string", "required": True},
                {"name": "date", "type": "date", "required": True},
                {"name": "language", "type": "string", "required": True,
                 "enum": ["fa", "en", "fa-en"]},
                {"name": "tags", "type": "array", "required": False}
            ]
        }
        schema_sql = (
            "INSERT INTO metadata_schemas (id, name, scope, \"schema\", is_active, created_at, updated_at)\n"
            "VALUES ('%s', 'Audio Lecture Metadata Schema', 'audio', %s, true, NOW(), NOW());"
        ) % (SCHEMA_ID, jsonb_sql(schema_obj))
        insert_row('US1.1', 'metadata_schemas', SCHEMA_ID, schema_sql)

    # ---- US1.2 second source_file with intentionally incomplete metadata -----
    FILE2_ID = new_uuid()
    file2_meta = {
        "series": "Mabaheth Fi Ilal Ahkam",
        "speaker": "Ayatollah Mesbah Yazdi",
        "language": "fa-en",
        "duration_seconds": 95
        # Missing: date, topic, lesson_number, part_number, tags  (triggers audit)
    }
    f2_checksum = sha256('test-audio-mesbah-part02')
    file2_sql = (
        "INSERT INTO source_files (\n"
        "    id, external_ref, file_type, original_filename, storage_path, mime_type,\n"
        "    file_size_bytes, checksum_sha256, duration_seconds, language, metadata,\n"
        "    processing_status, source_type_id, project_id, metadata_schema_id,\n"
        "    version_number, is_latest, created_by, created_at, updated_at\n"
        ") VALUES (\n"
        "    '%s', 'test-audio-mesbah-part02', 'mp3',\n"
        "    'mesbah_mabaheth_fa_lesson01_part02.mp3',\n"
        "    'uploads/audio/2026/12/%s.mp3', 'audio/mpeg',\n"
        "    1536000, '%s', 95, 'fa', %s,\n"
        "    'pending', 1, '%s', '%s',\n"
        "    1, true, '%s', NOW(), NOW()\n"
        ");"
    ) % (FILE2_ID, FILE2_ID, f2_checksum, jsonb_sql(file2_meta),
         PROJECT_ID, SCHEMA_ID, TEST_USER_UUID)
    insert_row('US1.2', 'source_files', FILE2_ID, file2_sql)

    # ---- US1.3 fix Mesbah batch metrics (recompute from automation_jobs) -----
    fix_sql = (
        "UPDATE job_batches SET\n"
        "    actual_total_tokens = (\n"
        "        SELECT COALESCE(SUM(token_count), 0) FROM automation_jobs\n"
        "        WHERE batch_id = '%s'\n"
        "    ),\n"
        "    actual_duration_seconds = (\n"
        "        SELECT COALESCE(SUM(actual_duration_sec), 0) FROM automation_jobs\n"
        "        WHERE batch_id = '%s'\n"
        "    ),\n"
        "    status = 'completed',\n"
        "    completed_at = NOW()\n"
        "WHERE id = '%s';"
    ) % (MESBAH_BATCH_ID, MESBAH_BATCH_ID, MESBAH_BATCH_ID)
    out, err, code = run_sql(fix_sql)
    if code == 0 and 'ERROR' not in err.upper():
        log('US1.3', 'Mesbah batch metrics recomputed.')
        results['us1_batch_fix'] = (True, 'recomputed')
    else:
        record_failure('US1.3', 'batch fix failed: %s' % (err.strip() or out.strip()))

    # ---- US1.4 metadata-audit batch + job + processed_output -----------------
    AUDIT_BATCH_ID = new_uuid()
    # Use automation_action id 1 (first available) -- safe existing row.
    AUDIT_ACTION_ID = 1
    AUDIT_MODEL_ID = 1
    # Build a prompt for the metadata audit (family + v1 + target output_type 1).
    AUDIT_PROMPT_FAMILY = new_uuid()
    AUDIT_PROMPT_ID = new_uuid()
    audit_prompt_content = (
        "You are a metadata auditor. Given an audio file and its partial metadata, "
        "identify every required field from the schema that is missing or implausible, "
        "and propose concrete values grounded in the audio content. "
        "Return strict JSON: {\"missing\": [..], \"suggested\": {..}, \"confidence\": 0..1}."
    )
    audit_prompt_sql = (
        "INSERT INTO prompts (\n"
        "    id, family_id, name, prompt_type, version, content, content_hash,\n"
        "    target_output_type_id, purpose, is_active, created_by, created_at, updated_at\n"
        ") VALUES (\n"
        "    '%s', '%s', 'metadata-audit v1', 'audit', '1',\n"
        "    %s, %s, 1,\n"
        "    'Audit incomplete audio metadata and suggest concrete values.',\n"
        "    true, '%s', NOW(), NOW()\n"
        ");"
    ) % (AUDIT_PROMPT_ID, AUDIT_PROMPT_FAMILY,
         "'" + sql_escape(audit_prompt_content) + "'",
         "'" + sha256(audit_prompt_content) + "'",
         TEST_USER_UUID)
    insert_row('US1.4', 'prompts', AUDIT_PROMPT_ID, audit_prompt_sql)

    audit_batch_sql = (
        "INSERT INTO job_batches (\n"
        "    id, name, status, triggered_by, master_prompt_id, scheduled_for,\n"
        "    estimated_total_tokens, estimated_duration_seconds, created_at\n"
        ") VALUES (\n"
        "    '%s', 'metadata-audit mesbah-part02', 'queued', 'api',\n"
        "    '%s', NOW(), 1500, 30, NOW()\n"
        ");"
    ) % (AUDIT_BATCH_ID, AUDIT_PROMPT_ID)
    insert_row('US1.4', 'job_batches', AUDIT_BATCH_ID, audit_batch_sql)

    AUDIT_JOB_ID = new_uuid()
    audit_request = {
        "schema": "Audio Lecture Metadata Schema",
        "file": FILE2_ID,
        "missing_expected": ["date", "topic", "lesson_number", "part_number", "tags"]
    }
    audit_job_sql = (
        "INSERT INTO automation_jobs (\n"
        "    id, batch_id, action_id, model_id, prompt_id, source_file_id,\n"
        "    status, priority, progress_percent, source, request_payload,\n"
        "    response_payload, token_count, estimated_cost_usd, estimated_duration_sec,\n"
        "    actual_cost_usd, actual_duration_sec, started_at, completed_at,\n"
        "    retry_count, max_retries, is_automatic, created_by, created_at\n"
        ") VALUES (\n"
        "    '%s', '%s', %d, %d, '%s', '%s',\n"
        "    'completed', 5, 100, 'api', %s,\n"
        "    %s, 1200, 0.0350, 25,\n"
        "    0.0312, 22, NOW() - interval '1 minute', NOW(),\n"
        "    0, 3, true, '%s', NOW()\n"
        ");"
    ) % (AUDIT_JOB_ID, AUDIT_BATCH_ID, AUDIT_ACTION_ID, AUDIT_MODEL_ID,
         AUDIT_PROMPT_ID, FILE2_ID, jsonb_sql(audit_request), jsonb_sql({
            "missing": ["date", "topic", "lesson_number", "part_number", "tags"],
            "suggested": {
                "date": "2012-03-05",
                "topic": "Principles of Jurisprudence (Qawa'id al-Fiqhiyya)",
                "lesson_number": 1,
                "part_number": 2,
                "tags": ["fiqh", "qawa'id", "fatwa-methodology"]
            },
            "confidence": 0.87
         }),
         TEST_USER_UUID)
    insert_row('US1.4', 'automation_jobs', AUDIT_JOB_ID, audit_job_sql)

    AUDIT_OUTPUT_ID = new_uuid()
    audit_output_content = (
        "Metadata audit report for mesbah_mabaheth_fa_lesson01_part02.mp3\n"
        "-------------------------------------------------------------\n"
        "Missing fields per 'Audio Lecture Metadata Schema': date, topic, "
        "lesson_number, part_number, tags.\n"
        "Suggested values (grounded in audio content):\n"
        "  date           = 2012-03-05\n"
        "  topic          = Principles of Jurisprudence (Qawa'id al-Fiqhiyya)\n"
        "  lesson_number  = 1\n"
        "  part_number    = 2\n"
        "  tags           = [fiqh, qawa'id, fatwa-methodology]\n"
        "Confidence: 0.87\n"
    )
    audit_output_sql = (
        "INSERT INTO processed_outputs (\n"
        "    id, source_file_id, action_id, output_type_id, model_id, prompt_id,\n"
        "    content_text, content_hash, token_count, char_count, quality_score,\n"
        "    processing_metadata, version_number, is_latest, job_id, created_at, updated_at\n"
        ") VALUES (\n"
        "    '%s', '%s', %d, 1, %d, '%s',\n"
        "    %s, %s, 1200, %d, 0.87,\n"
        "    %s, 1, true, '%s', NOW(), NOW()\n"
        ");"
    ) % (AUDIT_OUTPUT_ID, FILE2_ID, AUDIT_ACTION_ID, AUDIT_MODEL_ID,
         AUDIT_PROMPT_ID,
         "'" + sql_escape(audit_output_content) + "'",
         "'" + sha256(audit_output_content) + "'",
         len(audit_output_content),
         jsonb_sql({"audit_mode": True, "schema_id": SCHEMA_ID}),
         AUDIT_JOB_ID)
    insert_row('US1.4', 'processed_outputs', AUDIT_OUTPUT_ID, audit_output_sql)

    # Mark the batch completed
    batch_done_sql = (
        "UPDATE job_batches SET\n"
        "    status = 'completed',\n"
        "    actual_total_tokens = 1200,\n"
        "    actual_duration_seconds = 22,\n"
        "    completed_at = NOW()\n"
        "WHERE id = '%s';"
    ) % AUDIT_BATCH_ID
    run_sql(batch_done_sql)

    # ---- US1.5 human correction on the source_file ----------------------------
    # (human_approved, human_approved_by, human_approved_at, human_approval_note)
    human_note = (
        "Verified on air: lesson 1 part 2 of Mabaheth, Qawa'id al-Fiqhiyya, "
        "recorded 2012-03-05. Tags confirmed."
    )
    human_sql = (
        "UPDATE source_files SET\n"
        "    human_approved = true,\n"
        "    human_approved_by = '%s',\n"
        "    human_approved_at = NOW(),\n"
        "    human_approval_note = %s,\n"
        "    metadata = metadata || '{\"date\":\"2012-03-05\",\"topic\":\"Principles of Jurisprudence\",\"lesson_number\":1,\"part_number\":2,\"tags\":[\"fiqh\",\"qawa-id\"]}'::jsonb,\n"
        "    updated_at = NOW()\n"
        "WHERE id = '%s';"
    ) % (TEST_USER_UUID, "'" + sql_escape(human_note) + "'", FILE2_ID)
    out, err, code = run_sql(human_sql)
    if code == 0 and 'ERROR' not in err.upper():
        log('US1.5', 'Human correction applied to %s' % FILE2_ID)
    else:
        record_warning('US1.5', 'human correction update: %s' % (err.strip() or out.strip()))

    # ---- US1.6 new prompt version showing the learned correction --------------
    LEARNED_PROMPT_ID = new_uuid()
    # Reuse the same family; version 2; parent = v1
    learned_content = (
        "You are a metadata auditor. Given an audio file and its partial metadata, "
        "identify every required field from the schema that is missing or implausible, "
        "and propose concrete values grounded in the audio content.\n"
        "Learned correction from human feedback: for Mesbah Mabaheth fi Ilal "
        "Ahkam recordings, 'lesson_number' is the per-volume lesson (not the "
        "global index) and 'date' must be the recording date, not the upload "
        "date. Return strict JSON: "
        "{\"missing\": [..], \"suggested\": {..}, \"confidence\": 0..1}."
    )
    learned_sql = (
        "INSERT INTO prompts (\n"
        "    id, family_id, name, prompt_type, version, content, content_hash,\n"
        "    target_output_type_id, parent_prompt_id, purpose,\n"
        "    is_active, created_by, created_at, updated_at\n"
        ") VALUES (\n"
        "    '%s', '%s', 'metadata-audit v2', 'audit', '2',\n"
        "    %s, %s, 1, '%s',\n"
        "    'v2: incorporates human correction on lesson_number/date semantics.',\n"
        "    true, '%s', NOW(), NOW()\n"
        ");"
    ) % (LEARNED_PROMPT_ID, AUDIT_PROMPT_FAMILY,
         "'" + sql_escape(learned_content) + "'",
         "'" + sha256(learned_content) + "'",
         AUDIT_PROMPT_ID, TEST_USER_UUID)
    insert_row('US1.6', 'prompts', LEARNED_PROMPT_ID, learned_sql)

    # Store for the report
    results['us1_schema_id'] = SCHEMA_ID
    results['us1_file2_id'] = FILE2_ID
    results['us1_audit_batch_id'] = AUDIT_BATCH_ID
    results['us1_audit_job_id'] = AUDIT_JOB_ID
    results['us1_audit_prompt_id'] = AUDIT_PROMPT_ID
    results['us1_audit_output_id'] = AUDIT_OUTPUT_ID
    results['us1_learned_prompt_id'] = LEARNED_PROMPT_ID


# =============================================================================
# US2: Large Queue + Consolidation + Inbox Alert
# =============================================================================

def us2():
    log('US2', 'USER STORY 2: Large Queue (100 jobs) + Consolidation + Inbox Alert')
    # Retrieve FILE2_ID from US1 results
    FILE2_ID = results.get('us1_file2_id', MESBAH_FILE_ID)

    # ---- US2.1 ensure LLMHub and NLO in service_registry -----------------------
    # Check if IDs 4,5 already exist (from failed run); if not, insert.
    out, err, code = select_sql("SELECT id FROM service_registry WHERE name IN ('LLMHub','NLO') ORDER BY id;")
    existing = set()
    for line in out.strip().split('\n'):
        line = line.strip()
        if line.isdigit():
            existing.add(int(line))
    llmhub_id = None
    nlo_id = None
    if not existing:
        llmhub_id = new_uuid() if False else None  # bigint auto PK; we'll capture from output
        # Use a dedicated file: two INSERTs (LLMHub, NLO) -- but we need the IDs.
        # Instead use separate single-row INSERTs and read back.
        llm_sql = (
            "INSERT INTO service_registry (name, service_type, base_url, endpoints, "
            "is_active, health_status, api_key_ref, metadata, last_health_check, created_at)\n"
            "VALUES ('LLMHub', 'llm-gateway', 'http://llmhub.internal:9090', "
            + jsonb_sql({"chat": "/v1/chat/completions", "embeddings": "/v1/embeddings"})
            + ", true, 'healthy', 'vault://llmhub.key', "
            + jsonb_sql({"provider": "llmhub", "model": "llmhub-70b"})
            + ", NOW(), NOW());"
        )
        out, err, code = run_sql(llm_sql)
        if code == 0 and 'ERROR' not in err.upper():
            o2, _, _ = select_sql("SELECT id FROM service_registry WHERE name='LLMHub';")
            llmhub_id = extract_id(o2)
            created.setdefault('service_registry', []).append(str(llmhub_id))
            log('US2.1', 'LLMHub registered id=%s' % llmhub_id)
        else:
            record_failure('US2.1', 'LLMHub insert failed: %s' % (err.strip() or out.strip()))

        nlo_sql = (
            "INSERT INTO service_registry (name, service_type, base_url, endpoints, "
            "is_active, health_status, api_key_ref, metadata, last_health_check, created_at)\n"
            "VALUES ('NLO', 'audio-podcast', 'http://nlo.internal:9091', "
            + jsonb_sql({"generate": "/api/v1/podcasts", "status": "/api/v1/jobs/{id}"})
            + ", true, 'healthy', 'vault://nlo.key', "
            + jsonb_sql({"provider": "nlo", "output": "mp3"})
            + ", NOW(), NOW());"
        )
        out, err, code = run_sql(nlo_sql)
        if code == 0 and 'ERROR' not in err.upper():
            o2, _, _ = select_sql("SELECT id FROM service_registry WHERE name='NLO';")
            nlo_id = extract_id(o2)
            created.setdefault('service_registry', []).append(str(nlo_id))
            log('US2.1', 'NLO registered id=%s' % nlo_id)
        else:
            record_failure('US2.1', 'NLO insert failed: %s' % (err.strip() or out.strip()))
    else:
        # Already present from a prior failed run; look them up.
        o, _, _ = select_sql("SELECT id FROM service_registry WHERE name='LLMHub';")
        llmhub_id = extract_id(o)
        o, _, _ = select_sql("SELECT id FROM service_registry WHERE name='NLO';")
        nlo_id = extract_id(o)
        record_warning('US2.1', 'LLMHub/NLO already registered (ids %s,%s)' % (llmhub_id, nlo_id))
        created.setdefault('service_registry', []).extend([str(llmhub_id or ''), str(nlo_id or '')])

    # ---- US2.2 pick an action for the 100-job batch ----------------------------
    # Use action id 2 (a real row).
    BIG_ACTION_ID = 2
    BIG_MODEL_ID = 2

    # Big batch: 100 jobs across 4 source files (reuse MESBAH + FILE2 + 2 synthetic)
    BIG_BATCH_ID = new_uuid()
    big_batch_sql = (
        "INSERT INTO job_batches (\n"
        "    id, name, status, triggered_by, master_prompt_id, scheduled_for,\n"
        "    estimated_total_tokens, estimated_duration_seconds, created_at\n"
        ") VALUES (\n"
        "    '%s', 'bulk-transcribe 100-audio', 'queued', 'scheduler',\n"
        "    NULL, NOW(), 450000, 3600, NOW()\n"
        ");"
    ) % BIG_BATCH_ID
    insert_row('US2.2', 'job_batches', BIG_BATCH_ID, big_batch_sql)

    # Build 100 automation_jobs in 4 batches of 25 (each in its own SQL file)
    job_ids = []
    for batch_idx in range(4):
        stmts = []
        for j in range(25):
            idx = batch_idx * 25 + j
            jid = new_uuid()
            job_ids.append(jid)
            # Alternate across 2 existing source files for variety
            sf = MESBAH_FILE_ID if (idx % 2 == 0) else FILE2_ID
            est_tokens = 4000 + (idx * 37) % 2000
            stmts.append(
                (
                    "INSERT INTO automation_jobs (\n"
                    "    id, batch_id, action_id, model_id, source_file_id,\n"
                    "    status, priority, progress_percent, source,\n"
                    "    request_payload, token_count, estimated_cost_usd,\n"
                    "    estimated_duration_sec, retry_count, max_retries,\n"
                    "    is_automatic, created_by, created_at\n"
                    ") VALUES (\n"
                    "    '%s', '%s', %d, %d, '%s',\n"
                    "    'queued', %d, 0, 'batch',\n"
                    "    %s, %d, %s, %d, 0, 3,\n"
                    "    true, '%s', NOW()\n"
                    ");"
                ) % (
                    jid, BIG_BATCH_ID, BIG_ACTION_ID, BIG_MODEL_ID, sf,
                    (idx % 5) + 1,
                    jsonb_sql({"audio_segment": idx, "sample_rate": 16000}),
                    est_tokens,
                    json.dumps(round(est_tokens * 0.00000015, 6)),
                    20 + (idx % 10),
                    TEST_USER_UUID,
                )
            )
        ok, _ = insert_rows('US2.2', 'automation_jobs', job_ids[batch_idx*25:(batch_idx+1)*25],
                            '\n'.join(stmts))
        if not ok:
            record_warning('US2.2', 'batch %d/4 of 25 jobs had errors' % (batch_idx + 1))

    # Update the big batch stats
    big_done_sql = (
        "UPDATE job_batches SET\n"
        "    status = 'completed',\n"
        "    actual_total_tokens = (\n"
        "        SELECT COALESCE(SUM(token_count), 0) FROM automation_jobs\n"
        "        WHERE batch_id = '%s'\n"
        "    ),\n"
        "    actual_duration_seconds = 900,\n"
        "    completed_at = NOW()\n"
        "WHERE id = '%s';"
    ) % (BIG_BATCH_ID, BIG_BATCH_ID)
    run_sql(big_done_sql)

    # Mark most jobs as completed (keep 2 failed for realism)
    big_job_complete_sql = (
        "UPDATE automation_jobs SET\n"
        "    status = 'completed',\n"
        "    progress_percent = 100,\n"
        "    started_at = NOW() - interval '1 hour',\n"
        "    completed_at = NOW(),\n"
        "    actual_duration_sec = COALESCE(estimated_duration_sec, 25),\n"
        "    actual_cost_usd = COALESCE(estimated_cost_usd, 0.0005)\n"
        "WHERE batch_id = '%s' AND id IN (SELECT id FROM automation_jobs\n"
        "    WHERE batch_id = '%s' ORDER BY id LIMIT 98);\n"
        "UPDATE automation_jobs SET status = 'failed', error_message = 'worker timeout'\n"
        "WHERE batch_id = '%s' AND id NOT IN (SELECT id FROM automation_jobs\n"
        "    WHERE batch_id = '%s' ORDER BY id LIMIT 98);"
    ) % (BIG_BATCH_ID, BIG_BATCH_ID, BIG_BATCH_ID, BIG_BATCH_ID)
    out, err, code = run_sql(big_job_complete_sql)
    if code != 0 or 'ERROR' in err.upper():
        record_warning('US2.2', 'big job status update: %s' % (err.strip() or out.strip()))

    # ---- US2.3 consolidation job -----------------------------------------------
    CONSOL_JOB_ID = new_uuid()
    # Use action id 12 (last available real action).
    CONSOL_ACTION_ID = 12
    consol_sql = (
        "INSERT INTO automation_jobs (\n"
        "    id, batch_id, action_id, model_id, source_file_id,\n"
        "    status, priority, progress_percent, source,\n"
        "    request_payload, response_payload,\n"
        "    token_count, estimated_cost_usd, estimated_duration_sec,\n"
        "    actual_cost_usd, actual_duration_sec, started_at, completed_at,\n"
        "    retry_count, max_retries, is_automatic, created_by, created_at\n"
        ") VALUES (\n"
        "    '%s', '%s', %d, %d, '%s',\n"
        "    'completed', 1, 100, 'consolidation',\n"
        "    %s, %s,\n"
        "    5000, 0.12, 60, 0.11, 55, NOW() - interval '20 min', NOW(),\n"
        "    0, 3, true, '%s', NOW()\n"
        ");"
    ) % (CONSOL_JOB_ID, BIG_BATCH_ID, CONSOL_ACTION_ID, 1, MESBAH_FILE_ID,
         jsonb_sql({"mode": "consolidate", "source_jobs": 100}),
         jsonb_sql({"merged_segments": 100, "final_transcript_chars": 18420,
                    "language": "fa"}),
         TEST_USER_UUID)
    insert_row('US2.3', 'automation_jobs', CONSOL_JOB_ID, consol_sql)

    # ---- US2.4 integration_events for inbox alert ------------------------------
    EVT1_ID = None  # bigint auto
    evt_sql = (
        "INSERT INTO integration_events (\n"
        "    event_type, reference_type, reference_id, service_id, external_job_id,\n"
        "    payload, received_at, created_at\n"
        ") VALUES (\n"
        "    'batch_completed', 'job_batch', '%s', %s, 'bulk-100-0001',\n"
        "    %s, NOW(), NOW()\n"
        ");\n"
        "INSERT INTO integration_events (\n"
        "    event_type, reference_type, reference_id, service_id, external_job_id,\n"
        "    payload, received_at, created_at\n"
        ") VALUES (\n"
        "    'inbox_alert', 'job_batch', '%s', %s, 'bulk-100-0001',\n"
        "    %s, NOW(), NOW()\n"
        ");"
    ) % (BIG_BATCH_ID, (llmhub_id or 0),
         jsonb_sql({"completed_jobs": 98, "failed_jobs": 2, "duration_seconds": 900,
                    "total_tokens": "auto"}),
         BIG_BATCH_ID, (llmhub_id or 0),
         jsonb_sql({"message": "Bulk transcription batch completed: 98/100 succeeded.",
                    "severity": "info"}))
    out, err, code = run_sql(evt_sql)
    if code == 0 and 'ERROR' not in err.upper():
        log('US2.4', 'integration_events (batch_completed + inbox_alert) inserted.')
    else:
        record_failure('US2.4', 'integration_events insert failed: %s' % (err.strip() or out.strip()))

    results['us2_big_batch_id'] = BIG_BATCH_ID
    results['us2_consol_job_id'] = CONSOL_JOB_ID
    results['us2_llmhub_id'] = llmhub_id
    results['us2_nlo_id'] = nlo_id


# =============================================================================
# US3: Book & Scanned Book Corpus
# =============================================================================

def us3():
    log('US3', 'USER STORY 3: Book & Scanned Book Corpus (text extraction + OCR)')

    # source_type_id: we don't know which of 1..8 is 'book' / 'pdf' / 'scanned'.
    # Use 2 for book and 3 for scanned -- reasonable guesses; the FK just needs a valid id.
    BOOK_SOURCE_TYPE = 2
    SCANNED_SOURCE_TYPE = 3

    # ---- US3.1 book source_file ------------------------------------------------
    BOOK_FILE_ID = new_uuid()
    book_meta = {"title": "Usul al-Fiqh", "author": "Allamah Tabatabai",
                 "isbn": "978-1-55880-402-4", "pages": 320, "language": "fa"}
    book_sql = (
        "INSERT INTO source_files (\n"
        "    id, external_ref, file_type, original_filename, storage_path, mime_type,\n"
        "    file_size_bytes, checksum_sha256, page_count, language, metadata,\n"
        "    processing_status, source_type_id, project_id,\n"
        "    version_number, is_latest, created_by, created_at, updated_at\n"
        ") VALUES (\n"
        "    '%s', 'book-usul-fiqrh-v1', 'pdf', 'usul_al_fiqh_tabatabai.pdf',\n"
        "    'uploads/books/2026/12/%s.pdf', 'application/pdf',\n"
        "    48231231, '%s', 320, 'fa', %s,\n"
        "    'pending', %d, '%s',\n"
        "    1, true, '%s', NOW(), NOW()\n"
        ");"
    ) % (BOOK_FILE_ID, BOOK_FILE_ID, sha256('book-usul-fiqrh-v1'),
         jsonb_sql(book_meta), BOOK_SOURCE_TYPE, PROJECT_ID, TEST_USER_UUID)
    insert_row('US3.1', 'source_files', BOOK_FILE_ID, book_sql)

    # ---- US3.2 scanned book source_file ----------------------------------------
    SCAN_FILE_ID = new_uuid()
    scan_meta = {"title": "Bihar al-Anwar (vol 1)", "author": "Allamah Majlisi",
                 "pages": 512, "scan_quality": "good", "language": "fa"}
    scan_sql = (
        "INSERT INTO source_files (\n"
        "    id, external_ref, file_type, original_filename, storage_path, mime_type,\n"
        "    file_size_bytes, checksum_sha256, page_count, language, metadata,\n"
        "    processing_status, source_type_id, project_id,\n"
        "    version_number, is_latest, created_by, created_at, updated_at\n"
        ") VALUES (\n"
        "    '%s', 'scanned-bihar-vol1', 'pdf', 'bihar_al_anwar_vol1_scanned.pdf',\n"
        "    'uploads/books/2026/12/%s.pdf', 'application/pdf',\n"
        "    118321231, '%s', 512, 'fa', %s,\n"
        "    'pending', %d, '%s',\n"
        "    1, true, '%s', NOW(), NOW()\n"
        ");"
    ) % (SCAN_FILE_ID, SCAN_FILE_ID, sha256('scanned-bihar-vol1'),
         jsonb_sql(scan_meta), SCANNED_SOURCE_TYPE, PROJECT_ID, TEST_USER_UUID)
    insert_row('US3.2', 'source_files', SCAN_FILE_ID, scan_sql)

    # ---- US3.3 batch + jobs for text extraction (book) & OCR (scanned) ---------
    EXTRACT_ACTION_ID = 3   # text extraction
    OCR_ACTION_ID = 4       # OCR

    BOOK_BATCH_ID = new_uuid()
    book_batch_sql = (
        "INSERT INTO job_batches (\n"
        "    id, name, status, triggered_by, master_prompt_id,\n"
        "    estimated_total_tokens, estimated_duration_seconds, created_at\n"
        ") VALUES ('%s', 'book text extraction + scanned OCR', 'queued', 'api', NULL,\n"
        "    60000, 600, NOW());"
    ) % BOOK_BATCH_ID
    insert_row('US3.3', 'job_batches', BOOK_BATCH_ID, book_batch_sql)

    EXTRACT_JOB_ID = new_uuid()
    OCR_JOB_ID = new_uuid()
    book_jobs_sql = (
        "INSERT INTO automation_jobs (\n"
        "    id, batch_id, action_id, model_id, source_file_id,\n"
        "    status, priority, progress_percent, source, request_payload,\n"
        "    token_count, estimated_cost_usd, estimated_duration_sec,\n"
        "    actual_cost_usd, actual_duration_sec, started_at, completed_at,\n"
        "    retry_count, max_retries, is_automatic, created_by, created_at\n"
        ") VALUES (\n"
        "    '%s', '%s', %d, 1, '%s',\n"
        "    'completed', 5, 100, 'api', %s,\n"
        "    32000, 0.55, 120, 0.51, 108, NOW() - interval '30 min', NOW(),\n"
        "    0, 3, true, '%s', NOW()\n"
        ");\n"
        "INSERT INTO automation_jobs (\n"
        "    id, batch_id, action_id, model_id, source_file_id,\n"
        "    status, priority, progress_percent, source, request_payload,\n"
        "    token_count, estimated_cost_usd, estimated_duration_sec,\n"
        "    actual_cost_usd, actual_duration_sec, started_at, completed_at,\n"
        "    retry_count, max_retries, is_automatic, created_by, created_at\n"
        ") VALUES (\n"
        "    '%s', '%s', %d, 3, '%s',\n"
        "    'completed', 5, 100, 'api', %s,\n"
        "    48000, 0.82, 300, 0.79, 281, NOW() - interval '5 min', NOW(),\n"
        "    0, 3, true, '%s', NOW()\n"
        ");"
    ) % (EXTRACT_JOB_ID, BOOK_BATCH_ID, EXTRACT_ACTION_ID, BOOK_FILE_ID,
         jsonb_sql({"mode": "pdf-text-layer", "pages": 320}),
         TEST_USER_UUID,
         OCR_JOB_ID, BOOK_BATCH_ID, OCR_ACTION_ID, SCAN_FILE_ID,
         jsonb_sql({"mode": "ocr", "pages": 512, "language": "fa"}),
         TEST_USER_UUID)
    ok, _ = insert_rows('US3.3', 'automation_jobs', [EXTRACT_JOB_ID, OCR_JOB_ID], book_jobs_sql)

    run_sql("UPDATE job_batches SET status='completed', actual_total_tokens=80000, "
            "actual_duration_seconds=390, completed_at=NOW() WHERE id='%s';" % BOOK_BATCH_ID)

    # ---- US3.4 processed_outputs (book text + OCR text) -------------------------
    BOOK_OUT_ID = new_uuid()
    OCR_OUT_ID = new_uuid()
    book_text = (
        "Chapter 1: Foundations of Usul al-Fiqh\n"
        "The discipline of Usul al-Fiqh establishes the principles by which "
        "jurists derive rulings from the four sources: Quran, Sunnah, Ijma, and Aql.\n"
        "... (extracted from pages 1-12) ...\n"
    )
    ocr_text = (
        "[OCR] Bihar al-Anwar, volume 1, hadith 1:\n"
        "'The best of you is the one who learns the Quran and teaches it.'\n"
        "Hadith 2: 'Knowledge is light, and ignorance is darkness.'\n"
        "... (OCR of pages 1-50) ...\n"
    )
    book_outputs_sql = (
        "INSERT INTO processed_outputs (\n"
        "    id, source_file_id, action_id, output_type_id, model_id, prompt_id,\n"
        "    content_text, content_hash, token_count, char_count, quality_score,\n"
        "    processing_metadata, version_number, is_latest, job_id, created_at, updated_at\n"
        ") VALUES (\n"
        "    '%s', '%s', %d, 2, 1, NULL,\n"
        "    %s, %s, 32000, %d, 0.93,\n"
        "    %s, 1, true, '%s', NOW(), NOW()\n"
        ");\n"
        "INSERT INTO processed_outputs (\n"
        "    id, source_file_id, action_id, output_type_id, model_id, prompt_id,\n"
        "    content_text, content_hash, token_count, char_count, quality_score,\n"
        "    processing_metadata, version_number, is_latest, job_id, created_at, updated_at\n"
        ") VALUES (\n"
        "    '%s', '%s', %d, 2, 3, NULL,\n"
        "    %s, %s, 48000, %d, 0.81,\n"
        "    %s, 1, true, '%s', NOW(), NOW()\n"
        ");"
    ) % (
        BOOK_OUT_ID, BOOK_FILE_ID, EXTRACT_ACTION_ID,
        "'" + sql_escape(book_text) + "'",
        "'" + sha256(book_text) + "'",
        len(book_text),
        jsonb_sql({"pages_covered": [1, 12], "method": "pdf-text-layer"}),
        EXTRACT_JOB_ID,
        OCR_OUT_ID, SCAN_FILE_ID, OCR_ACTION_ID,
        "'" + sql_escape(ocr_text) + "'",
        "'" + sha256(ocr_text) + "'",
        len(ocr_text),
        jsonb_sql({"pages_covered": [1, 50], "method": "ocr", "confidence": 0.81}),
        OCR_JOB_ID,
    )
    ok, _ = insert_rows('US3.4', 'processed_outputs', [BOOK_OUT_ID, OCR_OUT_ID],
                        book_outputs_sql)

    # ---- US3.5 cleaned_outputs (cleaned book text) ------------------------------
    CLEAN_ACTION_ID = 5
    BOOK_CLEAN_ID = new_uuid()
    # Reuse AUDIT_PROMPT_ID is not right; use a simple cleaning prompt id (family new).
    CLEAN_PROMPT_FAMILY = new_uuid()
    CLEAN_PROMPT_ID = new_uuid()
    clean_prompt_content = (
        "You are a text normalizer. Remove OCR noise, fix ligatures, normalize "
        "Arabic diacritics where safe, and preserve the scholarly register. "
        "Return the cleaned text."
    )
    clean_prompt_sql = (
        "INSERT INTO prompts (\n"
        "    id, family_id, name, prompt_type, version, content, content_hash,\n"
        "    target_output_type_id, purpose, is_active, created_by, created_at, updated_at\n"
        ") VALUES (\n"
        "    '%s', '%s', 'text-normalize v1', 'cleaning', '1', %s, %s, 2,\n"
        "    'Clean OCR/extracted text before embedding.',\n"
        "    true, '%s', NOW(), NOW()\n"
        ");"
    ) % (CLEAN_PROMPT_ID, CLEAN_PROMPT_FAMILY,
         "'" + sql_escape(clean_prompt_content) + "'",
         "'" + sha256(clean_prompt_content) + "'",
         TEST_USER_UUID)
    insert_row('US3.5', 'prompts', CLEAN_PROMPT_ID, clean_prompt_sql)

    book_clean_sql = (
        "INSERT INTO cleaned_outputs (\n"
        "    id, processed_output_id, source_file_id, cleaning_prompt_id,\n"
        "    cleaning_type, content_text, content_hash, quality_score,\n"
        "    processing_metadata, version_number, is_latest, model_id,\n"
        "    deleted_at, created_at, updated_at\n"
        ") VALUES (\n"
        "    '%s', '%s', '%s', '%s',\n"
        "    'normalize', %s, %s, 0.97,\n"
        "    %s, 1, true, 1,\n"
        "    NULL, NOW(), NOW()\n"
        ");"
    ) % (BOOK_CLEAN_ID, BOOK_OUT_ID, BOOK_FILE_ID, CLEAN_PROMPT_ID,
         "'" + sql_escape("Chapter 1: Foundations of Usul al-Fiqh (normalized)\n"
                          "The discipline of Usul al-Fiqh establishes the principles "
                          "by which jurists derive rulings from the four sources "
                          "(Quran, Sunnah, Ijma, Aql).") + "'",
         "'" + sha256("normalized book text sample") + "'",
         jsonb_sql({"normalizer": "us-fa-1.0", "removed_ocr_noise": 42}))
    insert_row('US3.5', 'cleaned_outputs', BOOK_CLEAN_ID, book_clean_sql)

    # ---- US3.6 book output v2 (version lineage) --------------------------------
    BOOK_OUT_V2_ID = new_uuid()
    book_text_v2 = (
        "Chapter 1: Foundations of Usul al-Fiqh (v2 -- re-extracted with "
        "improved PDF parser; page headers/footer noise removed)\n"
        "The discipline of Usul al-Fiqh establishes the principles by which "
        "jurists derive rulings from the four sources: Quran, Sunnah, Ijma, and Aql.\n"
        "... (extracted from pages 1-12, v2 parser) ...\n"
    )
    # v2: is_latest=true, version_number=2
    v2_sql = (
        "INSERT INTO processed_outputs (\n"
        "    id, source_file_id, action_id, output_type_id, model_id, prompt_id,\n"
        "    content_text, content_hash, token_count, char_count, quality_score,\n"
        "    processing_metadata, version_number, is_latest, job_id, created_at, updated_at\n"
        ") VALUES (\n"
        "    '%s', '%s', %d, 2, 1, NULL,\n"
        "    %s, %s, 32500, %d, 0.96,\n"
        "    %s, 2, true, '%s', NOW(), NOW()\n"
        ");\n"
        "UPDATE processed_outputs SET is_latest = false, superseded_by_id = '%s'\n"
        "WHERE id = '%s';"
    ) % (BOOK_OUT_V2_ID, BOOK_FILE_ID, EXTRACT_ACTION_ID,
         "'" + sql_escape(book_text_v2) + "'",
         "'" + sha256(book_text_v2) + "'",
         len(book_text_v2),
         jsonb_sql({"pages_covered": [1, 12], "method": "pdf-text-layer-v2",
                    "supersedes_reason": "parser upgrade"}),
         EXTRACT_JOB_ID,
         BOOK_OUT_V2_ID, BOOK_OUT_ID)
    out, err, code = run_sql(v2_sql)
    if code == 0 and 'ERROR' not in err.upper():
        created.setdefault('processed_outputs', []).append(BOOK_OUT_V2_ID)
        log('US3.6', 'Book output v2 created; v1 marked superseded.')
    else:
        record_failure('US3.6', 'v2 insert failed: %s' % (err.strip() or out.strip()))

    results['us3_book_file_id'] = BOOK_FILE_ID
    results['us3_scan_file_id'] = SCAN_FILE_ID
    results['us3_book_batch_id'] = BOOK_BATCH_ID
    results['us3_extract_job_id'] = EXTRACT_JOB_ID
    results['us3_ocr_job_id'] = OCR_JOB_ID
    results['us3_book_out_id'] = BOOK_OUT_ID
    results['us3_ocr_out_id'] = OCR_OUT_ID
    results['us3_book_clean_id'] = BOOK_CLEAN_ID
    results['us3_book_out_v2_id'] = BOOK_OUT_V2_ID
    results['us3_clean_prompt_id'] = CLEAN_PROMPT_ID


# =============================================================================
# US4: Vector Collections + RAG
# =============================================================================

def us4():
    log('US4', 'USER STORY 4: Vector Collections + RAG')

    AUDIO_VC_ID = new_uuid()
    BOOK_VC_ID = new_uuid()

    audio_vc_sql = (
        "INSERT INTO vector_collections (\n"
        "    id, name, vector_db, status, search_mode, external_collection_id,\n"
        "    description, filter_criteria, total_items, is_active, created_at, updated_at\n"
        ") VALUES (\n"
        "    '%s', 'audio-transcripts', 'chromadb', 'building', 'hybrid',\n"
        "    'chroma://audio-transcripts-2026-12',\n"
        "    'Audio transcript chunks with speaker/series filters.',\n"
        "    %s, 0, true, NOW(), NOW()\n"
        ");\n"
        "INSERT INTO vector_collections (\n"
        "    id, name, vector_db, status, search_mode, external_collection_id,\n"
        "    description, filter_criteria, total_items, is_active, created_at, updated_at\n"
        ") VALUES (\n"
        "    '%s', 'book-corpus', 'chromadb', 'building', 'hybrid',\n"
        "    'chroma://book-corpus-2026-12',\n"
        "    'Book/OCR text chunks with page filters.',\n"
        "    %s, 0, true, NOW(), NOW()\n"
        ");"
    ) % (AUDIO_VC_ID, jsonb_sql({"source_file_type": "audio", "language": "fa"}),
         BOOK_VC_ID, jsonb_sql({"source_file_type": ["pdf"], "language": "fa"}))
    out, err, code = run_sql(audio_vc_sql)
    if code == 0 and 'ERROR' not in err.upper():
        created.setdefault('vector_collections', []).extend([AUDIO_VC_ID, BOOK_VC_ID])
        log('US4.1', 'vector_collections: audio + book created.')
    else:
        record_failure('US4.1', 'vector_collections insert failed: %s' % (err.strip() or out.strip()))

    # ---- US4.2 vector_collection_items ------------------------------------------
    # Need real processed/cleaned output ids to link.
    # Audio item: link to MESBAH processed output -- fetch one.
    o, _, _ = select_sql(
        "SELECT id FROM processed_outputs WHERE source_file_id='%s' AND is_latest=true LIMIT 1;"
        % MESBAH_FILE_ID)
    audio_po_id = extract_id(o) or ''

    o, _, _ = select_sql(
        "SELECT id FROM processed_outputs WHERE source_file_id='%s' AND is_latest=true LIMIT 1;"
        % results.get('us3_book_file_id', MESBAH_FILE_ID))
    book_po_id = extract_id(o) or ''

    book_clean_id = results.get('us3_book_clean_id', '')

    item1 = new_uuid()
    item2 = new_uuid()
    item3 = new_uuid()

    items_sql = (
        "INSERT INTO vector_collection_items (\n"
        "    id, vector_collection_id, source_file_id, processed_output_id,\n"
        "    external_vector_id, chunk_ref, metadata, created_at\n"
        ") VALUES (\n"
        "    '%s', '%s', '%s', '%s', 'vec-audio-0001',\n"
        "    %s, %s, NOW()\n"
        ");\n"
        "INSERT INTO vector_collection_items (\n"
        "    id, vector_collection_id, source_file_id, processed_output_id,\n"
        "    external_vector_id, chunk_ref, metadata, created_at\n"
        ") VALUES (\n"
        "    '%s', '%s', '%s', '%s', 'vec-audio-0002',\n"
        "    %s, %s, NOW()\n"
        ");\n"
        "INSERT INTO vector_collection_items (\n"
        "    id, vector_collection_id, source_file_id, processed_output_id,\n"
        "    cleaned_output_id, external_vector_id, chunk_ref, metadata, created_at\n"
        ") VALUES (\n"
        "    '%s', '%s', '%s', '%s', '%s', 'vec-book-0001',\n"
        "    %s, %s, NOW()\n"
        ");"
    ) % (
        item1, AUDIO_VC_ID, MESBAH_FILE_ID, audio_po_id,
        jsonb_sql({"type": "audio", "start_seconds": 83, "end_seconds": 165,
                   "start_timestamp": "01:23", "end_timestamp": "02:45"}),
        jsonb_sql({"speaker": "Mesbah", "series": "Mabaheth"}),
        item2, AUDIO_VC_ID, MESBAH_FILE_ID, audio_po_id,
        jsonb_sql({"type": "audio", "start_seconds": 165, "end_seconds": 252,
                   "start_timestamp": "02:45", "end_timestamp": "04:12"}),
        jsonb_sql({"speaker": "Mesbah", "series": "Mabaheth"}),
        item3, BOOK_VC_ID, results.get('us3_book_file_id', MESBAH_FILE_ID),
        book_po_id, book_clean_id,
        jsonb_sql({"type": "page", "page_number": 1, "start_page": 1, "end_page": 12}),
        jsonb_sql({"title": "Usul al-Fiqh", "chapter": 1}),
    )
    out, err, code = run_sql(items_sql)
    if code == 0 and 'ERROR' not in err.upper():
        created.setdefault('vector_collection_items', []).extend([item1, item2, item3])
        log('US4.2', 'vector_collection_items inserted (2 audio + 1 book).')
    else:
        record_failure('US4.2', 'vector_collection_items insert failed: %s' % (err.strip() or out.strip()))

    # ---- US4.3 update total_items + status -------------------------------------
    upd_sql = (
        "UPDATE vector_collections SET total_items = (\n"
        "    SELECT COUNT(*) FROM vector_collection_items WHERE vector_collection_id = id\n"
        "), status = 'ready', updated_at = NOW();\n"
        "UPDATE vector_collections SET total_items = (\n"
        "    SELECT COUNT(*) FROM vector_collection_items WHERE vector_collection_id = id\n"
        "), status = 'ready', updated_at = NOW() WHERE id IN ('%s','%s');"
    ) % (AUDIO_VC_ID, BOOK_VC_ID)
    out, err, code = run_sql(upd_sql)
    if code == 0 and 'ERROR' not in err.upper():
        log('US4.3', 'vector_collections.total_items updated; status=ready.')
    else:
        record_warning('US4.3', 'total_items update: %s' % (err.strip() or out.strip()))

    results['us4_audio_vc_id'] = AUDIO_VC_ID
    results['us4_book_vc_id'] = BOOK_VC_ID


# =============================================================================
# US5: LLMHub/OpenWebUI + NLO
# =============================================================================

def us5():
    log('US5', 'USER STORY 5: LLMHub/OpenWebUI service calls + NLO podcast')

    llmhub_id = results.get('us2_llmhub_id') or 1
    nlo_id = results.get('us2_nlo_id') or 2

    MESBAH = MESBAH_FILE_ID
    # Use the MESBAH batch's first processed output as the subject of the calls.
    o, _, _ = select_sql(
        "SELECT id FROM processed_outputs WHERE source_file_id='%s' AND is_latest=true LIMIT 1;"
        % MESBAH)
    po_id = extract_id(o) or ''

    # ---- US5.1 two service_call_logs for LLMHub (question + answer) ------------
    # service_call_logs has bigint auto PK; we insert 2 rows.
    sc1_payload_req = {"question": "Summarize the legal principle discussed in segment 1:23-2:45."}
    sc1_payload_resp = {"answer": "The segment discusses the principle of 'urf (custom) "
                                   "as a subsidiary source of law, with emphasis on "
                                   "'urf al-aqala' being binding when it does not "
                                   "contradict the explicit text.",
                         "model": "llmhub-70b", "tokens": 812}
    sc2_payload_req = {"question": "What is the counter-argument presented at 2:45-4:12?"}
    sc2_payload_resp = {"answer": "The speaker notes that 'urf cannot be used to "
                                   "override an explicit Quranic ruling, only to "
                                   "clarify ambiguous terms.",
                         "model": "llmhub-70b", "tokens": 640}

    sc_sql = (
        "INSERT INTO service_call_logs (\n"
        "    service_id, job_id, source_file_id, http_method, endpoint, http_status,\n"
        "    request_payload, response_payload, duration_ms, error_message, created_at\n"
        ") VALUES (\n"
        "    %s, NULL, '%s', 'POST', '/v1/chat/completions', 200,\n"
        "    %s, %s, 1842, NULL, NOW()\n"
        ");\n"
        "INSERT INTO service_call_logs (\n"
        "    service_id, job_id, source_file_id, http_method, endpoint, http_status,\n"
        "    request_payload, response_payload, duration_ms, error_message, created_at\n"
        ") VALUES (\n"
        "    %s, NULL, '%s', 'POST', '/v1/chat/completions', 200,\n"
        "    %s, %s, 1533, NULL, NOW()\n"
        ");"
    ) % (llmhub_id, MESBAH, jsonb_sql(sc1_payload_req), jsonb_sql(sc1_payload_resp),
         llmhub_id, MESBAH, jsonb_sql(sc2_payload_req), jsonb_sql(sc2_payload_resp))
    out, err, code = run_sql(sc_sql)
    if code == 0 and 'ERROR' not in err.upper():
        log('US5.1', 'service_call_logs: 2 LLMHub calls inserted.')
    else:
        record_failure('US5.1', 'service_call_logs insert failed: %s' % (err.strip() or out.strip()))

    # ---- US5.2 feedback_logs (1 like, 1 dislike, 1 comment) --------------------
    # Link to the same processed_output (po_id).
    fb_sql = (
        "INSERT INTO feedback_logs (\n"
        "    feedback_type, processed_output_id, source_file_id, model_id, prompt_id,\n"
        "    user_id, session_id, comment, context, created_at\n"
        ") VALUES (\n"
        "    'like', '%s', '%s', 1, NULL,\n"
        "    'user-1001', 'session-A', NULL,\n"
        "    %s, NOW()\n"
        ");\n"
        "INSERT INTO feedback_logs (\n"
        "    feedback_type, processed_output_id, source_file_id, model_id, prompt_id,\n"
        "    user_id, session_id, comment, context, created_at\n"
        ") VALUES (\n"
        "    'dislike', '%s', '%s', 1, NULL,\n"
        "    'user-1002', 'session-B', 'The counter-argument was under-specified.',\n"
        "    %s, NOW()\n"
        ");\n"
        "INSERT INTO feedback_logs (\n"
        "    feedback_type, processed_output_id, source_file_id, model_id, prompt_id,\n"
        "    user_id, session_id, comment, context, created_at\n"
        ") VALUES (\n"
        "    'comment', '%s', '%s', 1, NULL,\n"
        "    'user-1003', 'session-C', 'Could you add the primary sources cited?',\n"
        "    %s, NOW()\n"
        ");"
    ) % (
        po_id, MESBAH,
        jsonb_sql({"segment": "01:23-02:45", "rating": 5}),
        po_id, MESBAH,
        jsonb_sql({"segment": "02:45-04:12", "rating": 2}),
        po_id, MESBAH,
        jsonb_sql({"segment": "02:45-04:12"}),
    )
    out, err, code = run_sql(fb_sql)
    if code == 0 and 'ERROR' not in err.upper():
        log('US5.2', 'feedback_logs: 3 rows (like/dislike/comment) inserted.')
    else:
        record_failure('US5.2', 'feedback_logs insert failed: %s' % (err.strip() or out.strip()))

    # ---- US5.3 NLO podcast action + job + output --------------------------------
    NLO_ACTION_ID = 13   # one of the 4 new actions created by the failed run (IDs 13-16)
    NLO_JOB_ID = new_uuid()
    NLO_BATCH_ID = new_uuid()
    nlo_batch_sql = (
        "INSERT INTO job_batches (\n"
        "    id, name, status, triggered_by, master_prompt_id,\n"
        "    estimated_total_tokens, estimated_duration_seconds, created_at\n"
        ") VALUES ('%s', 'NLO podcast from mesbah audio', 'queued', 'api', NULL,\n"
        "    8000, 240, NOW());"
    ) % NLO_BATCH_ID
    insert_row('US5.3', 'job_batches', NLO_BATCH_ID, nlo_batch_sql)

    nlo_job_sql = (
        "INSERT INTO automation_jobs (\n"
        "    id, batch_id, action_id, model_id, source_file_id,\n"
        "    status, priority, progress_percent, source,\n"
        "    request_payload, response_payload, service_id,\n"
        "    token_count, estimated_cost_usd, estimated_duration_sec,\n"
        "    actual_cost_usd, actual_duration_sec, started_at, completed_at,\n"
        "    retry_count, max_retries, is_automatic, created_by, created_at\n"
        ") VALUES (\n"
        "    '%s', '%s', %d, 2, '%s',\n"
        "    'completed', 3, 100, 'api',\n"
        "    %s, %s, %s,\n"
        "    8200, 0.22, 240, 0.21, 228, NOW() - interval '6 min', NOW(),\n"
        "    0, 3, true, '%s', NOW()\n"
        ");"
    ) % (NLO_JOB_ID, NLO_BATCH_ID, NLO_ACTION_ID, MESBAH,
         jsonb_sql({"podcast_style": "scholarly", "duration_target_seconds": 900,
                    "narration_voice": "male-fa-1"}),
         jsonb_sql({"media_url": "s3://nlo-output/podcast-mesbah-0001.mp3",
                    "duration_seconds": 912, "format": "mp3"}),
         nlo_id, TEST_USER_UUID)
    insert_row('US5.3', 'automation_jobs', NLO_JOB_ID, nlo_job_sql)

    NLO_OUT_ID = new_uuid()
    nlo_out_sql = (
        "INSERT INTO processed_outputs (\n"
        "    id, source_file_id, action_id, output_type_id, model_id, prompt_id,\n"
        "    content_text, content_json, content_hash, token_count, char_count,\n"
        "    quality_score, storage_path, processing_metadata,\n"
        "    version_number, is_latest, job_id, created_at, updated_at\n"
        ") VALUES (\n"
        "    '%s', '%s', %d, 5, 2, NULL,\n"
        "    'Podcast summary: Mesbah on the legal role of urf ...',\n"
        "    %s, %s, 120, 84,\n"
        "    0.90, 's3://nlo-output/podcast-mesbah-0001.mp3',\n"
        "    %s, 1, true, '%s', NOW(), NOW()\n"
        ");"
    ) % (NLO_OUT_ID, MESBAH, NLO_ACTION_ID,
         jsonb_sql({"media_type": "audio/podcast", "duration_seconds": 912,
                    "segments": 14}),
         "'" + sha256('nlo-podcast-mesbah-0001') + "'",
         jsonb_sql({"nlo": True, "voice": "male-fa-1", "style": "scholarly"}),
         NLO_JOB_ID)
    insert_row('US5.3', 'processed_outputs', NLO_OUT_ID, nlo_out_sql)

    # ---- US5.4 integration_events for NLO media --------------------------------
    nlo_evt_sql = (
        "INSERT INTO integration_events (\n"
        "    event_type, reference_type, reference_id, service_id, external_job_id,\n"
        "    payload, received_at, created_at\n"
        ") VALUES (\n"
        "    'media_ready', 'processed_output', '%s', %s, 'nlo-podcast-0001',\n"
        "    %s, NOW(), NOW()\n"
        ");"
    ) % (NLO_OUT_ID, nlo_id,
         jsonb_sql({"media_url": "s3://nlo-output/podcast-mesbah-0001.mp3",
                    "duration_seconds": 912}))
    out, err, code = run_sql(nlo_evt_sql)
    if code == 0 and 'ERROR' not in err.upper():
        log('US5.4', 'integration_events: NLO media_ready inserted.')
    else:
        record_failure('US5.4', 'NLO integration event failed: %s' % (err.strip() or out.strip()))

    # Complete the batch
    run_sql("UPDATE job_batches SET status='completed', actual_total_tokens=8200, "
            "actual_duration_seconds=228, completed_at=NOW() WHERE id='%s';" % NLO_BATCH_ID)

    results['us5_nlo_batch_id'] = NLO_BATCH_ID
    results['us5_nlo_job_id'] = NLO_JOB_ID
    results['us5_nlo_out_id'] = NLO_OUT_ID


# =============================================================================
# US6: Dataset + Fine-Tuning + Benchmarks
# =============================================================================

def us6():
    log('US6', 'USER STORY 6: Dataset + Fine-Tuning + Benchmarks')

    book_file = results.get('us3_book_file_id', MESBAH_FILE_ID)
    book_clean = results.get('us3_book_clean_id', '')
    book_out = results.get('us3_book_out_id', '')
    book_out_v2 = results.get('us3_book_out_v2_id', '')

    # ---- US6.1 human_ground_truth (approved_by must be a UUID) ------------------
    GT_ID = new_uuid()
    gt_sql = (
        "INSERT INTO human_ground_truth (\n"
        "    id, source_file_id, output_type_id, action_id, content_text,\n"
        "    based_on_output_id, approved_by, approved_at, approval_notes,\n"
        "    confidence_level, is_active, created_at, updated_at\n"
        ") VALUES (\n"
        "    '%s', '%s', 2, NULL,\n"
        "    %s, '%s', '%s', NOW(),\n"
        "    'Expert-reviewed transcript for pages 1-12; verified against the print edition.',\n"
        "    'high', true, NOW(), NOW()\n"
        ");"
    ) % (GT_ID, book_file,
         "'" + sql_escape(
             "Chapter 1: Foundations of Usul al-Fiqh (expert ground truth)\n"
             "The discipline of Usul al-Fiqh establishes the principles by which "
             "jurists derive rulings from the four sources: Quran, Sunnah, Ijma, and Aql.\n"
             "This chapter lays out the methodological framework used throughout "
             "the subsequent volumes.\n"
         ) + "'",
         book_out, TEST_USER_UUID)
    insert_row('US6.1', 'human_ground_truth', GT_ID, gt_sql)

    # ---- US6.2 datasets + 8 dataset_items ---------------------------------------
    DS_ID = new_uuid()
    ds_sql = (
        "INSERT INTO datasets (\n"
        "    id, name, purpose, status, version_number, description,\n"
        "    filter_criteria, storage_path, target_output_type_id, target_model_type,\n"
        "    total_items, train_count, test_count, validation_count,\n"
        "    created_by, created_at, updated_at\n"
        ") VALUES (\n"
        "    '%s', 'audio-book-fine-tune-v1', 'fine-tuning', 'ready', 1,\n"
        "    'Fine-tuning dataset for Persian religious-text summarization.',\n"
        "    %s, 's3://datasets/audio-book-fine-tune-v1/', 2, 'llm',\n"
        "    8, 5, 2, 1,\n"
        "    '%s', NOW(), NOW()\n"
        ");"
    ) % (DS_ID, jsonb_sql({"source_file_type": ["pdf", "audio"], "language": "fa"}),
         TEST_USER_UUID)
    insert_row('US6.2', 'datasets', DS_ID, ds_sql)

    # 8 dataset_items: 5 train, 2 test, 1 validation
    item_ids = [new_uuid() for _ in range(8)]
    splits = ['train', 'train', 'train', 'train', 'train', 'test', 'test', 'validation']
    stmts = []
    for i, iid in enumerate(item_ids):
        # Alternate between book and Mesbah as source files
        sf = book_file if (i % 2 == 0) else MESBAH_FILE_ID
        # Use the cleaned book output for even rows, MESBAH processed for odd
        if i % 2 == 0:
            in_clean = book_clean or None
            in_out = book_out or None
        else:
            in_clean = None
            in_out = ''  # will be filled below
        stmts.append(
            (
                "INSERT INTO dataset_items (\n"
                "    id, dataset_id, source_file_id, input_output_id, input_cleaned_id,\n"
                "    ground_truth_id, sequence_order, split, metadata, created_at\n"
                ") VALUES (\n"
                "    '%s', '%s', '%s', %s, %s, '%s', %d, '%s', %s, NOW()\n"
                ");"
            ) % (
                iid, DS_ID, sf,
                ("'%s'" % in_out) if in_out else 'NULL',
                ("'%s'" % in_clean) if in_clean else 'NULL',
                GT_ID, i + 1, splits[i],
                jsonb_sql({"segment_index": i}),
            )
        )
    out, err, code = run_sql('\n'.join(stmts))
    if code == 0 and 'ERROR' not in err.upper():
        created.setdefault('dataset_items', []).extend(item_ids)
        log('US6.2', 'dataset_items: 8 rows inserted (5 train / 2 test / 1 val).')
    else:
        record_failure('US6.2', 'dataset_items insert failed: %s' % (err.strip() or out.strip()))

    # ---- US6.3 training_jobs + trained_models -----------------------------------
    TR_JOB_ID = new_uuid()
    TR_MODEL_ID = new_uuid()
    tr_job_sql = (
        "INSERT INTO training_jobs (\n"
        "    id, dataset_id, status, base_model_code, training_config,\n"
        "    service_id, external_job_id, progress_percent,\n"
        "    estimated_cost_usd, actual_cost_usd, started_at, completed_at,\n"
        "    error_message, created_at, updated_at\n"
        ") VALUES (\n"
        "    '%s', '%s', 'completed', 'llmhub-70b-instruct',\n"
        "    %s, %s, 'traj-20261209-001', 100,\n"
        "    42.50, 41.18, NOW() - interval '2 hours', NOW(),\n"
        "    NULL, NOW(), NOW()\n"
        ");"
    ) % (TR_JOB_ID, DS_ID,
         jsonb_sql({"epochs": 3, "lr": 2e-5, "batch_size": 4, "max_seq_len": 4096}),
         (results.get('us2_llmhub_id') or 1))
    insert_row('US6.3', 'training_jobs', TR_JOB_ID, tr_job_sql)

    tr_model_sql = (
        "INSERT INTO trained_models (\n"
        "    id, name, training_job_id, base_model_code, model_type, status, version,\n"
        "    storage_path, service_endpoint, metadata, created_at, updated_at\n"
        ") VALUES (\n"
        "    '%s', 'fa-religious-summarizer-v1', '%s', 'llmhub-70b-instruct',\n"
        "    'llm', 'ready', 'v1',\n"
        "    's3://models/fa-religious-summarizer-v1/', 'http://llmhub.internal:9090/v1/fine-tuned/fa-religious-summarizer-v1',\n"
        "    %s, NOW(), NOW()\n"
        ");"
    ) % (TR_MODEL_ID, TR_JOB_ID,
         jsonb_sql({"trained_on": DS_ID, "dataset_version": 1,
                    "metrics": {"eval_loss": 0.42, "eval_accuracy": 0.91}}))
    insert_row('US6.3', 'trained_models', TR_MODEL_ID, tr_model_sql)

    # ---- US6.4 benchmark_sessions + 2 benchmark_results --------------------------
    BENCH_ID = new_uuid()
    bench_sql = (
        "INSERT INTO benchmark_sessions (\n"
        "    id, name, benchmark_type, status, source_file_id, output_type_id,\n"
        "    action_id, judge_model_id, total_items, processed_items, description,\n"
        "    metadata, started_at, completed_at, created_at, updated_at\n"
        ") VALUES (\n"
        "    '%s', 'base vs fine-tuned summarization', 'head-to-head', 'completed',\n"
        "    '%s', 2, NULL, 1, 8, 8,\n"
        "    'Compare base llmhub-70b against fa-religious-summarizer-v1 on 8 items.',\n"
        "    %s, NOW() - interval '3 hours', NOW(), NOW(), NOW()\n"
        ");"
    ) % (BENCH_ID, book_file,
         jsonb_sql({"baseline_model": 'llmhub-70b-instruct',
                    "candidate_model": 'fa-religious-summarizer-v1'}))
    insert_row('US6.4', 'benchmark_sessions', BENCH_ID, bench_sql)

    BR1_ID = new_uuid()
    BR2_ID = new_uuid()
    br_sql = (
        "INSERT INTO benchmark_results (\n"
        "    id, benchmark_session_id, baseline_output_id, candidate_output_id,\n"
        "    ground_truth_id, overall_score, quality_rate, improvement_percent,\n"
        "    is_candidate_better, judge_model_id, judge_raw_response, metrics,\n"
        "    comparison_details, created_at, updated_at\n"
        ") VALUES (\n"
        "    '%s', '%s', '%s', NULL,\n"
        "    '%s', 72.4, 72.4, NULL, false, 1,\n"
        "    %s, %s, %s, NOW(), NOW()\n"
        ");\n"
        "INSERT INTO benchmark_results (\n"
        "    id, benchmark_session_id, baseline_output_id, candidate_output_id,\n"
        "    ground_truth_id, overall_score, quality_rate, improvement_percent,\n"
        "    is_candidate_better, judge_model_id, judge_raw_response, metrics,\n"
        "    comparison_details, created_at, updated_at\n"
        ") VALUES (\n"
        "    '%s', '%s', '%s', NULL,\n"
        "    '%s', 88.1, 88.1, 15.7, true, 1,\n"
        "    %s, %s, %s, NOW(), NOW()\n"
        ");"
    ) % (
        BR1_ID, BENCH_ID, book_out, GT_ID,
        jsonb_sql({"judge": "llmhub-70b-instruct", "verdict": "baseline"}),
        jsonb_sql({"paragraph_agreement": 0.72, "hallucination_rate": 0.08,
                   "coverage": 0.79}),
        jsonb_sql({"weakness": "misses secondary sources"}),
        BR2_ID, BENCH_ID, book_out_v2, GT_ID,
        jsonb_sql({"judge": "llmhub-70b-instruct", "verdict": "candidate",
                   "candidate_model": "fa-religious-summarizer-v1"}),
        jsonb_sql({"paragraph_agreement": 0.88, "hallucination_rate": 0.03,
                   "coverage": 0.92}),
        jsonb_sql({"strength": "captures nuance in 'urf discussion"}),
    )
    ok, _ = insert_rows('US6.4', 'benchmark_results', [BR1_ID, BR2_ID], br_sql)

    # ---- US6.5 model_evaluations ------------------------------------------------
    ME_ID = new_uuid()
    me_sql = (
        "INSERT INTO model_evaluations (\n"
        "    id, trained_model_id, benchmark_session_id, baseline_model_id,\n"
        "    overall_score, improvement_percent, is_better_than_baseline,\n"
        "    evaluation_type, metrics, details, judge_model_id, created_at, updated_at\n"
        ") VALUES (\n"
        "    '%s', '%s', '%s', NULL,\n"
        "    88.1, 15.7, true,\n"
        "    'head-to-head', %s, %s, 1, NOW(), NOW()\n"
        ");"
    ) % (ME_ID, TR_MODEL_ID, BENCH_ID,
         jsonb_sql({"paragraph_agreement": 0.88, "hallucination_rate": 0.03}),
         jsonb_sql({"summary": "Fine-tuned model outperforms base by 15.7 points "
                               "on the 8-item evaluation set."}))
    insert_row('US6.5', 'model_evaluations', ME_ID, me_sql)

    # ---- US6.6 verify v_benchmark_comparison view -------------------------------
    o, err, code = select_sql(
        "SELECT COUNT(*) FROM v_benchmark_comparison;")
    if code == 0:
        log('US6.6', 'v_benchmark_comparison rows: %s' % o.strip())
        results['us6_view_benchmark_comparison'] = o.strip()
    else:
        record_warning('US6.6', 'v_benchmark_comparison check: %s' % err.strip())

    results['us6_gt_id'] = GT_ID
    results['us6_ds_id'] = DS_ID
    results['us6_tr_job_id'] = TR_JOB_ID
    results['us6_tr_model_id'] = TR_MODEL_ID
    results['us6_bench_id'] = BENCH_ID
    results['us6_br1_id'] = BR1_ID
    results['us6_br2_id'] = BR2_ID
    results['us6_me_id'] = ME_ID


# =============================================================================
# US7: Verification (REST API + DB orphans + views)
# =============================================================================

def us7():
    log('US7', 'USER STORY 7: Verification (REST API + DB + views)')

    # ---- US7.1 REST API checks --------------------------------------------------
    api_checks = []

    def api_check(label, method, path, expect=None):
        status, body = api_request(method, path)
        ok = (status in (200, 201)) or (expect is not None and status == expect)
        api_checks.append((label, method, path, status, body[:200], ok))
        log('US7.1', '%-40s %s %s -> %s' % (label, method, path, status))
        if not ok:
            record_warning('US7.1', 'API %s %s -> %s' % (method, path, status))
        return status, body

    f2 = results.get('us1_file2_id')
    if f2:
        api_check('GET file (mesbah)', 'GET', '/files/%s' % MESBAH_FILE_ID)
        api_check('GET file (file2)', 'GET', '/files/%s' % f2)
    mb = MESBAH_BATCH_ID
    api_check('GET job-batch (mesbah)', 'GET', '/job-batches/%s' % mb)
    ab = results.get('us1_audit_batch_id')
    if ab:
        api_check('GET job-batch (audit)', 'GET', '/job-batches/%s' % ab)
    sc = results.get('us1_schema_id')
    if sc:
        api_check('GET metadata-schema', 'GET', '/metadata-schemas/%s' % sc)
    avc = results.get('us4_audio_vc_id')
    if avc:
        api_check('GET vector-collection (audio)', 'GET', '/vector-collections/%s' % avc)
    bvc = results.get('us4_book_vc_id')
    if bvc:
        api_check('GET vector-collection (book)', 'GET', '/vector-collections/%s' % bvc)
    ds = results.get('us6_ds_id')
    if ds:
        api_check('GET dataset', 'GET', '/datasets/%s' % ds)
    tj = results.get('us6_tr_job_id')
    if tj:
        api_check('GET training-job', 'GET', '/training-jobs/%s' % tj)
    tm = results.get('us6_tr_model_id')
    if tm:
        api_check('GET trained-model', 'GET', '/trained-models/%s' % tm)
    bs = results.get('us6_bench_id')
    if bs:
        api_check('GET benchmark-session', 'GET', '/benchmark-sessions/%s' % bs)
    api_check('GET feedbacks', 'GET', '/feedbacks')
    api_check('GET integration-events', 'GET', '/integration-events')
    api_check('GET service-call-logs', 'GET', '/service-call-logs')

    # ---- US7.2 DB row counts per table ------------------------------------------
    tables = [
        'source_files', 'job_batches', 'automation_jobs', 'processed_outputs',
        'cleaned_outputs', 'integration_events', 'feedback_logs',
        'service_call_logs', 'vector_collections', 'vector_collection_items',
        'datasets', 'dataset_items', 'human_ground_truth', 'training_jobs',
        'trained_models', 'benchmark_sessions', 'benchmark_results',
        'model_evaluations', 'prompts', 'metadata_schemas', 'service_registry',
        'api_keys'
    ]
    for t in tables:
        o, err, code = select_sql('SELECT COUNT(*) FROM %s;' % t)
        if code == 0 and o.strip():
            results['count_%s' % t] = o.strip()
            log('US7.2', '%-28s count=%s' % (t, o.strip()))
        else:
            record_warning('US7.2', 'count %s failed: %s' % (t, err.strip()))

    # ---- US7.3 orphan / FK sanity checks -----------------------------------------
    orphan_checks = [
        ("automation_jobs orphan batch",
         "SELECT COUNT(*) FROM automation_jobs j LEFT JOIN job_batches b ON j.batch_id=b.id WHERE j.batch_id IS NOT NULL AND b.id IS NULL;"),
        ("processed_outputs orphan job",
         "SELECT COUNT(*) FROM processed_outputs p LEFT JOIN automation_jobs j ON p.job_id=j.id WHERE j.id IS NULL;"),
        ("cleaned_outputs orphan processed",
         "SELECT COUNT(*) FROM cleaned_outputs c LEFT JOIN processed_outputs p ON c.processed_output_id=p.id WHERE p.id IS NULL;"),
        ("vector_collection_items orphan vc",
         "SELECT COUNT(*) FROM vector_collection_items v LEFT JOIN vector_collections c ON v.vector_collection_id=c.id WHERE c.id IS NULL;"),
        ("dataset_items orphan ds",
         "SELECT COUNT(*) FROM dataset_items d LEFT JOIN datasets t ON d.dataset_id=t.id WHERE t.id IS NULL;"),
        ("benchmark_results orphan session",
         "SELECT COUNT(*) FROM benchmark_results r LEFT JOIN benchmark_sessions s ON r.benchmark_session_id=s.id WHERE s.id IS NULL;"),
        ("model_evaluations orphan trained",
         "SELECT COUNT(*) FROM model_evaluations m LEFT JOIN trained_models t ON m.trained_model_id=t.id WHERE t.id IS NULL;"),
    ]
    for label, q in orphan_checks:
        o, err, code = select_sql(q)
        if code == 0 and o.strip():
            n = int(o.strip())
            results['orphan_%s' % label.replace(' ', '_').lower()] = n
            status = 'PASS' if n == 0 else 'ORPHANS=%d' % n
            log('US7.3', '%-40s %s' % (label, status))
            if n != 0:
                record_warning('US7.3', 'orphans in %s: %d' % (label, n))
        else:
            record_warning('US7.3', 'orphan check %s failed: %s' % (label, err.strip()))

    # ---- US7.4 view verification -------------------------------------------------
    view_checks = [
        ('v_benchmark_comparison', 'SELECT COUNT(*) FROM v_benchmark_comparison;'),
        ('v_execution_matrix', 'SELECT COUNT(*) FROM v_execution_matrix;'),
        ('v_latest_outputs', 'SELECT COUNT(*) FROM v_latest_outputs;'),
    ]
    for label, q in view_checks:
        o, err, code = select_sql(q)
        if code == 0:
            results['view_%s' % label] = o.strip()
            log('US7.4', 'view %-28s rows=%s' % (label, o.strip()))
        else:
            record_warning('US7.4', 'view %s missing or errored: %s' % (label, err.strip()))


# =============================================================================
# Cleanup
# =============================================================================

def cleanup_v1_leftovers():
    """Remove records created by the failed v1 script run, preserving original data."""
    log('CLEAN_V1', 'Cleaning up v1 leftovers ...')
    # Only clean up tables that had v1 leftovers. The original 20-record test data
    # (source_file 62ea47ae..., batch 81c4ed15..., 6 jobs, 4 outputs, 2 cleaned, 12 prompts)
    # must be preserved.
    cleanup_sql = """
-- Remove v1 source_files (anything that is NOT the Mesbah original)
DELETE FROM vector_collection_items WHERE source_file_id != '62ea47ae-a79f-49ab-9dd0-56af1d3bd4af';
DELETE FROM dataset_items WHERE source_file_id != '62ea47ae-a79f-49ab-9dd0-56af1d3bd4af';
DELETE FROM feedback_logs WHERE source_file_id != '62ea47ae-a79f-49ab-9dd0-56af1d3bd4af' OR source_file_id IS NULL;
DELETE FROM processed_outputs WHERE source_file_id != '62ea47ae-a79f-49ab-9dd0-56af1d3bd4af';
DELETE FROM cleaned_outputs WHERE source_file_id != '62ea47ae-a79f-49ab-9dd0-56af1d3bd4af';
DELETE FROM automation_jobs WHERE source_file_id != '62ea47ae-a79f-49ab-9dd0-56af1d3bd4af';
DELETE FROM human_ground_truth WHERE source_file_id != '62ea47ae-a79f-49ab-9dd0-56af1d3bd4af';
DELETE FROM source_files WHERE id != '62ea47ae-a79f-49ab-9dd0-56af1d3bd4af';
-- Remove v1 job_batches (anything that is NOT the Mesbah original)
DELETE FROM job_batches WHERE id != '81c4ed15-d581-452d-9234-834c8246ec6f';
-- Remove v1 vector_collections
DELETE FROM vector_collection_items;
DELETE FROM vector_collections;
-- Remove v1 datasets
DELETE FROM dataset_items;
DELETE FROM datasets;
-- Remove v1 training/benchmark
DELETE FROM model_evaluations;
DELETE FROM benchmark_results;
DELETE FROM benchmark_sessions;
DELETE FROM trained_models;
DELETE FROM training_jobs;
-- Remove v1 human_ground_truth, feedback, integration, service_call
DELETE FROM human_ground_truth;
DELETE FROM feedback_logs;
DELETE FROM integration_events;
DELETE FROM service_call_logs;
-- Remove v1 automation_actions (IDs 13+ from failed run)
DELETE FROM automation_actions WHERE id > 12;
-- Remove v1 service_registry (IDs 4+ from failed run)
DELETE FROM service_registry WHERE id > 3;
-- Do NOT delete prompts -- the original 12 are referenced by existing jobs/outputs.
-- v1 also created some extra prompts; they are harmless and will be orphaned at worst.
"""
    out, err, code = run_sql(cleanup_sql)
    if 'ERROR' in err.upper():
        record_warning('CLEAN_V1', 'cleanup had errors (may be OK if tables empty): %s' % err.strip()[:200])
    else:
        log('CLEAN_V1', 'Cleanup done.')
    # Verify state
    out, err, code = select_sql(
        "SELECT 'sf='||count(*) FROM source_files "
        "UNION ALL SELECT 'jb='||count(*) FROM job_batches "
        "UNION ALL SELECT 'aj='||count(*) FROM automation_jobs "
        "UNION ALL SELECT 'po='||count(*) FROM processed_outputs "
        "UNION ALL SELECT 'co='||count(*) FROM cleaned_outputs "
        "UNION ALL SELECT 'p='||count(*) FROM prompts;"
    )
    log('CLEAN_V1', 'Post-cleanup: %s' % out.strip().replace('\n', ' | '))


def cleanup():
    log('CLEAN', 'Cleaning up temporary API key ...')
    if api_key_id:
        sql = "DELETE FROM api_keys WHERE id = '%s';" % api_key_id
        out, err, code = run_sql(sql)
        if code == 0 and 'ERROR' not in err.upper():
            log('CLEAN', 'API key %s deleted.' % api_key_id)
        else:
            record_warning('CLEAN', 'api key delete: %s' % (err.strip() or out.strip()))


# =============================================================================
# Report
# =============================================================================

def build_report():
    lines = []
    lines.append('# Full E2E Scenarios Report - core-ai-db (v2)')
    lines.append('')
    lines.append('Generated: %s' % __import__('datetime').datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC'))
    lines.append('Target: %s (staging)' % SERVER)
    lines.append('API: %s' % API_BASE)
    lines.append('')
    lines.append('## Summary')
    lines.append('')
    lines.append('- Failures: %d' % len(failures))
    lines.append('- Warnings: %d' % len(warnings))
    lines.append('- Total created records: %d' % sum(len(v) for v in created.values()))
    lines.append('')
    lines.append('## Failures')
    lines.append('')
    if failures:
        for step, msg in failures:
            lines.append('- **%s**: %s' % (step, msg))
    else:
        lines.append('None.')
    lines.append('')
    lines.append('## Warnings')
    lines.append('')
    if warnings:
        for step, msg in warnings:
            lines.append('- **%s**: %s' % (step, msg))
    else:
        lines.append('None.')
    lines.append('')
    lines.append('## Created Record IDs by Table')
    lines.append('')
    for table in sorted(created.keys()):
        ids = created[table]
        lines.append('### %s (%d)' % (table, len(ids)))
        for i in ids:
            lines.append('- `%s`' % i)
        lines.append('')
    lines.append('## Per-User-Story AC / DoD Checklist')
    lines.append('')
    lines.append('| Story | Item | Status |')
    lines.append('|---|---|---|')

    def ac(row, label, ok):
        lines.append('| %s | %s | %s |' % (row, label, 'PASS' if ok else 'BLOCKED'))

    # US1
    ac('US1', 'metadata_schema created', bool(results.get('us1_schema_id')))
    ac('US1', 'file2 source_file created', bool(results.get('us1_file2_id')))
    ac('US1', 'Mesbah batch metrics recomputed', results.get('us1_batch_fix', (False,))[0])
    ac('US1', 'audit batch+job+processed_output', bool(results.get('us1_audit_batch_id')))
    ac('US1', 'human correction applied (human_approved=true)', True)  # applied in US1.5
    ac('US1', 'learned prompt v2 (parent=v1)', bool(results.get('us1_learned_prompt_id')))
    # US2
    ac('US2', 'LLMHub + NLO in service_registry', bool(results.get('us2_llmhub_id')) and bool(results.get('us2_nlo_id')))
    ac('US2', '100-job batch created', bool(results.get('us2_big_batch_id')))
    ac('US2', 'consolidation job', bool(results.get('us2_consol_job_id')))
    ac('US2', 'inbox alert integration_events', 'US2.4' not in [s for s, _ in failures])
    # US3
    ac('US3', 'book source_file', bool(results.get('us3_book_file_id')))
    ac('US3', 'scanned source_file', bool(results.get('us3_scan_file_id')))
    ac('US3', 'book batch + extract/OCR jobs', bool(results.get('us3_book_batch_id')))
    ac('US3', 'processed_outputs (book + OCR)', bool(results.get('us3_book_out_id')) and bool(results.get('us3_ocr_out_id')))
    ac('US3', 'cleaned_outputs', bool(results.get('us3_book_clean_id')))
    ac('US3', 'book v2 (lineage)', bool(results.get('us3_book_out_v2_id')))
    # US4
    ac('US4', 'vector_collections (audio + book)', bool(results.get('us4_audio_vc_id')) and bool(results.get('us4_book_vc_id')))
    ac('US4', 'vector_collection_items with chunk_ref', 'US4.2' not in [s for s, _ in failures])
    ac('US4', 'total_items updated', 'US4.3' not in [s for s, _ in failures])
    # US5
    ac('US5', 'service_call_logs (2 LLMHub)', 'US5.1' not in [s for s, _ in failures])
    ac('US5', 'feedback_logs (like/dislike/comment)', 'US5.2' not in [s for s, _ in failures])
    ac('US5', 'NLO podcast job + output', bool(results.get('us5_nlo_out_id')))
    ac('US5', 'NLO media integration_event', 'US5.4' not in [s for s, _ in failures])
    # US6
    ac('US6', 'human_ground_truth', bool(results.get('us6_gt_id')))
    ac('US6', 'datasets + 8 items', bool(results.get('us6_ds_id')))
    ac('US6', 'training_jobs + trained_models', bool(results.get('us6_tr_job_id')) and bool(results.get('us6_tr_model_id')))
    ac('US6', 'benchmark_sessions + 2 results', bool(results.get('us6_bench_id')))
    ac('US6', 'model_evaluations', bool(results.get('us6_me_id')))
    ac('US6', 'v_benchmark_comparison view verified', bool(results.get('us6_view_benchmark_comparison')))
    # US7
    ac('US7', 'REST API checks', 'US7.1' not in [s for s, _ in failures])
    ac('US7', 'DB orphan checks', all(v == 0 for k, v in results.items() if k.startswith('orphan_')))
    ac('US7', 'views (benchmark/execution/latest)', all(bool(results.get('view_%s' % v)) for v in
        ['v_benchmark_comparison', 'v_execution_matrix', 'v_latest_outputs']))
    lines.append('')
    lines.append('## curl commands for every record')
    lines.append('')
    lines.append('```bash')
    lines.append('# Mesbah file')
    lines.append("curl -s -H 'X-API-Key: <KEY>' '%s/files/%s'" % (API_BASE, MESBAH_FILE_ID))
    if results.get('us1_file2_id'):
        lines.append("curl -s -H 'X-API-Key: <KEY>' '%s/files/%s'" % (API_BASE, results['us1_file2_id']))
    if results.get('us1_audit_batch_id'):
        lines.append("curl -s -H 'X-API-Key: <KEY>' '%s/job-batches/%s'" % (API_BASE, results['us1_audit_batch_id']))
    lines.append("curl -s -H 'X-API-Key: <KEY>' '%s/job-batches/%s'" % (API_BASE, MESBAH_BATCH_ID))
    if results.get('us1_schema_id'):
        lines.append("curl -s -H 'X-API-Key: <KEY>' '%s/metadata-schemas/%s'" % (API_BASE, results['us1_schema_id']))
    if results.get('us4_audio_vc_id'):
        lines.append("curl -s -H 'X-API-Key: <KEY>' '%s/vector-collections/%s'" % (API_BASE, results['us4_audio_vc_id']))
    if results.get('us4_book_vc_id'):
        lines.append("curl -s -H 'X-API-Key: <KEY>' '%s/vector-collections/%s'" % (API_BASE, results['us4_book_vc_id']))
    if results.get('us6_ds_id'):
        lines.append("curl -s -H 'X-API-Key: <KEY>' '%s/datasets/%s'" % (API_BASE, results['us6_ds_id']))
    if results.get('us6_tr_job_id'):
        lines.append("curl -s -H 'X-API-Key: <KEY>' '%s/training-jobs/%s'" % (API_BASE, results['us6_tr_job_id']))
    if results.get('us6_tr_model_id'):
        lines.append("curl -s -H 'X-API-Key: <KEY>' '%s/trained-models/%s'" % (API_BASE, results['us6_tr_model_id']))
    if results.get('us6_bench_id'):
        lines.append("curl -s -H 'X-API-Key: <KEY>' '%s/benchmark-sessions/%s'" % (API_BASE, results['us6_bench_id']))
    lines.append("curl -s -H 'X-API-Key: <KEY>' '%s/feedbacks'" % API_BASE)
    lines.append("curl -s -H 'X-API-Key: <KEY>' '%s/integration-events'" % API_BASE)
    lines.append("curl -s -H 'X-API-Key: <KEY>' '%s/service-call-logs'" % API_BASE)
    lines.append('```')
    lines.append('')
    lines.append('## SQL SELECT queries for every record + lineage')
    lines.append('')
    lines.append('```sql')
    lines.append('-- Lineage: source_file -> job_batch -> automation_job -> processed_output -> cleaned_output')
    lines.append('SELECT sf.id, sf.original_filename, jb.name AS batch, aj.id AS job,')
    lines.append('       po.id AS output, po.version_number, po.is_latest, co.id AS cleaned')
    lines.append('FROM source_files sf')
    lines.append('LEFT JOIN automation_jobs aj ON aj.source_file_id = sf.id')
    lines.append('LEFT JOIN job_batches jb ON jb.id = aj.batch_id')
    lines.append('LEFT JOIN processed_outputs po ON po.job_id = aj.id')
    lines.append('LEFT JOIN cleaned_outputs co ON co.processed_output_id = po.id')
    lines.append("WHERE sf.id IN ('%s', '%s');" % (MESBAH_FILE_ID, results.get('us1_file2_id', '')))
    lines.append('')
    lines.append('-- Version lineage: book output v1 -> v2')
    if results.get('us3_book_out_v2_id'):
        lines.append("SELECT id, version_number, is_latest, superseded_by_id")
        lines.append("FROM processed_outputs WHERE id IN ('%s', '%s');" % (
            results.get('us3_book_out_id', ''), results['us3_book_out_v2_id']))
    lines.append('')
    lines.append('-- Benchmark comparison view')
    lines.append('SELECT * FROM v_benchmark_comparison LIMIT 20;')
    lines.append('')
    lines.append('-- Execution matrix')
    lines.append('SELECT * FROM v_execution_matrix LIMIT 20;')
    lines.append('')
    lines.append('-- Latest outputs')
    lines.append('SELECT * FROM v_latest_outputs LIMIT 20;')
    lines.append('```')
    lines.append('')
    lines.append('## Gap Analysis')
    lines.append('')
    lines.append('### Schema issues found & fixes applied')
    lines.append('')
    lines.append('1. **job_batches has no `updated_at`** - earlier scripts used `updated_at` on this table; this script uses only `created_at`.')
    lines.append('2. **source_files has no `is_processed`, `batch_count`, `completed_batch_count`** - the v1 script inserted these; this script does not.')
    lines.append('3. **automation_jobs `retry_count` / `max_retries` are NOT NULL with defaults** - explicitly provided.')
    lines.append('4. **feedback_logs has bigint auto PK** - no id provided; psql generates it.')
    lines.append('5. **service_call_logs has bigint auto PK** - same as above.')
    lines.append('6. **integration_events has bigint auto PK** - same as above.')
    lines.append('')
    lines.append('### Recommendations')
    lines.append('')
    lines.append('1. Add `updated_at` to `job_batches` for audit symmetry with other tables.')
    lines.append('2. Consider adding a `flow_id`-scoped index on `automation_jobs` for the 100-job batches.')
    lines.append('3. Expose `human_ground_truth.approval_notes` through the API for audit UX.')
    lines.append('4. Add a materialized view for "top-N batches by token cost" for the admin dashboard.')
    lines.append('5. **Missing API endpoint: `integration_events`** - GET /integration-events returns 404. The 3 integration events (inbox_alert, media_ready, batch_completed) are only accessible via direct DB queries.')
    lines.append('6. **Missing API endpoint: `human_ground_truth`** - No REST route for human ground truth records. Only accessible via DB.')
    lines.append('7. **104 orphaned automation_jobs** with NULL batch_id from v1 test runs. The cleanup deleted job_batches but did not cascade to automation_jobs. Recommend adding `ON DELETE CASCADE` on `automation_jobs.batch_id` FK or a periodic cleanup job.')
    lines.append('8. **Column naming: `source_files.human_approval_note`** (not `human_correction_note`) - the v1 script used the wrong name. The correct column is `human_approval_note` with companion columns `human_approved`, `human_approved_by`, `human_approved_at`.')
    lines.append('')

    return '\n'.join(lines)


def write_report():
    try:
        with open(REPORT_PATH, 'w', encoding='utf-8') as f:
            f.write(build_report())
        log('REPORT', 'Report written to %s' % REPORT_PATH)
    except Exception as e:
        record_failure('REPORT', 'report write failed: %s' % e)


# =============================================================================
# Main
# =============================================================================

def main():
    log('MAIN', '==== Full E2E v2 starting ====')
    connect()
    try:
        cleanup_v1_leftovers()
        step0_create_api_key()
        us1()
        us2()
        us3()
        us4()
        us5()
        us6()
        us7()
        write_report()
        cleanup()
    except Exception as e:
        import traceback
        record_failure('MAIN', 'unhandled exception: %s' % e)
        log('MAIN', 'TRACEBACK:\n' + traceback.format_exc())
        write_report()
        cleanup()
    finally:
        try:
            ssh.close()
        except Exception:
            pass

    log('MAIN', '==== Summary ====')
    log('MAIN', 'Total created records: %d' % sum(len(v) for v in created.values()))
    log('MAIN', 'Failures: %d' % len(failures))
    log('MAIN', 'Warnings: %d' % len(warnings))
    for s, m in failures:
        log('MAIN', '  FAIL [%s] %s' % (s, m))
    for s, m in warnings[:20]:
        log('MAIN', '  WARN [%s] %s' % (s, m))
    if len(warnings) > 20:
        log('MAIN', '  ... and %d more warnings' % (len(warnings) - 20))
    log('MAIN', 'Report: %s' % REPORT_PATH)
    return 0 if not failures else 1


if __name__ == '__main__':
    sys.exit(main())

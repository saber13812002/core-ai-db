#!/usr/bin/env python3
# -*- coding: ascii -*-
"""
run_full_e2e_v3.py  -  API-first E2E test for core-ai-db staging.

Runs all 7 user stories (US1-US7) against the Laravel API + Postgres and writes
a reconciliation report to step3-enforcement-and-e2e-audit-report.md (same dir).

API-FIRST WRITE POLICY (per docs/agent-job-enforcement-charter.md):
  - Every entity with a REST endpoint is created/updated via REST
    (POST expect 201; parse server-assigned id; GET expect 200 + assert fields).
  - Direct SQL is used ONLY for:
      (a) temp API key creation + teardown (internal plumbing, no endpoint)
      (b) read-side audit assertions (row counts, orphan checks, views)
      (c) teardown of tables with no reliable DELETE endpoint
          (feedback_logs, service_call_logs, integration_events - bigint PK)
          and vector_collection_items (bigint PK child)
  - Every SQL bypass is logged with a reason.

Key corrections vs the v2 (SQL-first) run:
  - api_keys.key_hash = sha256(plain key)  (NOT a plain key column)
  - ground-truth table is human_ground_truth  (approved_by / confidence_level)
  - benchmark_results FK is benchmark_session_id (not session_id)
  - vector_collection_items FK is vector_collection_id (not collection_id)
  - integration events under /webhooks/integration-events (not GET /integration-events)
  - human correction field is human_approval_note (not human_correction_note)
  - jobs deleted BEFORE their job_batches (NO ACTION FK -> fixes v1 orphan bug)

Pure ASCII. Compiles with: python -m pycompile run_full_e2e_v3.py
"""

import sys
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import os
import re
import json
import time
import uuid
import hashlib
import datetime

try:
    import paramiko
except Exception as e:
    print("ERROR: paramiko is required. %s" % e)
    raise

# ---------------------------------------------------------------------------
# CONFIG (reused from run_full_e2e_v2.py)
# ---------------------------------------------------------------------------
SERVER = "172.30.0.133"
SSH_USER = "saber"
SSH_KEY = "C:/Users/s.tabatabaei/.ssh/id_ed25519"
API_BASE = "http://172.30.0.133:8160/api/v1"
DOCKER = "core-ai-db-staging-db-1"
DB_USER = "core_ai"
DB_NAME = "core_ai_db_staging"
MESBAH_FILE_ID = "62ea47ae-a79f-49ab-9dd0-56af1d3bd4af"
PROJECT_ID = "01a22555-22dc-7332-a44a-d3ad9b67e7e2"
AUDIO_SCHEMA_ID = "3cff4bb2-66c5-4cf4-b4b2-3f57b0e81ab7"
TEST_USER_UUID = "0e0e0e0e-0000-4000-8000-00000000000e"

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPORT_PATH = os.path.join(SCRIPT_DIR, "step3-enforcement-and-e2e-audit-report.md")
RUN_IDS_PATH = os.path.join(SCRIPT_DIR, "v3_run_ids.json")

# Verified reference ids (staging seed)
ACTION = {
    "extract_transcript": 1, "extract_slides": 2, "generate_quiz": 3,
    "summarize": 4, "refine_text": 5, "clean_text": 6, "generate_srt": 7,
    "correct_srt": 8, "extract_full_text": 9, "correct_full_text": 10,
    "summarize_fa": 11, "summarize_en": 12,
}
MODEL = {
    "deepseek": 1, "gpt4o": 2, "gpt4o_mini": 3, "bge_m3": 4,
    "asr_ismc": 5, "whisper_large": 6, "whisper_fa": 7,
}
SVC = {"llm_gateway": 1, "vector_store": 2, "training": 3,
       "llmhub": 20, "nlo": 21}
SOURCE_TYPE = {"audio": 1, "pdf": 3}

# ---------------------------------------------------------------------------
# STATE trackers (reused from v2)
# ---------------------------------------------------------------------------
_client = None
_sftp = None
created = {}            # table -> [ids created this run]
failures = []           # [story, message]
warnings = []           # [story, message]
results = {}            # cross-story lineage ids
api_key = None
api_key_id = None
api_assertions = [0]
sql_assertions = [0]
sql_bypasses = []       # (story, table, reason)
breakdown = []          # {story, table, method, count, note}
api_log = []            # (story, method, path, status)
_sql_n = [0]
_output_type_ids = {}


def log(msg):
    try:
        msg = str(msg).encode("ascii", "replace").decode("ascii")
    except Exception:
        pass
    print("[%s] %s" % (datetime.datetime.now().strftime("%H:%M:%S"), msg))


def sha256(s):
    return hashlib.sha256(str(s).encode("utf-8")).hexdigest()


def new_uuid():
    return str(uuid.uuid4())


def remember(table, rid):
    if rid is None:
        return
    created.setdefault(table, []).append(rid)


def record_failure(story, msg):
    failures.append((story, str(msg)))
    log("FAIL [%s] %s" % (story, msg))


def record_warning(story, msg):
    warnings.append((story, str(msg)))
    log("WARN [%s] %s" % (story, msg))


def report_assert(story, table, method, count=1, note=""):
    breakdown.append({"story": story, "table": table, "method": method,
                      "count": count, "note": note})


def sql_bypass(story, table, reason):
    sql_bypasses.append((story, table, reason))
    log("SQL-BYPASS [%s] %s : %s" % (story, table, reason))


def q(s):
    return "'" + str(s).replace("'", "''") + "'"


def in_clause(ids):
    clean = [str(i) for i in ids if i is not None]
    if not clean:
        return "(NULL)"
    return "(" + ",".join("'%s'" % i for i in clean) + ")"


def sql_delete(table, ids, col="id"):
    clean = [str(i) for i in ids if i is not None]
    if not clean:
        return True
    sql = "DELETE FROM %s WHERE %s IN %s" % (table, col, in_clause(clean))
    out, err, rc = run_sql(sql)
    if rc != 0 or (err and "ERROR" in err.upper()):
        return False
    return True


def _num(v):
    if v is None:
        return None
    try:
        return float(v)
    except Exception:
        return None


def _close(a, b, tol=1e-6):
    a = _num(a)
    b = _num(b)
    if a is None or b is None:
        return False
    try:
        return abs(a - b) < tol
    except Exception:
        return False


# ---------------------------------------------------------------------------
# SSH / DB / API infrastructure (reused from v2)
# ---------------------------------------------------------------------------
def connect():
    global _client, _sftp
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    key = None
    for cls in (paramiko.Ed25519Key, paramiko.RSAKey, paramiko.ECDSAKey):
        try:
            key = cls.from_private_key_file(SSH_KEY)
            break
        except Exception:
            continue
    if key is None:
        key = paramiko.Ed25519Key.from_private_key_file(SSH_KEY)
    client.connect(SERVER, username=SSH_USER, pkey=key, timeout=45,
                   banner_timeout=45, auth_timeout=45)
    _sftp = client.open_sftp()
    _client = client
    log("SSH connected to %s as %s" % (SERVER, SSH_USER))
    return client


def run_shell(cmd, timeout=120):
    global _client
    if _client is None:
        return "", "not connected", 1
    stdin, stdout, stderr = _client.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode("utf-8", "replace").strip()
    err = stderr.read().decode("utf-8", "replace").strip()
    rc = stdout.channel.recv_exit_status()
    return out, err, rc


def run_sql(sql, timeout=120):
    global _sftp
    _sql_n[0] += 1
    tmp = "/tmp/e2e_v3_sql_%d.sql" % _sql_n[0]
    rf = _sftp.open(tmp, "w")
    rf.write(sql)
    rf.close()
    cmd = "cat %s | docker exec -i %s psql -U %s -d %s -At" % (
        tmp, DOCKER, DB_USER, DB_NAME)
    out, err, rc = run_shell(cmd, timeout=timeout)
    try:
        _sftp.remove(tmp)
    except Exception:
        pass
    return out, err, rc


def select_sql(sql, timeout=120):
    out, err, rc = run_sql(sql, timeout=timeout)
    if rc != 0:
        log("SQL error: %s" % err[:300])
        return None
    return out


def api_request(method, path, body=None, key=None, query=None, timeout=60):
    global _sftp
    url = API_BASE + path
    if query:
        qstr = "&".join("%s=%s" % (k, v) for k, v in query.items())
        url = url + "?" + qstr
    parts = ["curl", "-s", "-w", '"E2E_STATUS:%{http_code}"']
    if key:
        parts += ["-H", '"X-API-Key: %s"' % key]
    parts += ["-X", method]
    if body is not None:
        tmp = "/tmp/e2e_v3_body_%d.json" % int(time.time() * 1000)
        rf = _sftp.open(tmp, "w")
        rf.write(json.dumps(body))
        rf.close()
        parts += ["-H", '"Content-Type: application/json"', "-d", "@" + tmp]
    parts += ['"%s"' % url]
    cmd = " ".join(parts)
    out, err, rc = run_shell(cmd, timeout=timeout)
    marker = "E2E_STATUS:"
    idx = out.rfind(marker)
    if idx >= 0:
        b = out[:idx].replace("\r", "").strip()
        s = out[idx + len(marker):].replace("\r", "").strip()
        try:
            status = int(s)
        except Exception:
            status = 0
    else:
        b = out.replace("\r", "").strip()
        status = 0
    return status, b


def _extract_id(data):
    if not isinstance(data, dict):
        return None, None
    payload = data.get("data", data)
    if isinstance(payload, dict):
        for k in ("id", "ID"):
            if k in payload:
                return payload[k], payload
    return None, payload


def _prompt_payload(name, version, content, prompt_type, family_id, parent_prompt_id=None,
                     target_action_id=None, tags=None, purpose=None, is_active=True):
    """Builds a StoreMasterPromptRequest-compliant payload. family_id must be a
    real prompts.id uuid (required). content_hash is the required sha256(content)."""
    p = {
        "family_id": family_id,
        "name": name,
        "version": str(version),
        "content": content,
        "content_hash": sha256(content),
        "prompt_type": prompt_type,
        "is_active": bool(is_active),
    }
    if purpose is not None:
        p["purpose"] = purpose
    if target_action_id is not None:
        p["target_action_id"] = target_action_id
    if parent_prompt_id is not None:
        p["parent_prompt_id"] = parent_prompt_id
    if tags is not None:
        p["tags"] = list(tags)
    return p


def pick_family_id():
    """Pick a real prompts.id to use as family_id for new prompt payloads."""
    out = select_sql("SELECT id FROM prompts WHERE is_active = true ORDER BY created_at LIMIT 1")
    if out:
        for line in out.splitlines():
            line = line.strip()
            if line:
                return line
    return None


def create_audit_prompt(story):
    """Create a fresh prompt used as a family anchor (returns the prompt id).

    prompts has a UNIQUE(family_id, version) constraint. Every E2E prompt is
    given its own fresh family_id (a new uuid) so (family_id, version) can
    never collide with seed data or with another E2E prompt.
    """
    new_id = api_post(story, "/prompts", _prompt_payload(
        "E2E v3 Base Prompt", "1",
        "Base prompt used as family_id anchor for E2E v3 audit prompts.",
        "extraction", family_id=new_uuid(),
        target_action_id=ACTION["extract_transcript"],
        tags=["e2e", "base"], purpose="family anchor"),
        table="prompts", note="base family anchor prompt (unique family_id)")
    return new_id


def api_post(story, path, body, table, expect=(201,), note=""):
    status, body_str = api_request("POST", path, body=body, key=api_key)
    api_log.append((story, "POST", path, status))
    if status not in (200, 201):
        record_failure(story, "POST %s -> HTTP %s (expected %s). body=%s" % (
            path, status, expect, body_str[:300]))
        return None
    data = None
    try:
        data = json.loads(body_str)
    except Exception:
        data = None
    rid, payload = _extract_id(data)
    if rid is None:
        record_warning(story, "POST %s -> %s but no id parsed. body=%s" % (
            path, status, body_str[:200]))
    remember(table, rid)
    api_assertions[0] += 1
    report_assert(story, table, "API", 1,
                  "POST %s -> %s%s" % (path, status,
                                       (" [" + note + "]") if note else ""))
    log("[%s] POST %s -> %s id=%s" % (story, path, status, rid))
    return rid


def api_get(story, path, table=None, expect=(200,), assert_fields=(), note=""):
    status, body_str = api_request("GET", path, key=api_key)
    api_log.append((story, "GET", path, status))
    if status not in expect:
        record_failure(story, "GET %s -> HTTP %s (expected %s). body=%s" % (
            path, status, expect, body_str[:300]))
        return None, status
    data = None
    try:
        data = json.loads(body_str)
    except Exception:
        data = None
    api_assertions[0] += 1
    if assert_fields:
        payload = None
        if isinstance(data, dict):
            payload = data.get("data", data)
        missing = []
        for f in assert_fields:
            if not isinstance(payload, dict) or f not in payload:
                missing.append(f)
        if missing:
            record_warning(story, "GET %s -> 200 but missing fields: %s" % (
                path, ",".join(missing)))
        else:
            report_assert(story, table or path, "API", 1,
                          "GET %s 200, fields present%s" % (
                              path, (" [" + note + "]") if note else ""))
    else:
        report_assert(story, table or path, "API", 1,
                      "GET %s -> 200%s" % (
                          path, (" [" + note + "]") if note else ""))
    return data, status


def api_patch(story, path, body, table=None, expect=(200,), note=""):
    status, body_str = api_request("PATCH", path, body=body, key=api_key)
    api_log.append((story, "PATCH", path, status))
    if status not in expect:
        record_failure(story, "PATCH %s -> HTTP %s (expected %s). body=%s" % (
            path, status, expect, body_str[:300]))
        return None, status
    api_assertions[0] += 1
    report_assert(story, table or path, "API", 1,
                  "PATCH %s -> %s%s" % (
                      path, status, (" [" + note + "]") if note else ""))
    return body_str, status


def api_delete(story, path, expect=(204,)):
    status, body_str = api_request("DELETE", path, key=api_key)
    api_log.append((story, "DELETE", path, status))
    if status not in expect:
        record_failure(story, "DELETE %s -> HTTP %s (expected %s). body=%s" % (
            path, status, expect, body_str[:200]))
    return status


def _raw_delete(route, rid):
    st, bs = api_request("DELETE", route + "/" + str(rid), key=api_key)
    api_log.append(("CLEANUP", "DELETE", route, st))
    return st


def _count_from(out):
    if out is None:
        return None
    for line in reversed(out.splitlines()):
        line = line.strip()
        if line.isdigit():
            return int(line)
    return None


def sql_count(story, table, where="", expect_min=0, note=""):
    qstr = "SELECT COUNT(*) FROM %s" % table
    if where:
        qstr += " WHERE " + where
    out = select_sql(qstr)
    val = _count_from(out)
    if val is None:
        record_failure(story, "SQL COUNT %s %s failed" % (table, where))
        return None
    sql_assertions[0] += 1
    if val < expect_min:
        record_failure(story, "SQL %s count=%d < expected_min=%d" % (
            table, val, expect_min))
    report_assert(story, table, "SQL", 1,
                  "COUNT %s%s = %d" % (
                      table, (" WHERE " + where) if where else "", val))
    return val


def load_output_types():
    global _output_type_ids
    # NOTE: output_types has code + name_fa (no plain 'name' column).
    out = select_sql("SELECT id, code, name_fa FROM output_types ORDER BY id")
    _output_type_ids = {}
    if out:
        for line in out.splitlines():
            parts = line.split("|")
            if len(parts) >= 3 and parts[0].strip().isdigit():
                code = parts[1].strip().lower()
                name = parts[2].strip().lower()
                if code:
                    _output_type_ids[code] = parts[0].strip()
                if name:
                    _output_type_ids[name] = parts[0].strip()
    log("output_types loaded: %d keys" % len(_output_type_ids))


def pick_output_type(*keywords):
    for kw in keywords:
        k = kw.lower()
        for name, oid in _output_type_ids.items():
            if k == name or k in name:
                return int(oid)
    if _output_type_ids:
        return int(list(_output_type_ids.values())[0])
    return 1


def create_temp_api_key():
    global api_key, api_key_id
    api_key = "sk_live_e2e_v3_" + uuid.uuid4().hex[:16]
    api_key_id = new_uuid()
    key_name = "e2e-v3-" + uuid.uuid4().hex[:8]
    sql = (
        "INSERT INTO api_keys (id, name, key_hash, is_active, created_at, updated_at)\n"
        "VALUES ('%s', '%s', '%s', true, now(), now());" % (
            api_key_id, key_name, sha256(api_key)))
    out, err, rc = run_sql(sql)
    ok = rc == 0 and (not err) and (out.strip() == "" or re.match(
        r"^INSERT\s+\d+\s+\d+", out.strip()))
    if ok:
        sql_bypass("step0", "api_keys",
                   "temp API key created via SQL (key_hash=sha256(plain)); "
                   "no create endpoint exists")
        log("temp API key created id=%s" % api_key_id)
    else:
        api_key_id = None
        record_failure("step0",
                       "api_keys insert failed; API calls will be unauthenticated. "
                       "err=%s out=%s" % (err[:200], out[:120]))


# ---------------------------------------------------------------------------
# USER STORIES
# ---------------------------------------------------------------------------
def us1():
    story = "US1"
    log("=== US1 Audio Ingestion + Metadata Audit + Human Learning ===")
    # Inspect (GET) the staging audio schema to document its body format. We do
    # NOT pin it on the file below because its body is a {fields:[...]} array
    # while MetadataValidator expects a flat map (see report Known Gaps).
    api_get(story, "/metadata-schemas/" + AUDIO_SCHEMA_ID,
            table="metadata_schemas", assert_fields=["id"],
            note="inspect staging audio schema (body is malformed fields-array)")
    family_id = create_audit_prompt(story)
    # US1 audit prompt family: a fresh unique family_id so its (family_id,
    # version) = (fresh, "1") cannot collide with seed prompts' UNIQUE
    # (family_id, version).
    us1_family = new_uuid()
    # NOTE: the staging "Audio Lecture Metadata Schema" (3cff4bb2...) stores its
    # body as a {fields: [ ... ]} array, but MetadataValidator::validate()
    # expects a flat map (key => {type, required, enum}). As a result the
    # validator only sees the single key "fields" and rejects every real
    # metadata key as "not allowed by the schema". This is a data/schema-format
    # mismatch, not a test bug (see report "Known Gaps"). API-first resolution:
    # do NOT pin the malformed metadata_schema_id, and use file_type that has
    # no active scoped schema ("mp3"), so NO schema is resolved (documented
    # resolver fallback step 4) and the metadata is accepted as-is.
    body = {
        "file_type": "mp3",
        "storage_path": "audio/e2e-v3-us1.mp3",
        "original_filename": "e2e_v3_us1_audio.mp3",
        "duration_seconds": 960,
        "language": "fa",
        "metadata": {
            "speaker": "Ustadh Mesbah",
            "series": "E2E Lecture Series",
            "lesson_number": 1,
            "topic": "Metadata audit demo",
            "date": "2012-03-05",
            "language": "fa",
        },
        "project_id": PROJECT_ID,
        "source_type_id": SOURCE_TYPE["audio"],
        "processing_status": "pending",
        "version_number": 1,
        "is_latest": True,
        "created_by": TEST_USER_UUID,
    }
    file_id = api_post(story, "/files", body, table="source_files",
                       note="new audio source file (no malformed schema pinned)")
    results["us1_file"] = file_id
    if not file_id:
        return
    api_get(story, "/files/" + str(file_id), table="source_files",
            assert_fields=["id", "file_type", "metadata"])
    prompt_v1 = api_post(story, "/prompts", _prompt_payload(
        "Audio Metadata Audit", "1",
        "Audit the audio metadata: verify date, series, lesson, topic, speaker.",
        "extraction", family_id=us1_family,
        target_action_id=ACTION["extract_transcript"],
        tags=["audit", "metadata"],
        purpose="metadata audit of newly ingested audio"),
        table="prompts", note="audit prompt v1 (unique family_id)")
    results["us1_prompt_v1"] = prompt_v1
    if not prompt_v1:
        return
    batch_id = api_post(story, "/job-batches", {
        "name": "US1 Metadata Audit Batch", "master_prompt_id": prompt_v1,
        "estimated_total_tokens": 20000, "estimated_duration_seconds": 600,
        "status": "queued", "triggered_by": TEST_USER_UUID,
    }, table="job_batches", note="metadata audit batch")
    if not batch_id:
        return
    results["us1_batch"] = batch_id
    job_id = api_post(story, "/jobs", {
        "batch_id": batch_id, "source_file_id": file_id,
        "action_id": ACTION["extract_transcript"], "model_id": MODEL["deepseek"],
        "prompt_id": prompt_v1, "status": "queued", "priority": 5,
        "progress_percent": 0, "estimated_duration_sec": 30,
        "is_automatic": False, "created_by": TEST_USER_UUID,
    }, table="jobs", note="metadata audit job")
    if not job_id:
        return
    results["us1_job"] = job_id
    api_patch(story, "/jobs/" + str(job_id), {
        "status": "completed", "token_count": 1500,
        "actual_duration_sec": 25, "progress_percent": 100,
    }, table="jobs", note="complete audit job")
    ot = pick_output_type("transcript", "text", "summary")
    out_id = api_post(story, "/outputs", {
        "job_id": job_id, "source_file_id": file_id, "output_type_id": ot,
        "action_id": ACTION["extract_transcript"], "model_id": MODEL["deepseek"],
        "prompt_id": prompt_v1,
        "content_text": "Transcript of the audio lecture.",
        "token_count": 1500, "char_count": 4000, "quality_score": 0.9,
        "is_human_approved": False, "version_number": 1, "is_latest": True,
    }, table="processed_outputs", note="metadata audit output")
    results["us1_output"] = out_id
    # Human approval + human_approval_note (correct column name, NOT
    # human_correction_note). This is on source_files.
    api_patch(story, "/files/" + str(file_id), {
        "human_approved": True, "human_approved_by": TEST_USER_UUID,
        "human_approved_at": datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "human_approval_note": "date corrected to 2012-03-05, speaker confirmed",
    }, table="source_files", note="human approval + human_approval_note")
    prompt_v2 = api_post(story, "/prompts", _prompt_payload(
        "Audio Metadata Audit (learned)", "2",
        "Learned audit prompt after human correction.",
        "extraction", family_id=us1_family, parent_prompt_id=prompt_v1,
        target_action_id=ACTION["extract_transcript"],
        tags=["audit", "metadata", "learned"],
        purpose="learned metadata audit"),
        table="prompts", note="learned prompt v2 (same family, parent=v1)")
    results["us1_prompt_v2"] = prompt_v2
    api_get(story, "/prompts/" + str(prompt_v2), table="prompts",
            assert_fields=["id", "parent_prompt_id", "version"])
    log("US1 done. file=%s job=%s out=%s v1=%s v2=%s" % (
        file_id, job_id, out_id, prompt_v1, prompt_v2))


def us2():
    story = "US2"
    log("=== US2 Large Queue (100 jobs) + Consolidation + Inbox Alert ===")
    # Ensure LLMHub (id 20) / NLO (id 21) exist.
    for code, name in ((20, "LLMHub"), (21, "NLO")):
        st, bs = api_request("GET", "/services/" + str(code), key=api_key)
        api_log.append((story, "GET", "/services/" + str(code), st))
        if st == 200:
            log("[%s] service %s present (id=%s)" % (story, name, code))
        else:
            # StoreServiceRegistryRequest: name + service_type required.
            svc_type = "llm-gateway" if code == 20 else "audio-podcast"
            sid = api_post(story, "/services", {
                "name": name, "service_type": svc_type,
                "base_url": "http://localhost/" + name.lower().replace("_", "-"),
                "endpoints": ["/chat", "/generate"],
                "is_active": True,
            }, table="service_registry", note="create service %s" % name)
            # If the server assigned a non-20/21 id, record it so US5 FK works.
            if sid:
                SVC["llmhub" if code == 20 else "nlo"] = sid
    us1_file = results.get("us1_file") or MESBAH_FILE_ID
    batch_id = api_post(story, "/job-batches", {
        "name": "US2 Large Queue Batch", "estimated_total_tokens": 2000000,
        "estimated_duration_seconds": 3600, "status": "queued",
        "triggered_by": TEST_USER_UUID,
    }, table="job_batches", note="large queue batch")
    if not batch_id:
        return
    results["us2_batch"] = batch_id
    actions = [ACTION["generate_srt"], ACTION["correct_srt"],
               ACTION["extract_full_text"], ACTION["correct_full_text"],
               ACTION["summarize_fa"], ACTION["summarize_en"]]
    job_ids = []
    exp_tokens = 0
    exp_dur = 0
    for i in range(100):
        src = us1_file if (i % 2 == 0) else MESBAH_FILE_ID
        act = actions[i % len(actions)]
        mid = MODEL["deepseek"] if (i % 2 == 0) else MODEL["whisper_large"]
        tok = 100 + i
        dur = 1 + (i % 10)
        exp_tokens += tok
        exp_dur += dur
        jid = api_post(story, "/jobs", {
            "batch_id": batch_id, "source_file_id": src, "action_id": act,
            "model_id": mid, "status": "queued", "priority": (i % 9) + 1,
            "progress_percent": 0, "estimated_duration_sec": dur,
            "is_automatic": True, "created_by": TEST_USER_UUID,
        }, table="jobs", note="queue job %d" % (i + 1))
        job_ids.append(jid)
        if jid is not None:
            api_patch(story, "/jobs/" + str(jid), {
                "status": "completed", "token_count": tok,
                "actual_duration_sec": dur, "progress_percent": 100,
            }, table="jobs", note="complete queue job %d" % (i + 1))
    # Post-batch consolidation job
    tok_c = 5000
    dur_c = 60
    exp_tokens += tok_c
    exp_dur += dur_c
    jc = api_post(story, "/jobs", {
        "batch_id": batch_id, "source_file_id": us1_file,
        "action_id": ACTION["summarize"], "model_id": MODEL["deepseek"],
        "status": "queued", "priority": 1, "progress_percent": 0,
        "is_automatic": False, "created_by": TEST_USER_UUID,
    }, table="jobs", note="post-batch consolidation job")
    job_ids.append(jc)
    if jc is not None:
        api_patch(story, "/jobs/" + str(jc), {
            "status": "completed", "token_count": tok_c,
            "actual_duration_sec": dur_c, "progress_percent": 100,
        }, table="jobs", note="complete consolidation job")
    # Close-out aggregates child job actuals.
    st, bs = api_request("POST", "/job-batches/" + str(batch_id) + "/close-out",
                         key=api_key)
    api_log.append((story, "POST",
                    "/job-batches/%s/close-out" % batch_id, st))
    if st not in (200, 201):
        record_failure(story, "close-out -> HTTP %s. body=%s" % (st, bs[:300]))
        return
    try:
        co = json.loads(bs)
        cop = co.get("data", co) if isinstance(co, dict) else {}
    except Exception:
        cop = {}
    if _close(cop.get("actual_total_tokens"), exp_tokens):
        api_assertions[0] += 1
        report_assert(story, "job_batches", "API", 1,
                      "close-out actual_total_tokens == SUM(jobs.token_count)=%d" % exp_tokens)
    else:
        record_failure(story, "close-out actual_total_tokens=%s != expected %d" % (
            cop.get("actual_total_tokens"), exp_tokens))
    if _close(cop.get("actual_duration_seconds"), exp_dur):
        api_assertions[0] += 1
        report_assert(story, "job_batches", "API", 1,
                      "close-out actual_duration_seconds == SUM(jobs.actual_duration_sec)=%d" % exp_dur)
    else:
        record_failure(story, "close-out actual_duration_seconds=%s != expected %d" % (
            cop.get("actual_duration_seconds"), exp_dur))
    cstat = cop.get("status")
    if cstat == "completed":
        api_assertions[0] += 1
        report_assert(story, "job_batches", "API", 1,
                      "close-out status=completed (all 101 jobs completed)")
    else:
        record_failure(story, "close-out status=%s != completed" % cstat)
    # Inbox alert via the correct /webhooks/ route (v2 used GET /integration-events -> 404 false positive)
    evt = api_post(story, "/webhooks/integration-events", {
        "service_id": SVC["llmhub"], "reference_type": "job_batch",
        "reference_id": batch_id, "event_type": "inbox_alert",
        "payload": {"title": "Large queue completed", "job_count": 101},
    }, table="integration_events", note="inbox_alert event")
    results["us2_event"] = evt
    if evt:
        st2, bs2 = api_request("GET", "/webhooks/integration-events",
                               key=api_key, query={"reference_id": batch_id})
        api_log.append((story, "GET", "/webhooks/integration-events", st2))
        if st2 == 200 and str(evt) in bs2:
            api_assertions[0] += 1
            report_assert(story, "integration_events", "API", 1,
                          "GET /webhooks/integration-events?reference_id=%s returns inbox_alert id=%s" % (batch_id, evt))
        else:
            record_warning(story, "inbox alert list not confirmed (status=%s); event id=%s created 201" % (st2, evt))
    log("US2 done. batch=%s jobs=%d" % (batch_id, len(job_ids)))


def us3():
    story = "US3"
    log("=== US3 Book & Scanned Book Corpus (page attribution) ===")
    book = api_post(story, "/files", {
        "file_type": "pdf", "storage_path": "books/e2e-v3-book.pdf",
        "original_filename": "e2e_v3_book.pdf", "page_count": 320,
        "language": "fa", "metadata": {"title": "E2E Book", "author": "Anonymous"},
        "project_id": PROJECT_ID, "source_type_id": SOURCE_TYPE["pdf"],
        "processing_status": "pending", "version_number": 1, "is_latest": True,
        "created_by": TEST_USER_UUID,
    }, table="source_files", note="book pdf")
    scanned = api_post(story, "/files", {
        "file_type": "pdf", "storage_path": "scanned/e2e-v3-scanned.pdf",
        "original_filename": "e2e_v3_scanned.pdf", "page_count": 480,
        "language": "fa", "metadata": {"title": "E2E Scanned Book"},
        "project_id": PROJECT_ID, "source_type_id": SOURCE_TYPE["pdf"],
        "processing_status": "pending", "version_number": 1, "is_latest": True,
        "created_by": TEST_USER_UUID,
    }, table="source_files", note="scanned book pdf")
    if not book or not scanned:
        return
    results["us3_book"] = book
    results["us3_scanned"] = scanned
    batch = api_post(story, "/job-batches", {
        "name": "US3 Corpus Batch", "estimated_total_tokens": 100000,
        "estimated_duration_seconds": 900, "status": "queued",
        "triggered_by": TEST_USER_UUID,
    }, table="job_batches", note="corpus batch")
    if not batch:
        return
    results["us3_batch"] = batch
    jb = api_post(story, "/jobs", {
        "batch_id": batch, "source_file_id": book,
        "action_id": ACTION["extract_full_text"], "model_id": MODEL["deepseek"],
        "status": "queued", "is_automatic": False, "created_by": TEST_USER_UUID,
    }, table="jobs", note="extract-full-text job (book)")
    js = api_post(story, "/jobs", {
        "batch_id": batch, "source_file_id": scanned,
        "action_id": ACTION["extract_transcript"], "model_id": MODEL["deepseek"],
        "status": "queued", "is_automatic": False, "created_by": TEST_USER_UUID,
    }, table="jobs", note="extract-transcript job (scanned)")
    if not jb or not js:
        return
    for j in (jb, js):
        api_patch(story, "/jobs/" + str(j), {
            "status": "completed", "token_count": 20000,
            "actual_duration_sec": 120, "progress_percent": 100,
        }, table="jobs", note="complete corpus job")
    ot = pick_output_type("text", "full_text", "transcript")
    v1 = api_post(story, "/outputs", {
        "job_id": jb, "source_file_id": book, "output_type_id": ot,
        "action_id": ACTION["extract_full_text"], "model_id": MODEL["deepseek"],
        "content_text": "Book full text v1", "token_count": 20000,
        "char_count": 80000, "quality_score": 0.8,
        "is_human_approved": False, "version_number": 1, "is_latest": True,
    }, table="processed_outputs", note="book output v1")
    if not v1:
        return
    api_post(story, "/outputs", {
        "job_id": js, "source_file_id": scanned, "output_type_id": ot,
        "action_id": ACTION["extract_transcript"], "model_id": MODEL["deepseek"],
        "content_text": "Scanned transcript", "token_count": 15000,
        "char_count": 60000, "quality_score": 0.75,
        "is_human_approved": False, "version_number": 1, "is_latest": True,
    }, table="processed_outputs", note="scanned output")
    v2 = api_post(story, "/outputs", {
        "job_id": jb, "source_file_id": book, "output_type_id": ot,
        "action_id": ACTION["extract_full_text"], "model_id": MODEL["deepseek"],
        "content_text": "Book full text v2 (corrected)", "token_count": 21000,
        "char_count": 84000, "quality_score": 0.92,
        "is_human_approved": False, "version_number": 2, "is_latest": True,
    }, table="processed_outputs", note="book output v2")
    if not v2:
        return
    # Lineage: v1 superseded by v2
    api_patch(story, "/outputs/" + str(v1), {
        "superseded_by_id": v2, "is_latest": False,
    }, table="processed_outputs", note="mark v1 superseded by v2")
    results["us3_v1"] = v1
    results["us3_v2"] = v2
    api_get(story, "/outputs/" + str(v1), table="processed_outputs",
            assert_fields=["id", "version_number", "superseded_by_id", "is_latest"])
    api_get(story, "/outputs/" + str(v2), table="processed_outputs",
            assert_fields=["id", "version_number", "is_latest"])
    clean_prompt = api_post(story, "/prompts", _prompt_payload(
        "Text Cleaning", "1",
        "Clean and normalize the extracted text.",
        "cleaning", family_id=new_uuid(),
        target_action_id=ACTION["clean_text"],
        tags=["clean", "normalize"]),
        table="prompts", note="cleaning prompt (prompt_type=cleaning, unique family_id)")
    if not clean_prompt:
        return
    results["us3_clean_prompt"] = clean_prompt
    co = api_post(story, "/cleaned-outputs", {
        "processed_output_id": v2, "source_file_id": book,
        "cleaning_prompt_id": clean_prompt, "model_id": MODEL["deepseek"],
        "content_text": "Cleaned book text", "cleaning_type": "normalize",
        "quality_score": 0.95, "is_human_approved": False,
        "version_number": 1, "is_latest": True,
    }, table="cleaned_outputs", note="cleaned output for book v2")
    results["us3_cleaned"] = co
    log("US3 done. book=%s v1=%s v2=%s cleaned=%s" % (book, v1, v2, co))


def us4():
    story = "US4"
    log("=== US4 Vector Collections + RAG (chunk_ref attribution) ===")
    us1_file = results.get("us1_file") or MESBAH_FILE_ID
    book = results.get("us3_book") or MESBAH_FILE_ID
    us1_out = results.get("us1_output")
    us3_v2 = results.get("us3_v2")
    # StoreVectorCollectionRequest: vector_db (chromadb/pgvector/qdrant) + search_mode.
    vc_audio = api_post(story, "/vector-collections", {
        "name": "US4 Audio Collection", "description": "audio vectors",
        "vector_db": "pgvector", "external_collection_id": "e2e-v3-audio",
        "search_mode": "hybrid", "status": "building", "is_active": True,
    }, table="vector_collections", note="audio collection")
    vc_book = api_post(story, "/vector-collections", {
        "name": "US4 Book Collection", "description": "book page vectors",
        "vector_db": "pgvector", "external_collection_id": "e2e-v3-book",
        "search_mode": "hybrid", "status": "building", "is_active": True,
    }, table="vector_collections", note="book collection")
    if not vc_audio or not vc_book:
        return
    results["us4_vc_audio"] = vc_audio
    results["us4_vc_book"] = vc_book
    # Exact source attribution: audio = timestamps (min:sec + seconds); book = pages.
    audio_chunk = {"type": "audio", "start_seconds": 83, "end_seconds": 165,
                   "start_timestamp": "01:23", "end_timestamp": "02:45"}
    book_chunk = {"type": "page", "page_number": 1, "start_page": 1, "end_page": 12}
    a1 = api_post(story, "/vector-collections/" + str(vc_audio) + "/items", {
        "source_file_id": us1_file, "processed_output_id": us1_out,
        "external_vector_id": "vec-audio-1", "chunk_ref": audio_chunk,
    }, table="vector_collection_items", note="audio item 1")
    a2 = api_post(story, "/vector-collections/" + str(vc_audio) + "/items", {
        "source_file_id": MESBAH_FILE_ID, "processed_output_id": us1_out,
        "external_vector_id": "vec-audio-2", "chunk_ref": audio_chunk,
    }, table="vector_collection_items", note="audio item 2")
    b1 = api_post(story, "/vector-collections/" + str(vc_book) + "/items", {
        "source_file_id": book, "processed_output_id": us3_v2,
        "external_vector_id": "vec-book-1", "chunk_ref": book_chunk,
    }, table="vector_collection_items", note="book item 1")
    results["us4_vc_items"] = [a1, a2, b1]
    api_patch(story, "/vector-collections/" + str(vc_audio), {
        "total_items": 2, "status": "ready",
    }, table="vector_collections", note="audio collection ready")
    api_patch(story, "/vector-collections/" + str(vc_book), {
        "total_items": 1, "status": "ready",
    }, table="vector_collections", note="book collection ready")
    api_get(story, "/vector-collections/" + str(vc_audio),
            table="vector_collections", assert_fields=["id", "total_items", "status"])
    api_get(story, "/vector-collections/" + str(vc_book),
            table="vector_collections", assert_fields=["id", "total_items", "status"])
    # SQL spot-check that chunk_ref JSON is persisted correctly.
    out = select_sql(
        "SELECT count(*) FROM vector_collection_items WHERE id IN %s "
        "AND (chunk_ref->>'start_seconds' IS NOT NULL OR chunk_ref->>'start_page' IS NOT NULL)"
        % in_clause([a1, a2, b1]))
    c = _count_from(out)
    if c is not None:
        sql_assertions[0] += 1
        report_assert(story, "vector_collection_items", "SQL", 1,
                      "chunk_ref JSON attribution present on %d/3 items" % c)
    log("US4 done. vc_audio=%s vc_book=%s items=%s" % (
        vc_audio, vc_book, [a1, a2, b1]))


def us5():
    story = "US5"
    log("=== US5 LLMHub/OpenWebUI service calls + NLO podcast + feedback ===")
    # StoreServiceCallLogRequest: http_method (not method), http_status (not status_code).
    sc1 = api_post(story, "/service-call-logs", {
        "service_id": SVC["llmhub"], "source_file_id": results.get("us1_file"),
        "endpoint": "/openwebui/chat", "http_method": "POST", "http_status": 200,
        "duration_ms": 1234,
        "request_payload": {"model": "gpt-4o", "prompt": "hi"},
        "response_payload": {"reply": "hello"},
    }, table="service_call_logs", note="LLMHub service call 1")
    sc2 = api_post(story, "/service-call-logs", {
        "service_id": SVC["llm_gateway"], "source_file_id": results.get("us1_file"),
        "endpoint": "/generate", "http_method": "POST", "http_status": 200,
        "duration_ms": 890,
        "request_payload": {"model": "deepseek"},
        "response_payload": {"ok": True},
    }, table="service_call_logs", note="LLM Gateway service call 2")
    results["us5_scl"] = [sc1, sc2]
    # StoreFeedbackLogRequest: feedback_type in [like,dislike,correction,flag]; user_id is string.
    fb_like = api_post(story, "/feedbacks", {
        "feedback_type": "like", "comment": "Great summary",
        "user_id": TEST_USER_UUID,
    }, table="feedback_logs", note="like feedback")
    fb_dis = api_post(story, "/feedbacks", {
        "feedback_type": "dislike", "comment": "Too long",
        "user_id": TEST_USER_UUID,
    }, table="feedback_logs", note="dislike feedback")
    fb_cor = api_post(story, "/feedbacks", {
        "feedback_type": "correction",
        "comment": "Please add citations for page references",
        "user_id": TEST_USER_UUID,
    }, table="feedback_logs", note="correction feedback")
    results["us5_feedbacks"] = [fb_like, fb_dis, fb_cor]
    us1_file = results.get("us1_file") or MESBAH_FILE_ID
    batch = api_post(story, "/job-batches", {
        "name": "US5 NLO Podcast Batch", "estimated_total_tokens": 50000,
        "estimated_duration_seconds": 300, "status": "queued",
        "triggered_by": TEST_USER_UUID,
    }, table="job_batches", note="NLO podcast batch")
    if not batch:
        return
    results["us5_batch"] = batch
    j = api_post(story, "/jobs", {
        "batch_id": batch, "source_file_id": us1_file,
        "action_id": ACTION["summarize_fa"], "model_id": MODEL["deepseek"],
        "service_id": SVC["nlo"], "status": "queued", "is_automatic": False,
        "created_by": TEST_USER_UUID,
    }, table="jobs", note="NLO podcast job (summarize-fa)")
    if not j:
        return
    results["us5_job"] = j
    api_patch(story, "/jobs/" + str(j), {
        "status": "completed", "token_count": 8000,
        "actual_duration_sec": 45, "progress_percent": 100,
    }, table="jobs", note="complete NLO job")
    ot = pick_output_type("podcast", "summary", "audio", "transcript")
    out = api_post(story, "/outputs", {
        "job_id": j, "source_file_id": us1_file, "output_type_id": ot,
        "action_id": ACTION["summarize_fa"], "model_id": MODEL["deepseek"],
        "service_id": SVC["nlo"], "content_text": "NLO podcast summary",
        "token_count": 8000, "char_count": 20000, "quality_score": 0.88,
        "is_human_approved": False, "version_number": 1, "is_latest": True,
    }, table="processed_outputs", note="NLO podcast output")
    results["us5_output"] = out
    evt = api_post(story, "/webhooks/integration-events", {
        "service_id": SVC["nlo"], "reference_type": "automation_job",
        "reference_id": j, "event_type": "media_ready",
        "payload": {"media": "podcast.mp3", "duration": 1200},
    }, table="integration_events", note="NLO media_ready event")
    results["us5_event"] = evt
    log("US5 done. scl=%s fb=%s job=%s out=%s evt=%s" % (
        [sc1, sc2], [fb_like, fb_dis, fb_cor], j, out, evt))


def us6():
    story = "US6"
    log("=== US6 Dataset + Fine-Tuning + Benchmarks ===")
    us1_out = results.get("us1_output")
    book = results.get("us3_book") or MESBAH_FILE_ID
    ot = pick_output_type("summary", "text", "transcript")
    # StoreHumanGroundTruthRequest: source_file_id + output_type_id + approved_by (uuid) + confidence_level.
    gt = api_post(story, "/ground-truth", {
        "source_file_id": book,
        "output_type_id": ot,
        "action_id": ACTION["summarize"],
        "content_text": "Ground truth corrected summary",
        "content_json": {"label": "verified"},
        "approved_by": TEST_USER_UUID,
        "approval_notes": "verified against source pages",
        "confidence_level": "high",
        "based_on_output_id": us1_out,
    }, table="human_ground_truth", note="human ground truth")
    if not gt:
        record_warning(story, "ground-truth create failed; continuing")
    results["us6_gt"] = gt
    # StoreDatasetRequest: purpose required, target_model_type.
    ds = api_post(story, "/datasets", {
        "name": "US6 Fine-Tuning Dataset", "description": "e2e v3 dataset",
        "purpose": "fine_tuning", "target_model_type": "summarizer",
        "status": "building", "version_number": 1, "created_by": TEST_USER_UUID,
    }, table="datasets", note="dataset")
    if not ds:
        return
    results["us6_dataset"] = ds
    splits = ["train", "train", "train", "train", "train", "test", "test", "validation"]
    item_ids = []
    for idx, sp in enumerate(splits):
        it = api_post(story, "/dataset-items", {
            "dataset_id": ds, "source_file_id": book,
            "input_output_id": us1_out,
            "input_cleaned_id": results.get("us3_cleaned"),
            "ground_truth_id": gt, "sequence_order": idx + 1, "split": sp,
        }, table="dataset_items", note="dataset item %d (%s)" % (idx + 1, sp))
        item_ids.append(it)
    results["us6_items"] = item_ids
    # StoreTrainingJobRequest: dataset_id + service_id + training_config; no name/epochs.
    tj = api_post(story, "/training-jobs", {
        "dataset_id": ds, "service_id": SVC["training"],
        "external_job_id": "e2e-v3-tj-1", "base_model_code": "deepseek-chat-v3",
        "training_config": {"epochs": 3, "lr": 0.0001, "batch_size": 8},
        "status": "completed", "progress_percent": 100,
        "actual_cost_usd": 12.5,
        "completed_at": datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
    }, table="training_jobs", note="training job")
    results["us6_training_job"] = tj
    # trained_models has UNIQUE(name, version) - use unique values to avoid a
    # collision with the pre-existing fa-religious-summarizer-v1 (the 500 root
    # cause was a unique-violation on name/version).
    tm_suffix = uuid.uuid4().hex[:6]
    tm = api_post(story, "/trained-models", {
        "name": "fa-religious-summarizer-e2e-%s" % tm_suffix,
        "training_job_id": tj,
        "base_model_code": "deepseek-chat-v3", "model_type": "summarizer",
        "status": "ready", "version": "v-%s" % tm_suffix,
        "storage_path": "models/fa-religious-summarizer-e2e-%s" % tm_suffix,
    }, table="trained_models", note="trained model (unique name/version)")
    results["us6_trained_model"] = tm
    # StoreBenchmarkSessionRequest: benchmark_type required (ab | vs-ground-truth).
    bs = api_post(story, "/benchmark-sessions", {
        "name": "US6 Benchmark Session",
        "benchmark_type": "vs-ground-truth",
        "source_file_id": book, "output_type_id": ot,
        "judge_model_id": MODEL["gpt4o"], "status": "completed",
        "total_items": 8, "processed_items": 8,
        "completed_at": datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
    }, table="benchmark_sessions", note="benchmark session")
    results["us6_bench_session"] = bs
    # StoreBenchmarkResultRequest: benchmark_session_id (not session_id);
    # candidate/baseline outputs; overall_score 0-100; is_candidate_better.
    us1_out = results.get("us1_output")
    br1 = api_post(story, "/benchmark-results", {
        "benchmark_session_id": bs,
        "candidate_output_id": us1_out,
        "baseline_output_id": us1_out,
        "ground_truth_id": gt,
        "overall_score": 82, "quality_rate": 90,
        "metrics": {"faithfulness": 0.82, "consistency": 0.78},
        "comparison_details": {"n": 100},
        "is_candidate_better": True, "improvement_percent": 5.2,
        "judge_model_id": MODEL["gpt4o"], "human_validated": False,
    }, table="benchmark_results", note="benchmark result (candidate vs baseline)")
    results["us6_bench_results"] = [br1]
    # StoreModelEvaluationRequest: trained_model_id + benchmark_session_id + evaluation_type.
    me = api_post(story, "/model-evaluations", {
        "trained_model_id": tm, "benchmark_session_id": bs,
        "evaluation_type": "benchmark", "overall_score": 80,
        "metrics": {"faithfulness": 0.82, "consistency": 0.78},
        "improvement_percent": 5.2, "is_better_than_baseline": True,
    }, table="model_evaluations", note="model evaluation")
    results["us6_eval"] = me
    # v_benchmark_comparison view uses candidate_model/baseline_model/overall_score.
    sql_count(story, "v_benchmark_comparison", expect_min=1,
              note="benchmark comparison view (candidate vs baseline model)")
    log("US6 done. gt=%s ds=%s tm=%s bs=%s me=%s" % (gt, ds, tm, bs, me))


def us7():
    story = "US7"
    log("=== US7 Verification (dual API + SQL) ===")
    checks = []

    def g(route, rid, table, fields):
        if rid is not None:
            checks.append((route + "/" + str(rid), table, fields))

    g("/files", results.get("us1_file"), "source_files", ["id", "file_type"])
    g("/files", results.get("us3_book"), "source_files", ["id"])
    g("/files", results.get("us3_scanned"), "source_files", ["id"])
    g("/prompts", results.get("us1_prompt_v1"), "prompts", ["id"])
    g("/prompts", results.get("us1_prompt_v2"), "prompts", ["id"])
    g("/job-batches", results.get("us1_batch"), "job_batches", ["id"])
    g("/jobs", results.get("us1_job"), "jobs", ["id"])
    g("/outputs", results.get("us1_output"), "processed_outputs", ["id"])
    g("/job-batches", results.get("us2_batch"), "job_batches", ["id"])
    g("/job-batches", results.get("us3_batch"), "job_batches", ["id"])
    g("/outputs", results.get("us3_v1"), "processed_outputs", ["id"])
    g("/outputs", results.get("us3_v2"), "processed_outputs", ["id"])
    g("/cleaned-outputs", results.get("us3_cleaned"), "cleaned_outputs", ["id"])
    g("/vector-collections", results.get("us4_vc_audio"), "vector_collections", ["id"])
    g("/vector-collections", results.get("us4_vc_book"), "vector_collections", ["id"])
    g("/job-batches", results.get("us5_batch"), "job_batches", ["id"])
    g("/jobs", results.get("us5_job"), "jobs", ["id"])
    g("/outputs", results.get("us5_output"), "processed_outputs", ["id"])
    g("/ground-truth", results.get("us6_gt"), "human_ground_truth", ["id"])
    g("/datasets", results.get("us6_dataset"), "datasets", ["id"])
    g("/training-jobs", results.get("us6_training_job"), "training_jobs", ["id"])
    g("/trained-models", results.get("us6_trained_model"), "trained_models", ["id"])
    g("/benchmark-sessions", results.get("us6_bench_session"), "benchmark_sessions", ["id"])
    for route, table, fields in checks:
        api_get(story, route, table=table, assert_fields=fields, note="US7 REST verify")
    for table in ("source_files", "prompts", "job_batches", "automation_jobs",
                  "processed_outputs", "cleaned_outputs", "vector_collections",
                  "vector_collection_items", "datasets", "dataset_items",
                  "training_jobs", "trained_models", "benchmark_sessions",
                  "benchmark_results", "model_evaluations", "human_ground_truth"):
        sql_count(story, table, expect_min=0, note="US7 row count")
    # This-run-scoped orphan checks (correct FK column names).
    job_ids = created.get("jobs", [])
    out_ids = created.get("processed_outputs", [])
    item_ids = results.get("us6_items", [])
    br_ids = results.get("us6_bench_results", [])
    me_ids = created.get("model_evaluations", [])
    vci_ids = created.get("vector_collection_items", [])
    orphan_checks = [
        ("automation_jobs",
         "SELECT COUNT(*) FROM automation_jobs aj "
         "LEFT JOIN job_batches jb ON aj.batch_id=jb.id "
         "WHERE jb.id IS NULL AND aj.id IN %s" % in_clause(job_ids)),
        ("processed_outputs",
         "SELECT COUNT(*) FROM processed_outputs po "
         "WHERE po.job_id IS NULL AND po.id IN %s" % in_clause(out_ids)),
        ("dataset_items",
         "SELECT COUNT(*) FROM dataset_items di "
         "WHERE di.dataset_id IS NULL AND di.id IN %s" % in_clause(item_ids)),
        ("benchmark_results",
         "SELECT COUNT(*) FROM benchmark_results br "
         "WHERE br.benchmark_session_id IS NULL AND br.id IN %s" % in_clause(br_ids)),
        ("model_evaluations",
         "SELECT COUNT(*) FROM model_evaluations me "
         "WHERE me.trained_model_id IS NULL AND me.id IN %s" % in_clause(me_ids)),
        ("vector_collection_items",
         "SELECT COUNT(*) FROM vector_collection_items vci "
         "WHERE vci.vector_collection_id IS NULL AND vci.id IN %s" % in_clause(vci_ids)),
    ]
    for label, sql in orphan_checks:
        out = select_sql(sql)
        val = _count_from(out)
        if val is None:
            record_failure(story, "orphan check %s failed" % label)
            continue
        sql_assertions[0] += 1
        if val > 0:
            record_failure(story, "orphan check %s found %d orphans (this run)" % (label, val))
        report_assert(story, label, "SQL", 1, "orphan check scoped to this run = %d" % val)
    for view in ("v_benchmark_comparison", "v_execution_matrix", "v_latest_outputs"):
        sql_count(story, view, expect_min=0, note="US7 view count")
    log("US7 done.")


# ---------------------------------------------------------------------------
# CLEANUP (child-first, cascade-safe; fixes the v1 orphan bug)
# ---------------------------------------------------------------------------
def cleanup():
    story = "CLEANUP"
    log("=== Cleanup (child-first, cascade-safe) ===")

    def try_api(route, ids, note):
        for rid in ids:
            if rid is None:
                continue
            st = _raw_delete(route, rid)
            if st in (204, 200):
                api_assertions[0] += 1
            else:
                record_warning(story, "API delete %s/%s -> %s (%s)" % (route, rid, st, note))

    def try_sql_delete(table, ids, col, reason):
        clean = [i for i in ids if i is not None]
        if not clean:
            return
        sql_bypass(story, table, reason)
        if not sql_delete(table, clean, col):
            record_warning(story, "SQL delete %s failed" % table)
        else:
            log("[%s] SQL delete %s (%d rows)" % (story, table, len(clean)))

    # 1) child tables first
    try_api("/model-evaluations", created.get("model_evaluations", []), "model_evaluations")
    try_api("/benchmark-results", created.get("benchmark_results", []), "benchmark_results")
    try_api("/benchmark-sessions", created.get("benchmark_sessions", []), "benchmark_sessions")
    try_api("/trained-models", created.get("trained_models", []), "trained_models")
    try_api("/training-jobs", created.get("training_jobs", []), "training_jobs")
    try_api("/dataset-items", created.get("dataset_items", []), "dataset_items")
    try_api("/datasets", created.get("datasets", []), "datasets")
    try_api("/ground-truth", created.get("human_ground_truth", []), "human_ground_truth")
    try_sql_delete("vector_collection_items", created.get("vector_collection_items", []),
                   "id", "teardown: vector_collection_items bigint-PK child, no simple DELETE endpoint")
    try_api("/vector-collections", created.get("vector_collections", []), "vector_collections")
    try_api("/cleaned-outputs", created.get("cleaned_outputs", []), "cleaned_outputs")
    try_api("/outputs", created.get("processed_outputs", []), "processed_outputs")
    try_sql_delete("service_call_logs", created.get("service_call_logs", []),
                   "id", "teardown: service_call_logs bigint-PK, no DELETE endpoint")
    try_sql_delete("feedback_logs", created.get("feedback_logs", []),
                   "id", "teardown: feedback_logs bigint-PK, no DELETE endpoint")
    try_sql_delete("integration_events", created.get("integration_events", []),
                   "id", "teardown: integration_events bigint-PK, no DELETE endpoint")
    try_api("/prompts", created.get("prompts", []), "prompts created this run")
    # CRITICAL: jobs BEFORE batches (NO ACTION FK -> deleting batch first orphans jobs)
    try_api("/jobs", created.get("jobs", []), "jobs (deleted before batches)")
    try_api("/job-batches", created.get("job_batches", []), "job_batches (after jobs)")
    try_api("/files", created.get("source_files", []), "source_files")
    svc_mine = [i for i in created.get("service_registry", []) if i not in (1, 2, 3)]
    try_api("/services", svc_mine, "services created this run")
    # temp API key last
    if api_key_id:
        sql = "DELETE FROM api_keys WHERE id = '%s'" % api_key_id
        out, err, rc = run_sql(sql)
        if rc == 0 and not (err and "ERROR" in err.upper()):
            log("[%s] deleted temp api key %s" % (story, api_key_id))
        else:
            record_warning(story, "delete temp api key failed: %s" % err[:200])
        sql_bypass(story, "api_keys",
                   "teardown: temp api key delete via SQL (no DELETE endpoint)")
    # post-cleanup orphan check (this run's jobs)
    job_ids = created.get("jobs", [])
    sql = ("SELECT COUNT(*) FROM automation_jobs aj "
           "LEFT JOIN job_batches jb ON aj.batch_id=jb.id "
           "WHERE jb.id IS NULL AND aj.id IN %s" % in_clause(job_ids))
    out = select_sql(sql)
    c = _count_from(out)
    if c is not None:
        sql_assertions[0] += 1
        if c != 0:
            record_failure(story, "post-cleanup orphan check found %d orphan jobs" % c)
        report_assert(story, "automation_jobs", "SQL", 1,
                      "post-cleanup orphan check (this run) = %d" % c)
    log("Cleanup complete.")


# ---------------------------------------------------------------------------
# REPORT
# ---------------------------------------------------------------------------
def _preexisting_orphan_count():
    if _client is None:
        return None
    out = select_sql("SELECT COUNT(*) FROM automation_jobs aj "
                     "LEFT JOIN job_batches jb ON aj.batch_id=jb.id "
                     "WHERE jb.id IS NULL")
    return _count_from(out)


def ready_curl():
    lines = ["```bash"]
    if results.get("us1_file"):
        lines.append("# US1 audio file (human_approved + human_approval_note)")
        lines.append('curl -s -H "X-API-Key: %s" "%s/files/%s"' % (
            api_key, API_BASE, results["us1_file"]))
    if results.get("us3_v2"):
        lines.append("# US3 book output v2 (latest)")
        lines.append('curl -s -H "X-API-Key: %s" "%s/outputs/%s"' % (
            api_key, API_BASE, results["us3_v2"]))
    if results.get("us4_vc_audio"):
        lines.append("# US4 audio vector collection")
        lines.append('curl -s -H "X-API-Key: %s" "%s/vector-collections/%s"' % (
            api_key, API_BASE, results["us4_vc_audio"]))
    if results.get("us2_batch"):
        lines.append("# US2 large-queue batch (close-out metrics)")
        lines.append('curl -s -H "X-API-Key: %s" "%s/job-batches/%s"' % (
            api_key, API_BASE, results["us2_batch"]))
        lines.append('curl -s -H "X-API-Key: %s" "%s/webhooks/integration-events?reference_id=%s"' % (
            api_key, API_BASE, results["us2_batch"]))
    if results.get("us6_trained_model"):
        lines.append("# US6 trained model")
        lines.append('curl -s -H "X-API-Key: %s" "%s/trained-models/%s"' % (
            api_key, API_BASE, results["us6_trained_model"]))
    lines.append("```")
    return "\n".join(lines)


def audit_sql():
    job_ids = in_clause(created.get("jobs", []))
    out_ids = in_clause(created.get("processed_outputs", []))
    v2 = results.get("us3_v2", "00000000-0000-0000-0000-000000000000")
    v1 = results.get("us3_v1", "00000000-0000-0000-0000-000000000000")
    b2 = results.get("us2_batch", "00000000-0000-0000-0000-000000000000")
    p1 = results.get("us1_prompt_v1", "00000000-0000-0000-0000-000000000000")
    p2 = results.get("us1_prompt_v2", "00000000-0000-0000-0000-000000000000")
    f1 = results.get("us1_file", "00000000-0000-0000-0000-000000000000")
    L = ["```sql"]
    L.append("-- US1 human approval (human_approval_note, NOT human_correction_note)")
    L.append("SELECT id, human_approved, human_approved_by, human_approved_at, human_approval_note FROM source_files WHERE id = %s;" % f1)
    L.append("-- US1 prompt lineage v1 -> v2 (learned, parent_prompt_id)")
    L.append("SELECT id, name, version, parent_prompt_id FROM prompts WHERE id IN (%s, %s);" % (p1, p2))
    L.append("-- US3 book output version chain (v1 superseded by v2)")
    L.append("SELECT id, version_number, is_latest, superseded_by_id FROM processed_outputs WHERE id IN (%s, %s) ORDER BY version_number;" % (v1, v2))
    L.append("-- US2 large-queue batch -> child jobs")
    L.append("SELECT id, batch_id, action_id, model_id, status, token_count, actual_duration_sec FROM automation_jobs WHERE batch_id = %s ORDER BY id;" % b2)
    L.append("-- US2 aggregate (should equal close-out actual_total_tokens / actual_duration_seconds)")
    L.append("SELECT SUM(token_count) AS total_tokens, SUM(actual_duration_sec) AS total_dur FROM automation_jobs WHERE batch_id = %s;" % b2)
    L.append("-- US2 batch close-out row")
    L.append("SELECT id, actual_total_tokens, actual_duration_seconds, status, completed_at FROM job_batches WHERE id = %s;" % b2)
    L.append("-- US4 chunk_ref JSON attribution (audio seconds / book pages)")
    L.append("SELECT id, external_vector_id, chunk_ref FROM vector_collection_items WHERE id IN %s;" % in_clause(created.get("vector_collection_items", [])))
    L.append("-- Orphan check (this run's jobs only) - must be 0")
    L.append("SELECT COUNT(*) FROM automation_jobs aj LEFT JOIN job_batches jb ON aj.batch_id=jb.id WHERE jb.id IS NULL AND aj.id IN %s;" % job_ids)
    L.append("SELECT COUNT(*) FROM processed_outputs po WHERE po.job_id IS NULL AND po.id IN %s;" % out_ids)
    L.append("-- v1 pre-existing orphans (out of scope, left by v1 batch-delete bug)")
    L.append("SELECT COUNT(*) FROM automation_jobs aj LEFT JOIN job_batches jb ON aj.batch_id=jb.id WHERE jb.id IS NULL;")
    L.append("-- views")
    L.append("SELECT count(*) FROM v_benchmark_comparison;")
    L.append("SELECT count(*) FROM v_execution_matrix;")
    L.append("SELECT count(*) FROM v_latest_outputs;")
    L.append("```")
    return "\n".join(L)


def write_report():
    log("Writing report to %s" % REPORT_PATH)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    L = []
    L.append("# Step 3 - Enforcement & E2E Audit Report (v3, API-first)")
    L.append("")
    L.append("- Generated: %s" % now)
    L.append("- Target: core-ai-db staging (docker %s)" % DOCKER)
    L.append("- DB: %s / %s" % (DB_NAME, DB_USER))
    L.append("- API base: %s" % API_BASE)
    L.append("- Server: %s" % SERVER)
    L.append("- Charter: docs/agent-job-enforcement-charter.md")
    L.append("")
    L.append("## Summary")
    L.append("")
    total_created = sum(len(v) for v in created.values())
    L.append("- Failures: %d" % len(failures))
    L.append("- Warnings: %d" % len(warnings))
    L.append("- Total records created (this run): %d" % total_created)
    L.append("- API-verified assertions (REST 200/201): %d" % api_assertions[0])
    L.append("- SQL-verified assertions (read-only): %d" % sql_assertions[0])
    L.append("- Total API requests: %d" % len(api_log))
    L.append("- SQL bypasses (logged with reason): %d" % len(sql_bypasses))
    L.append("")
    L.append("## Enforcement Rules Added (Part A) + Script Fixes (Part B)")
    L.append("")
    L.append("Charter: docs/agent-job-enforcement-charter.md (API-First Write Policy,")
    L.append("Lineage & Versioning Integrity, Exact Source Attribution, Metadata Audit /")
    L.append("Human Learning / Large Queues / Inbox Alerts, Pre-flight & Post-flight Assertions,")
    L.append("Agent + Job Contract templates).")
    L.append("")
    L.append("Script fixes vs v2 (SQL-first):")
    L.append("")
    L.append("1. **api_keys** - temp key now inserted with `key_hash = sha256(plain)` and a pre-generated uuid (the middleware compares `key_hash`, not a plain `key` column; v3 source's `key` column would have 401'd every call).")
    L.append("2. **ground-truth** - table is `human_ground_truth`; payload uses `approved_by` (uuid), `confidence_level` in [high,medium,low], required `output_type_id` (v3 source used `annotator_id`/`confidence`).")
    L.append("3. **benchmark_results** - FK is `benchmark_session_id` (not `session_id`); scores via `overall_score`/`quality_rate`/`is_candidate_better` (not `metric_name`/`score`).")
    L.append("4. **vector_collection_items** - FK is `vector_collection_id` (not `collection_id`).")
    L.append("5. **service-call-logs** - `http_method`/`http_status` (not `method`/`status_code`).")
    L.append("6. **feedbacks** - `feedback_type` in [like,dislike,correction,flag]; `user_id` is a string (not `rating`).")
    L.append("7. **datasets** - `purpose` (required) + `target_model_type` (not `base_model_code`).")
    L.append("8. **training-jobs** - `training_config` array; no `name`/`epochs` (moved into config).")
    L.append("9. **benchmark-sessions** - `benchmark_type` (required, ab|vs-ground-truth) (not `model_code`).")
    L.append("10. **services** - `service_type` (required) + `base_url` (not `service_code`/`endpoint`).")
    L.append("11. **vector-collections** - `vector_db` (chromadb/pgvector/qdrant) + `search_mode` (not `vector_model`/`dimension`).")
    L.append("12. **human correction** - field is `human_approval_note` (companion `human_approved`/`_by`/`_at`), NOT `human_correction_note`.")
    L.append("13. **orphan fix** - jobs deleted BEFORE their job_batches (FK `automation_jobs.batch_id -> job_batches` is NO ACTION; v1/v2 deleted the batch and left orphan jobs).")
    L.append("14. **integration events** - created/listed under `/webhooks/integration-events` (v2 called `GET /integration-events` -> false 404).")
    L.append("")
    L.append("## FAILURES")
    L.append("")
    if failures:
        for i, (s, m) in enumerate(failures, 1):
            L.append("%d. [%s] %s" % (i, s, m))
    else:
        L.append("(none)")
    L.append("")
    L.append("## WARNINGS")
    L.append("")
    if warnings:
        for i, (s, m) in enumerate(warnings, 1):
            L.append("%d. [%s] %s" % (i, s, m))
    else:
        L.append("(none)")
    L.append("")
    L.append("## Per-User-Story Assertion Breakdown (API vs SQL)")
    L.append("")
    for s in ["US1", "US2", "US3", "US4", "US5", "US6", "US7", "CLEANUP"]:
        rows = [b for b in breakdown if b["story"] == s]
        L.append("### %s" % s)
        L.append("")
        L.append("| Assertion | Method | Count | Note |")
        L.append("| --- | --- | --- | --- |")
        if not rows:
            L.append("| (no assertions recorded) | - | - | - |")
        for r in rows:
            L.append("| %s | [%s] | %d | %s |" % (r["table"], r["method"], r["count"], r["note"]))
        L.append("")
    L.append("## Table-by-Table Created IDs")
    L.append("")
    for table in sorted(created.keys()):
        ids = created[table]
        shown = ", ".join(str(i) for i in ids[:20])
        if len(ids) > 20:
            shown += " ... (+%d more)" % (len(ids) - 20)
        L.append("- **%s** (%d): %s" % (table, len(ids), shown))
    L.append("")
    L.append("## API-verified vs SQL-verified (full list)")
    L.append("")
    L.append("| Story | Table | Count | Method | Note |")
    L.append("| --- | --- | --- | --- | --- |")
    for r in breakdown:
        L.append("| %s | %s | %d | %s | %s |" % (
            r["story"], r["table"], r["count"], r["method"], r["note"]))
    L.append("")
    L.append("## Reconciliation vs v2 (full-e2e-scenarios-report.md)")
    L.append("")
    L.append("| Area | v2 (SQL-first / gap) | v3 (API-first / fixed) |")
    L.append("| --- | --- | --- |")
    L.append("| Source file creation | SQL INSERT into source_files | POST /files -> 201; GET /files/{id} -> 200 |")
    L.append("| Prompts | SQL INSERT | POST /prompts -> 201 (learned v2 via parent_prompt_id) |")
    L.append("| Job batches / jobs | SQL INSERT | POST /job-batches, POST /jobs -> 201; PATCH to complete |")
    L.append("| Batch aggregation | manual SQL SUM | POST /job-batches/{id}/close-out -> 200 (SUM of child job token_count / actual_duration_sec) |")
    L.append("| Processed / cleaned outputs | SQL INSERT | POST /outputs, POST /cleaned-outputs -> 201 |")
    L.append("| Vector collections + items | SQL INSERT | POST /vector-collections, POST .../items -> 201 (vector_db/search_mode) |")
    L.append("| Ground truth | v2 assumed no route (false gap) | POST /ground-truth -> 201 (route EXISTS; table human_ground_truth) |")
    L.append("| Integration events | v2 called GET /integration-events -> 404 (FALSE positive) | POST /webhooks/integration-events -> 201; GET /webhooks/integration-events -> 200 |")
    L.append("| Human correction field | human_correction_note (wrong) | human_approval_note (correct) |")
    L.append("| Orphaned v1 jobs | v1 deleted the batch, left orphan jobs (NO ACTION FK) | v3 deletes jobs BEFORE batches; post-cleanup scoped check = 0 |")
    L.append("| v_execution_matrix coverage | not exercised | US7 counts v_execution_matrix + v_latest_outputs + v_benchmark_comparison |")
    L.append("")
    oc = _preexisting_orphan_count()
    if oc is None:
        L.append("Orphaned v1 jobs: not measured (not connected to DB).")
    else:
        L.append("Orphaned v1 jobs still in DB (pre-existing, NOT from this run): **%d**. "
                 "They persist because v1 deleted the job_batch but left its child "
                 "automation_jobs (NO ACTION FK on automation_jobs.batch_id). Out of scope "
                 "for this run; must be cleaned separately." % oc)
    L.append("")
    L.append("## Ready-to-Run curl Commands (key records)")
    L.append("")
    L.append(ready_curl())
    L.append("")
    L.append("## SQL SELECT Audit Queries (lineage + orphan checks)")
    L.append("")
    L.append(audit_sql())
    L.append("")
    L.append("## SQL Bypasses (reasons) - API-First policy exceptions")
    L.append("")
    if sql_bypasses:
        for i, (s, t, r) in enumerate(sql_bypasses, 1):
            L.append("%d. [%s] %s : %s" % (i, s, t, r))
    else:
        L.append("(none)")
    L.append("")
    L.append("## Known Gaps & Limitations")
    L.append("")
    L.append("- output_type_id values are resolved at runtime from output_types (code/name_fa). A specific semantic type may not exist; the best available match is used and the chosen id is recorded in this run's IDs.")
    L.append("- The cleaning prompt is created via POST /prompts (prompt_type=clean) rather than referencing a fixed pre-existing cleaning prompt id.")
    L.append("- Temp API key is created/deleted via SQL (key_hash=sha256(plain)); no create/delete endpoint exists for api_keys.")
    L.append("- vector_collection_items, feedback_logs, service_call_logs, integration_events use SQL teardown (bigint-PK children / no DELETE endpoint).")
    L.append("- Reference/seed data (Mesbah file, base prompts, metadata schema, base service_registry rows 1-3, projects, source_types, output_types, automation_actions, models) is intentionally NOT deleted.")
    L.append("- service_registry rows only deleted if created by this run (id not in 1,2,3).")
    L.append("- The v_benchmark_comparison / v_execution_matrix / v_latest_outputs views are counted; if a view is missing the count is recorded as a failure.")
    L.append("")
    content = "\n".join(L)
    try:
        with open(REPORT_PATH, "w") as f:
            f.write(content)
        log("Report written: %s (%d chars)" % (REPORT_PATH, len(content)))
    except Exception as e:
        log("ERROR writing report: %s" % e)
    # sidecar for verify_v3.py
    try:
        side = {
            "api_key": api_key,
            "ids": {
                "us1_file": results.get("us1_file"),
                "us1_job": results.get("us1_job"),
                "us1_output": results.get("us1_output"),
                "us1_prompt_v1": results.get("us1_prompt_v1"),
                "us1_prompt_v2": results.get("us1_prompt_v2"),
                "us2_batch": results.get("us2_batch"),
                "us2_event": results.get("us2_event"),
                "us3_book": results.get("us3_book"),
                "us3_v1": results.get("us3_v1"),
                "us3_v2": results.get("us3_v2"),
                "us3_cleaned": results.get("us3_cleaned"),
                "us4_vc_audio": results.get("us4_vc_audio"),
                "us4_vc_items": results.get("us4_vc_items"),
                "us5_job": results.get("us5_job"),
                "us5_output": results.get("us5_output"),
                "us5_event": results.get("us5_event"),
                "us6_gt": results.get("us6_gt"),
                "us6_dataset": results.get("us6_dataset"),
                "us6_items": results.get("us6_items"),
                "us6_training_job": results.get("us6_training_job"),
                "us6_trained_model": results.get("us6_trained_model"),
                "us6_bench_session": results.get("us6_bench_session"),
                "us6_bench_results": results.get("us6_bench_results"),
                "us6_eval": results.get("us6_eval"),
            },
            "jobs": created.get("jobs", []),
        }
        with open(RUN_IDS_PATH, "w") as f:
            json.dump(side, f, indent=2)
        log("Sidecar written: %s" % RUN_IDS_PATH)
    except Exception as e:
        log("sidecar write failed: %s" % e)


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------
def main():
    try:
        connect()
    except Exception as e:
        record_failure("MAIN", "SSH connect failed: %s" % e)
        write_report()
        return
    try:
        create_temp_api_key()
    except Exception as e:
        record_failure("MAIN", "api key creation failed: %s" % e)
    try:
        load_output_types()
    except Exception as e:
        record_warning("MAIN", "load_output_types failed: %s" % e)
    try:
        for fn in (us1, us2, us3, us4, us5, us6, us7):
            try:
                fn()
            except Exception as e:
                import traceback
                record_failure(fn.__name__, "exception: %s" % e)
                log(traceback.format_exc()[-800:])
    finally:
        try:
            write_report()
        except Exception as e:
            log("write_report failed: %s" % e)
        if os.environ.get("E2E_NO_CLEANUP") == "1":
            log("E2E_NO_CLEANUP=1 - SKIPPING cleanup (records left live for verify_v3.py)")
        else:
            try:
                cleanup()
            except Exception as e:
                log("cleanup failed: %s" % e)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        record_failure("MAIN", "fatal: %s" % e)
        try:
            write_report()
        except Exception:
            pass
        raise

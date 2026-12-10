"""
Generate API key + verify ALL records via REST API on 172.30.0.133:8160
"""
import paramiko, hashlib, json, uuid

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('172.30.0.133', username='saber', key_filename='C:/Users/s.tabatabaei/.ssh/id_ed25519')

def run_sql(q):
    sftp = ssh.open_sftp()
    sftp.open('/tmp/rpt.sql', 'w').write(q)
    sftp.close()
    stdin, stdout, stderr = ssh.exec_command(
        'docker cp /tmp/rpt.sql core-ai-db-staging-db-1:/tmp/rpt.sql && docker exec core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -At -f /tmp/rpt.sql 2>&1',
        timeout=30)
    return stdout.read().decode('utf-8', errors='replace').strip()

# ============================================================
# STEP 1: Generate a new API key and insert it
# ============================================================
plain_key = "sk_live_test_audit_" + uuid.uuid4().hex[:16]
key_hash = hashlib.sha256(plain_key.encode()).hexdigest()
key_id = str(uuid.uuid4())

run_sql(f"INSERT INTO api_keys (id, name, key_hash, is_active, created_by, created_at, updated_at) VALUES ('{key_id}', 'audit-verification-key', '{key_hash}', true, NULL, NOW(), NOW());")
print(f"API Key created: {plain_key}")
print(f"API Key ID: {key_id}")
print()

# ============================================================
# STEP 2: Get all record IDs
# ============================================================
sf_id = run_sql("SELECT id FROM source_files WHERE external_ref='test-audio-mesbah-final';")
batch_id = run_sql("SELECT id FROM job_batches WHERE name LIKE 'Audio Pipeline Test%';")

job_ids = run_sql(f"SELECT id FROM automation_jobs WHERE batch_id='{batch_id}' ORDER BY created_at;").split('\n')
po_ids = run_sql(f"SELECT id FROM processed_outputs WHERE source_file_id='{sf_id}' ORDER BY created_at;").split('\n')
co_ids = run_sql(f"SELECT id FROM cleaned_outputs WHERE source_file_id='{sf_id}' ORDER BY created_at;").split('\n')
prompt_ids = run_sql("SELECT id FROM prompts WHERE purpose='Audio pipeline' ORDER BY name;").split('\n')

print(f"source_file:   {sf_id}")
print(f"batch:         {batch_id}")
print(f"jobs:          {job_ids}")
print(f"processed_out: {po_ids}")
print(f"cleaned_out:   {co_ids}")
print(f"prompts:       {prompt_ids}")
print()

# ============================================================
# STEP 3: Verify via REST API using curl on the server
# ============================================================
API = "http://172.30.0.133:8160/api/v1"
KEY = plain_key
HDR = f"-H 'X-API-Key: {KEY}' -H 'Content-Type: application/json'"

def curl(url, desc=""):
    """Run curl on the remote server and return the output."""
    cmd = f"curl -s -w '\\n%{{http_code}}' {HDR} '{url}'"
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=30)
    out = stdout.read().decode('utf-8', errors='replace').strip()
    lines = out.rsplit('\n', 1)
    body = lines[0] if len(lines) > 1 else ''
    code = lines[-1] if len(lines) > 1 else '?'
    status = "OK" if code == '200' else "FAIL"
    print(f"  [{status}] {desc} -> HTTP {code}")
    return body, code

print("=" * 70)
print("REST API VERIFICATION")
print("=" * 70)

# --- Source File ---
print(f"\n--- Source File: {sf_id[:12]} ---")
curl(f"{API}/files/{sf_id}", "GET /files/{id}")

# --- Job Batch ---
print(f"\n--- Job Batch: {batch_id[:12]} ---")
curl(f"{API}/job-batches/{batch_id}", "GET /job-batches/{id}")

# --- Jobs ---
job_actions = ['generate-srt', 'correct-srt', 'extract-full-text', 'correct-full-text', 'summarize-fa', 'summarize-en']
for i, jid in enumerate(job_ids):
    print(f"\n--- Job {i+1}: {job_actions[i]} {jid[:12]} ---")
    curl(f"{API}/jobs/{jid}", f"GET /jobs/{jid[:12]}")

# --- Processed Outputs ---
po_types = ['subtitle (SRT)', 'full-text (raw)', 'audio-summary (FA)', 'audio-summary (EN)']
for i, pid in enumerate(po_ids):
    print(f"\n--- Processed Output: {po_types[i]} {pid[:12]} ---")
    curl(f"{API}/outputs/{pid}", f"GET /outputs/{pid[:12]}")

# --- Cleaned Outputs ---
co_types = ['corrected SRT', 'corrected full text']
for i, cid in enumerate(co_ids):
    print(f"\n--- Cleaned Output: {co_types[i]} {cid[:12]} ---")
    curl(f"{API}/cleaned-outputs/{cid}", f"GET /cleaned-outputs/{cid[:12]}")

# --- Prompts ---
prompt_names = ['Correct Full Text', 'Correct SRT', 'English Summary', 'Extract Full Text', 'Generate SRT', 'Persian Summary']
for i, pid in enumerate(prompt_ids):
    print(f"\n--- Prompt: {prompt_names[i]} {pid[:12]} ---")
    curl(f"{API}/prompts/{pid}", f"GET /prompts/{pid[:12]}")

# ============================================================
# STEP 4: Generate curl commands for the user
# ============================================================
print("\n" + "=" * 70)
print("CURL COMMANDS FOR YOUR OWN VERIFICATION")
print("=" * 70)
print(f"""
# Base URL: {API}
# Header: -H "X-API-Key: {KEY}"

# 1. Source File
curl -s -H "X-API-Key: {KEY}" "{API}/files/{sf_id}" | python -m json.tool

# 2. Job Batch
curl -s -H "X-API-Key: {KEY}" "{API}/job-batches/{batch_id}" | python -m json.tool

# 3. Jobs (6 total)
""")
for i, jid in enumerate(job_ids):
    print(f"# Job {i+1}: {job_actions[i]}")
    print(f'curl -s -H "X-API-Key: {KEY}" "{API}/jobs/{jid}" | python -m json.tool')
    print()

print("# 4. Processed Outputs (4 total)")
for i, pid in enumerate(po_ids):
    print(f"# {po_types[i]}")
    print(f'curl -s -H "X-API-Key: {KEY}" "{API}/outputs/{pid}" | python -m json.tool')
    print()

print("# 5. Cleaned Outputs (2 total)")
for i, cid in enumerate(co_ids):
    print(f"# {co_types[i]}")
    print(f'curl -s -H "X-API-Key: {KEY}" "{API}/cleaned-outputs/{cid}" | python -m json.tool')
    print()

print("# 6. Prompts (6 total)")
for i, pid in enumerate(prompt_ids):
    print(f"# {prompt_names[i]}")
    print(f'curl -s -H "X-API-Key: {KEY}" "{API}/prompts/{pid}" | python -m json.tool')
    print()

# ============================================================
# STEP 5: Also verify via raw DB SELECT
# ============================================================
print("\n" + "=" * 70)
print("RAW SQL SELECTS (for direct DB access)")
print("=" * 70)
print(f"""
-- Source File
SELECT * FROM source_files WHERE id = '{sf_id}';

-- Job Batch
SELECT * FROM job_batches WHERE id = '{batch_id}';

-- All Jobs (with lineage)
SELECT j.id, a.code as action, m.code as model, p.name as prompt,
       j.status, j.actual_cost_usd, j.actual_duration_sec, j.token_count,
       j.parent_job_id,
       CASE WHEN j.parent_job_id IS NULL THEN 'ROOT'
            ELSE 'child of ' || left(j.parent_job_id::text, 8) END as lineage
FROM automation_jobs j
JOIN automation_actions a ON j.action_id = a.id
LEFT JOIN models m ON j.model_id = m.id
LEFT JOIN prompts p ON j.prompt_id = p.id
WHERE j.batch_id = '{batch_id}'
ORDER BY j.created_at;

-- Processed Outputs
SELECT o.id, t.code as output_type, a.code as action, m.code as model,
       p.name as prompt, o.quality_score, o.token_count, o.char_count,
       left(j.id::text, 8) as job_id
FROM processed_outputs o
JOIN output_types t ON o.output_type_id = t.id
JOIN automation_actions a ON o.action_id = a.id
LEFT JOIN models m ON o.model_id = m.id
LEFT JOIN prompts p ON o.prompt_id = p.id
LEFT JOIN automation_jobs j ON o.job_id = j.id
WHERE o.source_file_id = '{sf_id}'
ORDER BY o.created_at;

-- Cleaned Outputs
SELECT c.id, c.cleaning_type, m.code as model, p.name as prompt,
       c.quality_score, left(c.processed_output_id::text, 8) as parent_output
FROM cleaned_outputs c
LEFT JOIN models m ON c.model_id = m.id
LEFT JOIN prompts p ON c.cleaning_prompt_id = p.id
WHERE c.source_file_id = '{sf_id}'
ORDER BY c.created_at;

-- Prompts
SELECT p.id, p.name, p.version, p.prompt_type,
       ot.code as target_output_type, aa.code as target_action
FROM prompts p
LEFT JOIN output_types ot ON p.target_output_type_id = ot.id
LEFT JOIN automation_actions aa ON p.target_action_id = aa.id
WHERE p.purpose = 'Audio pipeline'
ORDER BY p.name;
""")

# Clean up the test API key
run_sql(f"DELETE FROM api_keys WHERE id='{key_id}';")
print("[Cleanup] Test API key removed.")
ssh.close()
print("\nDone.")

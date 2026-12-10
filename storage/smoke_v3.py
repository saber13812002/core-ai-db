#!/usr/bin/env python3
# -*- coding: ascii -*-
# Read-mostly smoke test: creates a temp API key + a temp audio source file,
# hits the two previously-failing endpoints, then deletes the file + key.
import sys
sys.stdout.reconfigure(encoding="utf-8")
import json, time, uuid, hashlib, paramiko

SSH_KEY = "C:/Users/s.tabatabaei/.ssh/id_ed25519"
SERVER = "172.30.0.133"; USER = "saber"
DOCKER = "core-ai-db-staging-db-1"; DB_USER = "core_ai"; DB_NAME = "core_ai_db_staging"
API_BASE = "http://172.30.0.133:8160/api/v1"
PROJECT_ID = "01a22555-22dc-7332-a44a-d3ad9b67e7e2"
TEST_USER = "0e0e0e0e-0000-4000-8000-00000000000e"

ssh = paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(SERVER, username=USER, key_filename=SSH_KEY, timeout=45)
sftp = ssh.open_sftp()

def psql(query):
    cmd = 'docker exec %s psql -U %s -d %s -Atc "%s"' % (DOCKER, DB_USER, DB_NAME, query)
    _, o, e = ssh.exec_command(cmd, timeout=25)
    out = o.read().decode().strip(); err = e.read().decode().strip()
    return out if not err else ("ERR: " + err)

def curl(method, path, body=None, key=None):
    url = API_BASE + path
    parts = ["curl", "-s", "-w", '"E2E_STATUS:%{http_code}"']
    if key: parts += ["-H", '"X-API-Key: %s"' % key]
    parts += ["-X", method]
    if body is not None:
        tmp = "/tmp/smoke_%d.json" % int(time.time()*1000)
        f = sftp.open(tmp, "w"); f.write(json.dumps(body)); f.close()
        parts += ["-H", '"Content-Type: application/json"', "-d", "@"+tmp]
    parts += ['"%s"' % url]
    cmd = " ".join(parts)
    _, o, e = ssh.exec_command(cmd, timeout=40)
    out = o.read().decode().replace("\r","").strip()
    idx = out.rfind("E2E_STATUS:")
    b = out[:idx].strip(); s = out[idx+len("E2E_STATUS:"):].strip()
    try: st = int(s)
    except: st = 0
    return st, b

# temp api key
plain = "sk_smoke_" + uuid.uuid4().hex
kid = str(uuid.uuid4()); khash = hashlib.sha256(plain.encode()).hexdigest()
r = psql("INSERT INTO api_keys (id,name,key_hash,is_active,created_at,updated_at) "
         "VALUES ('%s','smoke-%s','%s',true,now(),now()) RETURNING id" % (kid, uuid.uuid4().hex[:8], khash))
print("api_key insert:", r)
# reference job uuid for event reference_id (use a temp batch? just use any uuid that is a job)
print("=== distinct automation_jobs.status ===", psql("SELECT DISTINCT status FROM automation_jobs ORDER BY 1"))

# TEST 1: POST /files (the US1 fix)
file_body = {
    "file_type": "mp3",
    "storage_path": "audio/smoke-us1.mp3",
    "original_filename": "smoke_us1_audio.mp3",
    "duration_seconds": 960,
    "language": "fa",
    "metadata": {"speaker":"Ustadh Mesbah","series":"Smoke","lesson_number":1,
                 "topic":"smoke test","date":"2012-03-05","language":"fa"},
    "project_id": PROJECT_ID, "source_type_id": 1,
    "processing_status":"pending","version_number":1,"is_latest":True,
    "created_by": TEST_USER,
}
st, b = curl("POST", "/files", file_body, plain)
print("TEST1 POST /files ->", st)
print("  body:", b[:500])
file_id = None
try:
    d = json.loads(b); file_id = d.get("data", d).get("id")
except: pass
print("  file_id:", file_id)

# TEST 2: integration-event reference_type=automation_job (needs a real job uuid)
job_uuid = psql("SELECT id FROM automation_jobs ORDER BY id DESC LIMIT 1")
print("ref job uuid:", job_uuid)
evt_body = {"service_id": 21, "reference_type":"automation_job",
            "reference_id": job_uuid, "event_type":"media_ready",
            "payload":{"media":"podcast.mp3","duration":1200}}
st, b = curl("POST", "/webhooks/integration-events", evt_body, plain)
print("TEST2 POST /webhooks/integration-events ->", st)
print("  body:", b[:500])
evt_id = None
try:
    d = json.loads(b); evt_id = d.get("data", d).get("id")
except: pass
print("  event_id:", evt_id)

# cleanup
if file_id:
    st2, _ = curl("DELETE", "/files/%s" % file_id, key=plain)
    print("cleanup DELETE /files/%s ->" % file_id, st2)
if evt_id:
    # try delete event
    st3, b3 = curl("DELETE", "/webhooks/integration-events/%s" % evt_id, key=plain)
    print("cleanup DELETE event ->", st3, b3[:120])
    if st3 not in (200,204):
        psql("DELETE FROM integration_events WHERE id=%s" % evt_id)
        print("  fallback SQL delete event")
psql("DELETE FROM api_keys WHERE id='%s'" % kid)
print("cleanup api key")
ssh.close()
print("SMOKE_DONE")

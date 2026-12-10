#!/usr/bin/env python3
# -*- coding: ascii -*-
import sys
sys.stdout.reconfigure(encoding="utf-8")
import json, time, uuid, hashlib, paramiko

SSH_KEY = "C:/Users/s.tabatabaei/.ssh/id_ed25519"
DOCKER_WEB = "core-ai-db-staging-web-1"
DOCKER_DB = "core-ai-db-staging-db-1"
DB_USER = "core_ai"; DB_NAME = "core_ai_db_staging"
API_BASE = "http://localhost:8160/api/v1"

ssh = paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect("172.30.0.133", username="saber", key_filename=SSH_KEY, timeout=45)
sftp = ssh.open_sftp()

def run(cmd, t=40):
    _, o, e = ssh.exec_command(cmd, timeout=t)
    return o.read().decode(errors="replace").strip(), e.read().decode(errors="replace").strip()

def psql(query):
    out, err = run('docker exec %s psql -U %s -d %s -Atc "%s"' % (DOCKER_DB, DB_USER, DB_NAME, query))
    return out if not err else ("ERR: " + err)

def curl(method, path, body=None, key=None):
    url = API_BASE + path
    parts = ["curl", "-s", "-w", '"E2E_STATUS:%{http_code}"']
    if key: parts += ["-H", '"X-API-Key: %s"' % key]
    parts += ["-X", method]
    if body is not None:
        tmp = "/tmp/pmt_%d.json" % int(time.time()*1000)
        f = sftp.open(tmp, "w"); f.write(json.dumps(body)); f.close()
        parts += ["-H", '"Content-Type: application/json"', "-d", "@"+tmp]
    parts += ['"%s"' % url]
    out, err = run(" ".join(parts))
    idx = out.rfind("E2E_STATUS:")
    b = out[:idx].strip(); s = out[idx+len("E2E_STATUS:"):].strip()
    try: st = int(s)
    except: st = 0
    return st, b

# temp api key
plain = "sk_pmt_" + uuid.uuid4().hex
kid = str(uuid.uuid4()); khash = hashlib.sha256(plain.encode()).hexdigest()
r = psql("INSERT INTO api_keys (id,name,key_hash,is_active,created_at,updated_at) VALUES ('%s','pmt-%s','%s',true,now(),now()) RETURNING id" % (kid, uuid.uuid4().hex[:8], khash))
print("api key:", r)

# pick a real prompts.id as family_id
fam = psql("SELECT id FROM prompts WHERE is_active=true ORDER BY created_at LIMIT 1")
print("family_id candidate:", fam)

content = "Smoke prompt content for 500 repro."
chash = hashlib.sha256(content.encode()).hexdigest()
payload = {
    "family_id": fam, "name": "PMT Smoke Prompt", "version": "1",
    "content": content, "content_hash": chash, "prompt_type": "extraction",
    "is_active": True, "tags": ["smoke"], "purpose": "smoke",
    "target_action_id": 1,
}
# mark log tail start
run("docker exec %s sh -c 'touch storage/logs/laravel.log 2>/dev/null; wc -l storage/logs/laravel.log' %s" % ("", DOCKER_WEB))
before = run("docker exec %s tail -n 200 storage/logs/laravel.log" % DOCKER_WEB)[0]
# capture line count
bcount = run("docker exec %s wc -l storage/logs/laravel.log" % DOCKER_WEB)[0]
print("log before:", bcount)

st, b = curl("POST", "/prompts", payload, plain)
print("POST /prompts ->", st)
print("body:", b[:600])

time.sleep(1)
# capture new log lines
after = run("docker exec %s tail -n 120 storage/logs/laravel.log" % DOCKER_WEB)[0]
print("=== LARAVEL LOG (last 120 lines) ===")
print(after[-4000:])

# cleanup: if a prompt was created, delete it; also delete api key
pid = None
try:
    d = json.loads(b); pid = d.get("data", d).get("id")
except: pass
if pid:
    st2,_ = curl("DELETE", "/prompts/%s" % pid, key=plain); print("cleanup prompt ->", st2)
psql("DELETE FROM api_keys WHERE id='%s'" % kid)
print("cleanup api key")
ssh.close()
print("DONE")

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
        tmp = "/tmp/pmt2_%d.json" % int(time.time()*1000)
        f = sftp.open(tmp, "w"); f.write(json.dumps(body)); f.close()
        parts += ["-H", '"Content-Type: application/json"', "-d", "@"+tmp]
    parts += ['"%s"' % url]
    out, err = run(" ".join(parts))
    idx = out.rfind("E2E_STATUS:")
    b = out[:idx].strip(); s = out[idx+len("E2E_STATUS:"):].strip()
    try: st = int(s)
    except: st = 0
    return st, b

plain = "sk_pmt2_" + uuid.uuid4().hex
kid = str(uuid.uuid4()); khash = hashlib.sha256(plain.encode()).hexdigest()
psql("INSERT INTO api_keys (id,name,key_hash,is_active,created_at,updated_at) VALUES ('%s','pmt2-%s','%s',true,now(),now())" % (kid, uuid.uuid4().hex[:8], khash))

fam = psql("SELECT id FROM prompts WHERE is_active=true ORDER BY created_at LIMIT 1")
content = "Smoke2 prompt content for 500 repro."
chash = hashlib.sha256(content.encode()).hexdigest()
payload = {
    "family_id": fam, "name": "PMT2 Smoke Prompt", "version": "1",
    "content": content, "content_hash": chash, "prompt_type": "extraction",
    "is_active": True, "tags": ["smoke2"], "purpose": "smoke", "target_action_id": 1,
}
bcount = run("docker exec %s wc -l storage/logs/laravel.log" % DOCKER_WEB)[0]
n_before = int(bcount.split()[0]) if bcount.split() else 0
print("log lines before:", n_before)

st, b = curl("POST", "/prompts", payload, plain)
print("POST /prompts ->", st)
print("body:", b[:400])
time.sleep(1)

n_after = int(run("docker exec %s wc -l storage/logs/laravel.log" % DOCKER_WEB)[0].split()[0])
delta = n_after - n_before
print("new log lines: %d (before=%d after=%d)" % (delta, n_before, n_after))
# print the new lines
newlines = run("docker exec %s tail -n %d storage/logs/laravel.log" % (DOCKER_WEB, max(delta,1)))[0]
print("=== NEW LARAVEL LOG LINES ===")
# Print only exception/message/ERROR lines and first few stack lines
for line in newlines.splitlines():
    low = line.lower()
    if any(k in low for k in ("error","exception","fail","exception","sqlstate","constraint","prompt","invalid","not found","foreign","column","undefined","null")):
        print(line[:300])

pid = None
try:
    d = json.loads(b); pid = d.get("data", d).get("id")
except: pass
if pid:
    curl("DELETE", "/prompts/%s" % pid, key=plain)
psql("DELETE FROM api_keys WHERE id='%s'" % kid)
ssh.close()
print("DONE")

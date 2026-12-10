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

print("=== storage/logs dir ===")
print(run("docker exec %s ls -la storage/logs" % DOCKER_WEB)[0])
print("=== .env LOG_* ===")
print(run("docker exec %s sh -c 'grep -i \"LOG_\" .env 2>/dev/null' %s" % ("", DOCKER_WEB))[0])
print("=== .env (APP_ENV) ===")
print(run("docker exec %s sh -c 'grep -i \"APP_ENV\\|APP_DEBUG\" .env 2>/dev/null' %s" % ("", DOCKER_WEB))[0])
print("=== recent laravel.log tail (last 40) ===")
print(run("docker exec %s tail -n 40 storage/logs/laravel.log" % DOCKER_WEB)[0][-3000:])

# trigger a 500 then inspect container stdout
plain = "sk_pmt3_" + uuid.uuid4().hex
kid = str(uuid.uuid4()); khash = hashlib.sha256(plain.encode()).hexdigest()
psql("INSERT INTO api_keys (id,name,key_hash,is_active,created_at,updated_at) VALUES ('%s','pmt3-%s','%s',true,now(),now())" % (kid, uuid.uuid4().hex[:8], khash))
fam = psql("SELECT id FROM prompts WHERE is_active=true ORDER BY created_at LIMIT 1")
content = "Smoke3 prompt content."
payload = {"family_id": fam, "name": "PMT3 Smoke", "version": "1", "content": content,
           "content_hash": hashlib.sha256(content.encode()).hexdigest(), "prompt_type": "extraction",
           "is_active": True, "tags": ["smoke3"], "target_action_id": 1}
# capture container logs before
before = run("docker logs --tail 5 %s 2>&1" % DOCKER_WEB)[0]
def curl(method, path, body=None, key=None):
    url = API_BASE + path
    parts = ["curl", "-s", "-w", '"E2E_STATUS:%{http_code}"']
    if key: parts += ["-H", '"X-API-Key: %s"' % key]
    parts += ["-X", method]
    if body is not None:
        tmp = "/tmp/pmt3_%d.json" % int(time.time()*1000)
        f = sftp.open(tmp, "w"); f.write(json.dumps(body)); f.close()
        parts += ["-H", '"Content-Type: application/json"', "-d", "@"+tmp]
    parts += ['"%s"' % url]
    out, err = run(" ".join(parts))
    idx = out.rfind("E2E_STATUS:")
    b = out[:idx].strip(); s = out[idx+len("E2E_STATUS:"):].strip()
    try: st = int(s)
    except: st = 0
    return st, b

st, b = curl("POST", "/prompts", payload, plain)
print("POST ->", st, b[:200])
time.sleep(1)
print("=== container logs after (tail 60) ===")
print(run("docker logs --tail 60 %s 2>&1" % DOCKER_WEB)[0][-4000:])

psql("DELETE FROM api_keys WHERE id='%s'" % kid)
ssh.close()
print("DONE")

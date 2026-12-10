#!/usr/bin/env python3
# -*- coding: ascii -*-
# Reproduce v2 same-family 500 via real HTTP POST from inside the web
# container, then read the newest Laravel log lines to capture the exception.
import sys
sys.stdout.reconfigure(encoding="utf-8")
import uuid, hashlib, paramiko, json, time

SSH_KEY = "C:/Users/s.tabatabaei/.ssh/id_ed25519"
DOCKER_WEB = "core-ai-db-staging-web-1"
DOCKER_DB = "core-ai-db-staging-db-1"
DB_USER = "core_ai"; DB_NAME = "core_ai_db_staging"
API = "http://localhost:8160/api/v1"

ssh = paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect("172.30.0.133", username="saber", key_filename=SSH_KEY, timeout=45)
sftp = ssh.open_sftp()

def run(cmd, t=120):
    _, o, e = ssh.exec_command(cmd, timeout=t)
    return o.read().decode(errors="replace").strip(), e.read().decode(errors="replace").strip()

def psql(q):
    out, err = run('docker exec %s psql -U %s -d %s -Atc "%s"' % (DOCKER_DB, DB_USER, DB_NAME, q))
    return out if not err else ("ERR: " + err)

plain = "sk_diagh_" + uuid.uuid4().hex
kid = str(uuid.uuid4()); khash = hashlib.sha256(plain.encode()).hexdigest()
psql("INSERT INTO api_keys (id,name,key_hash,is_active,created_at,updated_at) VALUES ('%s','diagh','%s',true,now(),now())" % (kid, khash))

fam = str(uuid.uuid4())
def pp(name, ver, content, ptype, famid, parent=None):
    p = {"family_id": famid, "name": name, "version": ver, "content": content,
         "content_hash": hashlib.sha256(content.encode()).hexdigest(),
         "prompt_type": ptype, "is_active": True, "tags": ["audit", "metadata"],
         "target_action_id": 1, "purpose": "audit demo"}
    if parent:
        p["parent_prompt_id"] = parent
    return p

def curl(body):
    tmp = "/tmp/dh_%d.json" % int(time.time() * 1000)
    f = sftp.open(tmp, "w"); f.write(json.dumps(body)); f.close()
    # single-quoted sh -c; use %% for literal curl format specifier
    cmd = ('docker exec %s sh -c '
           '"curl -s -o /tmp/dh_out.json -w \\"HTTP=%%{http_code}\\" '
           '-H \\"X-API-Key: %s\\" -H \\"Content-Type: application/json\\" '
           '-X POST -d @%s %s/prompts; echo; cat /tmp/dh_out.json"'
           % (DOCKER_WEB, plain, tmp, API))
    out, err = run(cmd, 60)
    st = 0
    if "HTTP=" in out:
        seg = out.split("HTTP=")[-1].strip()
        code = seg.split()[0] if seg.split() else ""
        st = int(code) if code.isdigit() else 0
    return st, out

out0, _ = run('docker exec %s sh -c "wc -l < /var/www/html/storage/logs/laravel.log 2>/dev/null || echo 0"' % DOCKER_WEB, 30)
logstart = (out0 or "0").strip()
print("logstart lines:", logstart)

st1, b1s = curl(pp("DH v1", "1", "ca", "extraction", fam))
print("v1 ->", st1)
print("v1 raw:", b1s[:250])
v1id = None
try:
    js = b1s.split("{", 1)
    js = "{" + js[1] if len(js) > 1 else b1s
    v1id = json.loads(js).get("data", {}).get("id")
except Exception as e:
    print("parse err:", e)
print("v1id:", v1id)

st2, b2s = curl(pp("DH v2", "2", "cb", "extraction", fam, parent=v1id))
print("v2 ->", st2)
print("v2 raw:", b2s[:700])

# read new log lines after logstart
out, err = run('docker exec %s sh -c "tail -n +%d /var/www/html/storage/logs/laravel.log 2>/dev/null | tail -n 80"' % (DOCKER_WEB, int(logstart) + 1), 60)
print("=== NEW LOG LINES ===")
print(out[:3500] if out else "(no new log lines)")

# cleanup
if v1id:
    run('docker exec %s sh -c "curl -s -X DELETE -H \\"X-API-Key: %s\\" %s/prompts/%s"' % (DOCKER_WEB, plain, API, v1id), 30)
psql("DELETE FROM prompts WHERE family_id='%s'" % fam)
psql("DELETE FROM api_keys WHERE id='%s'" % kid)
ssh.close()
print("DONE fam=%s" % fam)

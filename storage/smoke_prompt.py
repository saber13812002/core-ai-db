#!/usr/bin/env python3
# -*- coding: ascii -*-
# Smoke: verify POST /prompts with a fresh unique family_id works (no
# UNIQUE(family_id,version) collision). Creates 3 prompts then deletes them.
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

def run(cmd, t=50):
    _, o, e = ssh.exec_command(cmd, timeout=t)
    return o.read().decode(errors="replace").strip(), e.read().decode(errors="replace").strip()

def psql(q):
    out, err = run('docker exec %s psql -U %s -d %s -Atc "%s"' % (DOCKER_DB, DB_USER, DB_NAME, q))
    return out if not err else ("ERR: " + err)

def curl(method, path, body=None, key=None):
    url = API_BASE + path
    parts = ["curl", "-s", "-w", '"E2E_STATUS:%{http_code}"']
    if key: parts += ["-H", '"X-API-Key: %s"' % key]
    parts += ["-X", method]
    if body is not None:
        tmp = "/tmp/sp_%d.json" % int(time.time()*1000)
        f = sftp.open(tmp, "w"); f.write(json.dumps(body)); f.close()
        parts += ["-H", '"Content-Type: application/json"', "-d", "@"+tmp]
    parts += ['"%s"' % url]
    out, err = run(" ".join(parts))
    idx = out.rfind("E2E_STATUS:")
    b = out[:idx].strip(); s = out[idx+len("E2E_STATUS:"):].strip()
    try: st = int(s)
    except: st = 0
    return st, b

plain = "sk_spm_" + uuid.uuid4().hex
kid = str(uuid.uuid4()); khash = hashlib.sha256(plain.encode()).hexdigest()
psql("INSERT INTO api_keys (id,name,key_hash,is_active,created_at,updated_at) VALUES ('%s','spm-%s','%s',true,now(),now())" % (kid, uuid.uuid4().hex[:8], khash))

def prompt_payload(name, ver, content, ptype, fam, parent=None):
    p = {"family_id": fam, "name": name, "version": ver, "content": content,
         "content_hash": hashlib.sha256(content.encode()).hexdigest(),
         "prompt_type": ptype, "is_active": True, "tags": ["sp"], "target_action_id": 1}
    if parent: p["parent_prompt_id"] = parent
    return p

created = []
fam1 = str(uuid.uuid4())
st, b = curl("POST", "/prompts", prompt_payload("SP v1","1","c1","extraction",fam1), plain)
print("anchor+us1v1 fam=%s -> %s" % (fam1, st), b[:120]); 
if st==201:
    d=json.loads(b); pid=d.get("data",d).get("id"); created.append(pid)
fam_us1 = str(uuid.uuid4())
st, b = curl("POST", "/prompts", prompt_payload("SP audit v1","1","ca","extraction",fam_us1), plain)
print("us1 audit v1 fam=%s -> %s" % (fam_us1, st), b[:120])
if st==201:
    d=json.loads(b); pid=d.get("data",d).get("id"); created.append(pid)
    st, b = curl("POST", "/prompts", prompt_payload("SP audit v2","2","cb","extraction",fam_us1,parent=pid), plain)
    print("us1 audit v2 (same fam) -> %s" % st, b[:120])
    if st==201:
        d=json.loads(b); pid=d.get("data",d).get("id"); created.append(pid)
fam3 = str(uuid.uuid4())
st, b = curl("POST", "/prompts", prompt_payload("SP clean","1","cc","cleaning",fam3), plain)
print("us3 cleaning fam=%s -> %s" % (fam3, st), b[:120])
if st==201:
    d=json.loads(b); pid=d.get("data",d).get("id"); created.append(pid)

# cleanup prompts + api key
for p in created:
    st2,_ = curl("DELETE", "/prompts/%s" % p, key=plain)
    print("  del prompt %s -> %s" % (p, st2))
psql("DELETE FROM api_keys WHERE id='%s'" % kid)
ssh.close()
print("SMOKE_DONE created=%d" % len(created))

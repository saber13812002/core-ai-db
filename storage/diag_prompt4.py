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

print("=== .env tail (env file inside container) ===")
print(run("docker exec %s sh -c 'tail -n 25 .env' %s" % ("", DOCKER_WEB))[0])
print("=== laravel version / framework ===")
print(run("docker exec %s sh -c 'cat composer.json | grep -i laravel' %s" % ("", DOCKER_WEB))[0][:400])

# Trigger with APP_DEBUG=1 via php-fpm? We can't easily. Instead use artisan tinker-like: run the service create() via a quick tinker to see the exception.
# Use: docker exec web php artisan tinker --execute='...'
content = "Debug tinker prompt content."
chash = hashlib.sha256(content.encode()).hexdigest()
# pick a real family_id
fam = psql("SELECT id FROM prompts WHERE is_active=true ORDER BY created_at LIMIT 1")
# Build a tinker script that calls the repo directly to surface the DB error
tinker_code = (
  "try { "
  "$m = App\\Models\\MasterPrompt::create(["
  "'family_id' => '%s', 'name' => 'TK', 'version' => '1', "
  "'content' => 'x', 'content_hash' => '%s', 'prompt_type' => 'extraction', "
  "'is_active' => true, 'tags' => ['t'], 'created_by' => null]); "
  "echo 'CREATED id=' . $m->id; "
  "App\\Models\\MasterPrompt::find($m->id)->delete(); echo ' deleted'; "
  "} catch (Throwable $e) { echo 'EXC: ' . get_class($e) . ': ' . $e->getMessage(); }"
) % (fam, chash)
# Write the tinker to a file and run with artisan tinker --execute via a heredoc is tricky; use -r? Use php -r with the app bootstrap.
# Simpler: use `php artisan tinker --execute` with single-quoted code.
code_q = " " + tinker_code
cmd = "docker exec %s php artisan tinker --execute '%s'" % (DOCKER_WEB, code_q.replace("'", "\\'"))
out, err = run(cmd, 60)
print("=== TINKER direct create ===")
print(out[:1500])
print("ERR:", err[:500])

ssh.close()
print("DONE")

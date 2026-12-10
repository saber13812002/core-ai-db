#!/usr/bin/env python3
# -*- coding: ascii -*-
import sys
sys.stdout.reconfigure(encoding="utf-8")
import time, uuid, hashlib, paramiko

SSH_KEY = "C:/Users/s.tabatabaei/.ssh/id_ed25519"
DOCKER_WEB = "core-ai-db-staging-web-1"
DOCKER_DB = "core-ai-db-staging-db-1"
DB_USER = "core_ai"; DB_NAME = "core_ai_db_staging"

ssh = paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect("172.30.0.133", username="saber", key_filename=SSH_KEY, timeout=45)
sftp = ssh.open_sftp()

def run(cmd, t=60):
    _, o, e = ssh.exec_command(cmd, timeout=t)
    return o.read().decode(errors="replace").strip(), e.read().decode(errors="replace").strip()

def psql(query):
    out, err = run('docker exec %s psql -U %s -d %s -Atc "%s"' % (DOCKER_DB, DB_USER, DB_NAME, query))
    return out if not err else ("ERR: " + err)

fam = psql("SELECT id FROM prompts WHERE is_active=true ORDER BY created_at LIMIT 1")
chash = hashlib.sha256(b"x").hexdigest()

php = """<?php
require '/var/www/html/vendor/autoload.php';
$app = require '/var/www/html/bootstrap/app.php';
$kernel = $app->make(Illuminate\\Contracts\\Console\\Kernel::class);
$kernel->bootstrap();
try {
    $m = App\\Models\\MasterPrompt::create([
        'family_id' => '%s', 'name' => 'TK', 'version' => '1',
        'content' => 'x', 'content_hash' => '%s', 'prompt_type' => 'extraction',
        'is_active' => true, 'tags' => ['t'],
    ]);
    echo "CREATED id=" . $m->id . "\\n";
    App\\Models\\MasterPrompt::find($m->id)->delete();
    echo "deleted\\n";
} catch (Throwable $e) {
    echo "EXC: " . get_class($e) . ": " . $e->getMessage() . "\\n";
    echo "FILE: " . $e->getFile() . ":" . $e->getLine() . "\\n";
    echo "TRACE:\\n" . $e->getTraceAsString() . "\\n";
}
""" % (fam, chash)

# SFTP-write the php to host /tmp, docker cp into web container, then run.
f = sftp.open("/tmp/prompt_probe.php", "w"); f.write(php); f.close()
run("docker cp /tmp/prompt_probe.php %s:/tmp/prompt_probe.php" % DOCKER_WEB)
out, err = run("docker exec %s php /tmp/prompt_probe.php" % DOCKER_WEB, 90)
print("=== OUTPUT ===")
print(out[:3000])
print("=== ERR ===")
print(err[:1000])
ssh.close()
print("DONE")

#!/usr/bin/env python3
# -*- coding: ascii -*-
# Reproduce the v2 (same-family, version 2, parent set) 500 with a live PHP probe.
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

def run(cmd, t=90):
    _, o, e = ssh.exec_command(cmd, timeout=t)
    return o.read().decode(errors="replace").strip(), e.read().decode(errors="replace").strip()

def psql(q):
    out, err = run('docker exec %s psql -U %s -d %s -Atc "%s"' % (DOCKER_DB, DB_USER, DB_NAME, q))
    return out if not err else ("ERR: " + err)

fam = str(uuid.uuid4())
chash1 = hashlib.sha256(b"ca").hexdigest()
chash2 = hashlib.sha256(b"cb").hexdigest()

php = """<?php
require '/var/www/html/vendor/autoload.php';
$app = require '/var/www/html/bootstrap/app.php';
$app->make(Illuminate\\Contracts\\Console\\Kernel::class)->bootstrap();
$fam = '%s';
try {
    $p1 = App\\Models\\MasterPrompt::create([
        'family_id'=>$fam, 'name'=>'PV1','version'=>'1','content'=>'ca',
        'content_hash'=>'%s','prompt_type'=>'extraction','is_active'=>true,'tags'=>['x'],
    ]);
    echo "p1 id=" . $p1->id . " fam=" . $p1->family_id . " ver=" . $p1->version . "\\n";
    $p2 = App\\Models\\MasterPrompt::create([
        'family_id'=>$fam, 'name'=>'PV2','version'=>'2','content'=>'cb',
        'content_hash'=>'%s','prompt_type'=>'extraction','is_active'=>true,'tags'=>['x'],
        'parent_prompt_id'=>$p1->id,
    ]);
    echo "p2 id=" . $p2->id . " ver=" . $p2->version . " parent=" . $p2->parent_prompt_id . "\\n";
    App\\Models\\MasterPrompt::find($p2->id)->delete();
    App\\Models\\MasterPrompt::find($p1->id)->delete();
    echo "cleaned\\n";
} catch (Throwable $e) {
    echo "EXC: " . get_class($e) . ": " . $e->getMessage() . "\\n";
    echo "FILE: " . $e->getFile() . ":" . $e->getLine() . "\\n";
}
""" % (fam, chash1, chash2)

f = sftp.open("/tmp/v2probe.php", "w"); f.write(php); f.close()
run("docker cp /tmp/v2probe.php %s:/tmp/v2probe.php" % DOCKER_WEB)
out, err = run("docker exec %s php /tmp/v2probe.php" % DOCKER_WEB, 120)
print("=== OUTPUT ==="); print(out[:2000])
print("=== ERR ==="); print(err[:500])
ssh.close()
print("DONE")

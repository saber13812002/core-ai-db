#!/usr/bin/env python3
# -*- coding: ascii -*-
# Reproduce v2 same-family prompt 500 via direct Eloquent with the EXACT
# payload fields the smoke test uses (tags, target_action_id, purpose,
# parent_prompt_id). Cleans up with forceDelete (bypasses soft delete).
import sys
sys.stdout.reconfigure(encoding="utf-8")
import uuid, hashlib, paramiko

SSH_KEY = "C:/Users/s.tabatabaei/.ssh/id_ed25519"
DOCKER_WEB = "core-ai-db-staging-web-1"

ssh = paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect("172.30.0.133", username="saber", key_filename=SSH_KEY, timeout=45)
sftp = ssh.open_sftp()

def run(cmd, t=120):
    _, o, e = ssh.exec_command(cmd, timeout=t)
    return o.read().decode(errors="replace").strip(), e.read().decode(errors="replace").strip()

fam = str(uuid.uuid4())
ch1 = hashlib.sha256(b"ca").hexdigest()
ch2 = hashlib.sha256(b"cb").hexdigest()

php = '''<?php
require '/var/www/html/vendor/autoload.php';
$app = require '/var/www/html/bootstrap/app.php';
$app->make(Illuminate\\Contracts\\Console\\Kernel::class)->bootstrap();
$fam = '%s';
$p1 = App\\Models\\MasterPrompt::create([
  'family_id'=>$fam,'name'=>'PV1','version'=>'1','content'=>'ca',
  'content_hash'=>'%s','prompt_type'=>'extraction','is_active'=>true,
  'tags'=>['audit','metadata'],'target_action_id'=>1,'purpose'=>'x',
]);
echo "p1=" . $p1->id . "\\n";
try {
  $p2 = App\\Models\\MasterPrompt::create([
    'family_id'=>$fam,'name'=>'PV2','version'=>'2','content'=>'cb',
    'content_hash'=>'%s','prompt_type'=>'extraction','is_active'=>true,
    'tags'=>['audit','metadata','learned'],'target_action_id'=>1,'purpose'=>'y',
    'parent_prompt_id'=>$p1->id,
  ]);
  echo "p2=" . $p2->id . " parent=" . $p2->parent_prompt_id . "\\n";
} catch (Throwable $e) {
  echo "EXC: " . get_class($e) . ": " . $e->getMessage() . "\\n";
  echo "FILE: " . $e->getFile() . ":" . $e->getLine() . "\\n";
}
App\\Models\\MasterPrompt::withTrashed()->where('family_id', $fam)->forceDelete();
echo "cleaned\\n";
''' % (fam, ch1, ch2)

f = sftp.open("/tmp/p2p.php", "w"); f.write(php); f.close()
run("docker cp /tmp/p2p.php %s:/tmp/p2p.php" % DOCKER_WEB)
out, err = run("docker exec %s php /tmp/p2p.php" % DOCKER_WEB, 120)
print("=== OUT ==="); print(out[:2000])
print("=== ERR ==="); print(err[:500])
ssh.close()
print("DONE")

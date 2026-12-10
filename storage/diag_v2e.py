#!/usr/bin/env python3
# -*- coding: ascii -*-
# PHP probe v5: use app.call (Route dispatch via container) which RE-THROWS
# exceptions instead of returning 500. This lets us see the real error.
import sys
sys.stdout.reconfigure(encoding="utf-8")
import uuid, hashlib, paramiko, json, time

SSH_KEY = "C:/Users/s.tabatabaei/.ssh/id_ed25519"
DOCKER_WEB = "core-ai-db-staging-web-1"
DOCKER_DB = "core-ai-db-staging-db-1"
DB_USER = "core_ai"; DB_NAME = "core_ai_db_staging"

ssh = paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect("172.30.0.133", username="saber", key_filename=SSH_KEY, timeout=45)
sftp = ssh.open_sftp()

def run(cmd, t=200):
    _, o, e = ssh.exec_command(cmd, timeout=t)
    return o.read().decode(errors="replace").strip(), e.read().decode(errors="replace").strip()

def psql(q):
    out, err = run('docker exec %s psql -U %s -d %s -Atc "%s"' % (DOCKER_DB, DB_USER, DB_NAME, q))
    return out if not err else ("ERR: " + err)

plain = "sk_phpr5_" + uuid.uuid4().hex
khash = hashlib.sha256(plain.encode()).hexdigest()
kid = str(uuid.uuid4())
psql("INSERT INTO api_keys (id,name,key_hash,is_active,created_at,updated_at) VALUES ('%s','phpdiag5','%s',true,now(),now())" % (kid, khash))

fam2 = str(uuid.uuid4())
ch1 = hashlib.sha256(b"ca").hexdigest()
ch2 = hashlib.sha256(b"cb").hexdigest()

php = r'''<?php
require '/var/www/html/vendor/autoload.php';
$app = require '/var/www/html/bootstrap/app.php';
$app->make(Illuminate\Contracts\Console\Kernel::class)->bootstrap();

$plain = '%s';
$fam2 = '%s';
$ch1 = '%s';
$ch2 = '%s';

// Direct: create v1, then v2 same family, and catch the real exception
echo "== Direct Eloquent v1 ==\n";
$p1 = App\Models\MasterPrompt::create([
  'family_id'=>$fam2, 'name'=>'PV1', 'version'=>'1', 'content'=>'ca',
  'content_hash'=>$ch1, 'prompt_type'=>'extraction', 'is_active'=>true,
  'tags'=>['audit','metadata'], 'target_action_id'=>1, 'purpose'=>'x',
]);
echo "p1=" . $p1->id . "\n";

echo "== Direct Eloquent v2 (same family, parent=p1) ==\n";
try {
  $p2 = App\Models\MasterPrompt::create([
    'family_id'=>$fam2, 'name'=>'PV2', 'version'=>'2', 'content'=>'cb',
    'content_hash'=>$ch2, 'prompt_type'=>'extraction', 'is_active'=>true,
    'tags'=>['audit','metadata','learned'], 'target_action_id'=>1,
    'purpose'=>'y', 'parent_prompt_id'=>$p1->id,
  ]);
  echo "p2=" . $p2->id . " parent=" . $p2->parent_prompt_id . "\n";
} catch (Throwable $e) {
  echo "EXC: " . get_class($e) . ": " . $e->getMessage() . "\n";
  echo "FILE: " . $e->getFile() . ":" . $e->getLine() . "\n";
  echo "TRACE: " . substr($e->getTraceAsString(), 0, 3000) . "\n";
}

echo "== Now via HTTP kernel with APP_DEBUG forced ==\n";
config(['app.debug' => true]);
config(['logging.default' => 'stderr']);

// Reuse p1 as the v1; create v2 via HTTP to see if HTTP path differs
$kernel = $app->make(Illuminate\Contracts\Http\Kernel::class);
$v2j = [
  "family_id" => $fam2, "name" => "PV2b", "version" => "3", "content" => "cc",
  "content_hash" => '%s', "prompt_type" => "extraction", "is_active" => true,
  "tags" => ["audit"], "target_action_id" => 1, "purpose" => "y",
  "parent_prompt_id" => $p1->id,
];
$req = Illuminate\Http\Request::create('/api/v1/prompts', 'POST', [], [], [],
  ['HTTP_X_API_KEY' => $plain, 'CONTENT_TYPE' => 'application/json'],
  json_encode($v2j));
try {
  $res = $kernel->handle($req);
  echo "HTTP v2b status=" . $res->getStatusCode() . "\n";
  echo "HTTP v2b body=" . substr($res->getContent(), 0, 800) . "\n";
} catch (Throwable $e) {
  echo "HTTP EXC: " . get_class($e) . ": " . $e->getMessage() . "\n";
  echo "FILE: " . $e->getFile() . ":" . $e->getLine() . "\n";
}

App\Models\MasterPrompt::withTrashed()->where('family_id', $fam2)->forceDelete();
echo "cleaned\n";
''' % (plain, fam2, ch1, ch2, hashlib.sha256(b"cc").hexdigest())

f = sftp.open("/tmp/p5p.php", "w"); f.write(php); f.close()
run("docker cp /tmp/p5p.php %s:/tmp/p5p.php" % DOCKER_WEB)
out, err = run("docker exec %s php /tmp/p5p.php 2>&1" % DOCKER_WEB, 200)
print("=== OUT ==="); print(out[:5000])
print("=== ERR ==="); print(err[:800])
psql("DELETE FROM api_keys WHERE id='%s'" % kid)
ssh.close()
print("DONE")

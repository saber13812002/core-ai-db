#!/usr/bin/env python3
# -*- coding: ascii -*-
# PHP probe: dispatch the v2 same-family POST /prompts through the real
# HTTP kernel with middleware. Captures any exception with trace.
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

def run(cmd, t=180):
    _, o, e = ssh.exec_command(cmd, timeout=t)
    return o.read().decode(errors="replace").strip(), e.read().decode(errors="replace").strip()

def psql(q):
    out, err = run('docker exec %s psql -U %s -d %s -Atc "%s"' % (DOCKER_DB, DB_USER, DB_NAME, q))
    return out if not err else ("ERR: " + err)

plain = "sk_phpr_" + uuid.uuid4().hex
khash = hashlib.sha256(plain.encode()).hexdigest()
kid = str(uuid.uuid4())
# create temp key via SQL (we know the schema)
psql("INSERT INTO api_keys (id,name,key_hash,is_active,created_at,updated_at) VALUES ('%s','phpdiag','%s',true,now(),now())" % (kid, khash))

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

$v1 = json_encode([
  "family_id" => $fam2, "name" => "PV1", "version" => "1", "content" => "ca",
  "content_hash" => $ch1, "prompt_type" => "extraction", "is_active" => true,
  "tags" => ["audit","metadata"], "target_action_id" => 1, "purpose" => "x",
]);

// POST v1 via HTTP
$req1 = Illuminate\Http\Request::create('/api/v1/prompts', 'POST', [], [], [],
  ['HTTP_X_API_KEY' => $plain, 'CONTENT_TYPE' => 'application/json'], $v1);
$kernel = $app->make(Illuminate\Contracts\Http\Kernel::class);
try {
  $res1 = $kernel->handle($req1);
  echo "v1 status=" . $res1->getStatusCode() . "\n";
  $body1 = $res1->getContent();
  echo "v1 body=" . substr($body1, 0, 300) . "\n";
  $c = json_decode($body1, true);
  $v1id = (is_array($c) && isset($c['data']['id'])) ? $c['data']['id'] : null;
} catch (Throwable $e) {
  echo "V1 EXC: " . get_class($e) . ": " . $e->getMessage() . "\n";
  echo substr($e->getTraceAsString(), 0, 1500) . "\n";
  $v1id = null;
}

if (!$v1id) { echo "NO V1 ID - stopping\n"; exit(0); }

$v2j = [
  "family_id" => $fam2, "name" => "PV2", "version" => "2", "content" => "cb",
  "content_hash" => $ch2, "prompt_type" => "extraction", "is_active" => true,
  "tags" => ["audit","metadata","learned"], "target_action_id" => 1,
  "purpose" => "y", "parent_prompt_id" => $v1id,
];
echo "== POST v2 (same fam, parent=" . $v1id . ") ==\n";
$req2 = Illuminate\Http\Request::create('/api/v1/prompts', 'POST', [], [], [],
  ['HTTP_X_API_KEY' => $plain, 'CONTENT_TYPE' => 'application/json'],
  json_encode($v2j));
try {
  $res2 = $kernel->handle($req2);
  echo "v2 status=" . $res2->getStatusCode() . "\n";
  echo "v2 body=" . substr($res2->getContent(), 0, 600) . "\n";
} catch (Throwable $e) {
  echo "V2 EXC: " . get_class($e) . ": " . $e->getMessage() . "\n";
  echo "FILE: " . $e->getFile() . ":" . $e->getLine() . "\n";
  echo substr($e->getTraceAsString(), 0, 3000) . "\n";
}

// cleanup
App\Models\MasterPrompt::withTrashed()->where('family_id', $fam2)->forceDelete();
echo "cleaned prompts\n";
''' % (plain, fam2, ch1, ch2)

f = sftp.open("/tmp/p4p.php", "w"); f.write(php); f.close()
run("docker cp /tmp/p4p.php %s:/tmp/p4p.php" % DOCKER_WEB)
out, err = run("docker exec %s php /tmp/p4p.php" % DOCKER_WEB, 200)
print("=== OUT ==="); print(out[:5000])
print("=== ERR ==="); print(err[:800])

# cleanup temp key
psql("DELETE FROM api_keys WHERE id='%s'" % kid)
ssh.close()
print("DONE")

#!/usr/bin/env python3
# -*- coding: ascii -*-
# Verify the resource fix: v2 same-family prompt via HTTP should now be 201.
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

def run(cmd, t=150):
    _, o, e = ssh.exec_command(cmd, timeout=t)
    return o.read().decode(errors="replace").strip(), e.read().decode(errors="replace").strip()

def psql(q):
    out, err = run('docker exec %s psql -U %s -d %s -Atc "%s"' % (DOCKER_DB, DB_USER, DB_NAME, q))
    return out if not err else ("ERR: " + err)

plain = "sk_verify_" + uuid.uuid4().hex
khash = hashlib.sha256(plain.encode()).hexdigest()
kid = str(uuid.uuid4())
psql("INSERT INTO api_keys (id,name,key_hash,is_active,created_at,updated_at) VALUES ('%s','verify','%s',true,now(),now())" % (kid, khash))

fam2 = str(uuid.uuid4())

php = r'''<?php
require '/var/www/html/vendor/autoload.php';
$app = require '/var/www/html/bootstrap/app.php';
$app->make(Illuminate\Contracts\Console\Kernel::class)->bootstrap();
$plain = '%s';
$fam2 = '%s';
$kernel = $app->make(Illuminate\Contracts\Http\Kernel::class);

function post($app, $kernel, $body, $plain) {
  $req = Illuminate\Http\Request::create('/api/v1/prompts', 'POST', [], [], [],
    ['HTTP_X_API_KEY' => $plain, 'CONTENT_TYPE' => 'application/json'], $body);
  $res = $kernel->handle($req);
  return [$res->getStatusCode(), $res->getContent()];
}

// v1
list($s1, $b1) = post($app, $kernel, json_encode([
  "family_id"=>$fam2,"name"=>"VX1","version"=>"1","content"=>"ca",
  "content_hash"=>hash('sha256','ca'),"prompt_type"=>"extraction","is_active"=>true,
  "target_action_id"=>1,
]), $plain);
echo "v1 status=" . $s1 . " body=" . substr($b1,0,250) . "\n";
$v1id = json_decode($b1,true);
$v1id = $v1id['data']['id'] ?? null;

// v2 same family with parent
list($s2, $b2) = post($app, $kernel, json_encode([
  "family_id"=>$fam2,"name"=>"VX2","version"=>"2","content"=>"cb",
  "content_hash"=>hash('sha256','cb'),"prompt_type"=>"extraction","is_active"=>true,
  "target_action_id"=>1,"parent_prompt_id"=>$v1id,
]), $plain);
echo "v2 status=" . $s2 . " body=" . substr($b2,0,500) . "\n";

App\Models\MasterPrompt::withTrashed()->where('family_id',$fam2)->forceDelete();
echo "cleaned\n";
''' % (plain, fam2)

f = sftp.open("/tmp/verifyfix.php", "w"); f.write(php); f.close()
run("docker cp /tmp/verifyfix.php %s:/tmp/verifyfix.php" % DOCKER_WEB)
out, err = run("docker exec %s php /tmp/verifyfix.php 2>&1" % DOCKER_WEB, 150)
print("=== OUT ==="); print(out[:3000])
print("=== ERR ==="); print(err[:500])
psql("DELETE FROM api_keys WHERE id='%s'" % kid)
ssh.close()
print("DONE")

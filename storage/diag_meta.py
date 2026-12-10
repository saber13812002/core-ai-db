#!/usr/bin/env python3
# -*- coding: ascii -*-
import sys
sys.stdout.reconfigure(encoding="utf-8")
import paramiko

SSH_KEY = "C:/Users/s.tabatabaei/.ssh/id_ed25519"
SERVER = "172.30.0.133"
USER = "saber"
DOCKER = "core-ai-db-staging-db-1"
DB_USER = "core_ai"
DB_NAME = "core_ai_db_staging"

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(SERVER, username=USER, key_filename=SSH_KEY, timeout=45)

def psql(query):
    cmd = 'docker exec %s psql -U %s -d %s -Atc "%s"' % (DOCKER, DB_USER, DB_NAME, query)
    _, o, e = ssh.exec_command(cmd, timeout=25)
    out = o.read().decode().strip()
    err = e.read().decode().strip()
    return out if not err else ("ERR: " + err)

print("=== metadata_schemas columns ===")
print(psql("SELECT column_name, data_type FROM information_schema.columns WHERE table_name='metadata_schemas' ORDER BY ordinal_position"))
print("=== all schemas (id, name, scope, is_active) ===")
print(psql("SELECT id, name, scope, is_active FROM metadata_schemas ORDER BY name"))
print("=== audio schema body (jsonb) ===")
print(psql("SELECT jsonb_pretty(\"schema\") FROM metadata_schemas WHERE id='3cff4bb2-66c5-4cf4-b4b2-3f57b0e81ab7'"))
print("=== raw schema text for audio ===")
print(psql("SELECT name, scope, \"schema\"::text FROM metadata_schemas WHERE id='3cff4bb2-66c5-4cf4-b4b2-3f57b0e81ab7'"))
print("=== distinct file_type on source_files ===")
print(psql("SELECT file_type, count(*) FROM source_files GROUP BY file_type ORDER BY file_type"))
print("=== sample source_files metadata (audio) ===")
print(psql("SELECT id, metadata FROM source_files WHERE file_type='audio' LIMIT 2"))
ssh.close()
print("done")

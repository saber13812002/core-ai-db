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
    _, o, e = ssh.exec_command(cmd, timeout=20)
    return o.read().decode().strip(), e.read().decode().strip()

print("=== audio schema 3cff4bb2 ===")
print(psql("SELECT name, scope, \"schema\" FROM metadata_schemas WHERE id='3cff4bb2-66c5-4cf4-b4b2-3f57b0e81ab7'"))
print("=== job_batches.status enum? check distinct ===")
print(psql("SELECT DISTINCT status FROM job_batches ORDER BY status"))
print("=== information_schema columns for job_batches.status / source_files.processing_status ===")
print(psql("SELECT table_name, column_name, udt_name, is_nullable FROM information_schema.columns WHERE table_name IN ('job_batches','source_files') AND column_name IN ('status','processing_status')"))
print("=== trained_models columns ===")
print(psql("SELECT column_name, data_type, is_nullable, column_default FROM information_schema.columns WHERE table_name='trained_models' ORDER BY ordinal_position"))
print("=== check a known good trained model row ===")
print(psql("SELECT id, training_job_id, base_model_code, model_type, status, version, storage_path FROM trained_models LIMIT 2"))
print("=== model_evaluations FK check ===")
print(psql("SELECT column_name FROM information_schema.columns WHERE table_name='model_evaluations' ORDER BY ordinal_position"))
print("=== vci id sample (type) ===")
print(psql("SELECT id, pg_typeof(id) FROM vector_collection_items LIMIT 1"))
print("=== pre-existing orphan count ===")
print(psql("SELECT COUNT(*) FROM automation_jobs aj LEFT JOIN job_batches jb ON aj.batch_id=jb.id WHERE jb.id IS NULL"))
print("=== cleanup leftovers: my created records still present? ===")
print(psql("SELECT COUNT(*) AS vc FROM vector_collections WHERE name LIKE 'US4 %'"))
print(psql("SELECT COUNT(*) AS vci FROM vector_collection_items WHERE vector_collection_id IN (SELECT id FROM vector_collections WHERE name LIKE 'US4 %')"))
print(psql("SELECT COUNT(*) AS book FROM source_files WHERE original_filename LIKE 'e2e_v3_%'"))
print(psql("SELECT COUNT(*) AS ds FROM datasets WHERE name LIKE 'US6 %'"))
print(psql("SELECT COUNT(*) AS gt FROM human_ground_truth WHERE source_file_id IS NOT NULL AND created_at > now()-interval '2 day'"))
print(psql("SELECT COUNT(*) AS tj FROM training_jobs WHERE external_job_id='e2e-v3-tj-1'"))
print(psql("SELECT COUNT(*) AS bs FROM benchmark_sessions WHERE name LIKE 'US6 %'"))
print(psql("SELECT COUNT(*) AS br FROM benchmark_results WHERE created_at > now()-interval '2 day'"))
print(psql("SELECT COUNT(*) AS me FROM model_evaluations WHERE created_at > now()-interval '2 day'"))
print(psql("SELECT COUNT(*) AS jobs_orphan_new FROM automation_jobs aj LEFT JOIN job_batches jb ON aj.batch_id=jb.id WHERE jb.id IS NULL AND aj.created_at > now()-interval '2 day'"))
ssh.close()
print("done")

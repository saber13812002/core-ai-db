#!/usr/bin/env python3
import sys, paramiko
sys.stdout.reconfigure(encoding='utf-8')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('172.30.0.133', username='saber', key_filename=r'C:\Users\s.tabatabaei\.ssh\id_ed25519', timeout=20)
DOCKER='core-ai-db-staging-db-1'; DB_USER='core_ai'; DB_NAME='core_ai_db_staging'
def q(x):
    cmd=f'docker exec {DOCKER} psql -U {DB_USER} -d {DB_NAME} -Atc "{x}"'
    _,o,_=ssh.exec_command(cmd,timeout=20); return o.read().decode('utf-8','replace').strip()
checks = [
 ('FK automation_jobs.batch_id ondelete', "SELECT conname, confdeltype FROM pg_constraint WHERE conrelid='automation_jobs'::regclass AND contype='f' AND confrelid='job_batches'::regclass"),
 ('FK processed_outputs.job_id ondelete', "SELECT conname, confdeltype FROM pg_constraint WHERE conrelid='processed_outputs'::regclass AND contype='f' AND confrelid='automation_jobs'::regclass"),
 ('FK dataset_items.dataset_id ondelete', "SELECT conname, confdeltype FROM pg_constraint WHERE conrelid='dataset_items'::regclass AND contype='f' AND confrelid='datasets'::regclass"),
 ('FK benchmark_results.session ondelete', "SELECT conname, confdeltype FROM pg_constraint WHERE conrelid='benchmark_results'::regclass AND contype='f' AND confrelid='benchmark_sessions'::regclass"),
 ('output_types', "SELECT id,code,name FROM output_types ORDER BY id"),
 ('automation_actions', "SELECT id,code,name FROM automation_actions ORDER BY id LIMIT 30"),
 ('models', "SELECT id,code,name FROM models ORDER BY id LIMIT 20"),
 ('service_registry', "SELECT id,name,service_type FROM service_registry ORDER BY id"),
 ('source_types', "SELECT id,name FROM source_types ORDER BY id"),
 ('projects', "SELECT id,name FROM projects LIMIT 10"),
]
for name, sql in checks:
    print(f'--- {name} ---')
    print(q(sql))
    print()
ssh.close()

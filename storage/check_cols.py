#!/usr/bin/env python3
import sys, paramiko, os
sys.stdout.reconfigure(encoding='utf-8')

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('172.30.0.133', username='saber', key_filename=r'C:\Users\s.tabatabaei\.ssh\id_ed25519', timeout=15)

DOCKER='core-ai-db-staging-db-1'; DB_USER='core_ai'; DB_NAME='core_ai_db_staging'
def psql(q):
    cmd = f'docker exec {DOCKER} psql -U {DB_USER} -d {DB_NAME} -Atc "{q}"'
    _, stdout, _ = ssh.exec_command(cmd, timeout=15)
    return stdout.read().decode('utf-8','replace').strip()

print('--- source_files human/correction cols ---')
print(psql("SELECT column_name FROM information_schema.columns WHERE table_name='source_files' AND (column_name LIKE '%human%' OR column_name LIKE '%correct%' OR column_name LIKE '%approved%')"))
print('--- processed_outputs content cols ---')
print(psql("SELECT column_name FROM information_schema.columns WHERE table_name='processed_outputs' AND column_name LIKE '%content%'"))
print('--- v_benchmark_comparison cols ---')
print(psql("SELECT column_name FROM information_schema.columns WHERE table_name='v_benchmark_comparison'"))
print('--- model_evaluations cols ---')
print(psql("SELECT column_name FROM information_schema.columns WHERE table_name='model_evaluations'"))
print('--- orphan jobs detail ---')
print(psql("SELECT COUNT(*) FROM automation_jobs aj LEFT JOIN job_batches jb ON aj.batch_id=jb.id WHERE jb.id IS NULL"))
print('--- orphan jobs by batch_id ---')
print(psql("SELECT aj.batch_id, COUNT(*) FROM automation_jobs aj LEFT JOIN job_batches jb ON aj.batch_id=jb.id WHERE jb.id IS NULL GROUP BY aj.batch_id"))
ssh.close()

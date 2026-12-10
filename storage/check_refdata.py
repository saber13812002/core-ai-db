#!/usr/bin/env python3
import sys, paramiko
sys.stdout.reconfigure(encoding='utf-8')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('172.30.0.133', username='saber', key_filename=r'C:\Users\s.tabatabaei\.ssh\id_ed25519', timeout=20)
DOCKER='core-ai-db-staging-db-1'; DB_USER='core_ai'; DB_NAME='core_ai_db_staging'
def q(x):
    cmd=f'docker exec {DOCKER} psql -U {DB_USER} -d {DB_NAME} -Atc "{x}"'
    _,o,e=ssh.exec_command(cmd,timeout=20)
    return o.read().decode('utf-8','replace').strip() or e.read().decode('utf-8','replace').strip()
print('output_types:', q("SELECT id, code, name_fa, output_type_id IS NULL FROM output_types ORDER BY id"))
print()
print('automation_actions:', q("SELECT id, code, name_fa, output_type_id FROM automation_actions ORDER BY id"))
print()
print('models:', q("SELECT id, code, name_fa, provider FROM models ORDER BY id"))
print()
print('source_types:', q("SELECT id, code, label_fa FROM source_types ORDER BY id"))
print()
print('metadata_schemas:', q("SELECT id, name, scope FROM metadata_schemas ORDER BY id"))
print()
print('sample prompts (family):', q("SELECT id, name, version, parent_prompt_id, prompt_type FROM prompts WHERE deleted_at IS NULL ORDER BY id LIMIT 15"))
print()
print('current orphan jobs count:', q("SELECT COUNT(*) FROM automation_jobs aj LEFT JOIN job_batches jb ON aj.batch_id=jb.id WHERE jb.id IS NULL"))
print('null batch_id jobs:', q("SELECT COUNT(*) FROM automation_jobs WHERE batch_id IS NULL"))
print('total automation_jobs:', q("SELECT COUNT(*) FROM automation_jobs"))
print('total job_batches:', q("SELECT COUNT(*) FROM job_batches"))
ssh.close()

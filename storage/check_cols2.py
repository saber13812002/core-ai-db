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
    out=o.read().decode('utf-8','replace').strip()
    err=e.read().decode('utf-8','replace').strip()
    return out, err
for t in ['output_types','automation_actions','models','source_types','automation_flows','prompts','metadata_schemas','integration_events']:
    out,err=q(f"SELECT column_name FROM information_schema.columns WHERE table_name='{t}' ORDER BY ordinal_position")
    print(f'--- {t} cols ---')
    print(out or ('ERR:'+err))
    print()
out,err=q("SELECT id, code, name FROM automation_actions ORDER BY id")
print('automation_actions rows:', out or err)
out,err=q("SELECT id, code, name FROM output_types ORDER BY id")
print('output_types rows:', out or err)
out,err=q("SELECT id, code, name FROM models ORDER BY id LIMIT 10")
print('models rows:', out or err)
out,err=q("SELECT id, name FROM source_types ORDER BY id")
print('source_types rows:', out or err)
out,err=q("SELECT id, name, description FROM automation_flows ORDER BY id LIMIT 10")
print('automation_flows rows:', out or err)
out,err=q("SELECT COUNT(*) FROM prompts")
print('prompts count:', out or err)
ssh.close()

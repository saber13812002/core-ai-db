import paramiko, io, sys
sys.stdout.reconfigure(encoding='utf-8')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('172.30.0.133', username='saber', key_filename='C:/Users/s.tabatabaei/.ssh/id_ed25519')
with open(r'C:\Users\s.tabatabaei\Documents\saberprojects\core-ai-db\storage\restore_prompts.sql', 'rb') as f:
    sql = f.read()
tmp = '/tmp/restore_prompts.sql'
sftp = ssh.open_sftp()
sftp.putfo(io.BytesIO(sql), tmp)
sftp.close()
stdin, stdout, stderr = ssh.exec_command(
    f'cat {tmp} | docker exec -i core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -At 2>&1; rm -f {tmp}',
    timeout=30)
out = stdout.read().decode('utf-8', errors='replace')
err = stderr.read().decode('utf-8', errors='replace')
print("STDOUT:", out)
if err:
    print("STDERR:", err)
# Verify
stdin, stdout, stderr = ssh.exec_command(
    "docker exec core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -Atc \"SELECT count(*) FROM prompts;\"",
    timeout=15)
print("Prompt count:", stdout.read().decode().strip())
ssh.close()

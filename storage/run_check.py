import paramiko, io, sys
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('172.30.0.133', username='saber', key_filename='C:/Users/s.tabatabaei/.ssh/id_ed25519')
with open(r'C:\Users\s.tabatabaei\Documents\saberprojects\core-ai-db\storage\check_state.sql', 'rb') as f:
    sql = f.read()
tmp = '/tmp/check_state.sql'
sftp = ssh.open_sftp()
sftp.putfo(io.BytesIO(sql), tmp)
sftp.close()
stdin, stdout, stderr = ssh.exec_command(
    f'cat {tmp} | docker exec -i core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -At 2>&1; rm -f {tmp}',
    timeout=30)
out = stdout.read().decode('utf-8', errors='replace')
err = stderr.read().decode('utf-8', errors='replace')
sys.stdout.write(out)
if err:
    sys.stdout.write(f"ERR: {err}\n")
ssh.close()

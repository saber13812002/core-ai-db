"""Check what's actually in the DB."""
import paramiko

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('172.30.0.133', username='saber', key_filename='C:/Users/s.tabatabaei/.ssh/id_ed25519')

def run_sql(query):
    sftp = ssh.open_sftp()
    with sftp.open('/tmp/sql_check.sql', 'w') as f:
        f.write(query + '\n')
    sftp.close()
    cmd = "docker cp /tmp/sql_check.sql core-ai-db-staging-db-1:/tmp/sql_check.sql && docker exec core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -At -f /tmp/sql_check.sql 2>&1"
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=30)
    out = stdout.read().decode('utf-8', errors='replace').strip()
    ssh.exec_command("docker exec core-ai-db-staging-db-1 rm -f /tmp/sql_check.sql")
    return out

print("ALL SOURCE FILES:")
print(run_sql("SELECT id, external_ref, file_type, processing_status FROM source_files;"))

print("\nALL JOBS:")
print(run_sql("SELECT id, batch_id, source_file_id, action_id, status FROM automation_jobs ORDER BY created_at;"))

print("\nALL PROCESSED OUTPUTS:")
print(run_sql("SELECT id, job_id, source_file_id, output_type_id FROM processed_outputs;"))

print("\nALL CLEANED OUTPUTS:")
print(run_sql("SELECT id, processed_output_id, source_file_id FROM cleaned_outputs;"))

print("\nALL JOB BATCHES:")
print(run_sql("SELECT id, name, status FROM job_batches;"))

print("\nPROMPTS (all):")
print(run_sql("SELECT id, name, version, family_id, target_action_id FROM prompts ORDER BY created_at;"))

ssh.close()

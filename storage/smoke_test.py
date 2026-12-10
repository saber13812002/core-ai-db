"""Quick smoke test: verify SSH + fixed run_sql works"""
import paramiko, os, io

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('172.30.0.133', username='saber',
            key_filename='C:/Users/s.tabatabaei/.ssh/id_ed25519')

# Test 1: Simple query via docker exec (like DB_CMD)
stdin, stdout, stderr = ssh.exec_command(
    "docker exec core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -Atc \"SELECT count(*) FROM source_files;\"",
    timeout=30)
out = stdout.read().decode('utf-8', errors='replace')
err = stderr.read().decode('utf-8', errors='replace')
print(f"TEST1 count source_files: {out.strip()} | err: {err.strip()[:100]}")

# Test 2: Pipe SQL via stdin (the fixed run_sql pattern)
test_sql = "SELECT count(*) FROM automation_jobs;"
tmp = '/tmp/e2e_smoke_test.sql'
sftp = ssh.open_sftp()
sftp.putfo(io.BytesIO(test_sql.encode('utf-8')), tmp)
sftp.close()

cmd = 'cat ' + tmp + ' | docker exec -i core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -At 2>&1; rm -f ' + tmp
stdin, stdout, stderr = ssh.exec_command(cmd, timeout=30)
out = stdout.read().decode('utf-8', errors='replace')
err = stderr.read().decode('utf-8', errors='replace')
print(f"TEST2 count automation_jobs (pipe): {out.strip()} | err: {err.strip()[:100]}")

# Test 3: Multi-line SQL via pipe
test_sql2 = """
SELECT 'schema_count' as label, count(*) as cnt FROM metadata_schemas
UNION ALL
SELECT 'dataset_count', count(*) FROM datasets
UNION ALL
SELECT 'vector_col_count', count(*) FROM vector_collections;
"""
tmp2 = '/tmp/e2e_smoke_test2.sql'
sftp = ssh.open_sftp()
sftp.putfo(io.BytesIO(test_sql2.encode('utf-8')), tmp2)
sftp.close()

cmd2 = 'cat ' + tmp2 + ' | docker exec -i core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -At 2>&1; rm -f ' + tmp2
stdin, stdout, stderr = ssh.exec_command(cmd2, timeout=30)
out = stdout.read().decode('utf-8', errors='replace')
err = stderr.read().decode('utf-8', errors='replace')
print(f"TEST3 multi-row (pipe): {repr(out.strip())} | err: {err.strip()[:200]}")

ssh.close()
print("SMOKE TEST COMPLETE")

"""Fix the run_sql function in run_full_e2e.py"""
import re

path = r'C:\Users\s.tabatabaei\Documents\saberprojects\core-ai-db\storage\run_full_e2e.py'
with open(path, 'r', encoding='utf-8-sig') as f:
    content = f.read()

# Find the old run_sql function and replace it
start = content.find('def run_sql(sql):')
next_def = content.find('\ndef ', start + 10)

new_func = '''def run_sql(sql):
    """Execute SQL via docker exec psql. Returns (stdout, stderr)."""
    import io
    tmp = '/tmp/e2e_sql_{}.sql'.format(os.urandom(8).hex())
    sftp = ssh.open_sftp()
    sftp.putfo(io.BytesIO(sql.encode('utf-8')), tmp)
    sftp.close()
    # Pipe the SQL file into docker exec psql via stdin
    cmd = 'cat ' + tmp + ' | docker exec -i core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -At 2>&1; rm -f ' + tmp
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=120)
    out = stdout.read().decode('utf-8', errors='replace')
    err = stderr.read().decode('utf-8', errors='replace')
    return out, err

'''
content = content[:start] + new_func + content[next_def:]

with open(path, 'w', encoding='utf-8') as f:
    f.write(content)
print("Fixed run_sql function")

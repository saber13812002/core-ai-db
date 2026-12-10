import paramiko, json

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('172.30.0.133', port=22, username='saber', timeout=25, allow_agent=True, look_for_keys=True)

# Connect grafana container to core-ai-db-staging_default network
stdin, stdout, stderr = ssh.exec_command(
    "docker network connect core-ai-db-staging_default grafana",
    timeout=30
)
out = stdout.read().decode().strip()
err = stderr.read().decode().strip()
print(f'Network connect: {out} {err}')

# Verify resolution
stdin, stdout, stderr = ssh.exec_command(
    "docker exec grafana getent hosts core-ai-db-staging-db-1",
    timeout=30
)
out = stdout.read().decode().strip()
err = stderr.read().decode().strip()
print(f'DNS resolution: {out} {err}')

# Test TCP connection
stdin, stdout, stderr = ssh.exec_command(
    "docker exec grafana sh -c 'timeout 3 bash -c \"echo > /dev/tcp/core-ai-db-staging-db-1/5432\" && echo OK || echo FAIL'",
    timeout=15
)
out = stdout.read().decode().strip()
err = stderr.read().decode().strip()
print(f'TCP connect: {out} {err}')

# Test the datasource health again
stdin, stdout, stderr = ssh.exec_command(
    "curl -s -u 'admin:grafana2026!' -X POST 'http://localhost:3001/api/datasources/uid/core-ai-db/health'",
    timeout=30
)
out = stdout.read().decode().strip()
print(f'\nDatasource health: {out}')

# Run an actual query
query_body = json.dumps({
    "queries": [{
        "datasource": {"type": "postgres", "uid": "core-ai-db"},
        "refId": "A",
        "format": "table",
        "rawSql": "SELECT count(*) AS cnt FROM source_files"
    }],
    "from": "now-1h",
    "to": "now"
})

# Write query to temp file on 133 and use it
sftp = ssh.open_sftp()
with sftp.open('/tmp/grafana_query.json', 'wb') as f:
    f.write(query_body.encode())
sftp.close()

stdin, stdout, stderr = ssh.exec_command(
    "curl -s -u 'admin:grafana2026!' -X POST 'http://localhost:3001/api/ds/query' -H 'Content-Type: application/json' -d @/tmp/grafana_query.json",
    timeout=30
)
out = stdout.read().decode().strip()
print(f'\nQuery result: {out[:800]}')

ssh.close()

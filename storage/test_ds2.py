import paramiko, json

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('172.30.0.133', port=22, username='saber', timeout=25, allow_agent=True, look_for_keys=True)

# Test datasource health via the proper endpoint
stdin, stdout, stderr = ssh.exec_command(
    "curl -s -u 'admin:grafana2026!' 'http://localhost:3001/api/datasources/uid/core-ai-db'",
    timeout=30
)
out = stdout.read().decode().strip()
print(f'Datasource details: {out[:500]}')

# Test the actual postgres connection through Grafana
stdin, stdout, stderr = ssh.exec_command(
    "curl -s -u 'admin:grafana2026!' -X POST 'http://localhost:3001/api/datasources/uid/core-ai-db/health'",
    timeout=30
)
out = stdout.read().decode().strip()
print(f'\nDatasource health: {out[:500]}')

# Run a query the way Grafana frontend does
query_body = {
    "queries": [{
        "datasource": {"type": "postgres", "uid": "core-ai-db"},
        "refId": "A",
        "format": "table",
        "rawSql": "SELECT count(*) AS cnt FROM source_files"
    }],
    "from": "now-1h",
    "to": "now"
}

stdin, stdout, stderr = ssh.exec_command(
    f"curl -s -u 'admin:grafana2026!' -X POST 'http://localhost:3001/api/ds/query' -H 'Content-Type: application/json' -d @- <<< '{json.dumps(query_body)}'",
    timeout=30
)
out = stdout.read().decode().strip()
print(f'\nQuery result: {out[:800]}')

ssh.close()

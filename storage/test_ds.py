import paramiko, json, time

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('172.30.0.133', port=22, username='saber', timeout=25, allow_agent=True, look_for_keys=True)

# Test the datasource by running a query through Grafana
query = {
    "datasource": {"type": "postgres", "uid": "core-ai-db"},
    "queries": [{
        "refId": "A",
        "format": "table",
        "rawSql": "SELECT count(*) AS value FROM source_files WHERE deleted_at IS NULL"
    }]
}

stdin, stdout, stderr = ssh.exec_command(
    f"curl -s -u 'admin:grafana2026!' -X POST 'http://localhost:3001/api/ds/query' -H 'Content-Type: application/json' -d '{json.dumps(query)}'",
    timeout=30
)
out = stdout.read().decode().strip()
print(f'Datasource query test: {out[:500]}')

ssh.close()

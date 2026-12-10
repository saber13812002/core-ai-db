import paramiko, json, time

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('172.30.0.133', port=22, username='saber', timeout=25, allow_agent=True, look_for_keys=True)

sftp = ssh.open_sftp()

# Upload datasource.yml
with open(r'C:\Users\s.tabatabaei\Documents\saberprojects\core-ai-db\deploy\grafana\datasource.yml', 'rb') as f:
    ds_content = f.read()

with sftp.open('/home/saber/saberprojects/observability/grafana/provisioning/datasources/core-ai-db.yml', 'wb') as remote:
    remote.write(ds_content)
print('Uploaded datasource.yml')

# Upload dashboard JSON
with open(r'C:\Users\s.tabatabaei\Documents\saberprojects\core-ai-db\deploy\grafana\dashboard-core-ai-db.json', 'rb') as f:
    dash_content = f.read()

with sftp.open('/home/saber/saberprojects/observability/grafana/dashboards/core-ai-db.json', 'wb') as remote:
    remote.write(dash_content)
print('Uploaded dashboard JSON')

sftp.close()

# Restart grafana to pick up new datasource
stdin, stdout, stderr = ssh.exec_command("docker restart grafana", timeout=60)
out = stdout.read().decode().strip()
err = stderr.read().decode().strip()
print(f'Restart: {out} {err}')

# Wait for Grafana to come back
time.sleep(12)

# Verify health
stdin, stdout, stderr = ssh.exec_command("curl -s http://localhost:3001/api/health", timeout=30)
out = stdout.read().decode().strip()
print(f'Health: {out}')

# Verify datasource was provisioned - use basic auth
stdin, stdout, stderr = ssh.exec_command("curl -s -u 'admin:grafana2026!' http://localhost:3001/api/datasources", timeout=30)
out = stdout.read().decode().strip()
try:
    dss = json.loads(out)
    for d in dss:
        print(f"  DS: {d['name']} (uid={d.get('uid','?')}, type={d['type']})")
except:
    print(f'  Raw: {out[:500]}')

# Verify dashboard was auto-loaded
stdin, stdout, stderr = ssh.exec_command("curl -s -u 'admin:grafana2026!' 'http://localhost:3001/api/search?query=core-ai-db'", timeout=30)
out = stdout.read().decode().strip()
print(f'\nDashboard search: {out[:500]}')

ssh.close()

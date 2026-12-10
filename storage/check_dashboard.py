import paramiko, json, time

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('172.30.0.133', port=22, username='saber', timeout=25, allow_agent=True, look_for_keys=True)

# Wait for dashboard provisioning interval (30s)
time.sleep(5)

# Search for the dashboard
stdin, stdout, stderr = ssh.exec_command("curl -s -u 'admin:grafana2026!' 'http://localhost:3001/api/search?query=Core+AI'", timeout=30)
out = stdout.read().decode().strip()
print(f'Dashboard search "Core AI": {out}')

# Also try broader search
stdin, stdout, stderr = ssh.exec_command("curl -s -u 'admin:grafana2026!' 'http://localhost:3001/api/search?query=core'", timeout=30)
out = stdout.read().decode().strip()
print(f'\nDashboard search "core": {out[:500]}')

# Check if the dashboard file is readable by Grafana
stdin, stdout, stderr = ssh.exec_command("docker exec grafana ls -la /var/lib/grafana/dashboards/core-ai-db.json", timeout=30)
out = stdout.read().decode().strip()
err = stderr.read().decode().strip()
print(f'\nDashboard file in container: {out} {err}')

# Check dashboard provisioning log
stdin, stdout, stderr = ssh.exec_command("docker logs grafana 2>&1 | grep -i 'core-ai-db\\|dashboard.*provision\\|provision.*dashboard' | tail -20", timeout=30)
out = stdout.read().decode().strip()
print(f'\nGrafana logs (dashboard provisioning): {out[:2000]}')

# Try to manually import the dashboard via API as a fallback
stdin, stdout, stderr = ssh.exec_command("curl -s -u 'admin:grafana2026!' -X POST 'http://localhost:3001/api/dashboards/db' -H 'Content-Type: application/json' -d @/home/saber/saberprojects/observability/grafana/dashboards/core-ai-db.json", timeout=30)
out = stdout.read().decode().strip()
err = stderr.read().decode().strip()
print(f'\nManual dashboard import: {out[:500]} {err[:200]}')

ssh.close()

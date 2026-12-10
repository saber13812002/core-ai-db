import paramiko

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('172.30.0.133', port=22, username='saber', timeout=25, allow_agent=True, look_for_keys=True)

cmds = [
    # Check Grafana provisioning dirs
    "ls -la /etc/grafana/provisioning/datasources/ 2>/dev/null || echo 'NO DATASOURCES DIR'",
    "ls -la /etc/grafana/provisioning/dashboards/ 2>/dev/null || echo 'NO DASHBOARDS DIR'",
    # Check if Grafana runs in Docker or as a service
    "docker ps --format '{{.Names}} {{.Image}} {{.Ports}}' | grep -i grafana",
    "systemctl status grafana-server 2>/dev/null | head -5 || echo 'not a systemd service'",
    # Check Grafana version & health
    "curl -s http://localhost:3001/api/health",
    # Check existing datasources via API
    "curl -s http://localhost:3001/api/datasources -H 'Authorization: Bearer admin:admin' 2>/dev/null | head -200 || true",
    # Check if we can use admin/admin or need another auth
    "curl -s -o /dev/null -w '%{http_code}' http://localhost:3001/api/datasources",
]

for c in cmds:
    stdin, stdout, stderr = ssh.exec_command(c, timeout=30)
    out = stdout.read().decode().strip()
    err = stderr.read().decode().strip()
    print(f'=== {c[:100]} ===')
    print(out[:2000] if out else '(empty)')
    if err:
        print('STDERR:', err[:300])
    print()

ssh.close()

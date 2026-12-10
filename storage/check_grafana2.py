import paramiko, json

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('172.30.0.133', port=22, username='saber', timeout=25, allow_agent=True, look_for_keys=True)

cmds = [
    # Find Grafana container's provisioning paths
    "docker inspect grafana --format '{{json .Mounts}}' | python3 -m json.tool 2>/dev/null || docker inspect grafana --format '{{json .Mounts}}'",
    # Check Grafana env for admin password
    "docker inspect grafana --format '{{json .Config.Env}}' | python3 -c \"import sys,json; [print(e) for e in json.load(sys.stdin) if 'GRAFANA' in e or 'ADMIN' in e or 'PASSWORD' in e or 'SECRET' in e]\" 2>/dev/null || docker inspect grafana --format '{{json .Config.Env}}'",
    # Check if there's a docker-compose for grafana
    "find /opt /srv /home/saber /docker /compose -name 'docker-compose*' -o -name 'compose.y*ml' 2>/dev/null | head -20",
    # Check common grafana data paths
    "ls -la /var/lib/grafana 2>/dev/null || ls -la /opt/grafana 2>/dev/null || echo 'no common grafana dirs found'",
    "docker inspect grafana --format '{{range .Mounts}}{{.Source}} -> {{.Destination}}{{println}}{{end}}'",
]

for c in cmds:
    stdin, stdout, stderr = ssh.exec_command(c, timeout=30)
    out = stdout.read().decode().strip()
    err = stderr.read().decode().strip()
    print(f'=== {c[:100]} ===')
    print(out[:3000] if out else '(empty)')
    if err:
        print('STDERR:', err[:300])
    print()

ssh.close()

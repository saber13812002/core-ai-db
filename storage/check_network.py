import paramiko, json

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('172.30.0.133', port=22, username='saber', timeout=25, allow_agent=True, look_for_keys=True)

cmds = [
    # Check Docker networks
    "docker network ls --format '{{.Name}} {{.ID}}' | head -20",
    # Check what network grafana is on
    "docker inspect grafana --format '{{range $net, $cfg := .NetworkSettings.Networks}}{{$net}}: {{.IPAddress}}{{println}}{{end}}'",
    # Check what network the core-ai-db-staging-db-1 is on
    "docker inspect core-ai-db-staging-db-1 --format '{{range $net, $cfg := .NetworkSettings.Networks}}{{$net}}: {{.IPAddress}}{{println}}{{end}}'",
    # Try to resolve from grafana container
    "docker exec grafana getent hosts core-ai-db-staging-db-1 2>&1 || echo 'cannot resolve'",
    # Try to connect from grafana container
    "docker exec grafana sh -c 'echo > /dev/tcp/core-ai-db-staging-db-1/5432' 2>&1 || echo 'tcp connect failed'",
    # Check the docker-compose for core-ai-db-staging to see its network
    "docker inspect core-ai-db-staging-db-1 --format '{{.HostConfig.NetworkMode}}'",
    # Check if there's a compose file we can look at
    "find /opt /home/saber -name 'docker-compose*' -path '*core-ai*' 2>/dev/null | head -5",
]

for c in cmds:
    stdin, stdout, stderr = ssh.exec_command(c, timeout=30)
    out = stdout.read().decode().strip()
    err = stderr.read().decode().strip()
    print(f'=== {c[:100]} ===')
    print(out[:1500] if out else '(empty)')
    if err:
        print('STDERR:', err[:300])
    print()

ssh.close()

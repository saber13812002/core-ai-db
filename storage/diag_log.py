#!/usr/bin/env python3
# -*- coding: ascii -*-
import sys
sys.stdout.reconfigure(encoding="utf-8")
import paramiko

SSH_KEY = "C:/Users/s.tabatabaei/.ssh/id_ed25519"
ssh = paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect("172.30.0.133", username="saber", key_filename=SSH_KEY, timeout=45)

def run(cmd, t=30):
    _, o, e = ssh.exec_command(cmd, timeout=t)
    return o.read().decode(errors="replace").strip(), e.read().decode(errors="replace").strip()

print("=== docker ps (names) ===")
print(run("docker ps --format '{{.Names}}'") [0])
print("=== find laravel app dirs (artisan + storage/logs) ===")
print(run("find / -maxdepth 6 -name artisan -type f 2>/dev/null | head -20")[0])
print("=== find laravel.log ===")
print(run("find / -maxdepth 8 -name 'laravel.log' 2>/dev/null | head -20")[0])
ssh.close()
print("DONE")

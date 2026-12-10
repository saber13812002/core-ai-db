#!/usr/bin/env python3
"""Key-auth SSH to 172.30.0.133 (AI-TOOLS). Usage: ssh133.py "remote command" """
import sys
import paramiko

def main():
    command = " ".join(sys.argv[1:]) or "true"
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect("172.30.0.133", port=22, username="saber",
                   timeout=25, allow_agent=True, look_for_keys=True)
    stdin, stdout, stderr = client.exec_command(command, timeout=120)
    sys.stdout.write(stdout.read().decode("utf-8", "replace"))
    err = stderr.read().decode("utf-8", "replace")
    code = stdout.channel.recv_exit_status()
    if err.strip():
        sys.stdout.write("\n--- STDERR ---\n" + err)
    client.close()
    sys.exit(code)

if __name__ == "__main__":
    main()

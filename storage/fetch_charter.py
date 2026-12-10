import os
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("172.30.0.133", username="saber",
          key_filename=r"C:\Users\s.tabatabaei\.ssh\id_ed25519", timeout=45)
sftp = c.open_sftp()
os.makedirs("docs", exist_ok=True)

candidates = [
    "/var/www/html/docs/agent-job-enforcement-charter.md",
    "/var/www/core-ai-db/docs/agent-job-enforcement-charter.md",
]
found = None
for p in candidates:
    try:
        st = sftp.stat(p)
        print("FOUND", p, st.st_size)
        sftp.get(p, "docs/agent-job-enforcement-charter.md")
        found = p
        break
    except Exception as e:
        print("no", p, "->", e)

if not found:
    stdin, stdout, stderr = c.exec_command(
        "find /var /home/saber /opt -name 'agent-job-enforcement-charter.md' 2>/dev/null | head -5")
    res = stdout.read().decode().strip()
    print("find result:", res)
    if res:
        p = res.splitlines()[0].strip()
        sftp.get(p, "docs/agent-job-enforcement-charter.md")
        found = p

if found:
    print("SAVED from", found, "size", os.path.getsize("docs/agent-job-enforcement-charter.md"))
else:
    print("NOT FOUND anywhere")

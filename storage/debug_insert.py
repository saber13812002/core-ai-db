"""Debug: try to create source file and see the error."""
import paramiko, uuid, hashlib, time

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('172.30.0.133', username='saber', key_filename='C:/Users/s.tabatabaei/.ssh/id_ed25519')

# Get project and source type IDs
sftp = ssh.open_sftp()
with sftp.open('/tmp/q1.sql', 'w') as f:
    f.write("SELECT id FROM projects LIMIT 1;\nSELECT id FROM source_types WHERE code='audio';\n")
sftp.close()
cmd = "docker cp /tmp/q1.sql core-ai-db-staging-db-1:/tmp/q1.sql && docker exec core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -At -f /tmp/q1.sql 2>&1"
stdin, stdout, stderr = ssh.exec_command(cmd, timeout=30)
out = stdout.read().decode('utf-8').strip()
print(f"IDs: {out}")
project_id, source_type_id = out.split('\n')

# Now try to create source file - write the SQL to file and execute
file_id = str(uuid.uuid4())
ext_ref = "test-audio-mesbah-002"
chksum = hashlib.sha256(f"test-audio-mesbah-002-{time.time()}".encode()).hexdigest()

sql = f"""INSERT INTO source_files (id, external_ref, project_id, file_type, source_type_id, original_filename, storage_path, mime_type, file_size_bytes, checksum_sha256, duration_seconds, language, metadata, processing_status, version_number, is_latest, created_at, updated_at)
VALUES ('{file_id}', '{ext_ref}', '{project_id}', 'mp3', {source_type_id}, 'mesbah_mabaheth_fa_lesson01_part01.mp3', 'uploads/audio/2026/12/test.mp3', 'audio/mpeg', 1920000, '{chksum}', 120, 'fa', '{{"speaker":"Ayatollah Mesbah Yazdi","series":"Mabaheth Fi Ilal Ahkam","lesson_number":1}}', 'registered', 1, true, NOW(), NOW())
RETURNING id;
"""

sftp = ssh.open_sftp()
with sftp.open('/tmp/insert_sf.sql', 'w') as f:
    f.write(sql)
sftp.close()

cmd = "docker cp /tmp/insert_sf.sql core-ai-db-staging-db-1:/tmp/insert_sf.sql && docker exec core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -f /tmp/insert_sf.sql 2>&1"
stdin, stdout, stderr = ssh.exec_command(cmd, timeout=30)
out = stdout.read().decode('utf-8').strip()
err = stderr.read().decode('utf-8').strip()
print(f"STDOUT: {out}")
print(f"STDERR: {err}")

# Verify
sftp = ssh.open_sftp()
with sftp.open('/tmp/verify_sf.sql', 'w') as f:
    f.write(f"SELECT id, external_ref, file_type, processing_status FROM source_files WHERE external_ref='{ext_ref}';\n")
sftp.close()
cmd = "docker cp /tmp/verify_sf.sql core-ai-db-staging-db-1:/tmp/verify_sf.sql && docker exec core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -At -f /tmp/verify_sf.sql 2>&1"
stdin, stdout, stderr = ssh.exec_command(cmd, timeout=30)
out = stdout.read().decode('utf-8').strip()
print(f"VERIFY: {out}")

ssh.close()

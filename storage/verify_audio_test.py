"""Verify the audio test records in the DB."""
import paramiko

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('172.30.0.133', username='saber', key_filename='C:/Users/s.tabatabaei/.ssh/id_ed25519')

def run_sql(query):
    sftp = ssh.open_sftp()
    with sftp.open('/tmp/sql_verify.sql', 'w') as f:
        f.write(query + '\n')
    sftp.close()
    cmd = "docker cp /tmp/sql_verify.sql core-ai-db-staging-db-1:/tmp/sql_verify.sql && docker exec core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -At -f /tmp/sql_verify.sql 2>&1"
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=30)
    out = stdout.read().decode('utf-8', errors='replace').strip()
    ssh.exec_command("docker exec core-ai-db-staging-db-1 rm -f /tmp/sql_verify.sql")
    return out

print("=" * 70)
print("VERIFICATION: Audio Pipeline Test Records")
print("=" * 70)

# 1. Source file
print("\n--- SOURCE FILE ---")
out = run_sql("SELECT id, external_ref, file_type, duration_seconds, processing_status, metadata->>'speaker', metadata->>'series', metadata->>'lesson_number' FROM source_files WHERE external_ref='test-audio-mesbah-001';")
print(out)

# 2. All jobs
print("\n--- JOB LINEAGE ---")
out = run_sql("""SELECT 'Job '||substring(j.id::text,1,8)||' | '||a.code||' | '||j.status||' | model='||COALESCE(m.code,'-')||' | parent='||substring(COALESCE(j.parent_job_id::text,'ROOT'),1,8)
FROM automation_jobs j 
JOIN automation_actions a ON j.action_id=a.id 
LEFT JOIN models m ON j.model_id=m.id
WHERE j.batch_id='16e08c1b-a2b9-4d80-8bec-dbe6c5c78d74'
ORDER BY j.created_at;""")
print(out)

# 3. Processed outputs
print("\n--- PROCESSED OUTPUTS ---")
out = run_sql("""SELECT 'Out '||substring(o.id::text,1,8)||' | '||t.code||' | '||a.code||' | quality='||COALESCE(o.quality_score,0)||' | chars='||o.char_count||' | model='||COALESCE(m.code,'-')
FROM processed_outputs o
JOIN output_types t ON o.output_type_id=t.id
JOIN automation_actions a ON o.action_id=a.id
LEFT JOIN models m ON o.model_id=m.id
WHERE o.source_file_id='5adde841-e17a-46b1-912b-c2136100c671'
ORDER BY o.created_at;""")
print(out)

# 4. Cleaned outputs
print("\n--- CLEANED OUTPUTS ---")
out = run_sql("""SELECT 'Cleaned '||substring(c.id::text,1,8)||' | type='||c.cleaning_type||' | quality='||COALESCE(c.quality_score,0)||' | model='||COALESCE(m.code,'-')||' | parent_output='||substring(c.processed_output_id::text,1,8)
FROM cleaned_outputs c
LEFT JOIN models m ON c.model_id=m.id
WHERE c.source_file_id='5adde841-e17a-46b1-912b-c2136100c671'
ORDER BY c.created_at;""")
print(out)

# 5. Registered reference data
print("\n--- REGISTERED MODELS (ASR + LLM) ---")
out = run_sql("SELECT code, name_fa, provider, model_type, version, is_active FROM models ORDER BY id;")
print(out)

print("\n--- AUDIO ACTIONS ---")
out = run_sql("SELECT id, code, name_fa, action_category, input_file_types::text, requires_prompt FROM automation_actions WHERE id >= 7 ORDER BY id;")
print(out)

print("\n--- OUTPUT TYPES ---")
out = run_sql("SELECT id, code, name_fa, output_format, is_active FROM output_types ORDER BY id;")
print(out)

print("\n--- PROMPTS ---")
out = run_sql("SELECT substring(id::text,1,8), name, version, prompt_type, target_action_id FROM prompts ORDER BY created_at DESC LIMIT 10;")
print(out)

# 6. Job batch
print("\n--- JOB BATCH ---")
out = run_sql("SELECT id, name, status, actual_total_tokens, actual_duration_seconds FROM job_batches WHERE id='16e08c1b-a2b9-4d80-8bec-dbe6c5c78d74';")
print(out)

ssh.close()
print("\n" + "=" * 70)
print("VERIFICATION COMPLETE")
print("=" * 70)

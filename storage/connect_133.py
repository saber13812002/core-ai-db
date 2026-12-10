"""Connect to server 133 and check service status."""
import paramiko, json, sys

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('172.30.0.133', username='saber', key_filename='C:/Users/s.tabatabaei/.ssh/id_ed25519')

def run(cmd):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=30)
    out = stdout.read().decode('utf-8', errors='replace')
    err = stderr.read().decode('utf-8', errors='replace')
    return out, err

DB = "docker exec core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -Atc"

# 1. Docker containers
print("=== DOCKER CONTAINERS ===")
out, err = run('docker ps --format "table {{.Names}}\\t{{.Status}}\\t{{.Ports}}"')
print(out)

# 2. API health
print("=== API HEALTH ===")
out, err = run('curl -s http://localhost:8160/health')
print(out)

# 3. OpenAPI status
print("=== OPENAPI STATUS ===")
out, err = run('curl -s -o /dev/null -w "%{http_code}" http://localhost:8160/openapi.json')
print(f"HTTP {out}")

# 4. Swagger
print("=== SWAGGER ===")
out, err = run('curl -s -o /dev/null -w "%{http_code}" http://localhost:8161')
print(f"HTTP {out}")

# 5. Row counts per table
print("=== TABLE ROW COUNTS ===")
q = (
    "SELECT 'output_types', count(*) FROM output_types UNION ALL "
    "SELECT 'automation_actions', count(*) FROM automation_actions UNION ALL "
    "SELECT 'models', count(*) FROM models UNION ALL "
    "SELECT 'prompts', count(*) FROM prompts UNION ALL "
    "SELECT 'source_files', count(*) FROM source_files UNION ALL "
    "SELECT 'source_types', count(*) FROM source_types UNION ALL "
    "SELECT 'projects', count(*) FROM projects UNION ALL "
    "SELECT 'automation_jobs', count(*) FROM automation_jobs UNION ALL "
    "SELECT 'processed_outputs', count(*) FROM processed_outputs UNION ALL "
    "SELECT 'cleaned_outputs', count(*) FROM cleaned_outputs UNION ALL "
    "SELECT 'job_batches', count(*) FROM job_batches UNION ALL "
    "SELECT 'datasets', count(*) FROM datasets UNION ALL "
    "SELECT 'training_jobs', count(*) FROM training_jobs UNION ALL "
    "SELECT 'trained_models', count(*) FROM trained_models UNION ALL "
    "SELECT 'benchmark_sessions', count(*) FROM benchmark_sessions UNION ALL "
    "SELECT 'feedback_logs', count(*) FROM feedback_logs UNION ALL "
    "SELECT 'service_call_logs', count(*) FROM service_call_logs;"
)
out, err = run(f'{DB} "{q}"')
print(out)

# 6. Existing models
print("=== REGISTERED MODELS ===")
out, err = run(f'{DB} "SELECT id, code, COALESCE(name_fa,\'-\'), COALESCE(provider,\'-\'), COALESCE(model_type,\'-\'), COALESCE(version,\'-\'), is_active FROM models ORDER BY id;"')
print(out)

# 7. Existing automation actions
print("=== AUTOMATION ACTIONS ===")
out, err = run(f'{DB} "SELECT id, code, COALESCE(name_fa,\'-\'), COALESCE(action_category,\'-\'), input_file_types::text, output_type_id, requires_prompt, is_batchable, is_active FROM automation_actions ORDER BY id;"')
print(out)

# 8. Existing prompts
print("=== PROMPTS ===")
out, err = run(f'{DB} "SELECT id, family_id, name, version, prompt_type, target_output_type_id, target_action_id, is_active FROM prompts ORDER BY id;"')
print(out)

# 9. Existing output types
print("=== OUTPUT TYPES ===")
out, err = run(f'{DB} "SELECT id, code, COALESCE(name_fa,\'-\'), COALESCE(output_format,\'-\'), supports_chunk, is_active FROM output_types ORDER BY id;"')
print(out)

# 10. Existing projects
print("=== PROJECTS ===")
out, err = run(f'{DB} "SELECT id, name, COALESCE(description,\'-\'), is_active FROM projects ORDER BY id;"')
print(out)

# 11. API keys
print("=== API KEYS ===")
out, err = run(f'{DB} "SELECT id, name, is_active, last_used_at FROM api_keys ORDER BY id;"')
print(out)

# 12. Source files
print("=== SOURCE FILES ===")
out, err = run(f'{DB} "SELECT id, COALESCE(external_ref,\'-\'), file_type, COALESCE(original_filename,\'-\'), file_size_bytes, processing_status, is_latest FROM source_files ORDER BY created_at DESC LIMIT 10;"')
print(out)

# 13. Source types
print("=== SOURCE TYPES ===")
out, err = run(f'{DB} "SELECT id, code, COALESCE(label_fa,\'-\'), is_active FROM source_types ORDER BY id;"')
print(out)

# 14. Job batches
print("=== JOB BATCHES ===")
out, err = run(f'{DB} "SELECT id, COALESCE(name,\'-\'), status, created_at FROM job_batches ORDER BY created_at DESC LIMIT 10;"')
print(out)

ssh.close()
print("\n=== DONE ===")

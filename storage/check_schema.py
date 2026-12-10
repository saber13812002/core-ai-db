import paramiko

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('172.30.0.133', port=22, username='saber', timeout=25, allow_agent=True, look_for_keys=True)

tables = [
    'source_files', 'processed_outputs', 'cleaned_outputs',
    'service_call_logs', 'datasets', 'model_benchmark_metrics',
    'model_evaluations', 'automation_jobs', 'trained_models',
    'human_ground_truth', 'feedback_logs', 'vector_collections',
    'vector_collection_items', 'integration_events', 'api_keys',
    'model_releases', 'benchmark_results', 'benchmark_sessions',
]

for t in tables:
    cmd = f"docker exec core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -Atc \"SELECT column_name || ' ' || data_type FROM information_schema.columns WHERE table_name='{t}' ORDER BY ordinal_position;\""
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=30)
    out = stdout.read().decode().strip()
    err = stderr.read().decode().strip()
    print(f'=== {t} ===')
    print(out if out else f'(empty) {err}')
    print()

ssh.close()

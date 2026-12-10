"""Check all table row counts + key reference data."""
import paramiko

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('172.30.0.133', username='saber', key_filename='C:/Users/s.tabatabaei/.ssh/id_ed25519')

def run_sql(q):
    sftp = ssh.open_sftp()
    sftp.open('/tmp/chk.sql', 'w').write(q)
    sftp.close()
    stdin, stdout, stderr = ssh.exec_command(
        'docker cp /tmp/chk.sql core-ai-db-staging-db-1:/tmp/chk.sql && docker exec core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -At -f /tmp/chk.sql 2>&1',
        timeout=30)
    return stdout.read().decode('utf-8', errors='replace').strip()

# Row counts for all business tables
print("=== TABLE ROW COUNTS ===")
tables = ['api_keys','automation_actions','automation_flows','automation_jobs','benchmark_results',
          'benchmark_sessions','cleaned_outputs','dataset_items','datasets','feedback_logs',
          'human_ground_truth','integration_events','job_batches','metadata_schemas',
          'model_benchmark_metrics','model_evaluations','model_releases','models','output_types',
          'processed_outputs','projects','prompts','release_reports','service_call_logs',
          'service_registry','source_files','source_types','trained_models','training_jobs',
          'vector_collection_items','vector_collections']
for t in tables:
    count = run_sql(f"SELECT count(*) FROM {t};")
    print(f"  {t}: {count}")

print("\n=== SOURCE TYPES ===")
print(run_sql("SELECT id, code, label_fa FROM source_types ORDER BY id;"))

print("\n=== OUTPUT TYPES ===")
print(run_sql("SELECT id, code, name_fa, output_format FROM output_types ORDER BY id;"))

print("\n=== AUTOMATION ACTIONS ===")
print(run_sql("SELECT id, code, name_fa, input_file_types::text, output_type_id, requires_prompt FROM automation_actions ORDER BY id;"))

print("\n=== MODELS ===")
print(run_sql("SELECT id, code, name_fa, provider, model_type, version, is_active FROM models ORDER BY id;"))

print("\n=== PROJECTS ===")
print(run_sql("SELECT id, name, description FROM projects ORDER BY id;"))

print("\n=== METADATA SCHEMAS ===")
print(run_sql("SELECT id, name, scope, is_active FROM metadata_schemas WHERE is_active=true ORDER BY id;"))

print("\n=== SERVICE REGISTRY ===")
print(run_sql("SELECT id, name, service_type, base_url, is_active, health_status FROM service_registry ORDER BY id;"))

print("\n=== DATASETS ===")
print(run_sql("SELECT id, name, purpose, target_model_type, status, total_items, train_count, validation_count, test_count, version_number FROM datasets ORDER BY created_at;"))

print("\n=== TRAINING JOBS ===")
print(run_sql("SELECT id, dataset_id, base_model_code, status, progress_percent, actual_cost_usd, error_message FROM training_jobs ORDER BY created_at;"))

print("\n=== TRAINED MODELS ===")
print(run_sql("SELECT id, name, version, model_type, base_model_code, service_endpoint, status FROM trained_models ORDER BY created_at;"))

print("\n=== BENCHMARK SESSIONS ===")
print(run_sql("SELECT id, name, benchmark_type, status, total_items, processed_items FROM benchmark_sessions ORDER BY created_at;"))

print("\n=== BENCHMARK RESULTS ===")
print(run_sql("SELECT id, benchmark_session_id, overall_score, quality_rate, improvement_percent, is_candidate_better, human_validated FROM benchmark_results ORDER BY created_at;"))

print("\n=== MODEL EVALUATIONS ===")
print(run_sql("SELECT id, trained_model_id, evaluation_type, overall_score, improvement_percent, is_better_than_baseline FROM model_evaluations ORDER BY created_at;"))

print("\n=== MODEL RELEASES ===")
print(run_sql("SELECT id, trained_model_id, version, status, deployed_at, retired_at FROM model_releases ORDER BY created_at;"))

print("\n=== FEEDBACK LOGS ===")
print(run_sql("SELECT id, source_file_id, feedback_type, comment FROM feedback_logs ORDER BY created_at;"))

print("\n=== HUMAN GROUND TRUTH ===")
print(run_sql("SELECT id, source_file_id, output_type_id, confidence_level, approved_by FROM human_ground_truth ORDER BY created_at;"))

print("\n=== VECTOR COLLECTIONS ===")
print(run_sql("SELECT id, name, vector_db, status, total_items FROM vector_collections ORDER BY created_at;"))

print("\n=== VIEWS ===")
print(run_sql("SELECT 'v_latest_outputs: '||count(*) FROM v_latest_outputs;"))
print(run_sql("SELECT 'v_execution_matrix: '||count(*) FROM v_execution_matrix;"))
print(run_sql("SELECT 'v_benchmark_comparison: '||count(*) FROM v_benchmark_comparison;"))

print("\n=== INTEGRATION EVENTS ===")
print(run_sql("SELECT id, reference_type, reference_id, event_type FROM integration_events ORDER BY received_at;"))

print("\n=== PROMPTS (all) ===")
print(run_sql("SELECT id, family_id, name, version, prompt_type, purpose FROM prompts WHERE deleted_at IS NULL ORDER BY created_at;"))

ssh.close()
print("\nDone.")

#!/usr/bin/env python3
"""Final spot-check verification of key E2E records."""
import sys, paramiko, os
sys.stdout.reconfigure(encoding='utf-8')

SSH_KEY = os.path.expanduser(r'C:\Users\s.tabatabaei\.ssh\id_ed25519')
SERVER = '172.30.0.133'
USER = 'saber'
DOCKER = 'core-ai-db-staging-db-1'
DB_USER = 'core_ai'
DB_NAME = 'core_ai_db_staging'

def psql(ssh, query):
    cmd = f'docker exec {DOCKER} psql -U {DB_USER} -d {DB_NAME} -Atc "{query}"'
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=15)
    out = stdout.read().decode('utf-8', errors='replace')
    err = stderr.read().decode('utf-8', errors='replace')
    return out.strip(), err.strip()

def main():
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(SERVER, username=USER, key_filename=SSH_KEY, timeout=15)
    print('Connected to %s\n' % SERVER)

    checks = [
        ('US1.5: file2 metadata fields',
         "SELECT metadata->>'date', metadata->>'city', metadata->>'speaker' FROM source_files WHERE id='839bf2bd-dd4e-4a86-9ec4-e824125f67be'"),
        ('US1.5: human correction persisted',
         "SELECT human_approved, LEFT(human_correction_note, 60) FROM source_files WHERE id='839bf2bd-dd4e-4a86-9ec4-e824125f67be'"),
        ('US2.2: 100-job batch count',
         "SELECT COUNT(*) FROM automation_jobs WHERE batch_id='5be99ae3-f818-48e8-babe-ac4319442c95'"),
        ('US2.4: inbox alert event',
         "SELECT event_type, payload->>'title' FROM integration_events WHERE event_type='inbox_alert'"),
        ('US3.6: book v1 -> v2 lineage',
         "SELECT id, version_number, is_latest, LEFT(COALESCE(superseded_by_id::text,'NULL'),36) FROM processed_outputs WHERE id IN ('bbbe4eb3-003c-4df6-adcc-4529a78ce54c','84902ba3-dbda-412e-9046-9f89d76212ab') ORDER BY version_number"),
        ('US4.2: audio chunk_ref (timestamp)',
         "SELECT chunk_ref FROM vector_collection_items WHERE vector_collection_id='6a0522cb-d80e-4ebc-8e57-5f43ef6ec104' LIMIT 1"),
        ('US4.2: book chunk_ref (page)',
         "SELECT chunk_ref FROM vector_collection_items WHERE vector_collection_id='771f52bd-89e7-499d-8635-0b569d258892' LIMIT 1"),
        ('US5.3: NLO podcast output',
         "SELECT po.output_type_id, po.content_type, LEFT(po.content_summary, 60) FROM processed_outputs po WHERE po.id='2dc98ca4-648d-445d-80fc-ea00bfc32680'"),
        ('US5.4: NLO media_ready event',
         "SELECT event_type, payload->>'media_type' FROM integration_events WHERE event_type='media_ready'"),
        ('US6.2: dataset splits',
         "SELECT split, COUNT(*) FROM dataset_items WHERE dataset_id='d8183035-3d57-4fb4-862e-a97a606f7be3' GROUP BY split ORDER BY split"),
        ('US6.3: training job -> model',
         "SELECT tj.status, tm.name, tm.status AS model_status FROM training_jobs tj JOIN trained_models tm ON tm.training_job_id=tj.id WHERE tj.id='4cae7e67-871e-45be-8a3e-05e521af1c48'"),
        ('US6.4: benchmark results',
         "SELECT model_name, average_score FROM v_benchmark_comparison"),
        ('US6.5: model evaluation',
         "SELECT evaluator_type, overall_score, verdict FROM model_evaluations WHERE id='e7b04e8b-5fc9-4a92-a437-c3a06ff2663a'"),
        ('US7.3: orphan check (all)',
         "SELECT 'orphan_automation_jobs' AS chk, COUNT(*) FROM automation_jobs aj LEFT JOIN job_batches jb ON aj.batch_id=jb.id WHERE jb.id IS NULL UNION ALL SELECT 'orphan_processed_outputs', COUNT(*) FROM processed_outputs po LEFT JOIN automation_jobs aj ON po.job_id=aj.id WHERE aj.id IS NULL UNION ALL SELECT 'orphan_cleaned_outputs', COUNT(*) FROM cleaned_outputs co LEFT JOIN processed_outputs po ON co.processed_output_id=po.id WHERE po.id IS NULL UNION ALL SELECT 'orphan_vci', COUNT(*) FROM vector_collection_items vci LEFT JOIN vector_collections vc ON vci.vector_collection_id=vc.id WHERE vc.id IS NULL UNION ALL SELECT 'orphan_dataset_items', COUNT(*) FROM dataset_items di LEFT JOIN datasets ds ON di.dataset_id=ds.id WHERE ds.id IS NULL UNION ALL SELECT 'orphan_benchmark_results', COUNT(*) FROM benchmark_results br LEFT JOIN benchmark_sessions bs ON br.benchmark_session_id=bs.id WHERE bs.id IS NULL UNION ALL SELECT 'orphan_model_evaluations', COUNT(*) FROM model_evaluations me LEFT JOIN trained_models tm ON me.trained_model_id=tm.id WHERE tm.id IS NULL"),
        ('US7.4: v_execution_matrix rows',
         "SELECT COUNT(*) FROM v_execution_matrix"),
        ('US7.4: v_latest_outputs rows',
         "SELECT COUNT(*) FROM v_latest_outputs"),
        ('Total records across all tables',
         "SELECT 'source_files='||COUNT(*) FROM source_files UNION ALL SELECT 'job_batches='||COUNT(*) FROM job_batches UNION ALL SELECT 'automation_jobs='||COUNT(*) FROM automation_jobs UNION ALL SELECT 'processed_outputs='||COUNT(*) FROM processed_outputs UNION ALL SELECT 'cleaned_outputs='||COUNT(*) FROM cleaned_outputs UNION ALL SELECT 'integration_events='||COUNT(*) FROM integration_events UNION ALL SELECT 'feedback_logs='||COUNT(*) FROM feedback_logs UNION ALL SELECT 'service_call_logs='||COUNT(*) FROM service_call_logs UNION ALL SELECT 'vector_collections='||COUNT(*) FROM vector_collections UNION ALL SELECT 'vector_collection_items='||COUNT(*) FROM vector_collection_items UNION ALL SELECT 'datasets='||COUNT(*) FROM datasets UNION ALL SELECT 'dataset_items='||COUNT(*) FROM dataset_items UNION ALL SELECT 'human_ground_truth='||COUNT(*) FROM human_ground_truth UNION ALL SELECT 'training_jobs='||COUNT(*) FROM training_jobs UNION ALL SELECT 'trained_models='||COUNT(*) FROM trained_models UNION ALL SELECT 'benchmark_sessions='||COUNT(*) FROM benchmark_sessions UNION ALL SELECT 'benchmark_results='||COUNT(*) FROM benchmark_results UNION ALL SELECT 'model_evaluations='||COUNT(*) FROM model_evaluations UNION ALL SELECT 'prompts='||COUNT(*) FROM prompts UNION ALL SELECT 'metadata_schemas='||COUNT(*) FROM metadata_schemas UNION ALL SELECT 'service_registry='||COUNT(*) FROM service_registry"),
    ]

    for name, query in checks:
        out, err = psql(ssh, query)
        print(f'--- {name} ---')
        if err:
            print(f'  ERROR: {err}')
        else:
            for line in out.split('\n'):
                if line.strip():
                    print(f'  {line}')
        print()

    ssh.close()
    print('Done.')

if __name__ == '__main__':
    main()

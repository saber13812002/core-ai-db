\echo '===== QUERY 1: Source file full row ====='
SELECT * FROM source_files WHERE id = '62ea47ae-a79f-49ab-9dd0-56af1d3bd4af';

\echo '===== QUERY 2: Job batch full row ====='
SELECT * FROM job_batches WHERE id = '81c4ed15-d581-452d-9234-834c8246ec6f';

\echo '===== QUERY 3: All jobs with full detail ====='
SELECT 'JOB|' || j.id || '|' || j.batch_id || '|' || j.source_file_id || '|' || j.action_id || '|' || COALESCE(j.model_id::text,'NULL') || '|' || COALESCE(j.prompt_id::text,'NULL') || '|' || COALESCE(j.cleaning_prompt_id::text,'NULL') || '|' || COALESCE(j.parent_job_id::text,'NULL') || '|' || COALESCE(j.rerun_of_job_id::text,'NULL') || '|' || j.status || '|' || j.priority || '|' || j.progress_percent || '|' || COALESCE(j.estimated_cost_usd::text,'NULL') || '|' || COALESCE(j.actual_cost_usd::text,'NULL') || '|' || COALESCE(j.estimated_duration_sec::text,'NULL') || '|' || COALESCE(j.actual_duration_sec::text,'NULL') || '|' || COALESCE(j.token_count::text,'NULL') || '|' || COALESCE(j.service_id::text,'NULL') || '|' || COALESCE(j.external_job_id::text,'NULL') || '|' || COALESCE(j.error_message::text,'NULL') || '|' || j.retry_count || '|' || j.max_retries || '|' || j.queued_at || '|' || COALESCE(j.started_at::text,'NULL') || '|' || COALESCE(j.completed_at::text,'NULL') || '|' || j.created_at || '|' || COALESCE(j.created_by::text,'NULL') || '|' || j.source || '|' || j.is_automatic || '|' || COALESCE(j.request_payload::text,'NULL') || '|' || COALESCE(j.response_payload::text,'NULL') FROM automation_jobs j WHERE j.batch_id = '81c4ed15-d581-452d-9234-834c8246ec6f' ORDER BY j.created_at;

\echo '===== QUERY 4: All processed outputs full detail ====='
SELECT 'POUT|' || o.id || '|' || o.job_id || '|' || o.source_file_id || '|' || o.output_type_id || '|' || o.action_id || '|' || COALESCE(o.model_id::text,'NULL') || '|' || COALESCE(o.prompt_id::text,'NULL') || '|' || COALESCE(o.content_hash::text,'NULL') || '|' || COALESCE(o.token_count::text,'NULL') || '|' || COALESCE(o.char_count::text,'NULL') || '|' || COALESCE(o.quality_score::text,'NULL') || '|' || o.version_number || '|' || o.is_latest || '|' || COALESCE(o.is_human_approved::text,'NULL') || '|' || COALESCE(o.processing_metadata::text,'NULL') || '|' || COALESCE(o.storage_path::text,'NULL') || '|' || COALESCE(o.chunk_refs::text,'NULL') FROM processed_outputs o WHERE o.source_file_id = '62ea47ae-a79f-49ab-9dd0-56af1d3bd4af' ORDER BY o.created_at;

\echo '===== QUERY 5: All cleaned outputs full detail ====='
SELECT 'COUT|' || c.id || '|' || c.processed_output_id || '|' || c.source_file_id || '|' || c.cleaning_prompt_id || '|' || COALESCE(c.model_id::text,'NULL') || '|' || COALESCE(c.content_hash::text,'NULL') || '|' || c.cleaning_type || '|' || COALESCE(c.quality_score::text,'NULL') || '|' || c.version_number || '|' || c.is_latest || '|' || COALESCE(c.is_human_approved::text,'NULL') || '|' || COALESCE(c.processing_metadata::text,'NULL') || '|' || COALESCE(c.storage_path::text,'NULL') FROM cleaned_outputs c WHERE c.source_file_id = '62ea47ae-a79f-49ab-9dd0-56af1d3bd4af' ORDER BY c.created_at;

\echo '===== QUERY 6: All prompts full detail ====='
SELECT 'PROMPT|' || p.id || '|' || p.family_id || '|' || p.name || '|' || p.version || '|' || p.prompt_type || '|' || COALESCE(p.purpose::text,'NULL') || '|' || COALESCE(p.target_output_type_id::text,'NULL') || '|' || COALESCE(p.target_action_id::text,'NULL') || '|' || COALESCE(p.parent_prompt_id::text,'NULL') || '|' || p.is_active || '|' || COALESCE(p.tags::text,'NULL') || '|' || COALESCE(p.metadata::text,'NULL') FROM prompts p WHERE p.deleted_at IS NULL ORDER BY p.created_at;

\echo '===== QUERY 7: Token/cost/duration reconciliation ====='
SELECT 'RECON|' || COALESCE(sum(j.token_count)::text, 'NULL') || '|' || COALESCE(sum(j.actual_cost_usd)::text, 'NULL') || '|' || COALESCE(sum(j.actual_duration_sec)::text, 'NULL') || '|' || COALESCE(sum(j.estimated_cost_usd)::text, 'NULL') || '|' || COALESCE(sum(j.estimated_duration_sec)::text, 'NULL') FROM automation_jobs j WHERE j.batch_id = '81c4ed15-d581-452d-9234-834c8246ec6f';

\echo '===== QUERY 8: Individual job token/cost/duration ====='
SELECT 'JOB_METRIC|' || j.id || '|' || COALESCE(j.token_count::text,'NULL') || '|' || COALESCE(j.actual_cost_usd::text,'NULL') || '|' || COALESCE(j.actual_duration_sec::text,'NULL') || '|' || COALESCE(j.estimated_cost_usd::text,'NULL') || '|' || COALESCE(j.estimated_duration_sec::text,'NULL') FROM automation_jobs j WHERE j.batch_id = '81c4ed15-d581-452d-9234-834c8246ec6f' ORDER BY j.created_at;

\echo '===== QUERY 9: Reference: all models ====='
SELECT 'MODEL|' || id || '|' || code || '|' || COALESCE(name_fa::text,'NULL') || '|' || COALESCE(provider::text,'NULL') || '|' || COALESCE(model_type::text,'NULL') || '|' || COALESCE(version::text,'NULL') || '|' || is_active || '|' || COALESCE(endpoint::text,'NULL') FROM models ORDER BY id;

\echo '===== QUERY 10: Reference: all automation_actions ====='
SELECT 'ACTION|' || id || '|' || code || '|' || COALESCE(name_fa::text,'NULL') || '|' || COALESCE(action_category::text,'NULL') || '|' || input_file_types::text || '|' || COALESCE(output_type_id::text,'NULL') || '|' || requires_prompt || '|' || is_batchable || '|' || is_active FROM automation_actions ORDER BY id;

\echo '===== QUERY 11: Reference: all output_types ====='
SELECT 'OUTTYPE|' || id || '|' || code || '|' || COALESCE(name_fa::text,'NULL') || '|' || COALESCE(output_format::text,'NULL') || '|' || supports_chunk || '|' || is_active FROM output_types ORDER BY id;

\echo '===== QUERY 12: Reference: all source_types ====='
SELECT 'SRCTYPE|' || id || '|' || code || '|' || COALESCE(label_fa::text,'NULL') FROM source_types ORDER BY id;

\echo '===== QUERY 13: Reference: all projects ====='
SELECT 'PROJECT|' || id || '|' || name || '|' || COALESCE(description::text,'NULL') || '|' || is_active FROM projects ORDER BY id;

\echo '===== QUERY 14: Reference: service_registry ====='
SELECT 'SERVICE|' || id || '|' || name || '|' || service_type || '|' || COALESCE(base_url::text,'NULL') || '|' || is_active || '|' || health_status FROM service_registry ORDER BY id;

\echo '===== QUERY 15: Reference: automation_flows ====='
SELECT 'FLOW|' || id || '|' || name || '|' || platform || '|' || COALESCE(platform_flow_id::text,'NULL') || '|' || COALESCE(input_file_types::text,'NULL') || '|' || COALESCE(output_type_id::text,'NULL') || '|' || COALESCE(action_id::text,'NULL') || '|' || is_active FROM automation_flows ORDER BY id;

\echo '===== QUERY 16: Views ====='
SELECT 'VIEW_LATEST|' || count(*) || ' rows' FROM v_latest_outputs;
SELECT 'VIEW_MATRIX|' || count(*) || ' rows' FROM v_execution_matrix;
SELECT 'VIEW_BENCH|' || count(*) || ' rows' FROM v_benchmark_comparison;

\echo '===== QUERY 17: v_execution_matrix rows for our file ====='
SELECT 'MATRIX|' || source_file_id || '|' || file_ref || '|' || file_type || '|' || action_id || '|' || action_code || '|' || model_id || '|' || model_code || '|' || COALESCE(prompt_id::text,'NULL') || '|' || COALESCE(prompt_name::text,'NULL') || '|' || output_id || '|' || COALESCE(quality_score::text,'NULL') || '|' || is_latest || '|' || is_human_approved || '|' || job_status FROM v_execution_matrix WHERE source_file_id = '62ea47ae-a79f-49ab-9dd0-56af1d3bd4af' ORDER BY action_code;

\echo '===== QUERY 18: v_latest_outputs rows for our file ====='
SELECT 'LATEST|' || id || '|' || job_id || '|' || source_file_id || '|' || output_type_id || '|' || action_id || '|' || model_id || '|' || COALESCE(quality_score::text,'NULL') || '|' || is_latest || '|' || version_number FROM v_latest_outputs WHERE source_file_id = '62ea47ae-a79f-49ab-9dd0-56af1d3bd4af' ORDER BY output_type_id;

\echo '===== QUERY 19: Orphaned records / FK violations ====='
SELECT 'ORPHAN_JOB|' || count(*) FROM automation_jobs WHERE source_file_id NOT IN (SELECT id FROM source_files);
SELECT 'ORPHAN_POUT|' || count(*) FROM processed_outputs WHERE source_file_id NOT IN (SELECT id FROM source_files);
SELECT 'ORPHAN_COUT|' || count(*) FROM cleaned_outputs WHERE source_file_id NOT IN (SELECT id FROM source_files);
SELECT 'ORPHAN_POUT_JOB|' || count(*) FROM processed_outputs WHERE job_id NOT IN (SELECT id FROM automation_jobs);
SELECT 'ORPHAN_COUT_PO|' || count(*) FROM cleaned_outputs WHERE processed_output_id NOT IN (SELECT id FROM processed_outputs);
SELECT 'JOB_NO_PARENT|' || count(*) || ' (expected: jobs with parent_job_id set)' FROM automation_jobs WHERE batch_id = '81c4ed15-d581-452d-9234-834c8246ec6f' AND parent_job_id IS NOT NULL;
SELECT 'JOB_WITH_PARENT|' || count(*) || ' (expected: root jobs)' FROM automation_jobs WHERE batch_id = '81c4ed15-d581-452d-9234-834c8246ec6f' AND parent_job_id IS NULL;

\echo '===== QUERY 20: Content text lengths ====='
SELECT 'CONTENT_LEN|' || id || '|' || output_type_id || '|' || length(content_text) || ' chars' FROM processed_outputs WHERE source_file_id = '62ea47ae-a79f-49ab-9dd0-56af1d3bd4af' ORDER BY created_at;
SELECT 'COUT_CONTENT_LEN|' || id || '|' || length(content_text) || ' chars' FROM cleaned_outputs WHERE source_file_id = '62ea47ae-a79f-49ab-9dd0-56af1d3bd4af' ORDER BY created_at;

\echo '===== QUERY 21: Empty tables check ====='
SELECT 'EMPTY_CHECK|' || table_name || '|' || count(*) FROM (SELECT 'metadata_schemas' as table_name FROM metadata_schemas UNION ALL SELECT 'datasets' FROM datasets UNION ALL SELECT 'dataset_items' FROM dataset_items UNION ALL SELECT 'training_jobs' FROM training_jobs UNION ALL SELECT 'trained_models' FROM trained_models UNION ALL SELECT 'model_evaluations' FROM model_evaluations UNION ALL SELECT 'benchmark_sessions' FROM benchmark_sessions UNION ALL SELECT 'benchmark_results' FROM benchmark_results UNION ALL SELECT 'human_ground_truth' FROM human_ground_truth UNION ALL SELECT 'feedback_logs' FROM feedback_logs UNION ALL SELECT 'vector_collections' FROM vector_collections UNION ALL SELECT 'vector_collection_items' FROM vector_collection_items UNION ALL SELECT 'integration_events' FROM integration_events UNION ALL SELECT 'service_call_logs' FROM service_call_logs) t GROUP BY table_name ORDER BY table_name;

\echo '===== QUERY 22: API keys ====='
SELECT 'APIKEY|' || id || '|' || name || '|' || is_active || '|' || COALESCE(scopes::text,'NULL') FROM api_keys WHERE is_active = true ORDER BY name;

\echo '===== QUERY 23: Gap check for audio pipeline actions ====='
SELECT 'GAP_CHECK|' || code || '|' || COALESCE(output_type_id::text,'NULL') FROM automation_actions WHERE code IN ('generate-srt','correct-srt','extract-full-text','correct-full-text','summarize-fa','summarize-en');

\echo '===== QUERY 24: Prompt-to-action linkage integrity ====='
SELECT 'PROMPT_LINK|' || p.name || '|' || COALESCE(p.target_action_id::text,'NULL') || '|' || COALESCE(aa.code::text,'NULL') || '|' || COALESCE(p.target_output_type_id::text,'NULL') || '|' || COALESCE(ot.code::text,'NULL') FROM prompts p LEFT JOIN automation_actions aa ON p.target_action_id = aa.id LEFT JOIN output_types ot ON p.target_output_type_id = ot.id WHERE p.purpose = 'Audio pipeline' AND p.deleted_at IS NULL ORDER BY p.name;

\echo '===== QUERY 21: Empty tables check ====='
SELECT 'EMPTY_CHECK|' || t.table_name || '|' || t.cnt FROM (
  SELECT 'metadata_schemas' as table_name, (SELECT count(*) FROM metadata_schemas) as cnt
  UNION ALL SELECT 'datasets', (SELECT count(*) FROM datasets)
  UNION ALL SELECT 'dataset_items', (SELECT count(*) FROM dataset_items)
  UNION ALL SELECT 'training_jobs', (SELECT count(*) FROM training_jobs)
  UNION ALL SELECT 'trained_models', (SELECT count(*) FROM trained_models)
  UNION ALL SELECT 'model_evaluations', (SELECT count(*) FROM model_evaluations)
  UNION ALL SELECT 'benchmark_sessions', (SELECT count(*) FROM benchmark_sessions)
  UNION ALL SELECT 'benchmark_results', (SELECT count(*) FROM benchmark_results)
  UNION ALL SELECT 'human_ground_truth', (SELECT count(*) FROM human_ground_truth)
  UNION ALL SELECT 'feedback_logs', (SELECT count(*) FROM feedback_logs)
  UNION ALL SELECT 'vector_collections', (SELECT count(*) FROM vector_collections)
  UNION ALL SELECT 'vector_collection_items', (SELECT count(*) FROM vector_collection_items)
  UNION ALL SELECT 'integration_events', (SELECT count(*) FROM integration_events)
  UNION ALL SELECT 'service_call_logs', (SELECT count(*) FROM service_call_logs)
) t ORDER BY t.table_name;

SELECT 'prompts' as t, count(*) FROM prompts
UNION ALL SELECT 'source_files', count(*) FROM source_files
UNION ALL SELECT 'automation_jobs', count(*) FROM automation_jobs
UNION ALL SELECT 'processed_outputs', count(*) FROM processed_outputs
UNION ALL SELECT 'cleaned_outputs', count(*) FROM cleaned_outputs
UNION ALL SELECT 'job_batches', count(*) FROM job_batches
UNION ALL SELECT 'metadata_schemas', count(*) FROM metadata_schemas
UNION ALL SELECT 'api_keys', count(*) FROM api_keys
ORDER BY 1;

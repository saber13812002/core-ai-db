# Scenario 3: Integrated E2E — RAG / LLMHub / NLO / Dataset / FineTuning / Benchmarking

**Date:** 2026-12-11  
**Environment:** core-ai-db staging (`172.30.0.133`)  
**API:** `http://172.30.0.133:8160/api/v1`  
**DB:** `core_ai_db_staging` in container `core-ai-db-staging-db-1`  
**API Key:** `sk_live_REDACTED`  
**Anchor Audio:** `62ea47ae-a79f-49ab-9dd0-56af1d3bd4af` (mesbah_mabaheth_fa_lesson01_part01.mp3)

---

## Part 1: Vector Collections & RAG Attribution

### Created Records

| Table | ID | Details | HTTP |
|-------|-----|---------|------|
| vector_collections | `01a26454-8955-7292-93ec-fb3fdf8d750b` | SC3-Audio-RAG (pgvector, status=ready, total_items=2) | 201→200 |
| vector_collection_items | `01a26454-a6a5-7011-b34c-064f276c5ce2` | Audio seg 1: 01:23-02:45 (83s-165s) | 201 |
| vector_collection_items | `01a26454-a6c0-7046-ad5a-b0bf1825d4a6` | Audio seg 2: 02:45-04:10 (165s-250s) | 201 |

### API Proof
```bash
# Create collection
curl -X POST -H 'X-API-Key: sk_live_REDACTED' \
  -H 'Content-Type: application/json' --data-binary @/tmp/payload_vc_audio.json \
  http://172.30.0.133:8160/api/v1/vector-collections
# → HTTP 201, id: 01a26454-8955-7292-93ec-fb3fdf8d750b

# Add audio segment 1
curl -X POST -H 'X-API-Key: sk_live_REDACTED' \
  -H 'Content-Type: application/json' --data-binary @/tmp/payload_vc_item_audio.json \
  http://172.30.0.133:8160/api/v1/vector-collections/01a26454-8955-7292-93ec-fb3fdf8d750b/items
# → HTTP 201, id: 01a26454-a6a5-7011-b34c-064f276c5ce2
# chunk_ref: {"type":"audio","start_timestamp":"01:23","end_timestamp":"02:45","start_seconds":83,"end_seconds":165}
```

### DB Proof (audio min/sec attribution)
```sql
SELECT vci.id, sf.original_filename,
       vci.chunk_ref->>'type' AS type,
       vci.chunk_ref->>'start_timestamp' AS start_ts,
       vci.chunk_ref->>'end_timestamp' AS end_ts,
       vci.chunk_ref->>'start_seconds' AS start_sec,
       vci.chunk_ref->>'end_seconds' AS end_sec
FROM vector_collection_items vci
JOIN source_files sf ON sf.id = vci.source_file_id
WHERE vci.vector_collection_id = '01a26454-8955-7292-93ec-fb3fdf8d750b';

-- seg1: type=audio, 01:23-02:45, 83-165s ✓
-- seg2: type=audio, 02:45-04:10, 165-250s ✓
```

---

## Part 2: LLMHub Service Calls + Feedback

### Existing Service
- **LLMHub:** id=20, service_type=llm-gateway, base_url=http://llmhub.internal:9090, health_status=healthy, is_active=true

### Created Records

| Table | ID | Details | HTTP |
|-------|-----|---------|------|
| service_call_logs | 25 | LLMHub→deepseek-chat-v3, /chat/completions, 1842ms, HTTP 200 | 201 |
| service_call_logs | 26 | LLMHub→gpt-4o, /chat/completions, 2310ms, HTTP 200 | 201 |
| feedback_logs | 40 | like (model 1, segment 01:23-02:45) | 201 |
| feedback_logs | 41 | dislike (model 2, segment 02:45-04:10) | 201 |
| feedback_logs | 42 | correction (model 1, suggestion: improve_persian_terminology) | 201 |

### API Proof
```bash
# Service call 1
curl -X POST -H 'X-API-Key: sk_live_REDACTED' \
  -H 'Content-Type: application/json' --data-binary @/tmp/payload_svc_call1.json \
  http://172.30.0.133:8160/api/v1/service-call-logs
# → HTTP 201, id: 25, service_id=20 (LLMHub)

# Feedback like
curl -X POST -H 'X-API-Key: sk_live_REDACTED' \
  -H 'Content-Type: application/json' --data-binary @/tmp/payload_fb_like.json \
  http://172.30.0.133:8160/api/v1/feedbacks
# → HTTP 201, id: 40
```

### DB Proof
```sql
SELECT id, service_id, sr.name AS service_name, endpoint, http_status, duration_ms
FROM service_call_logs scl
JOIN service_registry sr ON sr.id = scl.service_id
WHERE scl.id IN (25, 26);
-- 2 rows: LLMHub, both HTTP 200

SELECT id, feedback_type, model_id, m.code AS model_code, context->>'segment' AS seg
FROM feedback_logs fl
LEFT JOIN models m ON m.id = fl.model_id
WHERE fl.id IN (40, 41, 42);
-- like(deepseek-chat-v3, 01:23-02:45), dislike(gpt-4o, 02:45-04:10), correction(deepseek-chat-v3)
```

### Gap
- `feedback_type` enum: `like, dislike, correction, flag` — **"comment" NOT valid** (422)

---

## Part 3: NLO Media Generation + Lineage + integration_events

### Existing Service
- **NLO:** id=21, service_type=audio-podcast, base_url=http://nlo.internal:9091, health_status=healthy

### Created Records

| Table | ID | Details | HTTP |
|-------|-----|---------|------|
| job_batches | `01a26455-df71-7145-856d-515040f1ae58` | SC3-NLO-Media-Batch | 201 |
| automation_jobs | `01a26456-0a56-736a-86a7-1caf4e72feb9` | NLO job (action 10, model 3, quality 90.50) | 201 |
| processed_outputs | `01a26456-3c38-7206-9c29-536e43f69967` | NLO podcast (audio-summary, chunk_refs 01:23-02:45) | 201 |
| integration_events | 27 | NLO media_ready → output 01a26456-3c38-7206-9c29-536e43f69967 | 201 |

### API Proof
```bash
# NLO job
curl -X POST -H 'X-API-Key: sk_live_REDACTED' \
  -H 'Content-Type: application/json' --data-binary @/tmp/payload_nlo_job2.json \
  http://172.30.0.133:8160/api/v1/jobs
# → HTTP 201, id: 01a26456-0a56-736a-86a7-1caf4e72feb9

# Integration event (media_ready)
curl -X POST -H 'X-API-Key: sk_live_REDACTED' \
  -H 'Content-Type: application/json' --data-binary @/tmp/payload_nlo_event.json \
  http://172.0.0.1:8160/api/v1/webhooks/integration-events
# → HTTP 201, id: 27
```

### DB Proof (lineage chain)
```sql
SELECT po.id, po.job_id, aj.batch_id, po.source_file_id,
       po.output_type_id, po.quality_score, po.chunk_refs
FROM processed_outputs po
JOIN automation_jobs aj ON aj.id = po.job_id
WHERE po.id = '01a26456-3c38-7206-9c29-536e43f69967';
-- source_file=62ea47ae, batch=01a26455-df71, quality=90.50, chunk_refs 01:23-02:45 ✓

SELECT id, service_id, sr.name, event_type, reference_id, payload->>'media_type'
FROM integration_events ie
JOIN service_registry sr ON sr.id = ie.service_id
WHERE ie.id = 27;
-- NLO, media_ready, reference_id=01a26456-3c38-7206-9c29-536e43f69967 ✓
```

---

## Part 4: Ground Truth + Dataset + Dataset Items

### Created Records

| Table | ID | Details | HTTP |
|-------|-----|---------|------|
| human_ground_truth | `01a26456-9c4e-7263-b444-1fc2489b8c90` | Verified transcript, confidence=high, based on NLO output | 201 |
| datasets | `01a26456-c4ea-71c3-8025-496be4063fcd` | SC3-FineTune-Transcript-v1 (v1, ready, 5 items: 3train/1val/1test) | 201 |
| dataset_items | `01a26457-38b3-71d6-a42d-262bc8b4b556` | train #1 (audio 62ea47ae, output 01a26456-3c38) | 201 |
| dataset_items | `01a26457-38cf-73e9-8bda-0bc8562d309c` | train #2 (audio 01a2644c, output 01a2644d-4e6b) | 201 |
| dataset_items | `01a26457-38ea-7368-850d-7c663f42f99f` | train #3 (audio 01a2644a, output 01a2644b-4b30) | 201 |
| dataset_items | `01a26457-3904-713a-a930-b5ad6defd6dc` | validation (segment 04:10-05:30) | 201 |
| dataset_items | `01a26457-391e-702a-aae9-65324013d184` | test (segment 05:30-07:00) | 201 |

### DB Proof (split distribution)
```sql
SELECT split, count(*) AS cnt
FROM dataset_items
WHERE dataset_id = '01a26456-c4ea-71c3-8025-496be4063fcd'
GROUP BY split ORDER BY split;
-- train=3, test=1, validation=1 ✓

SELECT id, source_file_id, input_output_id, ground_truth_id, split, sequence_order
FROM dataset_items
WHERE dataset_id = '01a26456-c4ea-71c3-8025-496be4063fcd'
ORDER BY sequence_order;
-- 5 rows, all linked to ground_truth 01a26456-9c4e ✓
```

---

## Part 5: Fine-Tuning + Benchmark

### Created Records

| Table | ID | Details | HTTP |
|-------|-----|---------|------|
| training_jobs | `01a26457-700a-72ce-9349-c716cd14b891` | Completed, $42.30, base=deepseek-chat-v3, 3 epochs | 201 |
| trained_models | `01a26457-9a8e-733a-9ada-5dfbc0a05afb` | sc3-transcript-ft v1.0.0, status=ready | 201 |
| benchmark_sessions | `01a26457-fcc0-705f-a963-23079356738e` | vs-ground-truth, completed, 5/5 items, judge=gpt-4o | 201 |
| benchmark_results | `01a26458-3110-710e-9a0a-c0a557260f50` | Score 91.50, baseline 72.40, improvement 26.38%, candidate_better=t | 201 |
| model_evaluations | `01a26458-6275-7107-a34e-77529d55d579` | Overall 91.50, better than baseline, 3 metrics | 201 |
| model_benchmark_metrics | `01a26458-a0d4-718b-9ea6-047ca0d21df4` | persian_terminology_accuracy: 94.50 (baseline 68.20) | 201 |
| model_benchmark_metrics | `01a26458-a0ea-7119-98e4-e3d49e1af863` | transcript_completeness: 88.75 (baseline 71.30) | 201 |

### DB Proof (benchmark result)
```sql
SELECT br.id, bs.name AS session, br.overall_score,
       br.comparison_details->>'baseline_score' AS baseline,
       br.comparison_details->>'candidate_score' AS candidate,
       br.improvement_percent, br.is_candidate_better,
       br.judge_model_id
FROM benchmark_results br
JOIN benchmark_sessions bs ON bs.id = br.benchmark_session_id
WHERE br.id = '01a26458-3110-710e-9a0a-c0a557260f50';
-- baseline=72.40, candidate=91.50, improvement=26.38, candidate_better=t ✓
```

### View Visibility
```sql
SELECT * FROM v_benchmark_comparison
WHERE benchmark_result_id = '01a26458-3110-710e-9a0a-c0a557260f50';
-- 1 row: SC3-Transcript-Benchmark, score 91.50, improvement 26.38%, candidate_better=t ✓

SELECT count(*) FROM v_execution_matrix; -- 82 (39 from my source files)
SELECT count(*) FROM v_latest_outputs; -- 19 (12 from my source files)
```

### Gap
- `benchmark_type` enum: only `ab` or `vs-ground-truth` — no fine-grained types

---

## Part 6: Final Audit

### Orphan Check (ALL ZERO)
```
SC3_NLO_JOB_ORPHAN=0
SC3_NLO_OUT_ORPHAN=0
SC3_GT_ORPHAN=0
SC3_DATASET_ITEM_ORPHANS=0
SC3_TRAIN_JOB_ORPHAN=0
SC3_TRAINED_MODEL_ORPHAN=0
SC3_BENCH_RESULT_ORPHAN=0
SC3_MODEL_EVAL_ORPHAN=0
SC3_METRIC_ORPHANS=0
SC3_VCI_ORPHANS=0
```

### Final Counts (All Affected Tables)

| Table | Count |
|-------|-------|
| api_keys | 5 |
| automation_jobs | 377 |
| benchmark_results | 4 |
| benchmark_sessions | 3 |
| cleaned_outputs | 10 |
| dataset_items | 21 |
| datasets | 3 |
| feedback_logs | 9 |
| human_ground_truth | 3 |
| integration_events | 6 |
| job_batches | 13 |
| metadata_schemas | 2 |
| model_benchmark_metrics | 5 |
| model_evaluations | 3 |
| processed_outputs (non-deleted) | 22 |
| prompts (non-deleted) | 38 |
| service_call_logs | 6 |
| service_registry | 5 |
| source_files (non-deleted) | 11 |
| trained_models | 3 |
| training_jobs | 3 |
| vector_collection_items | 13 |
| vector_collections | 6 |
| v_benchmark_comparison | 4 |
| v_execution_matrix | 82 |
| v_latest_outputs | 19 |

### Gaps/Warnings (All Scenarios)
1. **feedback_type enum:** `like,dislike,correction,flag` — "comment" not valid
2. **benchmark_type enum:** `ab,vs-ground-truth` only
3. **prompt_type enum:** `extraction,summarization,generation,cleaning,judging` — no "audit"
4. **Metadata schema format bug:** Existing schema uses array format, validator expects map
5. **No "book" source_type:** used `pdf` for digital + scanned
6. **No OCR-specific output_type:** used `full-text` for both
7. **chunk_refs (plural)** on processed_outputs vs **chunk_ref (singular)** on vector_collection_items
8. **Incomplete metadata constraint:** Validator requires all required fields present

---

## Ready-to-Run Verification Commands

### curl
```bash
# Auth
curl -s -o /dev/null -w '%{http_code}' -H 'X-API-Key: sk_live_REDACTED' \
  http://172.30.0.133:8160/api/v1/source-types

# Audio RAG collection
curl -s -H 'X-API-Key: sk_live_REDACTED' \
  http://172.30.0.133:8160/api/v1/vector-collections/01a26454-8955-7292-93ec-fb3fdf8d750b

# NLO output
curl -s -H 'X-API-Key: sk_live_REDACTED' \
  http://172.30.0.133:8160/api/v1/outputs/01a26456-3c38-7206-9c29-536e43f69967

# Trained model
curl -s -H 'X-API-Key: sk_live_REDACTED' \
  http://172.30.0.133:8160/api/v1/trained-models/01a26457-9a8e-733a-9ada-5dfbc0a05afb

# Benchmark session
curl -s -H 'X-API-Key: sk_live_REDACTED' \
  http://172.30.0.133:8160/api/v1/benchmark-sessions/01a26457-fcc0-705f-a963-23079356738e
```

### psql
```bash
# Audio RAG attribution
ssh -i ~/.ssh/id_53 saber@172.30.0.133 "docker exec -e PGUSER=core_ai -e PGPASSWORD=573b3284d88c3085c979e7464d9366bd -e PGDATABASE=core_ai_db_staging core-ai-db-staging-db-1 psql -h 127.0.0.1 -c \"
SELECT vci.id, vci.chunk_ref->>'type', vci.chunk_ref->>'start_timestamp',
       vci.chunk_ref->>'end_timestamp', vci.chunk_ref->>'start_seconds', vci.chunk_ref->>'end_seconds'
FROM vector_collection_items vci
WHERE vci.vector_collection_id = '01a26454-8955-7292-93ec-fb3fdf8d750b';
\""

# Benchmark comparison view
ssh -i ~/.ssh/id_53 saber@172.30.0.133 "docker exec -e PGUSER=core_ai -e PGPASSWORD=573b3284d88c3085c979e7464d9366bd -e PGDATABASE=core_ai_db_staging core-ai-db-staging-db-1 psql -h 127.0.0.1 -c \"
SELECT * FROM v_benchmark_comparison;
\""
```

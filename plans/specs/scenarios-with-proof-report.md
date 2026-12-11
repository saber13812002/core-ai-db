# Scenarios With Proof — Verification Report

**Date:** 2026-12-11  
**Environment:** core-ai-db staging (`172.30.0.133`)  
**API:** `http://172.30.0.133:8160/api/v1`  
**DB:** `core_ai_db_staging` in container `core-ai-db-staging-db-1`  
**API Key Used:** `sk_live_REDACTED` (ID: `01a26446-f96c-7391-ac8b-1374618bf748`)

---

## Baseline Counts (Before All Creation)

| Table | Baseline | After All Scenarios | Delta |
|-------|----------|---------------------|-------|
| api_keys | 5 | 5 | 0 |
| source_files (non-deleted) | 27* | 11 (soft-deleted baseline + new) | — |
| job_batches | 9 | 13 | +4 |
| automation_jobs | 372 | 377 | +5 |
| processed_outputs (non-deleted) | 44* | 22 (soft-deleted baseline + new) | — |
| cleaned_outputs | 9 | 10 | +1 |
| prompts (non-deleted) | 61* | 38 (soft-deleted baseline + new) | — |
| vector_collections | 4 | 6 | +2 |
| vector_collection_items | 9 | 13 | +4 |
| service_call_logs | 4 | 6 | +2 |
| feedback_logs | 6 | 9 | +3 |
| integration_events | 5 | 6 | +1 |
| human_ground_truth | 2 | 3 | +1 |
| datasets | 2 | 3 | +1 |
| dataset_items | 16 | 21 | +5 |
| training_jobs | 2 | 3 | +1 |
| trained_models | 2 | 3 | +1 |
| benchmark_sessions | 2 | 3 | +1 |
| benchmark_results | 3 | 4 | +1 |
| model_evaluations | 2 | 3 | +1 |
| model_benchmark_metrics | 3 | 5 | +2 |
| metadata_schemas | 1 | 2 | +1 |
| v_latest_outputs | — | 19 | — |
| v_execution_matrix | — | 82 | — |
| v_benchmark_comparison | 3 | 4 | +1 |

*Note: Baseline counts include soft-deleted records. The "non-deleted" counts reflect only active records.*

---

## SCENARIO 1: Audio Ingestion, Metadata Audit, Field Suggestions & Human Learning

### Step 1: Discovery & Auth
- **API Auth:** `GET /api/v1/source-types` with `X-API-Key` → **HTTP 200**
- **Schema Discovered:** `metadata_schemas`, `source_files`, `prompts`, `automation_jobs`, `job_batches`
- **MetadataSchema Bug Found:** Existing schema `3cff4bb2` stores `{fields:[...]}` array format but `MetadataValidator` expects `key=>def` map → **GAP/WARNING**

### Step 2: New Metadata Schema + Audio Ingestion

**Created:**
| Table | ID | Details |
|-------|-----|---------|
| metadata_schemas | `01a26449-5748-708e-a082-5d71c3a25a9a` | Audio lecture schema (map format) |
| source_files | `01a2644a-a129-713e-83b6-5d38a8d65930` | mesbah_mabaheth_fa_lesson02_part01.mp3 (item 1) |
| source_files | `01a2644c-d763-7377-9965-80798c3875fe` | mesbah_mabaheth_fa_lesson02_part02.mp3 (item 2) |

**API Proof:**
```bash
# Create schema
curl -X POST -H 'X-API-Key: sk_live_REDACTED' \
  -H 'Content-Type: application/json' \
  -d '{"name":"SC1-Audio-Lecture","scope":"audio","schema":{"date":{"type":"string","required":true},"topic":{"type":"string","required":true},"lesson_number":{"type":"integer","required":true},"part_number":{"type":"integer","required":false},"tags":{"type":"string","required":false},"description":{"type":"string","required":false},"speaker":{"type":"string","required":false}},"schema.additional":"reject"}' \
  http://172.30.0.133:8160/api/v1/metadata-schemas
# → HTTP 201, id: 01a26449-5748-708e-a082-5d71c3a25a9a
```

**DB Proof:**
```sql
SELECT id, name, scope, schema FROM metadata_schemas
WHERE id = '01a26449-5748-708e-a082-5d71c3a25a9a';
-- 1 row returned with correct map-format schema

SELECT id, original_filename, file_type, human_approved, human_approved_by
FROM source_files
WHERE id IN ('01a2644a-a129-713e-83b6-5d38a8d65930','01a2644c-d763-7377-9965-80798c3875fe');
-- 2 rows returned
```

### Step 3: Metadata Audit + Field Suggestions

**Created:**
| Table | ID | Details |
|-------|-----|---------|
| prompts (v1) | `01a2644a-7f8b-7206-abef-9a6189b1830c` | Audit prompt v1 (prompt_type=extraction, tags=[audit,metadata]) |
| job_batches | `01a2644a-fb5a-71e8-92e1-6d15b04e50d4` | Audit batch |
| automation_jobs | `01a2644b-1787-70fd-ad18-427568c613f1` | Audit job |
| processed_outputs | `01a2644b-4b30-715c-b390-d1fed69d6210` | Audit output with 4 structured suggestions |

**API Proof:**
```bash
# Create v1 audit prompt
curl -X POST -H 'X-API-Key: sk_live_REDACTED' \
  -H 'Content-Type: application/json' --data-binary @/tmp/payload_v1.json \
  http://172.30.0.133:8160/api/v1/prompts
# → HTTP 201, id: 01a2644a-7f8b-7206-abef-9a6189b1830c

# Create audit output (4 suggestions with reasoning + confidence)
curl -X POST -H 'X-API-Key: sk_live_REDACTED' \
  -H 'Content-Type: application/json' --data-binary @/tmp/payload_audit_out.json \
  http://172.30.0.133:8160/api/v1/outputs
# → HTTP 201, id: 01a2644b-4b30-715c-b390-d1fed69d6210
```

**DB Proof (suggestions in output):**
```sql
SELECT id, quality_score, metadata->'suggestions' FROM processed_outputs
WHERE id = '01a2644b-4b30-715c-b390-d1fed69d6210';
-- 1 row: 4 suggestions with field, suggested_value, reasoning, confidence
```

### Step 4: Human Approval + Learning Persistence

**Actions:**
- PATCH source_file `01a2644a-a129-713e-83b6-5d38a8d65930` → `human_approved=true`, `human_approved_by=<verifier>`, `human_approval_note="Approved with corrections: date=1404-03-15, topic=Mabaheth-e-Ulwiye, part_number=1"` → **HTTP 200**
- Created v2 learned prompt with `parent_prompt_id` → v1

**Created:**
| Table | ID | Details |
|-------|-----|---------|
| prompts (v2 learned) | `01a2644c-417c-71d3-91e5-79a14a37d619` | parent_prompt_id → `01a2644a-7f8b-7206-abef-9a6189b1830c`, metadata.learned_rule |

**API Proof:**
```bash
# Human approval
curl -X PATCH -H 'X-API-Key: sk_live_REDACTED' \
  -H 'Content-Type: application/json' \
  -d '{"human_approved":true,"human_approved_by":"01a26446-f96c-7391-ac8b-1374618bf748","human_approved_at":"2026-12-11 09:00:00","human_approval_note":"Approved with corrections: date=1404-03-15, topic=Mabaheth-e-Ulwiye, part_number=1"}' \
  http://172.30.0.133:8160/api/v1/files/01a2644a-a129-713e-83b6-5d38a8d65930
# → HTTP 200

# Create v2 learned prompt
curl -X POST -H 'X-API-Key: sk_live_REDACTED' \
  -H 'Content-Type: application/json' --data-binary @/tmp/payload_v2.json \
  http://172.30.0.133:8160/api/v1/prompts
# → HTTP 201, id: 01a2644c-417c-71d3-91e5-79a14a37d619
```

**DB Proof:**
```sql
SELECT id, version, parent_prompt_id, content_hash, tags,
       metadata->'learned_rule' AS learned_rule
FROM prompts
WHERE id = '01a2644c-417c-71d3-91e5-79a14a37d619';
-- 1 row: parent_prompt_id=01a2644a-7f8b-7206-abef-9a6189b1830c, learned_rule present

SELECT human_approved, human_approved_by, human_approval_note
FROM source_files WHERE id = '01a2644a-a129-713e-83b6-5d38a8d65930';
-- human_approved=t, note present
```

### Step 5: Second-Item Learning Verification

**Created:**
| Table | ID | Details |
|-------|-----|---------|
| job_batches | `01a2644c-f02d-7068-b42c-d6c9fd13ef5c` | Second audit batch |
| automation_jobs | `01a2644d-0d4b-72c5-afd4-9147f7bd3424` | Second audit job |
| processed_outputs | `01a2644d-4e6b-737e-9ed8-72b8364ea142` | Learned audit output (auto_applied: part_number, date), quality 91.0 |

**DB Proof (learning reflected):**
```sql
SELECT id, quality_score, metadata->'auto_applied' AS auto_applied
FROM processed_outputs
WHERE id = '01a2644d-4e6b-737e-9ed8-72b8364ea142';
-- auto_applied: ["part_number", "date"] → learning from v1 correction reflected
```

### Step 6: Lineage, Orphan & Metric Assertions

**DB Proof (zero orphans):**
```sql
-- Targeted orphan check (scoped to created IDs only)
-- MY_OUTPUTS_ORPHANS=0, MY_JOBS_ORPHANS=0, MY_FILES_ORPHANS=0,
-- MY_PROMPTS_ORPHANS=0, MY_BATCHES_EXIST=2, MY_SCHEMA_EXISTS=1
```

### Gaps/Warnings (Scenario 1)
1. **Metadata schema format bug:** Existing schema `3cff4bb2` uses `{fields:[...]}` array but validator expects map format → new schema created as workaround
2. **prompt_type enum gap:** 'audit' not in allowed values (`extraction,summarization,generation,cleaning,judging`) → used 'extraction' with tags
3. **Incomplete metadata constraint:** Validator requires all `required` fields present → truly incomplete audio cannot be created; used weak/ambiguous values instead

---

## SCENARIO 2: Book & Scanned Book Corpus Ingestion, Extraction/OCR, Versioning & Exact Page Attribution

### Step 2: Digital + Scanned Book Ingestion

**Created:**
| Table | ID | Details |
|-------|-----|---------|
| source_files | `01a2644e-e80e-7041-80ae-2f7c9507ef4e` | Digital book (pdf, 412pg) — usrul_al_khoda_majlesi_digital.pdf |
| source_files | `01a2644f-06e3-70b3-b98d-b80bd75c3a82` | Scanned book (pdf, 388pg) — nahj_al_balagha_vol1_scanned.pdf |
| job_batches | `01a2644f-1cbf-7304-bd30-f8b803464ed1` | Book processing batch |
| automation_jobs | `01a2644f-477b-7308-8358-6dad89162ae0` | Digital extraction (action 9) |
| automation_jobs | `01a2644f-4797-71b1-9b9c-181bb92d4784` | Scanned OCR (action 10) |

### Step 3: Extraction/OCR + Outputs + Cleaning

**Created:**
| Table | ID | Details |
|-------|-----|---------|
| processed_outputs | `01a2644f-8133-701b-9cf0-fd6c45bf8072` | Digital v1 (out_type 7, chunk_refs page 1-412) |
| processed_outputs | `01a2644f-b8a7-72c3-a76e-c1dee1384711` | Scanned OCR (action 10, v1, quality 64.00) |
| cleaned_outputs | `01a2644f-f0fb-70e8-abe3-b03902438db8` | Normalized (quality 88.50, prompt 01a25bcc-9d3d) |

### Step 4: Version Lineage v1→v2

**Created:**
| Table | ID | Details |
|-------|-----|---------|
| processed_outputs | `01a26450-2c9e-7005-9cbe-dc9920c90d41` | Digital v2 (quality 93.0, is_latest=t) |

**Version Chain (DB Proof):**
```sql
SELECT id, version_number, is_latest, superseded_by_id
FROM processed_outputs
WHERE id IN ('01a2644f-8133-701b-9cf0-fd6c45bf8072',
             '01a2644f-b8a7-72c3-a76e-c1dee1384711',
             '01a26450-2c9e-7005-9cbe-dc9920c90d41');

-- v1: is_latest=f, superseded_by_id=01a26450-2c9e-7005-9cbe-dc9920c90d41 ✓
-- OCR: is_latest=t, superseded_by_id=NULL ✓
-- v2: is_latest=t, superseded_by_id=NULL ✓
```

### Step 5: Corpus Vector Collection + Page Attribution

**Created:**
| Table | ID | Details |
|-------|-----|---------|
| vector_collections | `01a26452-ec9d-7031-b902-3f1afee0cdba` | SC2-Book-Corpus (chromadb, status=ready, total_items=2) |
| vector_collection_items | `01a26453-2d59-7239-a0db-66339550fd42` | Book1 (digital) → v2 output + cleaned, chunk_ref page 1-412 |
| vector_collection_items | `01a26453-2d74-7091-9413-b96786353dd4` | Book2 (scanned) → OCR output, chunk_ref page 1-388 |

**DB Proof (page attribution):**
```sql
SELECT vci.id, vci.source_file_id,
       vci.chunk_ref->>'type' AS chunk_type,
       vci.chunk_ref->>'page_number' AS page_number,
       vci.chunk_ref->>'start_page' AS start_page,
       vci.chunk_ref->>'end_page' AS end_page
FROM vector_collection_items vci
WHERE vci.vector_collection_id = '01a26452-ec9d-7031-b902-3f1afee0cdba';

-- book1: type=page, page_number=1, start_page=1, end_page=412 ✓
-- book2: type=page, page_number=1, start_page=1, end_page=388 ✓
```

### Step 6: Orphan Check (Scenario 2)

```
MY_BATCH_EXISTS=1, MY_JOB_ORPHANS=0, MY_OUTPUT_ORPHANS=0,
MY_CLEAN_ORPHANS=0, MY_VCI_ORPHANS=0, MY_FILES_EXIST=2
```

### Gaps/Warnings (Scenario 2)
1. `chunk_ref` column is actually named `chunk_refs` (plural) on `processed_outputs` — easy to confuse
2. No dedicated "book" source_type — used `pdf` (id 3) for both digital and scanned

---

## SCENARIO 3: Integrated E2E (RAG/LLMHub/NLO/Dataset/FineTuning/Benchmarking)

### Part 1: Vector Collections & RAG Attribution

**Created:**
| Table | ID | Details |
|-------|-----|---------|
| vector_collections | `01a26454-8955-7292-93ec-fb3fdf8d750b` | SC3-Audio-RAG (pgvector, status=ready, total_items=2) |
| vector_collection_items | `01a26454-a6a5-7011-b34c-064f276c5ce2` | Audio seg 01:23-02:45 (83s-165s) |
| vector_collection_items | `01a26454-a6c0-7046-ad5a-b0bf1825d4a6` | Audio seg 02:45-04:10 (165s-250s) |

**DB Proof (audio attribution):**
```sql
SELECT vci.id, vci.chunk_ref->>'type' AS type,
       vci.chunk_ref->>'start_timestamp' AS start_ts,
       vci.chunk_ref->>'end_timestamp' AS end_ts,
       vci.chunk_ref->>'start_seconds' AS start_sec,
       vci.chunk_ref->>'end_seconds' AS end_sec
FROM vector_collection_items vci
WHERE vci.vector_collection_id = '01a26454-8955-7292-93ec-fb3fdf8d750b';

-- seg1: type=audio, 01:23-02:45, 83-165s ✓
-- seg2: type=audio, 02:45-04:10, 165-250s ✓
```

### Part 2: LLMHub Service Calls + Feedback

**Created:**
| Table | ID | Details |
|-------|-----|---------|
| service_call_logs | 25 | LLMHub (svc 20) → deepseek-chat-v3, 1842ms, HTTP 200 |
| service_call_logs | 26 | LLMHub (svc 20) → gpt-4o, 2310ms, HTTP 200 |
| feedback_logs | 40 | like (model 1 deepseek-chat-v3, segment 01:23-02:45) |
| feedback_logs | 41 | dislike (model 2 gpt-4o, segment 02:45-04:10) |
| feedback_logs | 42 | correction (model 1, segment 01:23-02:45, suggestion: improve_persian_terminology) |

**DB Proof:**
```sql
SELECT id, service_id, endpoint, http_status, duration_ms
FROM service_call_logs WHERE id IN (25, 26);
-- 2 rows: svc 20 (LLMHub), both HTTP 200

SELECT id, feedback_type, model_id, context->>'segment' AS segment
FROM feedback_logs WHERE id IN (40, 41, 42);
-- like(1), dislike(2), correction(1) with segment context
```

**Gap:** `feedback_type` enum is `like,dislike,correction,flag` — "comment" NOT allowed (422). Used "correction" as closest match.

### Part 3: NLO Media Generation + Lineage

**Created:**
| Table | ID | Details |
|-------|-----|---------|
| job_batches | `01a26455-df71-7145-856d-515040f1ae58` | SC3-NLO-Media-Batch |
| automation_jobs | `01a26456-0a56-736a-86a7-1caf4e72feb9` | NLO job (action 10, model 3, quality 90.50) |
| processed_outputs | `01a26456-3c38-7206-9c29-536e43f69967` | NLO podcast output (audio-summary, chunk_refs 01:23-02:45) |
| integration_events | 27 | NLO (svc 21) media_ready → output 01a26456-3c38-7206-9c29-536e43f69967 |

**DB Proof:**
```sql
SELECT id, service_id, event_type, reference_id
FROM integration_events WHERE id = 27;
-- service_id=21 (NLO), event_type=media_ready, reference_id=01a26456-3c38-7206-9c29-536e43f69967 ✓
```

### Part 4: Ground Truth + Dataset + Dataset Items

**Created:**
| Table | ID | Details |
|-------|-----|---------|
| human_ground_truth | `01a26456-9c4e-7263-b444-1fc2489b8c90` | Verified transcript, confidence=high, based on NLO output |
| datasets | `01a26456-c4ea-71c3-8025-496be4063fcd` | SC3-FineTune-Transcript-v1 (v1, ready, 5 items: 3/1/1) |
| dataset_items | `01a26457-38b3-71d6-a42d-262bc8b4b556` | train #1 (audio 62ea47ae) |
| dataset_items | `01a26457-38cf-73e9-8bda-0bc8562d309c` | train #2 (audio 01a2644c) |
| dataset_items | `01a26457-38ea-7368-850d-7c663f42f99f` | train #3 (audio 01a2644a) |
| dataset_items | `01a26457-3904-713a-a930-b5ad6defd6dc` | validation (segment 04:10-05:30) |
| dataset_items | `01a26457-391e-702a-aae9-65324013d184` | test (segment 05:30-07:00) |

### Part 5: Fine-Tuning + Benchmark

**Created:**
| Table | ID | Details |
|-------|-----|---------|
| training_jobs | `01a26457-700a-72ce-9349-c716cd14b891` | Completed, cost $42.30, base=deepseek-chat-v3 |
| trained_models | `01a26457-9a8e-733a-9ada-5dfbc0a05afb` | sc3-transcript-ft v1.0.0, status=ready |
| benchmark_sessions | `01a26457-fcc0-705f-a963-23079356738e` | vs-ground-truth, completed, 5/5 items |
| benchmark_results | `01a26458-3110-710e-9a0a-c0a557260f50` | Score 91.50, improvement 26.38%, candidate_better=t |
| model_evaluations | `01a26458-6275-7107-a34e-77529d55d579` | Overall 91.50, better than baseline |
| model_benchmark_metrics | `01a26458-a0d4-718b-9ea6-047ca0d21df4` | persian_terminology_accuracy: 94.50 |
| model_benchmark_metrics | `01a26458-a0ea-7119-98e4-e3d49e1af863` | transcript_completeness: 88.75 |

### Part 6: View Visibility

**DB Proof:**
```sql
SELECT * FROM v_benchmark_comparison;
-- 4 rows including new: 01a26458-3110-710e-9a0a-c0a557260f50
-- (SC3-Transcript-Benchmark, score 91.50, improvement 26.38%, candidate_better=t)

SELECT count(*) FROM v_execution_matrix; -- 82 total, 39 from my source files
SELECT count(*) FROM v_latest_outputs; -- 19 total, 12 from my source files
```

### Scenario 3 Orphan Check
```
SC3_NLO_JOB_ORPHAN=0, SC3_NLO_OUT_ORPHAN=0, SC3_GT_ORPHAN=0,
SC3_DATASET_ITEM_ORPHANS=0, SC3_TRAIN_JOB_ORPHAN=0,
SC3_TRAINED_MODEL_ORPHAN=0, SC3_BENCH_RESULT_ORPHAN=0,
SC3_MODEL_EVAL_ORPHAN=0, SC3_METRIC_ORPHANS=0, SC3_VCI_ORPHANS=0
```

### Gaps/Warnings (Scenario 3)
1. **feedback_type enum:** "comment" not valid — must use `correction` or `flag`
2. **benchmark_type enum:** Only `ab` or `vs-ground-truth` — no "transcript-extraction" type
3. **No dedicated "book" source_type** — used `pdf` for both digital and scanned books
4. **processed_outputs.chunk_refs** (plural) — not `chunk_ref`

---

## All Created IDs Summary (for Cleanup)

### Scenario 1
- metadata_schemas: `01a26449-5748-708e-a082-5d71c3a25a9a`
- source_files: `01a2644a-a129-713e-83b6-5d38a8d65930`, `01a2644c-d763-7377-9965-80798c3875fe`
- prompts: `01a2644a-7f8b-7206-abef-9a6189b1830c` (v1), `01a2644c-417c-71d3-91e5-79a14a37d619` (v2)
- job_batches: `01a2644a-fb5a-71e8-92e1-6d15b04e50d4`, `01a2644c-f02d-7068-b42c-d6c9fd13ef5c`
- automation_jobs: `01a2644b-1787-70fd-ad18-427568c613f1`, `01a2644d-0d4b-72c5-afd4-9147f7bd3424`
- processed_outputs: `01a2644b-4b30-715c-b390-d1fed69d6210`, `01a2644d-4e6b-737e-9ed8-72b8364ea142`

### Scenario 2
- source_files: `01a2644e-e80e-7041-80ae-2f7c9507ef4e`, `01a2644f-06e3-70b3-b98d-b80bd75c3a82`
- job_batches: `01a2644f-1cbf-7304-bd30-f8b803464ed1`
- automation_jobs: `01a2644f-477b-7308-8358-6dad89162ae0`, `01a2644f-4797-71b1-9b9c-181bb92d4784`
- processed_outputs: `01a2644f-8133-701b-9cf0-fd6c45bf8072`, `01a2644f-b8a7-72c3-a76e-c1dee1384711`, `01a26450-2c9e-7005-9cbe-dc9920c90d41`
- cleaned_outputs: `01a2644f-f0fb-70e8-abe3-b03902438db8`
- vector_collections: `01a26452-ec9d-7031-b902-3f1afee0cdba`
- vector_collection_items: `01a26453-2d59-7239-a0db-66339550fd42`, `01a26453-2d74-7091-9413-b96786353dd4`

### Scenario 3
- vector_collections: `01a26454-8955-7292-93ec-fb3fdf8d750b`
- vector_collection_items: `01a26454-a6a5-7011-b34c-064f276c5ce2`, `01a26454-a6c0-7046-ad5a-b0bf1825d4a6`
- service_call_logs: 25, 26
- feedback_logs: 40, 41, 42
- job_batches: `01a26455-df71-7145-856d-515040f1ae58`
- automation_jobs: `01a26456-0a56-736a-86a7-1caf4e72feb9`
- processed_outputs: `01a26456-3c38-7206-9c29-536e43f69967`
- integration_events: 27
- human_ground_truth: `01a26456-9c4e-7263-b444-1fc2489b8c90`
- datasets: `01a26456-c4ea-71c3-8025-496be4063fcd`
- dataset_items: `01a26457-38b3-71d6-a42d-262bc8b4b556`, `01a26457-38cf-73e9-8bda-0bc8562d309c`, `01a26457-38ea-7368-850d-7c663f42f99f`, `01a26457-3904-713a-a930-b5ad6defd6dc`, `01a26457-391e-702a-aae9-65324013d184`
- training_jobs: `01a26457-700a-72ce-9349-c716cd14b891`
- trained_models: `01a26457-9a8e-733a-9ada-5dfbc0a05afb`
- benchmark_sessions: `01a26457-fcc0-705f-a963-23079356738e`
- benchmark_results: `01a26458-3110-710e-9a0a-c0a557260f50`
- model_evaluations: `01a26458-6275-7107-a34e-77529d55d579`
- model_benchmark_metrics: `01a26458-a0d4-718b-9ea6-047ca0d21df4`, `01a26458-a0ea-7119-98e4-e3d49e1af863`

### API Key (to be revoked)
- `01a26446-f96c-7391-ac8b-1374618bf748` (sk_live_REDACTED)

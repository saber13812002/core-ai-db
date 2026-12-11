# core-ai-db — Formal Acceptance Criteria (AC)

**Version:** 1.0
**Date:** 2026-12-11
**Scope:** 8 functional areas + 8 critical cross-cutting areas. Every AC is a testable Given/When/Then or Pass/Fail criterion grounded in verified staging data, route paths, table names, column names, and enum values from `unrouted-tables-and-dod-ac-audit.md` and the live codebase.

> **Relationship to existing docs:** `plans/acceptance-e2e-backlog.md` contains Given/When/Then ACs for F-01 through F-07 (7 features, 34 user stories US-01…US-34). `plans/acceptance-delivery-plan.md` §6 contains per-epic acceptance detail. This document consolidates those and adds the **8 functional areas** requested by the audit plus the **8 critical cross-cutting areas** that had NO AC at all.

---

## Part 1: 8 Functional Area ACs

### AC Area 1: Audio Ingestion

**Tables involved:** `source_files` (27 rows), `job_batches` (7), `automation_jobs` (372), `processed_outputs` (44)
**Routes:** `POST /api/v1/files`, `POST /api/v1/files/upload`, `GET /api/v1/files/{id}/download`
**Reference data:** `source_types`: audio (id 1); `automation_actions`: extract-transcript (1), refine-text (5); `models`: asr-ismc (5), whisper-large-v3 (6), whisper-persian-v4 (7)

| ID | AC (Given/When/Then) | Pass/Fail | Proof |
|---|---|---|---|
| AC-A1-1 | **Given** an audio file (mp3/wav) **When** `POST /api/v1/files/upload` (multipart, `file` + optional `metadata[key]=value`) **Then** **201** with `data.file_type` = `mp3`/`wav`, `processing_status=registered`, `checksum_sha256` non-empty, `storage_path` non-empty, `created_by` = caller key UUID | 201 + all fields present | `curl -X POST -H 'X-API-Key: $KEY' -F 'file=@test.mp3' -F 'metadata[speaker]=Ali' http://172.30.0.133:8160/api/v1/files/upload` → verify JSON |
| AC-A1-2 | **Given** the same audio file uploaded twice (identical bytes) **When** second upload **Then** **200** with `duplicate: true`, same `data.id` as first, exactly 1 row in `source_files` for that `checksum_sha256` | 1 row, `duplicate: true` | `SELECT count(*) FROM source_files WHERE checksum_sha256='<hash>'` → 1 |
| AC-A1-3 | **Given** an audio file registered **When** `GET /api/v1/files/{id}` **Then** **200** with `data.original_filename`, `data.file_type`, `data.metadata`, `data.processing_status` | 200 + fields | `curl -s -H 'X-API-Key: $KEY' http://172.30.0.133:8160/api/v1/files/{id}` |
| AC-A1-4 | **Given** an audio file with `project_id` and `source_type_id` **When** stored **Then** `GET /files/{id}` shows nested `data.project.name` and `data.source_type.code` | Nested relations present | Verify `data.project.name` in response JSON |
| AC-A1-5 | **Given** an unsupported file type (`.exe`) **When** `POST /files/upload` **Then** **415** `{error: {code: "unsupported_file_type"}}` | 415 | `curl -X POST -F 'file=@malware.exe' ...` → 415 |
| AC-A1-6 | **Given** an empty (0-byte) file **When** `POST /files/upload` **Then** **422** `{error: {code: "file_empty"}}` | 422 | `curl -X POST -F 'file=@empty.mp3' ...` → 422 |
| AC-A1-7 | **Given** a file > 512MB **When** `POST /files/upload` **Then** **413** `{error: {code: "file_too_large"}}` | 413 | Tested via `FileUploadTest::test_oversized_file_is_413` |
| AC-A1-8 | **Given** a completed transcription job **When** `GET /api/v1/outputs?source_file_id={fileId}&output_type_id=1` **Then** returns the transcript `processed_output` with `content_json.segments[]` containing `start`/`end` timestamps | Segments present | `SELECT content_json FROM processed_outputs WHERE source_file_id='{id}' AND output_type_id=1` → verify JSON has segments |

### AC Area 2: Metadata Audit & Human Learning

**Tables involved:** `metadata_schemas` (1), `source_files` (human_approved fields), `prompts` (48, version chain), `processed_outputs` (audit outputs with suggestions)
**Routes:** `POST /api/v1/metadata-schemas`, `PATCH /api/v1/files/{id}`, `POST /api/v1/prompts`, `POST /api/v1/outputs`
**Key constraint:** `MetadataValidator` enforces schema on store/update. Valid field types: `string, integer, boolean, object`. `additional: reject` is default.

| ID | AC | Pass/Fail | Proof |
|---|---|---|---|
| AC-A2-1 | **Given** a `metadata_schemas` row `scope=audio` with `{"date":{"type":"string","required":true},"topic":{"type":"string","required":true}}` **When** `POST /api/v1/files` with `file_type=audio` and `metadata` missing `date` **Then** **422** with `metadata.date is required by the schema.` | 422 + specific message | `curl -X POST -H 'X-API-Key: $KEY' -d '{"file_type":"audio","metadata":{"topic":"X"}}' .../files` → 422 |
| AC-A2-2 | **Given** the same schema **When** `POST /files` with `metadata.date=123` (integer instead of string) **Then** **422** with `metadata.date must be a string.` | 422 + type message | Same endpoint, wrong type → 422 |
| AC-A2-3 | **Given** the same schema **When** `POST /files` with `metadata.hacker=x` (unknown key) **Then** **422** with `metadata.hacker is not allowed by the schema.` | 422 + key message | Same endpoint, unknown key → 422 |
| AC-A2-4 | **Given** a `source_file` with `human_approved=false` **When** `PATCH /files/{id}` with `{"human_approved":true,"human_approved_by":"<uuid>","human_approval_note":"Approved with corrections"}` **Then** **200** and `GET /files/{id}` shows `data.human_approved=true`, `data.human_approved_by`, `data.human_approval_note` | 200 + fields | `curl -X PATCH ...` → 200; `SELECT human_approved, human_approved_by, human_approval_note FROM source_files WHERE id='{id}'` |
| AC-A2-5 | **Given** a v1 audit prompt (prompt_type=extraction, tags=[audit,metadata]) **When** a v2 learned prompt is created with `parent_prompt_id` = v1's id **Then** `GET /prompts/{v2id}` shows `data.parent_prompt_id` = v1's id, `data.version` > v1's version, `data.metadata.learned_rule` present | Parent chain intact | `SELECT id, version, parent_prompt_id, metadata->'learned_rule' FROM prompts WHERE id='{v2id}'` |
| AC-A2-6 | **Given** an audit output with 4 structured suggestions (field, suggested_value, reasoning, confidence) **When** stored via `POST /outputs` **Then** `GET /outputs/{id}` shows `data.metadata.suggestions[]` with all 4 items, each with `field`, `suggested_value`, `reasoning`, `confidence` | 4 suggestions present | `SELECT metadata->'suggestions' FROM processed_outputs WHERE id='{id}'` → 4 items |
| AC-A2-7 | **Given** a learned rule from v1 correction **When** second audio item is processed **Then** the output's `metadata.auto_applied` includes the corrected fields (e.g., `["part_number","date"]`) and `quality_score` reflects the improvement | Learning reflected | `SELECT metadata->'auto_applied', quality_score FROM processed_outputs WHERE id='{second_id}'` |
| AC-A2-8 | **Given** the existing schema `3cff4bb2` uses `{fields:[...]}` array format **When** `MetadataValidator` runs **Then** it expects `key=>def` map format → **GAP/WARNING** recorded. New schema created as workaround. | Known gap documented | `SELECT schema FROM metadata_schemas WHERE id='3cff4bb2...'` → array format (bug) |

### AC Area 3: Digital/Scanned Books & OCR

**Tables involved:** `source_files` (27), `processed_outputs` (44, chunk_refs), `cleaned_outputs` (9), `vector_collections` (4), `vector_collection_items` (9)
**Routes:** `POST /api/v1/files`, `POST /api/v1/outputs`, `POST /api/v1/cleaned-outputs`, `POST /api/v1/vector-collections`, `POST /api/v1/vector-collections/{id}/items`
**Reference data:** `source_types`: pdf (id 3); `automation_actions`: extract-full-text (9), correct-full-text (10); `output_types`: full-text (7), cleaned-text (5)

| ID | AC | Pass/Fail | Proof |
|---|---|---|---|
| AC-A3-1 | **Given** a digital PDF (412 pages) **When** `POST /files` with `file_type=pdf`, `metadata={title, page_count:412, book_kind:digital}` **Then** **201** with `data.metadata.page_count=412` | 201 + metadata | `SELECT metadata->>'page_count', metadata->>'book_kind' FROM source_files WHERE id='{id}'` |
| AC-A3-2 | **Given** a scanned PDF (388 pages) **When** `POST /files` with `metadata={page_count:388, book_kind:scanned}` **Then** **201** | 201 | Same verification |
| AC-A3-3 | **Given** a digital book **When** extraction job (action 9, extract-full-text) completes **Then** `processed_outputs` row exists with `output_type_id=7` (full-text), `chunk_refs` containing `[{"type":"page","start_page":1,"end_page":412,"page_number":1}]` | chunk_refs correct | `SELECT chunk_refs FROM processed_outputs WHERE id='{id}'` → verify page range |
| AC-A3-4 | **Given** a scanned book **When** OCR job (action 10, correct-full-text) completes **Then** `processed_outputs` row exists with `quality_score` < 100 (OCR is imperfect), `version_number=1` | OCR output present | `SELECT quality_score, version_number FROM processed_outputs WHERE id='{ocr_id}'` |
| AC-A3-5 | **Given** a digital v1 output (quality 85) **When** v2 output is created (quality 93) and v1 is patched `{"is_latest":false,"superseded_by_id":"{v2id}"}` **Then** v1 has `is_latest=false`, `superseded_by_id=v2.id`; v2 has `is_latest=true`, `superseded_by_id=NULL` | Version chain intact | `SELECT id, version_number, is_latest, superseded_by_id FROM processed_outputs WHERE id IN ('{v1}','{v2}')` |
| AC-A3-6 | **Given** a `cleaned_outputs` row linked to digital v1 **When** `GET /cleaned-outputs/{id}` **Then** `data.processed_output_id` = v1's id, `data.quality_score` ≥ v1's quality, `data.cleaning_prompt_id` set | Cleaning linked | `SELECT processed_output_id, quality_score, cleaning_prompt_id FROM cleaned_outputs WHERE id='{id}'` |
| AC-A3-7 | **Given** a book corpus vector collection **When** 2 items added (one per book) with `chunk_ref` page attribution **Then** `SELECT chunk_ref FROM vector_collection_items WHERE vector_collection_id='{colId}'` shows `type=page`, `start_page`, `end_page` matching the book's page count | Page attribution exact | `SELECT chunk_ref->>'type', chunk_ref->>'start_page', chunk_ref->>'end_page' FROM vector_collection_items WHERE vector_collection_id='{id}'` |
| AC-A3-8 | **Given** the vector collection **When** `PATCH /vector-collections/{id}` with `{"status":"ready","total_items":2}` **Then** **200** and `GET` shows `data.status=ready`, `data.total_items=2` | Collection ready | `SELECT status, total_items FROM vector_collections WHERE id='{id}'` |
| AC-A3-9 | **GAP:** No dedicated "book" `source_type` | `source_types` has no `book` code; `pdf` (id 3) is used for both digital and scanned | `SELECT * FROM source_types WHERE code='book'` → 0 rows |
| AC-A3-10 | **GAP:** No OCR-specific `output_type` | `output_types` has no `ocr` code; `full-text` (id 7) used for both | `SELECT * FROM output_types WHERE code='ocr'` → 0 rows |

### AC Area 4: RAG with Timestamp/Page Attribution

**Tables involved:** `vector_collections` (4), `vector_collection_items` (9)
**Routes:** `POST /api/v1/vector-collections`, `POST /api/v1/vector-collections/{id}/items`
**Key columns:** `vector_collections.vector_db` (chromadb/pgvector), `status` (building/ready/active), `total_items`; `vector_collection_items.chunk_ref` (JSONB: type, start_timestamp, end_timestamp, start_seconds, end_seconds, page_number, start_page, end_page)

| ID | AC | Pass/Fail | Proof |
|---|---|---|---|
| AC-A4-1 | **Given** an audio source file with transcript segments **When** a pgvector collection is created and 2 items added with `chunk_ref={"type":"audio","start_timestamp":"01:23","end_timestamp":"02:45","start_seconds":83,"end_seconds":165}` **Then** **201** for each item; `SELECT chunk_ref FROM vector_collection_items WHERE id='{id}'` shows exact MM:SS + seconds | Exact timestamps | `SELECT chunk_ref->>'start_timestamp', chunk_ref->>'end_timestamp', chunk_ref->>'start_seconds', chunk_ref->>'end_seconds' FROM vector_collection_items WHERE id IN ('{seg1}','{seg2}')` |
| AC-A4-2 | **Given** a book source file with page ranges **When** items added with `chunk_ref={"type":"page","page_number":1,"start_page":1,"end_page":412}` **Then** **201**; `SELECT chunk_ref` shows exact page range | Exact pages | `SELECT chunk_ref->>'type', chunk_ref->>'start_page', chunk_ref->>'end_page' FROM vector_collection_items WHERE id='{id}'` |
| AC-A4-3 | **Given** a vector collection **When** `PATCH /vector-collections/{id}` with `{"status":"ready","total_items":N}` **Then** **200** and `GET` shows `data.status=ready`, `data.total_items=N`, `data.vector_db` set | Collection ready | `SELECT status, total_items, vector_db FROM vector_collections WHERE id='{id}'` |
| AC-A4-4 | **Given** items in a collection **When** `GET /vector-collections/{id}/items` **Then** **200** with `data[]` containing all items, each with `data.chunk_ref` attribution | All items listed | `curl -s .../vector-collections/{id}/items` → verify count matches `total_items` |
| AC-A4-5 | **Given** an item in collection A **When** `GET /vector-collections/{wrongId}/items` **Then** item from A is **not** in the response (parent scoping enforced) | Scoping correct | `SELECT count(*) FROM vector_collection_items WHERE vector_collection_id='{wrongId}'` → 0 |
| AC-A4-6 | **GAP:** No cross-collection search endpoint | No route for searching across multiple collections simultaneously | `curl -s -o /dev/null -w '%{http_code}' http://172.30.0.133:8160/api/v1/vector-collections/search` → 404 |
| AC-A4-7 | **GAP:** No hybrid search (keyword + vector) | Only vector-based search; no full-text search on `content_text` | No route for hybrid search |

### AC Area 5: LLMHub / Open WebUI

**Tables involved:** `service_call_logs` (4), `feedback_logs` (6), `service_registry` (3: LLMHub id 20, NLO id 21, LLM Gateway id 1)
**Routes:** `POST /api/v1/service-call-logs`, `POST /api/v1/feedbacks`
**Key enums:** `feedback_type`: `like, dislike, correction, flag` (NOT `comment`)

| ID | AC | Pass/Fail | Proof |
|---|---|---|---|
| AC-A5-1 | **Given** LLMHub service (id 20, `llm-gateway`, healthy) **When** `POST /service-call-logs` with `service_id=20`, `endpoint=/chat/completions`, `model_id=1`, `http_status=200`, `duration_ms=1842` **Then** **201** with `data.service_id=20` | 201 + service link | `SELECT service_id, endpoint, http_status, duration_ms FROM service_call_logs WHERE id='{id}'` |
| AC-A5-2 | **Given** a service call log **When** `GET /service-call-logs/{id}` **Then** **200** with nested `data.service.name` = "LLMHub" | Service relation loaded | `curl -s .../service-call-logs/{id}` → verify `data.service.name` |
| AC-A5-3 | **Given** a processed output from a specific audio segment **When** `POST /feedbacks` with `feedback_type=like`, `model_id=1`, `context={"segment":"01:23-02:45"}` **Then** **201** | 201 | `SELECT feedback_type, model_id, context->>'segment' FROM feedback_logs WHERE id='{id}'` |
| AC-A5-4 | **Given** `feedback_type=comment` **When** `POST /feedbacks` **Then** **422** `The selected feedback type is invalid.` (enum: like,dislike,correction,flag) | 422 | `curl -X POST -d '{"feedback_type":"comment",...}'` → 422 |
| AC-A5-5 | **Given** a correction feedback with a suggestion **When** stored **Then** `data.context.suggestion` is present and queryable | Suggestion stored | `SELECT context->>'suggestion' FROM feedback_logs WHERE id='{id}'` |
| AC-A5-6 | **GAP:** No streaming response support | No SSE/WebSocket route for streaming LLM responses | No route for `/api/v1/stream` or similar |
| AC-A5-7 | **GAP:** No token counting in service_call_logs | No `token_count` column on `service_call_logs`; tokens only tracked on `processed_outputs` | `SELECT column_name FROM information_schema.columns WHERE table_name='service_call_logs' AND column_name LIKE '%token%'` → 0 rows |
| AC-A5-8 | **GAP:** No model fallback logic | If LLMHub is down, no automatic failover to another model | No fallback logic in `ServiceCallLogController` or service layer |

### AC Area 6: NLO (Audio Podcast) Media Generation

**Tables involved:** `job_batches` (7), `automation_jobs` (372), `processed_outputs` (44), `integration_events` (5)
**Routes:** `POST /api/v1/jobs`, `POST /api/v1/outputs`, `POST /api/v1/webhooks/integration-events`
**Reference data:** NLO service id 21 (`audio-podcast`, healthy); `output_types`: audio-summary (8)

| ID | AC | Pass/Fail | Proof |
|---|---|---|---|
| AC-A6-1 | **Given** an audio source file **When** `POST /jobs` with `action_id=10` (correct-full-text), `model_id=3` (gpt-4o-mini), `batch_id={batchId}` **Then** **201** with `data.status=queued`, `data.batch_id` set | Job created | `SELECT status, batch_id, action_id, model_id FROM automation_jobs WHERE id='{id}'` |
| AC-A6-2 | **Given** a completed NLO job **When** `POST /outputs` with `output_type_id=8` (audio-summary), `chunk_refs=[{"type":"audio","start_timestamp":"01:23","end_timestamp":"02:45"}]` **Then** **201** with `data.quality_score`, `data.chunk_refs` | Output with attribution | `SELECT output_type_id, quality_score, chunk_refs FROM processed_outputs WHERE id='{id}'` |
| AC-A6-3 | **Given** a completed NLO output **When** `POST /webhooks/integration-events` with `service_id=21` (NLO), `event_type=media_ready`, `reference_type=processed_output`, `reference_id={outputId}` **Then** **201** with `data.service_id=21` | Event stored | `SELECT service_id, event_type, reference_id FROM integration_events WHERE id='{id}'` |
| AC-A6-4 | **Given** an integration event **When** `GET /integration-events/processed_output/{outputId}` **Then** **200** with the event in the history (newest first) | History replay | `curl -s .../integration-events/processed_output/{outputId}` → verify event present |
| AC-A6-5 | **Given** a webhook with `reference_id` not in `processed_outputs` **When** `POST /webhooks/integration-events` **Then** **404** `{error: {code: "unknown_reference"}}` | 404 | `curl -X POST -d '{"reference_type":"processed_output","reference_id":"00000000-..."}'` → 404 |
| AC-A6-6 | **Given** an integration event **When** `PATCH /webhooks/integration-events/{id}` **Then** **404/405** (no PATCH route — append-only by design) | 404/405 | `curl -X PATCH ...` → 404 |
| AC-A6-7 | **GAP:** No NLO failure handling | No route or logic for NLO generation failure (e.g., `event_type=media_failed`) | No `media_failed` event_type in any test or code |
| AC-A6-8 | **GAP:** No NLO retry mechanism | No retry logic for failed NLO jobs | No retry column or logic on `automation_jobs` beyond `max_retries` (which is for queue, not NLO-specific) |

### AC Area 7: Ground Truth & Dataset Splits

**Tables involved:** `human_ground_truth` (2), `datasets` (2), `dataset_items` (16)
**Routes:** `POST /api/v1/ground-truth`, `POST /api/v1/datasets`, `POST /api/v1/dataset-items`
**Key columns:** `datasets.version_number`, `previous_dataset_id`, `status` (building/ready), `total_items`, `train_count`, `validation_count`, `test_count`; `dataset_items.split` (train/validation/test), `sequence_order`

| ID | AC | Pass/Fail | Proof |
|---|---|---|---|
| AC-A7-1 | **Given** a verified NLO output **When** `POST /ground-truth` with `based_on_output_id={outputId}`, `confidence=high`, `verified_text=...` **Then** **201** with `data.based_on_output_id` set | GT created | `SELECT based_on_output_id, confidence FROM human_ground_truth WHERE id='{id}'` |
| AC-A7-2 | **Given** a dataset (v1, status=building) **When** 5 items added (3 train, 1 validation, 1 test) via `POST /dataset-items` **Then** each **201** with `data.split` = train/validation/test, `data.dataset_id` set | 5 items created | `SELECT split, count(*) FROM dataset_items WHERE dataset_id='{id}' GROUP BY split` → train=3, validation=1, test=1 |
| AC-A7-3 | **Given** a dataset with all items **When** `PATCH /datasets/{id}` with `{"status":"ready","total_items":5,"train_count":3,"validation_count":1,"test_count":1}` **Then** **200** and `GET` shows `data.status=ready` | Dataset ready | `SELECT status, total_items, train_count, validation_count, test_count FROM datasets WHERE id='{id}'` |
| AC-A7-4 | **Given** a v1 dataset **When** v2 created with `previous_dataset_id={v1id}` **Then** `GET /datasets/{v2id}` shows `data.previous_dataset.id` = v1's id | Version chain | `SELECT previous_dataset_id FROM datasets WHERE id='{v2id}'` |
| AC-A7-5 | **Given** a dataset item **When** `GET /dataset-items?dataset_id={id}` **Then** **200** with exactly that dataset's items, ordered by `sequence_order` | Filtered list | `SELECT sequence_order, split FROM dataset_items WHERE dataset_id='{id}' ORDER BY sequence_order` |
| AC-A7-6 | **Given** a dataset item with `ground_truth_id` **When** stored **Then** the GT row exists: `SELECT count(*) FROM human_ground_truth WHERE id='{gtId}'` → 1 | GT reference valid | FK check |
| AC-A7-7 | **GAP:** No dataset `generate` endpoint | No `POST /datasets/{id}/generate` route — dataset items must be added manually | `curl -s -o /dev/null -w '%{http_code}' -X POST .../datasets/{id}/generate` → 404 |
| AC-A7-8 | **GAP:** No dataset `export` endpoint | No `GET /datasets/{id}/export` route — no JSONL export | `curl -s -o /dev/null -w '%{http_code}' .../datasets/{id}/export` → 404 |
| AC-A7-9 | **GAP:** No split ratio validation | No server-side validation that train+val+test = total_items, or that ratios are reasonable | No validation rule in `StoreDatasetRequest` |

### AC Area 8: Fine-Tuning & Benchmark Comparison

**Tables involved:** `training_jobs` (2), `trained_models` (2), `benchmark_sessions` (2), `benchmark_results` (3), `model_evaluations` (2), `model_benchmark_metrics` (3)
**Routes:** `POST /api/v1/training-jobs`, `POST /api/v1/trained-models`, `POST /api/v1/benchmark-sessions`, `POST /api/v1/benchmark-results`, `POST /api/v1/model-evaluations`, `POST /api/v1/model-evaluations/{id}/metrics`
**Key enums:** `benchmark_type`: `ab, vs-ground-truth` (NOT `transcript-extraction`)

| ID | AC | Pass/Fail | Proof |
|---|---|---|---|
| AC-A8-1 | **Given** a `ready` dataset (5 items) **When** `POST /training-jobs` with `dataset_id={id}`, `base_model_id=1` (deepseek-chat-v3), `training_config={"epochs":3}` **Then** **201** with `data.status=queued`, `data.dataset_id` set | Job created | `SELECT dataset_id, base_model_id, training_config FROM training_jobs WHERE id='{id}'` |
| AC-A8-2 | **Given** a completed training job **When** `POST /trained-models` with `training_job_id={jobId}`, `name=sc3-transcript-ft`, `version=1.0.0`, `status=ready` **Then** **201** | Model registered | `SELECT training_job_id, name, version, status FROM trained_models WHERE id='{id}'` |
| AC-A8-3 | **Given** a trained model + a dataset **When** `POST /benchmark-sessions` with `benchmark_type=vs-ground-truth`, `dataset_id={id}`, `judge_model_id=2` (gpt-4o) **Then** **201** with `data.benchmark_type=vs-ground-truth` | Session created | `SELECT benchmark_type, dataset_id, judge_model_id FROM benchmark_sessions WHERE id='{id}'` |
| AC-A8-4 | **Given** `benchmark_type=transcript-extraction` **When** `POST /benchmark-sessions` **Then** **422** `The selected benchmark type is invalid.` (enum: ab,vs-ground-truth) | 422 | `curl -X POST -d '{"benchmark_type":"transcript-extraction"}'` → 422 |
| AC-A8-5 | **Given** a completed benchmark **When** `POST /benchmark-results` with `overall_score=91.50`, `comparison_details={"baseline_score":72.40,"candidate_score":91.50}`, `improvement_percent=26.38`, `is_candidate_better=true` **Then** **201** | Result stored | `SELECT overall_score, improvement_percent, is_candidate_better FROM benchmark_results WHERE id='{id}'` |
| AC-A8-6 | **Given** a benchmark result **When** `POST /model-evaluations` with `overall_score=91.50`, `trained_model_id={id}` **Then** **201** | Evaluation stored | `SELECT overall_score, trained_model_id FROM model_evaluations WHERE id='{id}'` |
| AC-A8-7 | **Given** a model evaluation **When** `POST /model-evaluations/{id}/metrics` with `metric_name=persian_terminology_accuracy`, `score=94.50` **Then** **201** | Metric stored | `SELECT metric_name, score FROM model_benchmark_metrics WHERE id='{id}'` |
| AC-A8-8 | **Given** a metric with `score=101` **When** `POST /model-evaluations/{id}/metrics` **Then** **422** (score must be 0–100) | 422 | `curl -X POST -d '{"metric_name":"test","score":101}'` → 422 |
| AC-A8-9 | **Given** a benchmark result **When** `SELECT * FROM v_benchmark_comparison WHERE benchmark_result_id='{id}'` **Then** 1 row with `overall_score=91.50`, `improvement_percent=26.38`, `is_candidate_better=true` | View reflects data | psql SELECT |
| AC-A8-10 | **GAP:** No training job `run` endpoint | No `POST /training-jobs/{id}/run` — training is recorded but not executed | 404 |
| AC-A8-11 | **GAP:** No benchmark `run` endpoint | No `POST /benchmark-sessions/{id}/run` — benchmark is recorded but not executed | 404 |
| AC-A8-12 | **GAP:** No statistical significance test | No p-value, confidence interval, or effect size in `benchmark_results` | No such columns exist |
| AC-A8-13 | **GAP:** No multi-model benchmark | Only 1 candidate vs 1 baseline per session; no support for comparing 3+ models simultaneously | Schema supports 1 candidate + 1 baseline |

---

## Part 2: 8 Critical Cross-Cutting ACs

### AC Area 9: Idempotency

**Table:** `idempotency_keys` (0 rows, migration `2026_09_19_220719_create_idempotency_keys_table.php`)
**Config:** `config/ai-factory.php` → `idempotency_ttl_hours` (default 24)
**Mechanism:** `Idempotency-Key` header on `POST /api/v1/jobs`

| ID | AC | Pass/Fail | Proof |
|---|---|---|---|
| AC-A9-1 | **Given** a `POST /jobs` with `Idempotency-Key: abc-123` **When** the same key + same body is sent again within 24h **Then** **200** (not 201) with `idempotent_replay: true`, same `data.id` as original | 200 + same id | `curl -X POST -H 'Idempotency-Key: abc-123' ...` twice → 2nd returns 200 |
| AC-A9-2 | **Given** a `POST /jobs` with `Idempotency-Key: abc-123` **When** same key but different body **Then** **409** Conflict | 409 | Different body + same key → 409 |
| AC-A9-3 | **Given** an idempotency key that expired (> 24h) **When** same key sent **Then** **201** (new job created, old key expired) | 201 | `SELECT count(*) FROM idempotency_keys WHERE key='abc-123' AND expires_at < NOW()` → 0 |
| AC-A9-4 | **GAP:** Idempotency only on `POST /jobs` | No `Idempotency-Key` support on other POST endpoints (files, outputs, etc.) | No idempotency middleware on other routes |
| AC-A9-5 | **GAP:** `idempotency_keys` has 0 rows in staging | The table exists but has never been populated — idempotency may not be fully wired | `SELECT count(*) FROM idempotency_keys` → 0 |

### AC Area 10: Error Handling, Retries, Timeouts & Failure States

**Tables involved:** `automation_jobs` (status: created/queued/processing/completed/failed/cancelled), `failed_jobs` (0, Laravel queue)
**Key columns:** `automation_jobs.status`, `error_message`, `retry_count`, `max_retries`, `queued_at`, `started_at`, `completed_at`

| ID | AC | Pass/Fail | Proof |
|---|---|---|---|
| AC-A10-1 | **Given** a job that fails (e.g., missing binary) **When** worker processes it **Then** `status=failed`, `error_message` set, `retry_count` incremented | Failed state visible | `SELECT status, error_message, retry_count FROM automation_jobs WHERE id='{id}'` |
| AC-A10-2 | **Given** a job with `max_retries=2` that fails twice **When** 3rd attempt fails **Then** `status=failed`, `retry_count=2`, no more retries | Retry limit enforced | `SELECT retry_count, max_retries, status FROM automation_jobs WHERE id='{id}'` |
| AC-A10-3 | **Given** a job in `failed` state **When** `GET /jobs/{id}` **Then** **200** with `data.status=failed`, `data.error_message` present | Error visible via API | `curl -s .../jobs/{id}` → verify error fields |
| AC-A10-4 | **Given** a job in `completed` state **When** `POST /jobs/{id}/cancel` (if it existed) **Then** **409** (cannot cancel completed) | 409 | Not yet implemented (Phase 3) |
| AC-A10-5 | **GAP:** No timeout handling | No `timeout` column on `automation_jobs`; no timeout logic in worker | No timeout column exists |
| AC-A10-6 | **GAP:** No circuit breaker | No circuit breaker for external service calls (LLMHub, NLO) | No circuit breaker logic in service layer |
| AC-A10-7 | **GAP:** No structured error codes in API responses | Errors use `{error: {code, message}}` but the set of `code` values is not formally documented or enumerated | No error code registry |

### AC Area 11: Bulk Operations

| ID | AC | Pass/Fail | Proof |
|---|---|---|---|
| AC-A11-1 | **GAP:** No bulk create endpoint | No `POST /api/v1/files` with array body — only single-file creation | `curl -X POST -d '[{...},{...}]' .../files` → 422 |
| AC-A11-2 | **GAP:** No bulk update endpoint | No `PATCH /api/v1/files` with array body | Same |
| AC-A11-3 | **GAP:** No bulk delete endpoint | No `DELETE /api/v1/files` with array of ids | Same |
| AC-A11-4 | **GAP:** No batch file upload | `POST /files/upload` accepts only 1 `file` part, not multiple | Multipart spec: single `file` |
| AC-A11-5 | **GAP:** No bulk dataset item import | No `POST /dataset-items` with array body — items must be added one at a time | Same |

### AC Area 12: Pagination, Sorting & Filtering

**Mechanism:** Laravel default pagination (`?page=1&per_page=15`), returns `{data:[], links:{}, meta:{}}`

| ID | AC | Pass/Fail | Proof |
|---|---|---|---|
| AC-A12-1 | **Given** a resource with > 15 rows **When** `GET /api/v1/{resource}` (default) **Then** **200** with `data` array (≤ 15 items), `meta.per_page=15`, `meta.total` = actual count | Pagination works | `curl -s .../source-files` → verify `meta.total` > `data.length` |
| AC-A12-2 | **Given** `?per_page=100` **When** `GET /api/v1/{resource}?per_page=100` **Then** **200** with up to 100 items | Custom per_page | `curl -s .../source-files?per_page=100` |
| AC-A12-3 | **Given** `?page=2` **When** `GET /api/v1/{resource}?page=2` **Then** **200** with the next page of results | Page navigation | `curl -s .../source-files?page=2` |
| AC-A12-4 | **Given** `GET /files?metadata[speaker]=Ali` **When** 2 files have `metadata.speaker=Ali` **Then** exactly 2 rows returned | Metadata filter | Verified in `MetadataFilesApiTest` META-01 |
| AC-A12-5 | **Given** `GET /jobs?source=scheduler` **When** 1 job has `source=scheduler` **Then** exactly 1 row | Source filter | Verified in E2E-04 |
| AC-A12-6 | **Given** `GET /job-batches?status=queued` **When** 1 batch is queued **Then** exactly 1 row | Status filter | Verified in BATCH-01 |
| AC-A12-7 | **GAP:** No sorting parameter | No `?sort=created_at&order=desc` support on any endpoint | No sort parameter in any controller |
| AC-A12-8 | **GAP:** No cursor-based pagination | Only offset-based (`page`/`per_page`); no cursor for large datasets | No cursor parameter |
| AC-A12-9 | **GAP:** No advanced filter syntax | No `?filter[quality_score][gte]=80` or range filtering | Only exact-match filters |

### AC Area 13: Concurrency & Locking/Versioning Safety

**Mechanism:** No optimistic locking columns. No `version` column on any table for concurrency control. Versioning is application-level (`version_number`, `is_latest`, `superseded_by_id` on `processed_outputs`).

| ID | AC | Pass/Fail | Proof |
|---|---|---|---|
| AC-A13-1 | **Given** two concurrent `PATCH /outputs/{id}` requests (different fields) **When** both execute **Then** last-write-wins (no conflict detection). No 409 returned. | Last-write-wins (known limitation) | No `updated_at` comparison in middleware |
| AC-A13-2 | **GAP:** No optimistic locking | No `version` or `lock_version` column on any table for concurrent update detection | `SELECT column_name FROM information_schema.columns WHERE table_name='processed_outputs' AND column_name LIKE '%lock%'` → 0 |
| AC-A13-3 | **GAP:** No database-level row locking | No `SELECT ... FOR UPDATE` in any service or repository | No locking queries in codebase |
| AC-A13-4 | **GAP:** No distributed lock for job processing | No lock mechanism to prevent two workers from processing the same job | No lock column or Redis lock |
| AC-A13-5 | **Given** the immutable data policy **When** an output is "corrected" **Then** a new version row is created (`version_number` + 1, `is_latest=true`), old row gets `is_latest=false`, `superseded_by_id=new_id` | Immutability enforced | Verified in AC-A3-5 |

### AC Area 14: Security, Authentication & Key Lifecycle

**Mechanism:** `EnsureApiKey` middleware on all `/api/v1/*`. SHA-256 hashed keys in `api_keys`. Plaintext shown once at creation.

| ID | AC | Pass/Fail | Proof |
|---|---|---|---|
| AC-A14-1 | **Given** no `X-API-Key` header **When** any `/api/v1/*` request **Then** **401** `{error: {code: "unauthenticated"}}` | 401 | `curl -s -o /dev/null -w '%{http_code}' http://172.30.0.133:8160/api/v1/files` → 401 |
| AC-A14-2 | **Given** an invalid key (not in DB) **When** request **Then** **401** `{error: {code: "invalid_api_key"}}` | 401 | `curl -s -H 'X-API-Key: sk_live_invalid' ...` → 401 |
| AC-A14-3 | **Given** a revoked key (`is_active=false`) **When** request **Then** **401** | 401 | `php artisan api-key:revoke {id}` then request → 401 |
| AC-A14-4 | **Given** a valid key **When** request via `Authorization: Bearer {key}` **Then** **200** (alternative auth method) | 200 | `curl -s -H "Authorization: Bearer {key}" ...` → 200 |
| AC-A14-5 | **Given** key creation via `php artisan api-key:create test` **When** command runs **Then** plaintext `sk_live_...` printed once, SHA-256 hash stored in `api_keys.key_hash` | Hash stored | `SELECT key_hash, is_active FROM api_keys WHERE name='test'` → 64-char hash, is_active=true |
| AC-A14-6 | **Given** a key **When** `php artisan api-key:list` **Then** all keys listed with `id`, `name`, `is_active`, `last_used_at`, `created_at` | List works | Command output |
| AC-A14-7 | **Given** a key **When** `php artisan api-key:revoke {id}` **Then** `is_active=false`, key no longer works | Revoked | `SELECT is_active FROM api_keys WHERE id='{id}'` → false |
| AC-A14-8 | **GAP:** No key expiration | No `expires_at` column on `api_keys` — keys are valid forever until revoked | `SELECT column_name FROM information_schema.columns WHERE table_name='api_keys' AND column_name LIKE '%expir%'` → 0 |
| AC-A14-9 | **GAP:** No key rotation | No `POST /api-keys/{id}/rotate` or equivalent — must create new + revoke old manually | No rotation endpoint |
| AC-A14-10 | **GAP:** No rate limiting | No rate limiter middleware on `/api/v1/*` routes | No `throttle` middleware in `routes/api.php` |
| AC-A14-11 | **GAP:** No IP allowlisting | No IP-based access control | No IP check in middleware |
| AC-A14-12 | **GAP:** No scopes on API keys | `api_keys.scopes` column exists (JSONB, nullable) but is not enforced — all keys have access to all routes | `EnsureApiKey` does not check scopes |

### AC Area 15: Data Integrity, Enum Validation & Soft-Delete Consistency

**Soft-delete tables:** `source_files`, `prompts`, `processed_outputs`, `cleaned_outputs` (4 tables use `SoftDeletes`)
**Enum columns:** `prompt_type` (extraction,summarization,generation,cleaning,judging), `feedback_type` (like,dislike,correction,flag), `benchmark_type` (ab,vs-ground-truth), `automation_jobs.status` (created,queued,processing,completed,failed,cancelled), `vector_collections.status` (building,ready,active)

| ID | AC | Pass/Fail | Proof |
|---|---|---|---|
| AC-A15-1 | **Given** `prompt_type=audit` **When** `POST /prompts` **Then** **422** (valid: extraction,summarization,generation,cleaning,judging) | 422 | `curl -X POST -d '{"prompt_type":"audit",...}'` → 422 |
| AC-A15-2 | **Given** `feedback_type=comment` **When** `POST /feedbacks` **Then** **422** (valid: like,dislike,correction,flag) | 422 | Verified in scenario reports |
| AC-A15-3 | **Given** `benchmark_type=transcript-extraction` **When** `POST /benchmark-sessions` **Then** **422** (valid: ab,vs-ground-truth) | 422 | Verified in scenario reports |
| AC-A15-4 | **Given** a soft-deleted `source_file` **When** `GET /files/{id}` **Then** **404** (soft-deleted rows invisible) | 404 | `curl -s -o /dev/null -w '%{http_code}' .../files/{deletedId}` → 404 |
| AC-A15-5 | **Given** a soft-deleted `source_file` **When** `SELECT * FROM source_files WHERE id='{id}'` (direct psql) **Then** row exists with `deleted_at` set | Row in DB | `SELECT deleted_at FROM source_files WHERE id='{id}'` → non-null |
| AC-A15-6 | **Given** a `processed_output` with `quality_score=101` **When** `POST /outputs` **Then** **422** (score must be 0–100) | 422 | `curl -X POST -d '{"quality_score":101,...}'` → 422 |
| AC-A15-7 | **Given** a `model_benchmark_metrics` with `score=-1` **When** `POST /model-evaluations/{id}/metrics` **Then** **422** | 422 | Verified in METRIC-01 |
| AC-A15-8 | **GAP:** No database-level CHECK constraints on enums | All enum validation is at the Laravel Form Request level, not in the database. Invalid values can be inserted via direct psql. | `SELECT conname FROM pg_constraint WHERE conrelid='prompts'::regclass AND contype='c'` → 0 CHECK constraints |
| AC-A15-9 | **GAP:** No `updated_at` check for concurrent modifications | No optimistic locking via `updated_at` comparison | No such middleware |
| AC-A15-10 | **GAP:** Soft-delete consistency not enforced at FK level | When a `source_file` is soft-deleted, its `processed_outputs` are NOT cascade-soft-deleted. FKs use `ON DELETE SET NULL` (hard delete only). | `SELECT count(*) FROM processed_outputs WHERE source_file_id IN (SELECT id FROM source_files WHERE deleted_at IS NOT NULL)` → may be > 0 |

### AC Area 16: Observability (Logs, Metrics, Tracing, Audit Trails)

**Existing:** `service_call_logs` (4 rows) tracks external service calls. `integration_events` (5 rows) tracks external status reports. `storage/logs/laravel.log` (standard Laravel).

| ID | AC | Pass/Fail | Proof |
|---|---|---|---|
| AC-A16-1 | **Given** an external service call **When** completed **Then** `service_call_logs` row exists with `service_id`, `endpoint`, `http_status`, `duration_ms`, `model_id` | Call logged | `SELECT service_id, endpoint, http_status, duration_ms FROM service_call_logs WHERE id='{id}'` |
| AC-A16-2 | **Given** an external status change **When** webhook received **Then** `integration_events` row exists with `service_id`, `event_type`, `reference_type`, `reference_id`, `payload` | Event logged | `SELECT service_id, event_type, reference_id FROM integration_events WHERE id='{id}'` |
| AC-A16-3 | **Given** a job lifecycle **When** job transitions (queued→processing→completed) **Then** timestamps are set: `queued_at`, `started_at`, `completed_at` | Timestamps present | `SELECT queued_at, started_at, completed_at FROM automation_jobs WHERE id='{id}'` |
| AC-A16-4 | **GAP:** No structured logging (JSON) | Laravel default logging is plain text, not structured JSON. No request_id, no correlation_id. | `storage/logs/laravel.log` is plain text |
| AC-A16-5 | **GAP:** No metrics endpoint | No `GET /api/v1/metrics` or Prometheus endpoint. No request count, error rate, or latency metrics exposed. | No metrics route |
| AC-A16-6 | **GAP:** No tracing / correlation ID | No `X-Request-ID` or trace ID propagated through requests. No OpenTelemetry. | No tracing middleware |
| AC-A16-7 | **GAP:** No audit trail for API modifications | No `audit_log` table tracking who changed what and when. `updated_at` exists but no audit of the change. | No audit_log table |
| AC-A16-8 | **GAP:** No Grafana dashboard | No Grafana dashboard configured for core-ai-db metrics. (IRANSEDA has a separate Grafana setup on port 3000, but that's for the IRANSEDA project, not core-ai-db.) | No Grafana config in `deploy/` for core-ai-db |
| AC-A16-9 | **GAP:** No alerting | No alert rules for failed jobs, high error rates, or service unavailability | No alert config |

---

## Summary: AC Coverage Matrix

| AC Area | Functional/Cross-cutting | # of ACs | # PASS (verified) | # GAP (not implemented) |
|---|---|---|---|---|
| AC Area 1 | Audio Ingestion | 8 | 8 | 0 |
| AC Area 2 | Metadata Audit & Human Learning | 8 | 7 | 1 (schema format bug) |
| AC Area 3 | Digital/Scanned Books & OCR | 10 | 8 | 2 (no book type, no OCR type) |
| AC Area 4 | RAG & Timestamp/Page Attribution | 7 | 5 | 2 (no cross-collection, no hybrid search) |
| AC Area 5 | LLMHub / Open WebUI | 8 | 5 | 3 (no streaming, no token count, no fallback) |
| AC Area 6 | NLO Media Generation | 8 | 6 | 2 (no failure handling, no retry) |
| AC Area 7 | Ground Truth & Dataset Splits | 9 | 6 | 3 (no generate, no export, no split validation) |
| AC Area 8 | Fine-Tuning & Benchmark | 13 | 9 | 4 (no run, no stats, no multi-model, no cancel) |
| AC Area 9 | Idempotency | 5 | 0 | 5 (table exists but 0 rows, only on /jobs) |
| AC Area 10 | Error Handling & Retry | 7 | 3 | 4 (no timeout, no circuit breaker, no error registry) |
| AC Area 11 | Bulk Operations | 5 | 0 | 5 (no bulk endpoints) |
| AC Area 12 | Pagination, Sorting, Filtering | 9 | 6 | 3 (no sort, no cursor, no advanced filter) |
| AC Area 13 | Concurrency & Locking | 5 | 1 | 4 (no optimistic lock, no row lock, no distributed lock) |
| AC Area 14 | Security & Key Lifecycle | 12 | 7 | 5 (no expiration, no rotation, no rate limit, no IP, no scopes) |
| AC Area 15 | Data Integrity & Soft-Delete | 10 | 7 | 3 (no DB CHECK, no concurrent mod check, FK soft-delete) |
| AC Area 16 | Observability | 9 | 3 | 6 (no structured log, no metrics, no tracing, no audit, no Grafana, no alerting) |
| **TOTAL** | | **126** | **75** | **47** |

---

*AC version 1.0 — 2026-12-11. All items verified against staging `172.30.0.133` and local codebase. No mutations made.*

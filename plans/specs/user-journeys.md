# core-ai-db — Formal End-to-End User Journeys

**Version:** 1.0
**Date:** 2026-12-11
**Scope:** 3 existing journeys (verified in staging with curl+psql proof) + 7 missing journeys (designed from verified schema, routes, and models).
**Grounding:** Every table, route, column, and enum below is traceable to `routes/api.php`, `unrouted-tables-and-dod-ac-audit.md`, the scenario proof reports, and the live codebase.

> **Relationship to existing docs:** `plans/acceptance-e2e-backlog.md` maps E2E-01…E2E-09 to `PipelineE2eTest` methods. `plans/acceptance-delivery-plan.md` contains 14 Epics and 34 User Stories. This document consolidates those into **10 concrete journeys** with step-by-step actors, API/CLI/DB touchpoints, and expected outcomes. The 3 existing journeys are grounded in the verified scenario reports (`scenarios-with-proof-report.md`). The 7 missing journeys are **design specifications** — they describe the intended workflow using only verified tables, routes, and columns; they are NOT yet implemented end-to-end.

---

## Table of Contents

| # | Journey | Status | Primary Tables |
|---|---|---|---|
| J-01 | Audio Ingestion, Metadata Audit & Human Learning | **EXISTS** (verified) | `source_files`, `metadata_schemas`, `prompts`, `processed_outputs`, `job_batches`, `automation_jobs` |
| J-02 | Digital/Scanned Book Ingestion, OCR & Page Attribution | **EXISTS** (verified) | `source_files`, `processed_outputs`, `cleaned_outputs`, `vector_collections`, `vector_collection_items` |
| J-03 | Integrated E2E: RAG → LLMHub → NLO → Dataset → Fine-Tuning → Benchmark | **EXISTS** (verified) | `vector_collections`, `service_call_logs`, `feedback_logs`, `integration_events`, `human_ground_truth`, `datasets`, `training_jobs`, `trained_models`, `benchmark_sessions`, `model_evaluations` |
| J-04 | Admin & API Key Management | **MISSING** (design) | `api_keys` (no REST route) |
| J-05 | Flow-Based Automation & Batch Close-Out | **MISSING** (design) | `automation_flows`, `job_batches`, `automation_jobs` |
| J-06 | Model Release Pipeline | **MISSING** (design) | `trained_models`, `model_evaluations`, `model_releases`, `release_reports` |
| J-07 | Feedback Loop & Continuous Improvement | **MISSING** (design) | `feedback_logs`, `prompts`, `metadata_schemas`, `datasets` |
| J-08 | Error Recovery & Job Retry | **MISSING** (design) | `automation_jobs`, `failed_jobs`, `job_batches` |
| J-09 | Multi-User Collaboration & Review/Approval | **MISSING** (design) | `users`, `source_files`, `processed_outputs`, `feedback_logs` |
| J-10 | Project Onboarding & Schema Setup | **MISSING** (design) | `projects`, `metadata_schemas`, `source_types`, `source_files` |

---

## J-01: Audio Ingestion, Metadata Audit & Human Learning

**Status:** EXISTS — verified end-to-end in staging (Scenario 1, `scenarios-with-proof-report.md`)
**Actor:** Content Operator (uses API key)
**Goal:** Ingest audio lectures, audit metadata with LLM suggestions, human-approve corrections, and persist learned rules for subsequent items.

### Step-by-Step

| Step | Actor | Action | API/CLI/DB Touchpoint | Expected Outcome |
|------|-------|--------|----------------------|-----------------|
| 1 | Operator | Discover reference data | `GET /api/v1/source-types` → 200 | `audio` (id 1) present in response. `source_types` table: 8 rows. |
| 2 | Operator | Create metadata schema for audio lectures | `POST /api/v1/metadata-schemas` with `name`, `scope=audio`, `schema={date:{type:string,required:true}, topic:{type:string,required:true}, lesson_number:{type:integer,required:true}, ...}` | 201. `metadata_schemas` row created with map-format schema. `MetadataValidator` will enforce this schema on all audio files. |
| 3 | Operator | Upload audio file #1 (mp3) | `POST /api/v1/files/upload` (multipart: `file`, `metadata[speaker]`, `metadata[date]`, `metadata[topic]`, `metadata[lesson_number]`) | 201. `source_files` row: `file_type=mp3`, `processing_status=registered`, `checksum_sha256` set, `created_by` = caller key UUID. **If metadata is incomplete/wrong type/unknown key → 422** (schema enforcement). |
| 4 | Operator | Upload audio file #2 (mp3) | `POST /api/v1/files/upload` (same schema) | 201. Second `source_files` row. |
| 5 | Operator | Create v1 audit prompt | `POST /api/v1/prompts` with `prompt_type=extraction`, `tags=["audit","metadata"]`, `content` (system prompt for metadata auditing) | 201. `prompts` row: v1, `parent_prompt_id=NULL`. |
| 6 | Operator | Run audit (simulated in staging) | `POST /api/v1/job-batches` → `POST /api/v1/jobs` (batch_id, action_id=1, model_id) | 201 for both. `job_batches` + `automation_jobs` rows created. |
| 7 | System (future) | Worker processes job, generates audit output | `POST /api/v1/outputs` with `metadata.suggestions[]` = 4 items (field, suggested_value, reasoning, confidence) | 201. `processed_outputs` row with structured suggestions. |
| 8 | Operator | Review audit suggestions, approve with corrections | `PATCH /api/v1/files/{id}` with `{"human_approved":true,"human_approved_by":"<uuid>","human_approved_at":"...","human_approval_note":"Approved with corrections: date=1404-03-15, topic=Mabaheth-e-Ulwiye, part_number=1"}` | 200. `source_files` row updated: `human_approved=true`, `human_approved_by`, `human_approval_note` all set. |
| 9 | Operator | Create v2 learned prompt | `POST /api/v1/prompts` with `parent_prompt_id` = v1's id, `version` = v1+1, `metadata.learned_rule` = extracted correction rule | 201. `prompts` row: v2, `parent_prompt_id` = v1, `metadata.learned_rule` present. |
| 10 | Operator | Process second item with learned rules | `POST /api/v1/job-batches` → `POST /api/v1/jobs` → `POST /api/v1/outputs` | 201. Output `metadata.auto_applied` includes corrected fields (e.g., `["part_number","date"]`). `quality_score` reflects improvement. |

### Verified IDs (Scenario 1)

| Table | ID |
|-------|-----|
| `metadata_schemas` | `01a26449-5748-708e-a082-5d71c3a25a9a` |
| `source_files` | `01a2644a-a129-713e-83b6-5d38a8d65930`, `01a2644c-d763-7377-9965-80798c3875fe` |
| `prompts` v1 | `01a2644a-7f8b-7206-abef-9a6189b1830c` |
| `prompts` v2 | `01a2644c-417c-71d3-91e5-79a14a37d619` |
| `processed_outputs` (audit) | `01a2644b-4b30-715c-b390-d1fed69d6210` |
| `processed_outputs` (learned) | `01a2644d-4e6b-737e-9ed8-72b8364ea142` |

### Known Gaps in This Journey
- **prompt_type enum:** `audit` is NOT a valid value (valid: `extraction, summarization, generation, cleaning, judging`). Workaround: use `extraction` + `tags=["audit","metadata"]`.
- **Metadata schema format bug:** Existing schema `3cff4bb2` stores `{fields:[...]}` array format but `MetadataValidator` expects `key=>def` map format. New schema created as workaround.
- **Incomplete metadata:** `MetadataValidator` requires ALL `required` fields present. A truly incomplete audio file cannot be created — must use weak/ambiguous values instead of missing values.
- **No in-app job worker:** `config('ai-factory.processor') = 'sim'` is a placeholder. No `SimProcessor` or `ProcessAutomationJob` queue job exists. (Phase 3 of delivery plan.)

---

## J-02: Digital/Scanned Book Ingestion, OCR & Page Attribution

**Status:** EXISTS — verified end-to-end in staging (Scenario 2, `scenarios-with-proof-report.md` + `book-and-scan-scenario-report.md`)
**Actor:** Content Operator
**Goal:** Ingest digital and scanned books, extract/OCR text, version outputs, create a book corpus vector collection with exact page attribution.

### Step-by-Step

| Step | Actor | Action | API/CLI/DB Touchpoint | Expected Outcome |
|------|-------|--------|----------------------|-----------------|
| 1 | Operator | Register digital book (PDF, 412 pages) | `POST /api/v1/files` with `file_type=pdf`, `metadata={title, page_count:412, book_kind:digital}` | 201. `source_files` row: `source_type_id=3` (pdf), `metadata.page_count=412`. |
| 2 | Operator | Register scanned book (PDF, 388 pages) | `POST /api/v1/files` with `file_type=pdf`, `metadata={title, page_count:388, book_kind:scanned}` | 201. Second `source_files` row. |
| 3 | Operator | Create processing batch | `POST /api/v1/job-batches` | 201. `job_batches` row. |
| 4 | System (future) | Digital extraction job (action 9: extract-full-text) | `POST /api/v1/jobs` (action_id=9, model_id) → `POST /api/v1/outputs` (output_type_id=7: full-text) | 201. `processed_outputs` row: `output_type_id=7`, `chunk_refs=[{"type":"page","start_page":1,"end_page":412,"page_number":1}]`, `version_number=1`, `is_latest=true`. |
| 5 | System (future) | Scanned OCR job (action 10: correct-full-text) | `POST /api/v1/jobs` (action_id=10) → `POST /api/v1/outputs` (output_type_id=7) | 201. `processed_outputs` row: `quality_score` < 100 (OCR is imperfect), `version_number=1`. |
| 6 | Operator | Clean/normalize text | `POST /api/v1/cleaned-outputs` with `processed_output_id` (digital v1), `quality_score`, `cleaning_prompt_id` | 201. `cleaned_outputs` row linked to digital v1. |
| 7 | Operator | Create v2 (improved) digital output | `POST /api/v1/outputs` (new version) → `PATCH /api/v1/outputs/{v1id}` with `{"is_latest":false,"superseded_by_id":"{v2id}"}` | v1: `is_latest=false`, `superseded_by_id=v2.id`. v2: `is_latest=true`, `superseded_by_id=NULL`. Version chain intact. |
| 8 | Operator | Create book corpus vector collection | `POST /api/v1/vector-collections` with `name=SC2-Book-Corpus`, `vector_db=chromadb`, `status=building` | 201. `vector_collections` row. |
| 9 | Operator | Add items with page attribution | `POST /api/v1/vector-collections/{id}/items` (2 items: one per book) with `chunk_ref={"type":"page","page_number":1,"start_page":1,"end_page":412}` and `{"type":"page","page_number":1,"start_page":1,"end_page":388}` | 201 for each. `vector_collection_items` rows with exact page ranges. |
| 10 | Operator | Mark collection ready | `PATCH /api/v1/vector-collections/{id}` with `{"status":"ready","total_items":2}` | 200. `vector_collections`: `status=ready`, `total_items=2`. |

### Verified IDs (Scenario 2)

| Table | ID |
|-------|-----|
| `source_files` (digital) | `01a2644e-e80e-7041-80ae-2f7c9507ef4e` |
| `source_files` (scanned) | `01a2644f-06e3-70b3-b98d-b80bd75c3a82` |
| `processed_outputs` (digital v1) | `01a2644f-8133-701b-9cf0-fd6c45bf8072` |
| `processed_outputs` (scanned OCR) | `01a2644f-b8a7-72c3-a76e-c1dee1384711` |
| `processed_outputs` (digital v2) | `01a26450-2c9e-7005-9cbe-dc9920c90d41` |
| `cleaned_outputs` | `01a2644f-f0fb-70e8-abe3-b03902438db8` |
| `vector_collections` | `01a26452-ec9d-7031-b902-3f1afee0cdba` |
| `vector_collection_items` | `01a26453-2d59-7239-a0db-66339550fd42`, `01a26453-2d74-7091-9413-b96786353dd4` |

### Known Gaps in This Journey
- **No dedicated "book" `source_type`:** `source_types` has no `book` code. `pdf` (id 3) is used for both digital and scanned books.
- **No OCR-specific `output_type`:** `output_types` has no `ocr` code. `full-text` (id 7) is used for both extraction and OCR output.
- **No in-app job worker:** Extraction/OCR jobs are recorded but not executed (Phase 3).

---

## J-03: Integrated E2E — RAG → LLMHub → NLO → Dataset → Fine-Tuning → Benchmark

**Status:** EXISTS — verified end-to-end in staging (Scenario 3, `scenarios-with-proof-report.md` + `downstream-ai-pipeline-report.md`)
**Actor:** ML Engineer / Data Scientist
**Goal:** Build the full pipeline: vector collections with timestamp attribution → LLMHub service calls with feedback → NLO media generation with integration events → ground truth → dataset with splits → fine-tuning → benchmark comparison → model evaluation.

### Step-by-Step

| Step | Actor | Action | API/CLI/DB Touchpoint | Expected Outcome |
|------|-------|--------|----------------------|-----------------|
| **Part 1: RAG** |||||
| 1 | ML Engineer | Create audio RAG vector collection | `POST /api/v1/vector-collections` with `name=SC3-Audio-RAG`, `vector_db=pgvector` | 201. `vector_collections` row. |
| 2 | ML Engineer | Add items with MM:SS + seconds attribution | `POST /api/v1/vector-collections/{id}/items` (2 items) with `chunk_ref={"type":"audio","start_timestamp":"01:23","end_timestamp":"02:45","start_seconds":83,"end_seconds":165}` and `{"type":"audio","start_timestamp":"02:45","end_timestamp":"04:10","start_seconds":165,"end_seconds":250}` | 201 for each. Exact timestamps verifiable via `SELECT chunk_ref->>'start_seconds', chunk_ref->>'end_seconds' FROM vector_collection_items`. |
| 3 | ML Engineer | Mark collection ready | `PATCH /api/v1/vector-collections/{id}` with `{"status":"ready","total_items":2}` | 200. |
| **Part 2: LLMHub** |||||
| 4 | ML Engineer | Log LLMHub service call #1 | `POST /api/v1/service-call-logs` with `service_id=20` (LLMHub), `endpoint=/chat/completions`, `model_id=1` (deepseek-chat-v3), `http_status=200`, `duration_ms=1842` | 201. `service_call_logs` row. |
| 5 | ML Engineer | Log LLMHub service call #2 | `POST /api/v1/service-call-logs` with `service_id=20`, `model_id=2` (gpt-4o), `duration_ms=2310` | 201. |
| 6 | ML Engineer | Log feedback: like | `POST /api/v1/feedbacks` with `feedback_type=like`, `model_id=1`, `context={"segment":"01:23-02:45"}` | 201. `feedback_logs` row. |
| 7 | ML Engineer | Log feedback: dislike | `POST /api/v1/feedbacks` with `feedback_type=dislike`, `model_id=2`, `context={"segment":"02:45-04:10"}` | 201. |
| 8 | ML Engineer | Log feedback: correction | `POST /api/v1/feedbacks` with `feedback_type=correction`, `model_id=1`, `context={"segment":"01:23-02:45","suggestion":"improve_persian_terminology"}` | 201. |
| **Part 3: NLO** |||||
| 9 | ML Engineer | Create NLO media job | `POST /api/v1/job-batches` → `POST /api/v1/jobs` (action_id=10, model_id=3: gpt-4o-mini, batch_id) | 201 for both. |
| 10 | System (future) | NLO generates podcast | `POST /api/v1/outputs` with `output_type_id=8` (audio-summary), `chunk_refs=[{"type":"audio","start_timestamp":"01:23","end_timestamp":"02:45"}]` | 201. `processed_outputs` row. |
| 11 | NLO Service (external) | Report media ready via webhook | `POST /api/v1/webhooks/integration-events` with `service_id=21` (NLO), `event_type=media_ready`, `reference_type=processed_output`, `reference_id={outputId}` | 201. `integration_events` row. Append-only (no PATCH/DELETE). |
| 12 | ML Engineer | Query event history | `GET /api/v1/integration-events/processed_output/{outputId}` | 200. Event history (newest first). |
| **Part 4: Ground Truth + Dataset** |||||
| 13 | ML Engineer | Create ground truth | `POST /api/v1/ground-truth` with `based_on_output_id={outputId}`, `confidence=high`, `verified_text=...` | 201. `human_ground_truth` row. |
| 14 | ML Engineer | Create dataset v1 | `POST /api/v1/datasets` with `name=SC3-FineTune-Transcript-v1`, `version_number=1`, `status=building` | 201. `datasets` row. |
| 15 | ML Engineer | Add dataset items (3 train, 1 validation, 1 test) | `POST /api/v1/dataset-items` × 5 with `split=train/validation/test`, `sequence_order=1..5`, `ground_truth_id` where applicable | 201 for each. `dataset_items` rows. |
| 16 | ML Engineer | Mark dataset ready | `PATCH /api/v1/datasets/{id}` with `{"status":"ready","total_items":5,"train_count":3,"validation_count":1,"test_count":1}` | 200. |
| **Part 5: Fine-Tuning + Benchmark** |||||
| 17 | ML Engineer | Create training job | `POST /api/v1/training-jobs` with `dataset_id={id}`, `base_model_id=1` (deepseek-chat-v3), `training_config={"epochs":3}` | 201. `training_jobs` row: `status=queued`. |
| 18 | System (future) | Training completes | `PATCH /api/v1/training-jobs/{id}` with `{"status":"completed","cost_usd":42.30}` | 200. |
| 19 | ML Engineer | Register trained model | `POST /api/v1/trained-models` with `training_job_id={jobId}`, `name=sc3-transcript-ft`, `version=1.0.0`, `status=ready` | 201. `trained_models` row. |
| 20 | ML Engineer | Create benchmark session | `POST /api/v1/benchmark-sessions` with `benchmark_type=vs-ground-truth`, `dataset_id={id}`, `judge_model_id=2` (gpt-4o) | 201. `benchmark_sessions` row. |
| 21 | System (future) | Benchmark completes | `POST /api/v1/benchmark-results` with `overall_score=91.50`, `comparison_details={"baseline_score":72.40,"candidate_score":91.50}`, `improvement_percent=26.38`, `is_candidate_better=true` | 201. `benchmark_results` row. |
| 22 | ML Engineer | Create model evaluation | `POST /api/v1/model-evaluations` with `overall_score=91.50`, `trained_model_id={id}` | 201. `model_evaluations` row. |
| 23 | ML Engineer | Add benchmark metrics | `POST /api/v1/model-evaluations/{id}/metrics` with `metric_name=persian_terminology_accuracy`, `score=94.50` and `metric_name=transcript_completeness`, `score=88.75` | 201 for each. `model_benchmark_metrics` rows. |
| 24 | ML Engineer | Verify view visibility | `SELECT * FROM v_benchmark_comparison WHERE benchmark_result_id='{id}'` | 1 row with score 91.50, improvement 26.38%, `is_candidate_better=true`. |

### Verified IDs (Scenario 3)

| Table | ID |
|-------|-----|
| `vector_collections` | `01a26454-8955-7292-93ec-fb3fdf8d750b` |
| `vector_collection_items` | `01a26454-a6a5-7011-b34c-064f276c5ce2`, `01a26454-a6c0-7046-ad5a-b0bf1825d4a6` |
| `service_call_logs` | 25, 26 |
| `feedback_logs` | 40, 41, 42 |
| `job_batches` | `01a26455-df71-7145-856d-515040f1ae58` |
| `automation_jobs` | `01a26456-0a56-736a-86a7-1caf4e72feb9` |
| `processed_outputs` | `01a26456-3c38-7206-9c29-536e43f69967` |
| `integration_events` | 27 |
| `human_ground_truth` | `01a26456-9c4e-7263-b444-1fc2489b8c90` |
| `datasets` | `01a26456-c4ea-71c3-8025-496be4063fcd` |
| `dataset_items` | 5 UUIDs (see scenario report) |
| `training_jobs` | `01a26457-700a-72ce-9349-c716cd14b891` |
| `trained_models` | `01a26457-9a8e-733a-9ada-5dfbc0a05afb` |
| `benchmark_sessions` | `01a26457-fcc0-705f-a963-23079356738e` |
| `benchmark_results` | `01a26458-3110-710e-9a0a-c0a557260f50` |
| `model_evaluations` | `01a26458-6275-7107-a34e-77529d55d579` |
| `model_benchmark_metrics` | `01a26458-a0d4-718b-9ea6-047ca0d21df4`, `01a26458-a0ea-7119-98e4-e3d49e1af863` |

### Known Gaps in This Journey
- **No training/benchmark `run` endpoints:** Training and benchmark are recorded but not executed. No `POST /training-jobs/{id}/run` or `POST /benchmark-sessions/{id}/run`. (Phase 6.)
- **No dataset `generate`/`export` endpoints:** Dataset items must be added manually. No JSONL export. (Phase 5.)
- **feedback_type enum:** `comment` is NOT valid (valid: `like, dislike, correction, flag`).
- **benchmark_type enum:** `transcript-extraction` is NOT valid (valid: `ab, vs-ground-truth`).
- **No statistical significance:** No p-value, confidence interval, or effect size in `benchmark_results`.
- **No multi-model benchmark:** Only 1 candidate vs 1 baseline per session.

---

## J-04: Admin & API Key Management

**Status:** MISSING (design) — `api_keys` has NO REST route. Management is artisan-only.
**Actor:** DevOps Admin (SSH access to server)
**Goal:** Create, list, and revoke API keys for operators and services.

### Step-by-Step

| Step | Actor | Action | CLI/DB Touchpoint | Expected Outcome |
|------|-------|--------|-------------------|-----------------|
| 1 | Admin | SSH into staging server | `ssh -i ~/.ssh/id_53 saber@172.30.0.133` | Shell access. |
| 2 | Admin | Create API key | `cd /var/www/html && php artisan api-key:create "operator-ali"` | Command prints plaintext `sk_live_...` **once**. `api_keys` row: `key_hash` = SHA-256(plaintext), `is_active=true`, `name=operator-ali`. |
| 3 | Admin | List all keys | `php artisan api-key:list` | Table of keys: `id`, `name`, `is_active`, `last_used_at`, `created_at`. Current baseline: 5 keys. |
| 4 | Admin | Share plaintext key with operator | Manual (out-of-band) | Operator uses `X-API-Key: sk_live_...` header on all API calls. |
| 5 | Admin | Revoke a key (e.g., compromised) | `php artisan api-key:revoke {key-uuid}` | `api_keys.is_active` set to `false`. Subsequent requests with revoked key → **401**. |
| 6 | Admin | Verify revocation | `curl -s -o /dev/null -w '%{http_code}' -H 'X-API-Key: <revoked>' http://172.30.0.133:8160/api/v1/files` | **401**. |
| 7 | Admin | Create a new key for rotation | `php artisan api-key:create "operator-ali-v2"` | New key created. Old key can be revoked after operator switches. |

### Tables & Columns

- `api_keys`: `id` (UUID), `name`, `key_hash` (SHA-256, 64 chars), `is_active` (bool), `scopes` (JSONB, nullable — **not enforced**), `last_used_at`, `created_at`.
- **No REST route:** `GET /api/v1/api-keys` → **404**. No `ApiKeyController` exists.
- **No key expiration:** No `expires_at` column. Keys are valid forever until revoked.
- **No rotation endpoint:** Must create new + revoke old manually.
- **No rate limiting:** No `throttle` middleware on `/api/v1/*`.

### GAP Flag
- **GAP-1** (`dod.md`): `api_keys` has no REST route. Proposed fix: Add `GET/POST/DELETE /api/v1/api-keys` + `ApiKeyController`.

---

## J-05: Flow-Based Automation & Batch Close-Out

**Status:** MISSING (design) — Routes exist for `automation_flows`, `job_batches`, `automation_jobs` but no flow execution engine.
**Actor:** Pipeline Orchestrator (API) / Ops Admin
**Goal:** Define an automation flow (sequence of actions), execute it as a batch of jobs, track progress, and close out with aggregated actuals.

### Step-by-Step

| Step | Actor | Action | API/CLI/DB Touchpoint | Expected Outcome |
|------|-------|--------|----------------------|-----------------|
| 1 | Operator | Create automation flow | `POST /api/v1/automation-flows` with `name`, `description`, `steps[]` (ordered list of `{action_id, model_id, params}`) | 201. `automation_flows` row. Baseline: 2 rows. |
| 2 | Operator | Create job batch | `POST /api/v1/job-batches` with `name`, `status=queued` | 201. `job_batches` row. Baseline: 7 rows. |
| 3 | Operator | Create automation jobs (one per flow step) | `POST /api/v1/jobs` with `batch_id`, `action_id`, `model_id`, `source_file_id`, `status=queued` | 201 for each. `automation_jobs` rows. Baseline: 372 rows. |
| 4 | System (future) | Worker picks up jobs, processes in flow order | Worker sets `status=processing`, `started_at`; on completion: `status=completed`, `completed_at` | Jobs transition: `queued → processing → completed`. Timestamps set. |
| 5 | System (future) | Worker generates outputs per job | `POST /api/v1/outputs` per job | `processed_outputs` rows linked to each `automation_job`. |
| 6 | Operator | Check batch progress | `GET /api/v1/job-batches/{id}` → 200 with nested jobs and counts | Response shows per-job status. |
| 7 | Operator | Close out batch | `POST /api/v1/job-batches/{id}/close-out` | 200. Aggregated actuals: total jobs, completed, failed, total cost, duration. `job_batches` updated. |
| 8 | Operator | Review close-out report | `GET /api/v1/job-batches/{id}` | Shows final status, aggregated metrics. |

### Tables & Columns

- `automation_flows`: `id` (UUID), `name`, `description`, `steps` (JSONB), `created_by`. Baseline: 2 rows.
- `job_batches`: `id` (UUID), `name`, `status`, `total_jobs`, `completed_jobs`, `failed_jobs`, `total_cost_usd`, `started_at`, `completed_at`, `close_out_summary` (JSONB). Baseline: 7 rows.
- `automation_jobs`: `id` (UUID), `batch_id`, `action_id`, `model_id`, `source_file_id`, `status` (created/queued/processing/completed/failed/cancelled), `error_message`, `retry_count`, `max_retries`, `queued_at`, `started_at`, `completed_at`, `cost_usd`. Baseline: 372 rows.
- `automation_actions`: 12 rows (extract-transcript, refine-text, clean-text, extract-full-text, correct-full-text, etc.)

### Known Gaps
- **No flow execution engine:** `automation_flows` is reference data only. No `POST /automation-flows/{id}/execute` route. Flow steps are not automatically expanded into jobs.
- **No in-app job worker:** Jobs are recorded but not processed. (Phase 3.)
- **No job cancel endpoint:** No `POST /jobs/{id}/cancel` route.

---

## J-06: Model Release Pipeline

**Status:** MISSING (design) — Routes exist for `trained_models`, `model_evaluations`, `model_releases`, `release_reports` but no automated promotion pipeline.
**Actor:** ML Engineer / Release Manager
**Goal:** Evaluate a trained model, create a release, generate a release report, and promote to production.

### Step-by-Step

| Step | Actor | Action | API/CLI/DB Touchpoint | Expected Outcome |
|------|-------|--------|----------------------|-----------------|
| 1 | ML Engineer | Train model (via J-03 Part 5) | `POST /api/v1/training-jobs` → `POST /api/v1/trained-models` | 201. `trained_models` row: `status=ready`. |
| 2 | ML Engineer | Run benchmark (via J-03 Part 5) | `POST /api/v1/benchmark-sessions` → `POST /api/v1/benchmark-results` | 201. `benchmark_results` row with scores. |
| 3 | ML Engineer | Create model evaluation | `POST /api/v1/model-evaluations` with `trained_model_id`, `overall_score`, `benchmark_session_id`, `baseline_model_id` (GAP: no FK to `models`) | 201. `model_evaluations` row. |
| 4 | ML Engineer | Add evaluation metrics | `POST /api/v1/model-evaluations/{id}/metrics` (multiple metrics) | 201 for each. `model_benchmark_metrics` rows. |
| 5 | Release Manager | Decide: promote to release | `POST /api/v1/model-releases` with `trained_model_id`, `version`, `status=staging`, `evaluation_id`, `release_notes` | 201. `model_releases` row. Baseline: 0 rows (no releases yet). |
| 6 | Release Manager | Generate release report | `POST /api/v1/release-reports` with `release_id`, `summary`, `metrics_snapshot` (JSONB), `risk_assessment` | 201. `release_reports` row. Baseline: 1 row. |
| 7 | Release Manager | Promote to production | `PATCH /api/v1/model-releases/{id}` with `{"status":"production"}` | 200. `model_releases`: `status=production`. |
| 8 | Release Manager | Verify | `GET /api/v1/model-releases/{id}` → 200 with nested `trained_model`, `evaluation` | Full release details. |

### Tables & Columns

- `model_releases`: `id` (UUID), `trained_model_id`, `version`, `status` (staging/production/deprecated), `evaluation_id`, `release_notes`, `released_by`, `released_at`. Baseline: **0 rows** (no releases yet).
- `release_reports`: `id` (UUID), `release_id`, `summary`, `metrics_snapshot` (JSONB), `risk_assessment`. Baseline: 1 row.

### Known Gaps
- **No automated promotion:** No `POST /model-evaluations/{id}/promote` route. Release is manual.
- **`baseline_model_id` has no FK to `models`:** Dangling reference possible. (GAP-4 in `dod.md`.)
- **No rollback mechanism:** No `POST /model-releases/{id}/rollback` route.
- **No A/B testing integration:** No route to split traffic between baseline and candidate.

---

## J-07: Feedback Loop & Continuous Improvement

**Status:** MISSING (design) — `feedback_logs` exists with routes, but no automated feedback → prompt/schema/dataset refinement pipeline.
**Actor:** ML Engineer / Content Operator
**Goal:** Collect feedback on outputs, analyze patterns, refine prompts/metadata schemas/datasets, and re-evaluate.

### Step-by-Step

| Step | Actor | Action | API/CLI/DB Touchpoint | Expected Outcome |
|------|-------|--------|----------------------|-----------------|
| 1 | End User | Submit feedback: like | `POST /api/v1/feedbacks` with `feedback_type=like`, `model_id`, `output_id`, `context={"segment":"01:23-02:45"}` | 201. `feedback_logs` row. |
| 2 | End User | Submit feedback: dislike | `POST /api/v1/feedbacks` with `feedback_type=dislike`, `model_id`, `output_id` | 201. |
| 3 | End User | Submit feedback: correction | `POST /api/v1/feedbacks` with `feedback_type=correction`, `model_id`, `context={"suggestion":"improve_persian_terminology"}` | 201. |
| 4 | End User | Submit feedback: flag | `POST /api/v1/feedbacks` with `feedback_type=flag`, `output_id`, `context={"reason":"inaccurate_transcription"}` | 201. |
| 5 | ML Engineer | Analyze feedback patterns | `GET /api/v1/feedbacks?model_id={id}&feedback_type=dislike` | 200. Filtered list of disapproval feedback. Identify common issues. |
| 6 | ML Engineer | Refine prompt based on feedback | `POST /api/v1/prompts` with `parent_prompt_id` = current prompt, `version` +1, updated `content` addressing the feedback patterns | 201. New prompt version. Version chain: v1 → v2 → v3. |
| 7 | ML Engineer | Refine metadata schema | `POST /api/v1/metadata-schemas` with improved schema (new fields, relaxed constraints) | 201. New schema version. |
| 8 | ML Engineer | Build improved dataset from feedback | `POST /api/v1/datasets` (v2, `previous_dataset_id` = v1) → `POST /api/v1/dataset-items` with corrected examples from feedback | 201. Dataset v2. |
| 9 | ML Engineer | Re-evaluate with new prompt/dataset | Re-run benchmark (J-03 Part 5) with updated prompt and dataset | New `benchmark_results` showing improvement. |
| 10 | ML Engineer | Verify improvement | `SELECT * FROM v_benchmark_comparison ORDER BY overall_score DESC LIMIT 5` | Top scores include the new benchmark. |

### Tables & Columns

- `feedback_logs`: `id` (int), `feedback_type` (like/dislike/correction/flag), `model_id`, `output_id` (nullable), `context` (JSONB), `created_by`. Baseline: 6 rows.
- `prompts`: `parent_prompt_id` enables version chains. `metadata.learned_rule` stores extracted rules.
- `metadata_schemas`: `scope` (audio/text/book), `schema` (JSONB map).

### Known Gaps
- **No feedback analytics endpoint:** No `GET /feedbacks/analytics` or aggregation route. Pattern analysis is manual.
- **No automated prompt refinement:** Feedback does not automatically create a new prompt version.
- **No feedback-to-dataset pipeline:** No `POST /datasets/{id}/import-feedback` route.
- **No A/B testing:** No mechanism to test old vs new prompt side-by-side.

---

## J-08: Error Recovery & Job Retry

**Status:** MISSING (design) — `automation_jobs` has `retry_count`, `max_retries`, `error_message` columns, but no retry endpoint or worker.
**Actor:** Ops Admin / ML Engineer
**Goal:** Detect failed jobs, inspect errors, retry or cancel, and recover the pipeline.

### Step-by-Step

| Step | Actor | Action | API/CLI/DB Touchpoint | Expected Outcome |
|------|-------|--------|----------------------|-----------------|
| 1 | System (future) | Job fails during processing | Worker sets `automation_jobs.status=failed`, `error_message="ASR service timeout after 30s"`, `retry_count=1` | Job in `failed` state. |
| 2 | Ops Admin | Check failed jobs | `GET /api/v1/jobs?status=failed` | 200. List of failed jobs with `error_message`. |
| 3 | Ops Admin | Inspect specific job | `GET /api/v1/jobs/{id}` | 200. Full job details: `status=failed`, `error_message`, `retry_count`, `max_retries`, `queued_at`, `started_at`. |
| 4 | Ops Admin | Check batch impact | `GET /api/v1/job-batches/{batchId}` | 200. Batch shows `failed_jobs` count. |
| 5 | Ops Admin | Retry the job | `POST /api/v1/jobs/{id}/retry` (GAP: route does not exist) | **GAP:** No retry endpoint. Workaround: create a new job with the same parameters. |
| 6 | Ops Admin | Check Laravel queue failures | `php artisan queue:failed` (CLI) | List of failed queue jobs. `failed_jobs` table: 0 rows in staging. |
| 7 | Ops Admin | Retry via queue | `php artisan queue:retry {id}` (CLI) | Job re-queued. |
| 8 | Ops Admin | Cancel a stuck job | `POST /api/v1/jobs/{id}/cancel` (GAP: route does not exist) | **GAP:** No cancel endpoint. |
| 9 | Ops Admin | Verify recovery | `GET /api/v1/jobs/{id}` → `status=completed` or new job `status=completed` | Job resolved. |

### Tables & Columns

- `automation_jobs`: `status` (created/queued/processing/completed/failed/cancelled), `error_message` (text), `retry_count` (int), `max_retries` (int), `queued_at`, `started_at`, `completed_at`.
- `failed_jobs`: Laravel queue infrastructure. Baseline: 0 rows.
- `job_batches`: `failed_jobs` count tracked.

### Known Gaps
- **No retry endpoint:** No `POST /jobs/{id}/retry` route.
- **No cancel endpoint:** No `POST /jobs/{id}/cancel` route.
- **No timeout handling:** No `timeout` column on `automation_jobs`.
- **No circuit breaker:** No circuit breaker for external service calls.
- **No structured error codes:** Error responses use `{error: {code, message}}` but the set of `code` values is not formally enumerated.
- **No in-app job worker:** No `ProcessAutomationJob` queue job. (Phase 3.)

---

## J-09: Multi-User Collaboration & Review/Approval

**Status:** MISSING (design) — `users` table exists (0 rows, no REST route). `source_files` has `human_approved`, `human_approved_by`, `human_approval_note` columns. `processed_outputs` has `is_human_approved`, `human_approved_by`, `human_approved_at`, `human_notes` columns.
**Actor:** Multiple reviewers (API keys representing different users)
**Goal:** Multiple reviewers independently review outputs, approve/reject with notes, and track approval history.

### Step-by-Step

| Step | Actor | Action | API/CLI/DB Touchpoint | Expected Outcome |
|------|-------|--------|----------------------|-----------------|
| 1 | Admin | Create API keys for each reviewer | `php artisan api-key:create "reviewer-alice"`, `php artisan api-key:create "reviewer-bob"` | 2 keys created. Each reviewer uses their own `X-API-Key`. |
| 2 | Reviewer A | Review output #1 | `GET /api/v1/outputs/{id}` → 200. Reviewer reads `content_text`, `quality_score`, `metadata`. | Output visible. |
| 3 | Reviewer A | Approve output #1 | `PATCH /api/v1/outputs/{id}` with `{"is_human_approved":true,"human_approved_by":"<alice-uuid>","human_approved_at":"...","human_notes":"Good transcription, minor accent issues"}` | 200. `processed_outputs` row updated. |
| 4 | Reviewer B | Review output #2 | `GET /api/v1/outputs/{id}` → 200. | Output visible. |
| 5 | Reviewer B | Reject output #2 with feedback | `PATCH /api/v1/outputs/{id}` with `{"is_human_approved":false,"human_approved_by":"<bob-uuid>","human_notes":"Inaccurate terminology in segment 02:45"}` | 200. |
| 6 | Reviewer B | Log correction feedback | `POST /api/v1/feedbacks` with `feedback_type=correction`, `output_id`, `context={"suggestion":"Fix Persian term: 'مباحث' → 'مباحث علوی'","segment":"02:45-03:00"}` | 201. `feedback_logs` row. |
| 7 | Operator | Create corrected v2 output | `POST /api/v1/outputs` (new version) → `PATCH /api/v1/outputs/{v1id}` with `{"is_latest":false,"superseded_by_id":"{v2id}"}` | Version chain: v1 rejected → v2 approved. |
| 8 | Reviewer A | Approve v2 | `PATCH /api/v1/outputs/{v2id}` with `{"is_human_approved":true,...}` | 200. |
| 9 | Operator | Approve source file metadata | `PATCH /api/v1/files/{id}` with `{"human_approved":true,"human_approved_by":"<uuid>","human_approval_note":"Metadata verified"}` | 200. `source_files` row updated. |

### Tables & Columns

- `users`: `id`, `name`, `email`, `role`, `created_at`. Baseline: **0 rows**. **No REST route** (GAP-2).
- `source_files`: `human_approved` (bool), `human_approved_by` (UUID, nullable), `human_approved_at` (timestamp), `human_approval_note` (text).
- `processed_outputs`: `is_human_approved` (bool), `human_approved_by` (UUID, nullable), `human_approved_at` (timestamp), `human_notes` (text).

### Known Gaps
- **`users` has no REST route:** User management requires direct DB access. No `UserController`. (GAP-2.)
- **No role-based access control (RBAC):** All API keys have identical access. No permission checks.
- **No approval workflow state machine:** No `pending_review → approved/rejected` state. Approval is a single boolean.
- **No audit trail:** No `audit_log` table tracking who changed what and when.

---

## J-10: Project Onboarding & Schema Setup

**Status:** MISSING (design) — `projects` (2 rows), `metadata_schemas` (1 row), `source_types` (8 rows) exist with routes, but no guided onboarding flow.
**Actor:** New Project Owner
**Goal:** Create a project, configure metadata schemas for each content type, register reference data, and complete the first ingestion.

### Step-by-Step

| Step | Actor | Action | API/CLI/DB Touchpoint | Expected Outcome |
|------|-------|--------|----------------------|-----------------|
| 1 | New Owner | Discover available source types | `GET /api/v1/source-types` → 200 | 8 types: audio, video, pdf, docx, xlsx, pptx, image, text. |
| 2 | New Owner | Discover available output types | `GET /api/v1/output-types` → 200 | 8 types: lecture-transcript, summary, cleaned-text, full-text, audio-summary, etc. |
| 3 | New Owner | Discover available automation actions | `GET /api/v1/automation-actions` → 200 | 12 actions: extract-transcript, refine-text, clean-text, extract-full-text, correct-full-text, etc. |
| 4 | New Owner | Discover available models | `GET /api/v1/models` → 200 | 7 models: deepseek-chat-v3, gpt-4o, gpt-4o-mini, bge-m3, asr-ismc, whisper-large-v3, whisper-persian-v4. |
| 5 | New Owner | Create project | `POST /api/v1/projects` with `name`, `description`, `owner` | 201. `projects` row. Baseline: 2 rows (مجمع حکمت خراسانی, سماوه). |
| 6 | New Owner | Create metadata schema for audio | `POST /api/v1/metadata-schemas` with `scope=audio`, `schema={date:{type:string,required:true}, topic:{type:string,required:true}, speaker:{type:string,required:false}, ...}` | 201. Schema enforced on all audio files in this scope. |
| 7 | New Owner | Create metadata schema for books | `POST /api/v1/metadata-schemas` with `scope=text`, `schema={title:{type:string,required:true}, page_count:{type:integer,required:true}, book_kind:{type:string,required:false}, ...}` | 201. |
| 8 | New Owner | Create automation flow | `POST /api/v1/automation-flows` with `name`, `steps[]` defining the processing pipeline | 201. |
| 9 | New Owner | Register first source file | `POST /api/v1/files` with `project_id`, `source_type_id`, `file_type`, `metadata` (validating against schema) | 201. **If metadata violates schema → 422.** |
| 10 | New Owner | Upload first file | `POST /api/v1/files/upload` (multipart) | 201. File stored, checksum computed. |
| 11 | New Owner | Create processing job | `POST /api/v1/job-batches` → `POST /api/v1/jobs` | 201. Pipeline started. |
| 12 | New Owner | Verify pipeline | `GET /api/v1/outputs?source_file_id={id}` → 200 | Outputs appearing. |
| 13 | New Owner | Check project status | `GET /api/v1/projects/{id}` → 200 with nested counts | Project dashboard data. |

### Tables & Columns

- `projects`: `id` (UUID), `name`, `description`, `owner`, `created_at`. Baseline: 2 rows.
- `metadata_schemas`: `id` (UUID), `name`, `scope` (audio/text/book), `schema` (JSONB), `created_at`. Baseline: 1 row.
- `source_types`: `id` (int), `code`, `name`, `mime_types`. Baseline: 8 rows.
- `output_types`: `id` (int), `code`, `name`. Baseline: 8 rows.
- `automation_actions`: `id` (int), `code`, `name`. Baseline: 12 rows.

### Known Gaps
- **No onboarding wizard:** No guided setup flow. Each step is a separate API call.
- **No project-scoped reference data:** `source_types`, `output_types`, `automation_actions` are global, not per-project.
- **No schema versioning:** No `version` column on `metadata_schemas`. Schema changes are in-place.
- **No project isolation:** Any API key can access any project's data. No project-level ACL.

---

## Journey-to-DoD/AC Cross-Reference

| Journey | DoD Items | AC Items |
|---------|-----------|----------|
| J-01 | DoD-1.1, DoD-2.1–2.6, DoD-9.1–9.2, DoD-11.1–11.2 | AC-A1-1–A1-8, AC-A2-1–A2-8 |
| J-02 | DoD-1.1, DoD-2.1–2.3, DoD-9.1, DoD-10.2 | AC-A3-1–A3-10 |
| J-03 | DoD-1.1–1.5, DoD-6.1–6.10, DoD-7.1–7.4, DoD-10.1 | AC-A4-1–A4-7, AC-A5-1–A5-8, AC-A6-1–A6-8, AC-A7-1–A7-9, AC-A8-1–A8-13 |
| J-04 | DoD-3.1–3.4, DoD-1.6 | AC-A14-1–A14-12 |
| J-05 | DoD-1.1, DoD-1.4, DoD-6.7 | AC-A10-1–A10-3 |
| J-06 | DoD-1.1, DoD-6.6 | (no specific ACs — Phase 7 of delivery plan) |
| J-07 | DoD-9.2, DoD-11.2 | AC-A5-3–A5-5 |
| J-08 | DoD-2.5, DoD-1.1 | AC-A10-1–A10-7 |
| J-09 | DoD-1.7, DoD-11.1 | (no specific ACs — Phase 8 of delivery plan) |
| J-10 | DoD-1.1, DoD-8.1–8.9 | AC-A2-1–A2-3, AC-A1-1 |

---

*User Journeys version 1.0 — 2026-12-11. J-01 through J-03 verified against staging `172.30.0.133` with curl+psql proof. J-04 through J-10 are design specifications grounded in verified schema and routes. No mutations made.*

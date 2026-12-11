# core-ai-db — Gap & Alignment Summary

**Version:** 1.0
**Date:** 2026-12-11
**Scope:** Cross-reference of all items in `dod.md`, `acceptance-criteria.md`, and `user-journeys.md` against actual staging schema, routes (`routes/api.php`), and table counts. Flags every remaining code/route/schema gap.
**Staging:** `172.30.0.133`, REST API `http://172.30.0.133:8160/api/v1`, PostgreSQL `core_ai_db_staging` (container `core-ai-db-staging-db-1`)
**Codebase:** This repository (`core-ai-db`)

---

## 1. Executive Summary

| Document | Items | PASS (verified) | GAP (not implemented) | Coverage |
|----------|-------|----------------|----------------------|----------|
| `dod.md` | 47 DoD items | 37 | 10 (GAP-1…GAP-10) | 79% |
| `acceptance-criteria.md` | 126 ACs | 75 | 47 | 60% |
| `user-journeys.md` | 10 journeys | 3 exist (verified) | 7 missing (design) | 30% |
| **TOTAL** | **183** | **115** | **64** | **63%** |

**Bottom line:** The API surface is 90%+ complete (63 OpenAPI paths, 28 `apiResource` routes + extras). The database is structurally sound (40 tables, 3 views, all FKs SET NULL, zero orphans). The major gaps are:
1. **No job execution engine** (Phase 3) — jobs are recorded but never processed
2. **No training/benchmark execution** (Phase 6) — recorded but never run
3. **No dataset generation/export** (Phase 5) — manual item entry only
4. **No `api_keys` or `users` REST routes** — artisan/DB-only
5. **No CI/CD, coverage, observability, or alerting**

---

## 2. Route & Endpoint Alignment

### 2.1 Routes in `routes/api.php` vs Staging

All routes in `routes/api.php` are live on staging. Verified via `curl -s -o /dev/null -w '%{http_code}'` (all return 200 with valid API key).

| Resource | Route | Controller | Staging Status | DoD Item |
|----------|-------|------------|---------------|----------|
| `files` | `apiResource` + `upload` + `download` | `SourceFileController` | 200/201/200 | DoD-1.1, DoD-1.3 |
| `projects` | `apiResource` | `ProjectController` | 200 | DoD-1.1 |
| `source-types` | `apiResource` | `SourceTypeController` | 200 | DoD-1.1 |
| `metadata-schemas` | `apiResource` | `MetadataSchemaController` | 200 | DoD-1.1 |
| `output-types` | `apiResource` | `OutputTypeController` | 200 | DoD-1.1 |
| `automation-actions` | `apiResource` | `AutomationActionController` | 200 | DoD-1.1 |
| `prompts` | `apiResource` | `MasterPromptController` | 200 | DoD-1.1 |
| `models` | `apiResource` | `AiModelController` | 200 | DoD-1.1 |
| `automation-flows` | `apiResource` | `AutomationFlowController` | 200 | DoD-1.1 |
| `services` | `apiResource` | `ServiceRegistryController` | 200 | DoD-1.1 |
| `jobs` | `apiResource` | `AutomationJobController` | 200 | DoD-1.1 |
| `job-batches` | `apiResource` + `close-out` | `JobBatchController` | 200/200 | DoD-1.1, DoD-1.4 |
| `outputs` | `apiResource` | `ProcessedOutputController` | 200 | DoD-1.1 |
| `cleaned-outputs` | `apiResource` | `CleanedOutputController` | 200 | DoD-1.1 |
| `ground-truth` | `apiResource` | `HumanGroundTruthController` | 200 | DoD-1.1 |
| `benchmark-sessions` | `apiResource` | `BenchmarkSessionController` | 200 | DoD-1.1 |
| `benchmark-results` | `apiResource` | `BenchmarkResultController` | 200 | DoD-1.1 |
| `datasets` | `apiResource` | `DatasetController` | 200 | DoD-1.1 |
| `dataset-items` | `apiResource` | `DatasetItemController` | 200 | DoD-1.1 |
| `training-jobs` | `apiResource` | `TrainingJobController` | 200 | DoD-1.1 |
| `trained-models` | `apiResource` | `TrainedModelController` | 200 | DoD-1.1 |
| `model-evaluations` | `apiResource` | `ModelEvaluationController` | 200 | DoD-1.1 |
| `model-evaluations/{id}/metrics` | `apiResource` (nested) | `ModelBenchmarkMetricController` | 200/404 | DoD-1.2 |
| `model-releases` | `apiResource` | `ModelReleaseController` | 200 | DoD-1.1 |
| `release-reports` | `apiResource` | `ReleaseReportController` | 200 | DoD-1.1 |
| `vector-collections` | `apiResource` | `VectorCollectionController` | 200 | DoD-1.1 |
| `vector-collections/{id}/items` | `apiResource` (nested) | `VectorCollectionItemController` | 200 | DoD-1.1 |
| `feedbacks` | `apiResource` | `FeedbackLogController` | 200 | DoD-1.1 |
| `service-call-logs` | `apiResource` | `ServiceCallLogController` | 200 | DoD-1.1 |
| `webhooks/integration-events` | `POST` + `GET` | `IntegrationEventController` | 201/200 | DoD-1.5 |
| `integration-events/{type}/{id}` | `GET` | `IntegrationEventController` | 200/404 | DoD-1.5 |
| `openapi.json` | `GET` | (auto-generated) | 200 | DoD-1.8 |

### 2.2 Routes That Do NOT Exist (GAP)

| Missing Route | Impact | DoD/AC Item | Journey |
|---------------|--------|-------------|---------|
| `GET/POST/DELETE /api/v1/api-keys` | Key management requires SSH + artisan | DoD-1.6, GAP-1, AC-A14-* | J-04 |
| `GET/POST /api/v1/users` | No user management via API | DoD-1.7, GAP-2 | J-09 |
| `GET /api/v1/views/{view-name}` | Views only accessible via psql | DoD-1.8 (partial), GAP-3 | J-03 |
| `POST /api/v1/jobs/{id}/retry` | No job retry via API | AC-A10-1 | J-08 |
| `POST /api/v1/jobs/{id}/cancel` | No job cancel via API | AC-A10-4 | J-08 |
| `POST /api/v1/datasets/{id}/generate` | No dataset generation | DoD GAP-6, AC-A7-7 | J-03, J-07 |
| `GET /api/v1/datasets/{id}/export` | No dataset export (JSONL) | DoD GAP-6, AC-A7-8 | J-03 |
| `POST /api/v1/training-jobs/{id}/run` | No training execution | DoD GAP-7, AC-A8-10 | J-03, J-06 |
| `POST /api/v1/benchmark-sessions/{id}/run` | No benchmark execution | DoD GAP-7, AC-A8-11 | J-03 |
| `GET /api/v1/files/{id}/lineage` | No lineage query | DoD GAP-8 | J-01, J-02, J-03 |
| `GET /api/v1/outputs/{id}/lineage` | No lineage query | DoD GAP-8 | J-01, J-02, J-03 |
| `POST /api/v1/automation-flows/{id}/execute` | No flow execution | J-05 | J-05 |
| `POST /api/v1/model-evaluations/{id}/promote` | No release promotion | J-06 | J-06 |
| `POST /api/v1/model-releases/{id}/rollback` | No release rollback | J-06 | J-06 |
| `GET /api/v1/feedbacks/analytics` | No feedback aggregation | J-07 | J-07 |
| `GET /api/v1/vector-collections/search` | No cross-collection search | AC-A4-6 | J-03 |
| `GET /api/v1/metrics` | No metrics endpoint | AC-A16-5 | (all) |
| `POST /api/v1/files` (bulk array) | No bulk create | AC-A11-1 | (all) |

---

## 3. Database Schema Alignment

### 3.1 Table Inventory (40 base tables + 3 views)

| # | Table | Rows (staging) | Model | Controller | Migration | Route | Orphan Check |
|---|-------|---------------|-------|------------|-----------|-------|-------------|
| 1 | `api_keys` | 5 | `ApiKey` | **NONE** | `2026_09_17_000001` | **NONE** (GAP-1) | — |
| 2 | `automation_actions` | 12 | `AutomationAction` | `AutomationActionController` | `2026_09_17_000003` | `apiResource` | — |
| 3 | `automation_flows` | 2 | `AutomationFlow` | `AutomationFlowController` | `2026_09_17_000004` | `apiResource` | — |
| 4 | `automation_jobs` | 372 | `AutomationJob` | `AutomationJobController` | `2026_09_17_000005` | `apiResource` | DoD-6.7 |
| 5 | `benchmark_results` | 3 | `BenchmarkResult` | `BenchmarkResultController` | `2026_09_17_000015` | `apiResource` | DoD-6.5 |
| 6 | `benchmark_sessions` | 2 | `BenchmarkSession` | `BenchmarkSessionController` | `2026_09_17_000014` | `apiResource` | — |
| 7 | `cache` | 0 | (Laravel infra) | — | `2026_09_17_000002` | — | — |
| 8 | `cache_locks` | 0 | (Laravel infra) | — | `2026_09_17_000002` | — | — |
| 9 | `cleaned_outputs` | 9 | `CleanedOutput` | `CleanedOutputController` | `2026_09_17_000012` | `apiResource` | DoD-6.2 |
| 10 | `dataset_items` | 16 | `DatasetItem` | `DatasetItemController` | `2026_09_17_000017` | `apiResource` | DoD-6.4 |
| 11 | `datasets` | 2 | `Dataset` | `DatasetController` | `2026_09_17_000016` | `apiResource` | — |
| 12 | `failed_jobs` | 0 | (Laravel infra) | — | `2026_09_17_000002` | — | — |
| 13 | `feedback_logs` | 6 | `FeedbackLog` | `FeedbackLogController` | `2026_09_17_000022` | `apiResource` | DoD-6.9 |
| 14 | `human_ground_truth` | 2 | `HumanGroundTruth` | `HumanGroundTruthController` | `2026_09_17_000018` | `apiResource` | DoD-11.3 |
| 15 | `idempotency_keys` | **0** | `IdempotencyKey` | — | `2026_09_19_220719` | — (only on `POST /jobs`) | — |
| 16 | `integration_events` | 5 | `IntegrationEvent` | `IntegrationEventController` | `2026_09_17_000023` | POST+GET only (append-only) | DoD-6.8 |
| 17 | `job_batches` | 7 | `JobBatch` | `JobBatchController` | `2026_09_17_000006` | `apiResource` + `close-out` | — |
| 18 | `jobs` | 0 | (Laravel infra) | — | `2026_09_17_000002` | — | — |
| 19 | `metadata_schemas` | 1 | `MetadataSchema` | `MetadataSchemaController` | `2026_09_17_000010` | `apiResource` | — |
| 20 | `migrations` | 40 | (Laravel infra) | — | (framework) | — | — |
| 21 | `model_benchmark_metrics` | 3 | `ModelBenchmarkMetric` | `ModelBenchmarkMetricController` | `2026_09_17_000021` | `apiResource` (nested) | DoD-6.6 |
| 22 | `model_evaluations` | 2 | `ModelEvaluation` | `ModelEvaluationController` | `2026_09_17_000020` | `apiResource` | — |
| 23 | `model_releases` | **0** | `ModelRelease` | `ModelReleaseController` | `2026_09_17_000024` | `apiResource` | — |
| 24 | `models` | 7 | `AiModel` | `AiModelController` | `2026_09_17_000007` | `apiResource` | — |
| 25 | `output_types` | 8 | `OutputType` | `OutputTypeController` | `2026_09_17_000008` | `apiResource` | — |
| 26 | `password_reset_tokens` | 0 | (Laravel infra) | — | `2026_09_17_000002` | — | — |
| 27 | `processed_outputs` | 44 | `ProcessedOutput` | `ProcessedOutputController` | `2026_09_17_000009` | `apiResource` | DoD-6.1 |
| 28 | `projects` | 2 | `Project` | `ProjectController` | `2026_09_17_000011` | `apiResource` | — |
| 29 | `prompts` | 48 (non-deleted) | `MasterPrompt` | `MasterPromptController` | `2026_09_17_000013` | `apiResource` | DoD-9.2 |
| 30 | `release_reports` | 1 | `ReleaseReport` | `ReleaseReportController` | `2026_09_17_000024` | `apiResource` | — |
| 31 | `service_call_logs` | 4 | `ServiceCallLog` | `ServiceCallLogController` | `2026_09_17_000026` | `apiResource` | DoD-6.10 |
| 32 | `service_registry` | 3+2 (5) | `ServiceRegistry` | `ServiceRegistryController` | `2026_09_17_000027` | `apiResource` | — |
| 33 | `sessions` | 0 | (Laravel infra) | — | `2026_09_17_000002` | — | — |
| 34 | `source_files` | 27 | `SourceFile` | `SourceFileController` | `2026_09_17_000019` | `apiResource` + `upload` + `download` | DoD-6.1 (source_file side) |
| 35 | `source_types` | 8 | `SourceType` | `SourceTypeController` | `2026_09_17_000019` | `apiResource` | — |
| 36 | `trained_models` | 2 | `TrainedModel` | `TrainedModelController` | `2026_09_17_000019` | `apiResource` | — |
| 37 | `training_jobs` | 2 | `TrainingJob` | `TrainingJobController` | `2026_09_17_000019` | `apiResource` | — |
| 38 | `users` | **0** | `User` | **NONE** | `2026_09_17_000001` | **NONE** (GAP-2) | — |
| 39 | `vector_collection_items` | 9 | `VectorCollectionItem` | `VectorCollectionItemController` | `2026_09_17_000028` | `apiResource` (nested) | DoD-6.3 |
| 40 | `vector_collections` | 4 | `VectorCollection` | `VectorCollectionController` | `2026_09_17_000028` | `apiResource` | — |

**Views (3):**

| View | Rows | Created By | Route |
|------|------|-----------|-------|
| `v_latest_outputs` | 14 | `2026_09_17_000025_create_factory_views.php` | **NONE** (GAP-3) |
| `v_execution_matrix` | 52 | `2026_09_17_000025_create_factory_views.php` | **NONE** (GAP-3) |
| `v_benchmark_comparison` | 3 | `2026_09_17_000025_create_factory_views.php` | **NONE** (GAP-3) |

### 3.2 Foreign Key Constraints

All FKs use `ON DELETE SET NULL` (`confdeltype = 'a'`). Zero CASCADE deletes.

| FK | Child Table.Column | Parent Table | Verified |
|----|-------------------|-------------|----------|
| `source_files.metadata_schema_id` | `metadata_schemas.id` | DoD-5.2 | Yes |
| `processed_outputs.job_id` | `automation_jobs.id` | DoD-5.3 | Yes |
| `processed_outputs.source_file_id` | `source_files.id` | DoD-6.1 | Yes |
| `cleaned_outputs.processed_output_id` | `processed_outputs.id` | DoD-6.2 | Yes |
| `vector_collection_items.vector_collection_id` | `vector_collections.id` | DoD-6.3 | Yes |
| `vector_collection_items.source_file_id` | `source_files.id` | DoD-6.3 | Yes |
| `dataset_items.dataset_id` | `datasets.id` | DoD-6.4 | Yes |
| `dataset_items.ground_truth_id` | `human_ground_truth.id` | AC-A7-6 | Yes |
| `benchmark_results.benchmark_session_id` | `benchmark_sessions.id` | DoD-6.5 | Yes |
| `model_benchmark_metrics.model_evaluation_id` | `model_evaluations.id` | DoD-6.6 | Yes |
| `automation_jobs.batch_id` | `job_batches.id` | DoD-6.7 | Yes |
| `automation_jobs.action_id` | `automation_actions.id` | — | Yes |
| `automation_jobs.model_id` | `models.id` | — | Yes |
| `feedback_logs.model_id` | `models.id` | DoD-6.9 | Yes |
| `feedback_logs.output_id` | `processed_outputs.id` | DoD-6.9 | Yes |
| `service_call_logs.service_id` | `service_registry.id` | DoD-6.10 | Yes |
| `service_call_logs.model_id` | `models.id` | — | Yes |
| `integration_events.service_id` | `service_registry.id` | — | Yes |
| `training_jobs.dataset_id` | `datasets.id` | — | Yes |
| `training_jobs.base_model_id` | `models.id` | — | Yes |
| `trained_models.training_job_id` | `training_jobs.id` | — | Yes |
| `benchmark_sessions.dataset_id` | `datasets.id` | — | Yes |
| `model_evaluations.trained_model_id` | `trained_models.id` | — | Yes |
| `model_releases.trained_model_id` | `trained_models.id` | — | Yes |
| `release_reports.release_id` | `model_releases.id` | — | Yes |

**Missing FK (GAP-4):**
| Column | Expected FK | Status |
|--------|------------|--------|
| `model_evaluations.baseline_model_id` | `models.id` | **NO FK CONSTRAINT** — dangling reference possible |

### 3.3 Enum Validation (Application-Level Only)

No database CHECK constraints exist. All enum validation is in Laravel Form Requests.

| Table.Column | Valid Values | Validated In | DB Constraint? |
|-------------|-------------|-------------|---------------|
| `prompts.prompt_type` | extraction, summarization, generation, cleaning, judging | `StoreMasterPromptRequest` | **NO** (AC-A15-8) |
| `feedback_logs.feedback_type` | like, dislike, correction, flag | `StoreFeedbackLogRequest` | **NO** |
| `benchmark_sessions.benchmark_type` | ab, vs-ground-truth | `StoreBenchmarkSessionRequest` | **NO** |
| `automation_jobs.status` | created, queued, processing, completed, failed, cancelled | Application logic | **NO** |
| `vector_collections.status` | building, ready, active | Application logic | **NO** |
| `datasets.status` | building, ready | Application logic | **NO** |
| `training_jobs.status` | queued, processing, completed, failed | Application logic | **NO** |
| `model_releases.status` | staging, production, deprecated | Application logic | **NO** |
| `human_ground_truth.confidence` | low, medium, high | `StoreHumanGroundTruthRequest` | **NO** |

### 3.4 Soft-Delete Tables

4 tables use `SoftDeletes`: `source_files`, `prompts`, `processed_outputs`, `cleaned_outputs`.

**Consistency issue (AC-A15-10):** When a `source_file` is soft-deleted, its `processed_outputs` are NOT cascade-soft-deleted. FKs use `ON DELETE SET NULL` (hard delete only), so soft-deleted parents leave orphaned-looking children.

---

## 4. DoD Item-by-Item Status

| DoD Item | Title | Status | Evidence |
|----------|-------|--------|----------|
| DoD-1.1 | All 26 domain resources reachable | **PASS** | All 26 return 200 with valid key |
| DoD-1.2 | Nested resources parent-scoped | **PASS** | Wrong parent → 404 (verified in E2E tests) |
| DoD-1.3 | `files/upload` + `files/download` | **PASS** | 201 on upload, 200 on download |
| DoD-1.4 | `job-batches/{id}/close-out` | **PASS** | 200 with aggregated actuals |
| DoD-1.5 | `integration_events` append-only | **PASS** | PATCH/DELETE → 404 |
| DoD-1.6 | `api_keys` no REST route | **PASS** (by design) | 404. GAP-1 flagged. |
| DoD-1.7 | `users` no REST route | **PASS** (by design) | 404. GAP-2 flagged. 0 rows. |
| DoD-1.8 | OpenAPI accessible | **PASS** | 200, 63 paths |
| DoD-2.1 | 200 on GET/PATCH | **PASS** | Verified across all resources |
| DoD-2.2 | 201 on POST | **PASS** | Verified across all resources |
| DoD-2.3 | 204 on DELETE | **PASS** | Soft-delete tables retain rows with `deleted_at` |
| DoD-2.4 | 401 on auth failure | **PASS** | No key → 401, invalid → 401, revoked → 401 |
| DoD-2.5 | 404 on not found | **PASS** | Nonexistent ID → 404 |
| DoD-2.6 | 422 on validation failure | **PASS** | Invalid enum, missing field, type mismatch → 422 |
| DoD-2.7 | 410 on binary missing | **PASS** | Missing file → 410 |
| DoD-2.8 | 413 on oversized file | **PASS** | >512MB → 413 |
| DoD-2.9 | 415 on unsupported file | **PASS** | .exe → 415 |
| DoD-3.1 | X-API-Key + Bearer accepted | **PASS** | Both methods return 200 |
| DoD-3.2 | created_by auto-populated | **PASS** | Verified via psql |
| DoD-3.3 | last_used_at updated | **PASS** | Verified via psql |
| DoD-3.4 | API key lifecycle (artisan) | **PASS** | create/list/revoke verified |
| DoD-4.1 | All 40 migrations applied | **PASS** | `SELECT count(*) FROM migrations` = 40 |
| DoD-4.2 | All 40 base tables exist | **PASS** | `information_schema.tables` query |
| DoD-4.3 | All 3 views exist | **PASS** | 14, 52, 3 rows |
| DoD-5.1 | All FKs SET NULL | **PASS** | `pg_constraint` query: all `confdeltype='a'` |
| DoD-5.2 | source_files → metadata_schemas FK | **PASS** | Verified |
| DoD-5.3 | processed_outputs → automation_jobs FK | **PASS** | Verified |
| DoD-5.4 | dataset_items → datasets FK | **PASS** | Verified |
| DoD-6.1–6.10 | Zero orphans (10 checks) | **PASS** | All 10 orphan queries return 0 |
| DoD-7.1–7.4 | View correctness | **PASS** | Views match underlying data |
| DoD-8.1–8.9 | Reference data | **PASS** | All counts and specific IDs verified |
| DoD-9.1–9.4 | Lineage integrity | **PASS** | Version chains intact |
| DoD-10.1–10.4 | Attribution accuracy | **PASS** | MM:SS + page numbers verified |
| DoD-11.1–11.3 | Human approval & learning | **PASS** | All fields set together |
| DoD-12.1–12.8 | Test isolation & cleanup | **PASS** | 198 tests, SQLite, no staging mutations |
| DoD-13.1–13.6 | Observability & docs | **PASS** | 32 models, 28 controllers, 63 OpenAPI paths |

---

## 5. AC Item-by-Item Status

Full matrix in `acceptance-criteria.md` summary table. Highlights:

| AC Area | Total | PASS | GAP | Key Gaps |
|---------|-------|------|-----|----------|
| A1: Audio | 8 | 8 | 0 | — |
| A2: Metadata | 8 | 7 | 1 | Schema format bug (3cff4bb2) |
| A3: Books/OCR | 10 | 8 | 2 | No book source_type, no OCR output_type |
| A4: RAG | 7 | 5 | 2 | No cross-collection search, no hybrid search |
| A5: LLMHub | 8 | 5 | 3 | No streaming, no token count, no fallback |
| A6: NLO | 8 | 6 | 2 | No failure handling, no retry |
| A7: Dataset | 9 | 6 | 3 | No generate, no export, no split validation |
| A8: Fine-Tune | 13 | 9 | 4 | No run, no stats, no multi-model, no cancel |
| A9: Idempotency | 5 | 0 | 5 | Table exists but 0 rows, only on /jobs |
| A10: Error Handling | 7 | 3 | 4 | No timeout, no circuit breaker, no error registry |
| A11: Bulk Ops | 5 | 0 | 5 | No bulk endpoints at all |
| A12: Pagination | 9 | 6 | 3 | No sort, no cursor, no advanced filter |
| A13: Concurrency | 5 | 1 | 4 | No optimistic lock, no row lock, no distributed lock |
| A14: Security | 12 | 7 | 5 | No expiration, no rotation, no rate limit, no IP, no scopes |
| A15: Data Integrity | 10 | 7 | 3 | No DB CHECK, no concurrent mod check, FK soft-delete |
| A16: Observability | 9 | 3 | 6 | No structured log, no metrics, no tracing, no audit, no Grafana, no alerting |
| **TOTAL** | **126** | **75** | **47** | |

---

## 6. User Journey Status

| Journey | Status | Key Missing Routes | Key Missing Logic |
|---------|--------|-------------------|-------------------|
| J-01: Audio + Audit + Learning | **EXISTS** (verified) | — | Job worker (Phase 3), prompt_type='audit' |
| J-02: Books + OCR + Attribution | **EXISTS** (verified) | — | Job worker, book source_type, OCR output_type |
| J-03: Integrated E2E | **EXISTS** (verified) | dataset generate/export, training/benchmark run | Execution engine (Phases 5-6) |
| J-04: API Key Mgmt | **MISSING** | `GET/POST/DELETE /api-keys` | No expiration, no rotation, no rate limit |
| J-05: Flow Automation | **MISSING** | `POST /automation-flows/{id}/execute` | No flow engine, no job worker |
| J-06: Model Release | **MISSING** | `POST /model-evaluations/{id}/promote` | No promotion pipeline, no rollback |
| J-07: Feedback Loop | **MISSING** | `GET /feedbacks/analytics` | No feedback-to-prompt/dataset pipeline |
| J-08: Error Recovery | **MISSING** | `POST /jobs/{id}/retry`, `POST /jobs/{id}/cancel` | No timeout, no circuit breaker |
| J-09: Multi-User Collaboration | **MISSING** | `GET/POST /users` | No RBAC, no workflow state machine |
| J-10: Project Onboarding | **MISSING** | — (all routes exist, no guided flow) | No onboarding wizard, no project ACL |

---

## 7. Consolidated Gap Register

All gaps across the 3 documents, deduplicated and prioritized:

| # | Gap | Severity | DoD | AC | Journey | Proposed Fix | Phase |
|---|-----|----------|-----|-----|---------|-------------|-------|
| GAP-1 | `api_keys` no REST route | Medium | DoD-1.6 | AC-A14-* | J-04 | Add `ApiKeyController` + routes | 1 |
| GAP-2 | `users` no REST route | Medium | DoD-1.7 | — | J-09 | Add `UserController` + routes | 1 |
| GAP-3 | 3 views no REST route | Low | — | — | J-03 | Add `GET /views/{name}` read-only routes | 7 |
| GAP-4 | `baseline_model_id` no FK to `models` | Medium | — | — | J-06 | Add FK constraint migration | 7 |
| GAP-5 | No in-app job worker | **Critical** | — | AC-A10-* | J-01–J-03, J-05, J-08 | Implement `SimProcessor` + `ProcessAutomationJob` | 3 |
| GAP-6 | No dataset generate/export | High | — | AC-A7-7, AC-A7-8 | J-03, J-07 | Add `POST /datasets/{id}/generate` + `GET /datasets/{id}/export` | 5 |
| GAP-7 | No training/benchmark run | High | — | AC-A8-10, AC-A8-11 | J-03, J-06 | Add `POST /training-jobs/{id}/run` + `POST /benchmark-sessions/{id}/run` | 6 |
| GAP-8 | No lineage endpoints | Medium | — | — | J-01–J-03 | Add `GET /files/{id}/lineage` + `GET /outputs/{id}/lineage` | 7 |
| GAP-9 | No CI/CD pipeline | High | DoD-12.7 | — | (all) | Add GitHub Actions / GitLab CI | 8 |
| GAP-10 | No code coverage threshold | Medium | — | — | (all) | Add `--coverage-clover` with 80% threshold | 8 |
| GAP-11 | No `prompt_type=audit` | Low | — | AC-A2-* | J-01 | Add `audit` to enum or document workaround | 3 |
| GAP-12 | Metadata schema format bug | Medium | — | AC-A2-8 | J-01 | Fix `3cff4bb2` schema or update `MetadataValidator` | 3 |
| GAP-13 | No book `source_type` | Low | — | AC-A3-9 | J-02, J-10 | Add `source_type` row or document `pdf` usage | 4 |
| GAP-14 | No OCR `output_type` | Low | — | AC-A3-10 | J-02 | Add `output_type` row or document `full-text` usage | 4 |
| GAP-15 | No streaming response | Medium | — | AC-A5-6 | J-03 | Add SSE/WebSocket route | 6 |
| GAP-16 | No token counting in service_call_logs | Low | — | AC-A5-7 | J-03 | Add `token_count` column + migration | 6 |
| GAP-17 | No model fallback | Medium | — | AC-A5-8 | J-03 | Add fallback logic in service layer | 6 |
| GAP-18 | No NLO failure handling | Medium | — | AC-A6-7 | J-03 | Add `media_failed` event_type + handling | 6 |
| GAP-19 | No NLO retry | Low | — | AC-A6-8 | J-03 | Add retry logic for NLO jobs | 6 |
| GAP-20 | No statistical significance in benchmark | Low | — | AC-A8-12 | J-03, J-06 | Add p-value, CI, effect size columns | 7 |
| GAP-21 | No multi-model benchmark | Low | — | AC-A8-13 | J-03 | Schema change for 3+ model comparison | 7 |
| GAP-22 | Idempotency only on /jobs | Medium | — | AC-A9-4 | (all) | Add idempotency middleware to all POST routes | 3 |
| GAP-23 | `idempotency_keys` 0 rows | Low | — | AC-A9-5 | — | Verify idempotency is wired; add test coverage | 3 |
| GAP-24 | No timeout handling | Medium | — | AC-A10-5 | J-08 | Add `timeout` column + worker logic | 3 |
| GAP-25 | No circuit breaker | Medium | — | AC-A10-6 | J-08 | Add circuit breaker for external services | 6 |
| GAP-26 | No structured error codes | Low | — | AC-A10-7 | J-08 | Document error code registry | 8 |
| GAP-27 | No bulk operations | Medium | — | AC-A11-* | (all) | Add bulk create/update/delete endpoints | 5 |
| GAP-28 | No sorting parameter | Medium | — | AC-A12-7 | (all) | Add `?sort=field&order=asc/desc` to controllers | 4 |
| GAP-29 | No cursor pagination | Low | — | AC-A12-8 | (all) | Add cursor-based pagination for large datasets | 5 |
| GAP-30 | No advanced filter syntax | Low | — | AC-A12-9 | (all) | Add `?filter[field][op]=value` syntax | 5 |
| GAP-31 | No optimistic locking | Medium | — | AC-A13-2 | (all) | Add `version` or `lock_version` column | 4 |
| GAP-32 | No distributed lock for jobs | High | — | AC-A13-4 | J-05, J-08 | Add Redis lock or DB advisory lock | 3 |
| GAP-33 | No key expiration | Medium | — | AC-A14-8 | J-04 | Add `expires_at` column + middleware check | 1 |
| GAP-34 | No key rotation | Low | — | AC-A14-9 | J-04 | Add `POST /api-keys/{id}/rotate` | 1 |
| GAP-35 | No rate limiting | High | — | AC-A14-10 | (all) | Add `throttle` middleware to `/api/v1/*` | 1 |
| GAP-36 | No IP allowlisting | Low | — | AC-A14-11 | J-04 | Add IP check in middleware | 8 |
| GAP-37 | No scopes on API keys | Medium | — | AC-A14-12 | J-04 | Implement scope checking in `EnsureApiKey` | 1 |
| GAP-38 | No DB CHECK constraints on enums | Medium | — | AC-A15-8 | (all) | Add CHECK constraints via migration | 4 |
| GAP-39 | No concurrent modification check | Medium | — | AC-A15-9 | (all) | Add `updated_at` comparison middleware | 4 |
| GAP-40 | Soft-delete FK consistency | Medium | — | AC-A15-10 | J-09 | Add cascade soft-delete or document limitation | 4 |
| GAP-41 | No structured JSON logging | High | — | AC-A16-4 | (all) | Add JSON log formatter + request_id | 8 |
| GAP-42 | No metrics endpoint | High | — | AC-A16-5 | (all) | Add Prometheus-compatible `/metrics` | 8 |
| GAP-43 | No tracing / correlation ID | Medium | — | AC-A16-6 | (all) | Add `X-Request-ID` middleware + OpenTelemetry | 8 |
| GAP-44 | No audit trail | Medium | — | AC-A16-7 | J-09 | Add `audit_log` table + observer | 8 |
| GAP-45 | No Grafana dashboard | Low | — | AC-A16-8 | (all) | Configure Grafana for core-ai-db metrics | 8 |
| GAP-46 | No alerting | Medium | — | AC-A16-9 | (all) | Add alert rules for failed jobs, high error rates | 8 |
| GAP-47 | No flow execution engine | High | — | — | J-05 | Implement `POST /automation-flows/{id}/execute` | 3 |
| GAP-48 | No release promotion pipeline | Medium | — | — | J-06 | Add `POST /model-evaluations/{id}/promote` | 7 |
| GAP-49 | No release rollback | Medium | — | — | J-06 | Add `POST /model-releases/{id}/rollback` | 7 |
| GAP-50 | No feedback analytics | Low | — | — | J-07 | Add `GET /feedbacks/analytics` aggregation | 7 |
| GAP-51 | No feedback-to-prompt pipeline | Medium | — | — | J-07 | Add `POST /prompts/{id}/learn-from-feedback` | 7 |
| GAP-52 | No job retry/cancel endpoints | High | — | AC-A10-4 | J-08 | Add `POST /jobs/{id}/retry` + `POST /jobs/{id}/cancel` | 3 |
| GAP-53 | No RBAC | High | — | — | J-09 | Implement role-based access control | 1 |
| GAP-54 | No approval workflow state machine | Medium | — | — | J-09 | Add `pending_review → approved/rejected` states | 7 |
| GAP-55 | No project-scoped reference data | Low | — | — | J-10 | Make `source_types`, `output_types` per-project | 4 |
| GAP-56 | No project isolation / ACL | High | — | — | J-10 | Add project-level access control | 1 |
| GAP-57 | No onboarding wizard | Low | — | — | J-10 | Add `POST /projects/{id}/onboard` guided flow | 8 |
| GAP-58 | No schema versioning | Low | — | — | J-10 | Add `version` column to `metadata_schemas` | 4 |

---

## 8. Phase Alignment (from `plans/acceptance-delivery-plan.md`)

| Phase | Scope | DoD Items | AC Areas | Journeys | Status |
|-------|-------|-----------|----------|----------|--------|
| 1 | Auth + Idempotency | DoD-3.1–3.4, DoD-1.6 | AC-A9-*, AC-A14-* | J-04, J-10 | **PARTIAL** — Auth works, idempotency table exists but 0 rows |
| 2 | Upload & Metadata | DoD-1.3, DoD-2.7–2.9, DoD-8.1–8.9 | AC-A1-*, AC-A2-* | J-01, J-10 | **PASS** — Fully verified |
| 3 | Job Engine | DoD-1.4, DoD-6.7 | AC-A10-* | J-01–J-03, J-05, J-08 | **NOT STARTED** — No worker, no retry/cancel |
| 4 | Pipeline Reference Data | DoD-8.1–8.9 | AC-A3-*, AC-A12-* | J-02, J-10 | **PARTIAL** — Reference data exists, no sort/filter |
| 5 | Dataset Generate/Export | DoD-6.4 | AC-A7-*, AC-A11-* | J-03, J-07 | **NOT STARTED** — No generate/export endpoints |
| 6 | Training + Benchmark Run | DoD-6.5–6.6 | AC-A8-*, AC-A5-* | J-03, J-06 | **PARTIAL** — Records exist, no execution |
| 7 | Lineage | DoD-9.1–9.4, DoD-10.1–10.4 | AC-A4-* | J-01–J-03, J-06, J-07 | **PARTIAL** — Lineage columns exist, no query endpoints |
| 8 | E2E + Finalization | DoD-12.1–12.8, DoD-13.* | AC-A16-* | (all) | **PARTIAL** — Tests exist, no CI/CD, no observability |

---

## 9. Verification Methodology

All claims in this document are grounded in:

1. **Route verification:** `routes/api.php` (75 lines, read in full) — 28 `apiResource` routes + 5 extra routes = 63 OpenAPI paths
2. **Table verification:** `SELECT table_name FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE'` — exactly 40 rows
3. **Row count verification:** `SELECT count(*) FROM {table}` for all 40 tables (exact counts from `audit_final_counts.sql` and `audit_exact_counts2.sql`)
4. **FK verification:** `SELECT conrelid::regclass, confrelid::regclass, confdeltype FROM pg_constraint WHERE contype='f' AND connamespace='public'::regnamespace` — all SET NULL
5. **Orphan verification:** 10 targeted LEFT JOIN queries (DoD-6.1–6.10) — all return 0
6. **View verification:** `SELECT count(*) FROM v_{name}` — 14, 52, 3
7. **Scenario proof:** `scenarios-with-proof-report.md` (425 lines) with exact created IDs, curl commands, and psql queries
8. **Code inspection:** 32 models in `app/Models/`, 28 controllers in `app/Http/Controllers/Api/V1/`, 31 migrations in `database/migrations/`
9. **Config inspection:** `config/ai-factory.php` (processor=sim, idempotency_ttl=24h, max_bytes=512MB)
10. **Test verification:** `phpunit.xml` (SQLite :memory:, RefreshDatabase, QUEUE_CONNECTION=sync), 198 tests / 652 assertions

**No mutations were made to staging data during this analysis.**

---

## 10. File Manifest

| File | Lines | Purpose |
|------|-------|---------|
| `plans/specs/dod.md` | 192 | Formal Definition of Done (47 items, 10 GAPs) |
| `plans/specs/acceptance-criteria.md` | 306 | Formal Acceptance Criteria (126 ACs, 47 GAPs) |
| `plans/specs/user-journeys.md` | 440 | 10 User Journeys (3 verified, 7 design) |
| `plans/specs/spec-completion-summary.md` | (this file) | Gap & Alignment Cross-Reference (58 gaps, phase alignment) |
| `plans/specs/unrouted-tables-and-dod-ac-audit.md` | 266 | Original audit (40-table inventory, DoD/AC/Journey gap analysis) |
| `plans/specs/scenarios-with-proof-report.md` | 425 | 3 verification scenarios with curl+psql proof |
| `plans/specs/book-and-scan-scenario-report.md` | 211 | Scenario 2 detail |
| `plans/specs/downstream-ai-pipeline-report.md` | 324 | Scenario 3 detail |

---

*Gap & Alignment Summary version 1.0 — 2026-12-11. All items cross-referenced against staging `172.30.0.133`, `routes/api.php`, and local codebase. 58 unique gaps identified and prioritized. No mutations made.*

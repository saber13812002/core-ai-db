# core-ai-db Staging — Unrouted Tables & DoD/AC/Journey Audit

**Date:** 2026-12-11 19:41 +03:30
**Target:** `172.30.0.133` | REST `http://172.30.0.133:8160/api/v1` | PostgreSQL `core_ai_db_staging` (container `core-ai-db-staging-db-1`)
**Mode:** STRICTLY READ-ONLY — no rows created, modified, or deleted.

---

## PART A: Complete Table/View Inventory → REST Route Mapping

### A.1 — Full Table Inventory (40 base tables + 3 views)

Proof: `SELECT t.table_name, c.reltuples::int FROM information_schema.tables t JOIN pg_class c ON c.relname=t.table_name JOIN pg_namespace n ON n.oid=c.relnamespace AND n.nspname='public' WHERE t.table_schema='public' AND t.table_type='BASE TABLE'`
Exact counts: `SELECT ... COUNT(*)` for each table (see A.2 for exact numbers).

| # | Table Name | Exact Rows | Route (api.php) | HTTP Methods | Status |
|---|---|---|---|---|---|
| 1 | `api_keys` | 5 | **NO ROUTE** | — | ❌ UNROUTED (artisan only) |
| 2 | `automation_actions` | 12 | `/api/v1/automation-actions` | GET, POST, GET/{id}, PUT/PATCH, DELETE | ✅ Full CRUD |
| 3 | `automation_flows` | 2 | `/api/v1/automation-flows` | GET, POST, GET/{id}, PUT/PATCH, DELETE | ✅ Full CRUD |
| 4 | `automation_jobs` | 372 | `/api/v1/jobs` | GET, POST, GET/{id}, PUT/PATCH, DELETE | ✅ Full CRUD |
| 5 | `benchmark_results` | 3 | `/api/v1/benchmark-results` | GET, POST, GET/{id}, PUT/PATCH, DELETE | ✅ Full CRUD |
| 6 | `benchmark_sessions` | 2 | `/api/v1/benchmark-sessions` | GET, POST, GET/{id}, PUT/PATCH, DELETE | ✅ Full CRUD |
| 7 | `cache` | 0 | **NO ROUTE** | — | ⚪ Laravel infra |
| 8 | `cache_locks` | 0 | **NO ROUTE** | — | ⚪ Laravel infra |
| 9 | `cleaned_outputs` | 9 | `/api/v1/cleaned-outputs` | GET, POST, GET/{id}, PUT/PATCH, DELETE | ✅ Full CRUD |
| 10 | `dataset_items` | 16 | `/api/v1/dataset-items` | GET, POST, GET/{id}, PUT/PATCH, DELETE | ✅ Full CRUD |
| 11 | `datasets` | 2 | `/api/v1/datasets` | GET, POST, GET/{id}, PUT/PATCH, DELETE | ✅ Full CRUD |
| 12 | `failed_jobs` | 0 | **NO ROUTE** | — | ⚪ Laravel infra |
| 13 | `feedback_logs` | 6 | `/api/v1/feedbacks` | GET, POST, GET/{id}, PUT/PATCH, DELETE | ✅ Full CRUD |
| 14 | `human_ground_truth` | 2 | `/api/v1/ground-truth` | GET, POST, GET/{id}, PUT/PATCH, DELETE | ✅ Full CRUD |
| 15 | `idempotency_keys` | 0 | **NO ROUTE** | — | ⚪ Internal (middleware) |
| 16 | `integration_events` | 5 | `POST /api/v1/webhooks/integration-events` + `GET /api/v1/webhooks/integration-events` + `GET /api/v1/integration-events/{referenceType}/{referenceId}` | POST, GET | ⚠️ PARTIAL |
| 17 | `job_batches` | 7 | `/api/v1/job-batches` + `POST /api/v1/job-batches/{jobBatch}/close-out` | GET, POST, GET/{id}, PUT/PATCH, DELETE, POST/close-out | ✅ Full CRUD + action |
| 18 | `jobs` | 0 | **NO ROUTE** | — | ⚪ Laravel infra (queue) |
| 19 | `metadata_schemas` | 1 | `/api/v1/metadata-schemas` | GET, POST, GET/{id}, PUT/PATCH, DELETE | ✅ Full CRUD |
| 20 | `migrations` | 40 | **NO ROUTE** | — | ⚪ Laravel infra |
| 21 | `model_benchmark_metrics` | 3 | `/api/v1/model-evaluations/{modelEvaluation}/metrics` | GET, POST, GET/{id}, PUT/PATCH, DELETE | ✅ Full CRUD (nested) |
| 22 | `model_evaluations` | 2 | `/api/v1/model-evaluations` | GET, POST, GET/{id}, PUT/PATCH, DELETE | ✅ Full CRUD |
| 23 | `model_releases` | 0 | `/api/v1/model-releases` | GET, POST, GET/{id}, PUT/PATCH, DELETE | ✅ Full CRUD |
| 24 | `models` | 7 | `/api/v1/models` | GET, POST, GET/{id}, PUT/PATCH, DELETE | ✅ Full CRUD |
| 25 | `output_types` | 8 | `/api/v1/output-types` | GET, POST, GET/{id}, PUT/PATCH, DELETE | ✅ Full CRUD |
| 26 | `password_reset_tokens` | 0 | **NO ROUTE** | — | ⚪ Laravel infra |
| 27 | `processed_outputs` | 44 | `/api/v1/outputs` | GET, POST, GET/{id}, PUT/PATCH, DELETE | ✅ Full CRUD |
| 28 | `projects` | 2 | `/api/v1/projects` | GET, POST, GET/{id}, PUT/PATCH, DELETE | ✅ Full CRUD |
| 29 | `prompts` | 48 | `/api/v1/prompts` | GET, POST, GET/{id}, PUT/PATCH, DELETE | ✅ Full CRUD |
| 30 | `release_reports` | 1 | `/api/v1/release-reports` | GET, POST, GET/{id}, PUT/PATCH, DELETE | ✅ Full CRUD |
| 31 | `service_call_logs` | 4 | `/api/v1/service-call-logs` | GET, POST, GET/{id}, PUT/PATCH, DELETE | ✅ Full CRUD |
| 32 | `service_registry` | 3 | `/api/v1/services` | GET, POST, GET/{id}, PUT/PATCH, DELETE | ✅ Full CRUD |
| 33 | `sessions` | 0 | **NO ROUTE** | — | ⚪ Laravel infra |
| 34 | `source_files` | 27 | `/api/v1/files` + `POST /api/v1/files/upload` + `GET /api/v1/files/{file}/download` | GET, POST, GET/{id}, PUT/PATCH, DELETE, POST/upload, GET/download | ✅ Full CRUD + actions |
| 35 | `source_types` | 8 | `/api/v1/source-types` | GET, POST, GET/{id}, PUT/PATCH, DELETE | ✅ Full CRUD |
| 36 | `trained_models` | 2 | `/api/v1/trained-models` | GET, POST, GET/{id}, PUT/PATCH, DELETE | ✅ Full CRUD |
| 37 | `training_jobs` | 2 | `/api/v1/training-jobs` | GET, POST, GET/{id}, PUT/PATCH, DELETE | ✅ Full CRUD |
| 38 | `users` | 0 | **NO ROUTE** | — | ❌ UNROUTED (domain table) |
| 39 | `vector_collection_items` | 9 | `/api/v1/vector-collections/{vectorCollection}/items` | GET, POST, GET/{id}, PUT/PATCH, DELETE | ✅ Full CRUD (nested) |
| 40 | `vector_collections` | 4 | `/api/v1/vector-collections` | GET, POST, GET/{id}, PUT/PATCH, DELETE | ✅ Full CRUD |

### A.1b — Views (3)

| View | Exact Rows | Route | Status |
|---|---|---|---|
| `v_latest_outputs` | 14 | **NO ROUTE** | ⚪ Read-only DB view (no controller/model needed) |
| `v_execution_matrix` | 52 | **NO ROUTE** | ⚪ Read-only DB view |
| `v_benchmark_comparison` | 3 | **NO ROUTE** | ⚪ Read-only DB view |

**Proof:** Views created by migration `2026_09_17_000025_create_factory_views.php`. They are pure read-only SQL objects — no Eloquent model, no controller, no route. Data is accessed directly via `psql` SELECT.

---

### A.2 — UNROUTED Tables (No REST Route at All)

| Table | Rows | Controller | Model | Migration | Data Access Method | Is a Route Needed? |
|---|---|---|---|---|---|---|
| `api_keys` | 5 | ❌ No controller | ✅ `ApiKey.php` | ✅ `create_api_keys_table` | `php artisan api-key:create`, `api-key:list`, `api-key:revoke` in web container | **YES — should have GET/POST/DELETE for key management** |
| `users` | 0 | ❌ No controller | ✅ `User.php` | ✅ `create_users_table` (Laravel default) | Direct psql / Laravel default | **YES — should have GET/POST for user management** |
| `cache` | 0 | ❌ | ❌ | ✅ (Laravel default) | Internal Laravel cache driver | No (infrastructure) |
| `cache_locks` | 0 | ❌ | ❌ | ✅ (Laravel default) | Internal Laravel cache locks | No (infrastructure) |
| `failed_jobs` | 0 | ❌ | ❌ | ✅ (Laravel default) | `php artisan queue:failed` / `queue:retry` | No (infrastructure) |
| `jobs` | 0 | ❌ | ❌ | ✅ (Laravel default) | Internal Laravel queue worker | No (infrastructure) |
| `migrations` | 40 | ❌ | ❌ | ✅ (Laravel default) | `php artisan migrate` | No (infrastructure) |
| `password_reset_tokens` | 0 | ❌ | ❌ | ✅ (Laravel default) | Laravel default | No (infrastructure) |
| `sessions` | 0 | ❌ | ❌ | ✅ (Laravel default) | Laravel session driver | No (infrastructure) |
| `idempotency_keys` | 0 | ❌ No controller | ✅ `IdempotencyKey.php` | ✅ `create_idempotency_keys_table` | Internal middleware (idempotency check on write) | No (internal mechanism) |

**Summary:** 10 tables have NO REST route. Of those, 7 are pure Laravel infrastructure (not domain). **2 domain tables are unrouted: `api_keys` and `users`.** 1 is an internal mechanism (`idempotency_keys`).

### A.3 — PARTIALLY ROUTED Tables

| Table | Rows | Route(s) | Missing Methods | Controller | Model | Data Access |
|---|---|---|---|---|---|---|
| `integration_events` | 5 | `POST /webhooks/integration-events` (store) + `GET /webhooks/integration-events` (index) + `GET /integration-events/{referenceType}/{referenceId}` (show) | **NO PUT/PATCH, NO DELETE, NO store-by-id, NO PUT/{id}** | ✅ `IntegrationEventController.php` (3 methods: index, store, show) | ✅ `IntegrationEvent.php` | Webhook POST from external services (LLMHub, NLO, Vector Store); read via GET. Append-only by design. |

**Design intent:** `integration_events` is intentionally append-only (audit log). External services POST webhooks; you can list and query them. No PATCH/DELETE is by design. **No additional route is strictly needed unless admin override is required.**

### A.4 — Views (No Route — by design)

| View | Rows | Controller | Model | Migration | Data Access |
|---|---|---|---|---|---|
| `v_latest_outputs` | 14 | ❌ | ❌ | ✅ `2026_09_17_000025_create_factory_views.php` | psql SELECT only |
| `v_execution_matrix` | 52 | ❌ | ❌ | ✅ same | psql SELECT only |
| `v_benchmark_comparison` | 3 | ❌ | ❌ | ✅ same | psql SELECT only |

**Assessment:** These are read-only analytical views. A GET route could be added for API consumption (e.g., `GET /api/v1/views/latest-outputs`), but currently they are only accessible via direct psql. **Low priority — could be added as read-only convenience routes.**

---

### A.5 — Route Evidence

**Source file:** `core-ai-db-staging-web-1:/var/www/html/routes/api.php` (read in full, 82 lines)

```
Route::prefix('v1')->group:
  apiResource('files', SourceFileController) + POST files/upload + GET files/{file}/download
  apiResource('projects', ProjectController)
  apiResource('source-types', SourceTypeController)
  apiResource('metadata-schemas', MetadataSchemaController)
  apiResource('output-types', OutputTypeController)
  apiResource('automation-actions', AutomationActionController)
  apiResource('prompts', MasterPromptController)
  apiResource('models', AiModelController)
  apiResource('automation-flows', AutomationFlowController)
  apiResource('services', ServiceRegistryController)
  apiResource('jobs', AutomationJobController)
  apiResource('job-batches', JobBatchController) + POST job-batches/{jobBatch}/close-out
  apiResource('outputs', ProcessedOutputController)
  apiResource('cleaned-outputs', CleanedOutputController)
  apiResource('ground-truth', HumanGroundTruthController)
  apiResource('benchmark-sessions', BenchmarkSessionController)
  apiResource('benchmark-results', BenchmarkResultController)
  apiResource('datasets', DatasetController)
  apiResource('dataset-items', DatasetItemController)
  apiResource('training-jobs', TrainingJobController)
  apiResource('trained-models', TrainedModelController)
  apiResource('model-evaluations', ModelEvaluationController)
  apiResource('model-evaluations/{modelEvaluation}/metrics', ModelBenchmarkMetricController)
  apiResource('model-releases', ModelReleaseController)
  apiResource('release-reports', ReleaseReportController)
  apiResource('vector-collections', VectorCollectionController)
  apiResource('vector-collections/{vectorCollection}/items', VectorCollectionItemController)
  apiResource('feedbacks', FeedbackLogController)
  apiResource('service-call-logs', ServiceCallLogController)
  POST webhooks/integration-events (IntegrationEventController::store)
  GET  webhooks/integration-events (IntegrationEventController::index)
  GET  integration-events/{referenceType}/{referenceId} (IntegrationEventController::show)
```

**OpenAPI spec:** `http://172.30.0.133:8160/openapi.json` (533KB) — 63 paths confirmed. Schemas section contains only generic `ResourceData`, `Paginated`, `Error` (no per-resource schemas).

**Swagger UI:** `http://172.30.0.133:8161` — 404 (nginx not serving OpenAPI directly on that port; accessible via `/openapi.json`).

---

## PART B: DoD / Acceptance Criteria / User Journey Completeness

### B.1 — Definition of Done (DoD)

**Finding: NOT FOUND — No formal DoD document exists anywhere.**

| Location Searched | Result |
|---|---|
| `C:\Users\saber\` (local workspace, all subdirs) | NOT FOUND — no file named `*dod*`, `*definition-of-done*`, `*dod*` |
| `C:\Users\saber\storage\` (3 reports) | NOT FOUND — no DoD section in any report |
| `C:\Users\saber\*.md` (all markdown files) | NOT FOUND — only 3 scenario reports + IRANSEDA_Grafana_7jobs.md (unrelated) |
| `core-ai-db-staging-web-1:/var/www/html` (entire web root) | NOT FOUND — no .md files, no docs/ folder, no .git directory |
| Git repository | NOT FOUND — no .git directory on web container (`git log` exits 128), no local repo |

**What exists implicitly (not a formal DoD):**
- The 3 scenario reports contain implicit completion criteria (each scenario ends with "orphan check = 0" and "baseline verified intact").
- No consolidated DoD list exists. No checklist. No sign-off mechanism.

**Gaps — What a DoD should include but does NOT exist:**
1. No "all API endpoints respond 2xx/4xx correctly" checklist
2. No "all database constraints/FKs are valid" checklist
3. No "all migrations applied cleanly" checklist
4. No "all views return expected row counts" checklist
5. No "no orphaned records" checklist (only done ad-hoc in scenario reports)
6. No "all required reference data seeded" checklist
7. No "all enum values documented" checklist
8. No "all error responses return proper 4xx/5xx codes" checklist
9. No "API key lifecycle (create/list/revoke) works" checklist
10. No "all 3 views reflect live data" checklist

### B.2 — Acceptance Criteria (AC) per Feature/Scenario

**Finding: NOT FOUND — No formal AC document exists. ACs are implicit in the 3 scenario reports only.**

| Feature/Scenario | AC Exists? | Location | Gaps |
|---|---|---|---|
| Audio Ingestion | ✅ Implicit | `storage/scenarios-with-proof-report.md` (SC1, 7 steps) | No formal AC list; no AC for bulk upload; no AC for file format validation |
| Metadata Audit & Human Learning | ✅ Implicit | `storage/scenarios-with-proof-report.md` (SC1, steps 4-7) | No AC for concurrent audit; no AC for multi-schema; no AC for schema versioning |
| Digital/Scanned Book & OCR | ✅ Implicit | `storage/book-and-scan-scenario-report.md` (7 steps) | No AC for partial OCR failure; no AC for multi-page image; no AC for language detection |
| RAG & Timestamp/Page Attribution | ✅ Implicit | `storage/downstream-ai-pipeline-report.md` (Part 1) + `book-and-scan-scenario-report.md` (Part 5) | No AC for cross-collection search; no AC for hybrid search (keyword+vector); no AC for chunk overlap |
| LLMHub / Open WebUI | ✅ Implicit | `storage/downstream-ai-pipeline-report.md` (Part 2) | No AC for streaming responses; no AC for token counting; no AC for model fallback; no AC for rate limiting |
| NLO (Audio Podcast) | ✅ Implicit | `storage/downstream-ai-pipeline-report.md` (Part 3) | No AC for failed NLO generation; no AC for NLO retry; no AC for NLO output format validation |
| Ground Truth & Dataset Splits | ✅ Implicit | `storage/downstream-ai-pipeline-report.md` (Part 4) | No AC for dataset versioning; no AC for dataset merge; no AC for dataset export; no AC for split ratio validation |
| Fine-tuning & Benchmark Comparison | ✅ Implicit | `storage/downstream-ai-pipeline-report.md` (Part 5-6) | No AC for training job cancellation; no AC for multi-model benchmark; no AC for statistical significance; no AC for benchmark reproducibility |

**Critical AC Gaps (no AC exists at all for these):**
1. **Idempotency** — `idempotency_keys` table exists (0 rows), no AC for idempotent writes
2. **Error Handling & Retry** — No AC for 5xx retry, no AC for timeout handling, no AC for circuit breaker
3. **Bulk Operations** — No AC for bulk create/update/delete
4. **Pagination & Filtering** — No AC for cursor-based pagination, no AC for advanced filters
5. **Concurrency** — No AC for concurrent job creation, no AC for optimistic locking
6. **Security** — No AC for API key rotation, no AC for key expiration, no AC for rate limiting
7. **Data Integrity** — No AC for referential integrity checks, no AC for soft-delete consistency
8. **Observability** — No AC for logging, no AC for metrics, no AC for tracing

### B.3 — User Journey Scenarios

**Finding: NOT FOUND — No formal User Journey document exists. 3 implicit scenarios found in storage reports.**

| # | Journey/Scenario | Location | Steps | Complete? |
|---|---|---|---|---|
| 1 | Audio Ingestion → Metadata Audit → Human Learning | `storage/scenarios-with-proof-report.md` (SC1) | 7 steps | ⚠️ Implicit — no separate journey doc |
| 2 | Book & Scanned Book → Extraction/OCR → Versioning → Page Attribution | `storage/book-and-scan-scenario-report.md` | 7 steps | ⚠️ Implicit — no separate journey doc |
| 3 | Integrated E2E: RAG → LLMHub → NLO → Dataset → Fine-tuning → Benchmark | `storage/downstream-ai-pipeline-report.md` | 6 parts | ⚠️ Implicit — no separate journey doc |

**Missing Journeys (not covered by any scenario):**
1. **Admin / Key Management Journey** — Create → List → Revoke → Rotate API key (no journey exists; only artisan commands tested)
2. **Flow-Based Automation Journey** — Create flow → Trigger flow → Track jobs → Close-out batch (partially covered in SC1 but no dedicated journey)
3. **Model Release Pipeline Journey** — Evaluate → Release → Release Report → Deploy (no journey exists; `model_releases` has 0 rows)
4. **Feedback Loop Journey** — Like/Dislike/Correction → Learn → Improve (partially in SC1 but no dedicated journey)
5. **Error Recovery Journey** — Failed job → Retry → Recover (no journey exists)
6. **Multi-User Collaboration Journey** — User A creates → User B reviews → User C approves (no journey exists; `users` table has 0 rows)
7. **Project Onboarding Journey** — Create project → Configure schemas → First ingestion (partially in SC1 but no dedicated journey)

---

## SUMMARY OF FINDINGS

### Part A — Unrouted/Partially-Routed Tables

| Category | Count | Tables |
|---|---|---|
| ❌ Domain tables with NO route | **2** | `api_keys` (5 rows), `users` (0 rows) |
| ⚪ Laravel infrastructure (no route needed) | **7** | `cache`, `cache_locks`, `failed_jobs`, `jobs`, `migrations`, `password_reset_tokens`, `sessions` |
| ⚪ Internal mechanism (no route needed) | **1** | `idempotency_keys` (0 rows) |
| ⚠️ Partially routed | **1** | `integration_events` (5 rows) — POST+GET only, no PATCH/DELETE (by design) |
| ⚪ Read-only views (no route) | **3** | `v_latest_outputs` (14), `v_execution_matrix` (52), `v_benchmark_comparison` (3) |
| ✅ Fully routed | **26** | All other domain tables |

### Part B — DoD / AC / Journey Completeness

| Artifact | Status | Location | Completeness |
|---|---|---|---|
| DoD Document | **NOT FOUND** | None | 0% — no formal DoD exists |
| AC Document | **NOT FOUND** | Implicit in 3 storage reports | ~40% — 8 scenarios have implicit ACs, 8 critical areas have NO AC |
| User Journey Document | **NOT FOUND** | Implicit in 3 storage reports | ~30% — 3 journeys exist, 7 journeys missing |

---

## RECOMMENDATIONS (read-only — no action taken)

1. **Add API routes for `api_keys`** — GET (list), POST (create), DELETE (revoke) — currently only accessible via artisan commands
2. **Add API routes for `users`** — GET (list), POST (create) — currently 0 rows and no route
3. **Consider adding read-only GET routes for the 3 views** — `GET /api/v1/views/latest-outputs`, `GET /api/v1/views/execution-matrix`, `GET /api/v1/views/benchmark-comparison`
4. **Create a formal DoD document** — at minimum: all endpoints tested, all migrations clean, all views correct, no orphans, all enums documented
5. **Create a formal AC document** — for each of the 8 feature areas, with explicit pass/fail criteria
6. **Create a User Journey document** — covering the 7 missing journeys listed above
7. **Add ACs for critical gaps** — idempotency, error handling, bulk operations, pagination, concurrency, security, data integrity, observability

---

*Report generated: 2026-12-11 19:41 +03:30*
*All data verified via psql SELECT and route file inspection. No modifications made.*

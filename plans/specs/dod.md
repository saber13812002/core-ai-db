# core-ai-db — Formal Definition of Done (DoD)

**Version:** 1.0
**Date:** 2026-12-11
**Scope:** `core-ai-db` staging (`172.30.0.133`), REST API `http://172.30.0.133:8160/api/v1`, PostgreSQL `core_ai_db_staging` (40 base tables + 3 views), Laravel 13.
**Grounding:** Every item below is traceable to a verified table name, route path, migration file, model class, or SQL query from `unrouted-tables-and-dod-ac-audit.md` and the live codebase in this repository.

> **Relationship to existing docs:** This is the *formal, consolidated* DoD. The project already has an implicit DoD in `plans/acceptance-e2e-backlog.md` §5 (17 items, mostly checked) and `plans/acceptance-delivery-plan.md` §9 (8 items). This document supersedes and consolidates both, adds the missing items identified by the audit, and makes every item **verifiable** (each row names the exact command, query, or file that proves pass/fail).

---

## 1. REST API Contract Compliance

### 1.1 Route & Endpoint Existence

| # | Item | Pass/Fail Criteria | Verification Command |
|---|---|---|---|
| DoD-1.1 | All 26 domain tables with full `apiResource` CRUD are reachable | `GET /api/v1/{resource}` returns **200** with `data` + `meta` for each of the 26 resources | `curl -s -o /dev/null -w '%{http_code}' -H 'X-API-Key: $KEY' http://172.30.0.133:8160/api/v1/{resource}` — expect 200 for: `files`, `projects`, `source-types`, `metadata-schemas`, `output-types`, `automation-actions`, `prompts`, `models`, `automation-flows`, `services`, `jobs`, `job-batches`, `outputs`, `cleaned-outputs`, `ground-truth`, `benchmark-sessions`, `benchmark-results`, `datasets`, `dataset-items`, `training-jobs`, `trained-models`, `model-evaluations`, `model-releases`, `release-reports`, `vector-collections`, `feedbacks`, `service-call-logs` |
| DoD-1.2 | Nested resources are parent-scoped | `GET /api/v1/model-evaluations/{evalId}/metrics` returns only metrics of that evaluation; wrong parent → **404** | `curl -s -o /dev/null -w '%{http_code}' -H 'X-API-Key: $KEY' http://172.30.0.133:8160/api/v1/model-evaluations/{wrongId}/metrics` — expect 404 |
| DoD-1.3 | `files` has extra routes: `POST /files/upload`, `GET /files/{id}/download` | Both return correct HTTP codes (201 on upload, 200 on download) | `curl -s -o /dev/null -w '%{http_code}' -X POST -H 'X-API-Key: $KEY' -F 'file=@sample.mp3' http://172.30.0.133:8160/api/v1/files/upload` — expect 201 |
| DoD-1.4 | `job-batches` has `POST /job-batches/{id}/close-out` | Returns **200** with aggregated actuals | `curl -s -X POST -H 'X-API-Key: $KEY' http://172.30.0.133:8160/api/v1/job-batches/{id}/close-out` — expect 200 |
| DoD-1.5 | `integration_events` is append-only (POST + GET only) | `PATCH`/`DELETE` on `integration-events` → **405 Method Not Allowed** or **404** | `curl -s -o /dev/null -w '%{http_code}' -X PATCH -H 'X-API-Key: $KEY' http://172.30.0.133:8160/api/v1/webhooks/integration-events/{id}` — expect 404/405 |
| DoD-1.6 | `api_keys` has NO REST route (artisan-only) | `GET /api/v1/api-keys` → **404** | `curl -s -o /dev/null -w '%{http_code}' -H 'X-API-Key: $KEY' http://172.30.0.133:8160/api/v1/api-keys` — expect 404. **GAP FLAG:** No route exists. Management is via `php artisan api-key:create|list|revoke` only. |
| DoD-1.7 | `users` has NO REST route | `GET /api/v1/users` → **404** | `curl -s -o /dev/null -w '%{http_code}' -H 'X-API-Key: $KEY' http://172.30.0.133:8160/api/v1/users` — expect 404. **GAP FLAG:** No route exists. 0 rows in staging. |
| DoD-1.8 | OpenAPI spec is accessible | `GET /openapi.json` returns **200** with `paths` object containing ≥ 63 entries | `curl -s -o /dev/null -w '%{http_code}' http://172.30.0.133:8160/openapi.json` — expect 200 |

### 1.2 HTTP Status Code Contract

| # | Item | Pass/Fail Criteria |
|---|---|---|
| DoD-2.1 | **200** on `GET` (list + show) and `PATCH`/`PUT` (update) | Every `GET /{resource}` and `GET /{resource}/{id}` returns 200 with valid JSON envelope. Every `PATCH /{resource}/{id}` returns 200. |
| DoD-2.2 | **201** on `POST` (store) | Every `POST /{resource}` with a valid payload returns 201 + `{data: {id, ...}}`. |
| DoD-2.3 | **204** on `DELETE` (destroy) | Every `DELETE /{resource}/{id}` returns 204. For soft-delete tables (`source_files`, `prompts`, `processed_outputs`, `cleaned_outputs`), the row remains with `deleted_at` set. |
| DoD-2.4 | **401** on auth failure | No `X-API-Key` → 401 `{error: {code: "unauthenticated"}}`. Invalid key → 401 `{error: {code: "invalid_api_key"}}`. Revoked key (`is_active=false`) → 401. |
| DoD-2.5 | **404** on not found | `GET /{resource}/{nonexistent-id}` → 404. `GET /{resource}/{wrong-parent-id}/metrics` → 404. Webhook with missing reference → 404 `{error: {code: "unknown_reference"}}`. |
| DoD-2.6 | **422** on validation failure | Invalid enum value, missing required field, type mismatch, score out of 0–100 range → 422 with field-level error messages. Nothing persisted. |
| DoD-2.7 | **410** on binary missing | `GET /files/{id}/download` when `storage_path` file is missing from disk → 410 `{error: {code: "file_unavailable"}}`. |
| DoD-2.8 | **413** on oversized file | `POST /files/upload` with file > `max_bytes` (512MB default) → 413 `{error: {code: "file_too_large"}}`. |
| DoD-2.9 | **415** on unsupported file type | `POST /files/upload` with `.exe` or unknown extension → 415 `{error: {code: "unsupported_file_type"}}`. Mime/extension mismatch → 415 `{error: {code: "mime_mismatch"}}`. |

### 1.3 Auth Contract

| # | Item | Pass/Fail Criteria |
|---|---|---|
| DoD-3.1 | `X-API-Key` header or `Authorization: Bearer <key>` accepted | Both methods return 200 for a valid key. |
| DoD-3.2 | `created_by` auto-populated | `POST /{resource}` without explicit `created_by` → `created_by` = calling API key's UUID. Verified via `SELECT created_by FROM {table} WHERE id = '<new-id>'`. |
| DoD-3.3 | `api_keys.last_used_at` updated on every authenticated request | After a successful request, `SELECT last_used_at FROM api_keys WHERE id = '<key-id>'` shows a recent timestamp. |
| DoD-3.4 | API key lifecycle (artisan) | `php artisan api-key:create test-key` → prints plaintext `sk_live_...`. `php artisan api-key:list` → shows it. `php artisan api-key:revoke <id>` → sets `is_active=false`. Subsequent request with revoked key → 401. |

---

## 2. Database Migrations, Constraints & Orphan Records

### 2.1 Migrations

| # | Item | Pass/Fail Criteria | Verification |
|---|---|---|---|
| DoD-4.1 | All 40 migrations applied cleanly | `php artisan migrate --pretend` shows no pending migrations. `SELECT count(*) FROM migrations` = 40 in staging. |
| DoD-4.2 | All 40 base tables exist in `public` schema | `SELECT table_name FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE'` returns exactly 40 rows matching the list in `unrouted-tables-and-dod-ac-audit.md` §A.1. |
| DoD-4.3 | All 3 views exist and are queryable | `SELECT count(*) FROM v_latest_outputs` → 14. `SELECT count(*) FROM v_execution_matrix` → 52. `SELECT count(*) FROM v_benchmark_comparison` → 3. All return rows without error. |

### 2.2 Foreign Keys & Constraints

| # | Item | Pass/Fail Criteria | Verification |
|---|---|---|---|
| DoD-5.1 | All FKs use `ON DELETE SET NULL` (no cascade) | `SELECT conrelid::regclass, confrelid::regclass, confdeltype FROM pg_constraint WHERE contype='f' AND connamespace='public'::regnamespace` — every row shows `confdeltype = 'a'` (SET NULL). Zero rows with `c` (CASCADE). |
| DoD-5.2 | `source_files.metadata_schema_id` → `metadata_schemas.id` FK exists | `SELECT conname FROM pg_constraint WHERE conrelid='source_files'::regclass AND confrelid='metadata_schemas'::regclass` — returns 1 row. |
| DoD-5.3 | `processed_outputs.job_id` → `automation_jobs.id` FK exists | `SELECT conname FROM pg_constraint WHERE conrelid='processed_outputs'::regclass AND confrelid='automation_jobs'::regclass` — returns 1 row. |
| DoD-5.4 | `dataset_items.dataset_id` → `datasets.id` FK exists | `SELECT conname FROM pg_constraint WHERE conrelid='dataset_items'::regclass AND confrelid='datasets'::regclass` — returns 1 row. |

### 2.3 Zero Orphaned Records

| # | Item | Pass/Fail Criteria | Verification |
|---|---|---|---|
| DoD-6.1 | No orphaned `processed_outputs` (job_id or source_file_id pointing to non-existent rows) | `SELECT count(*) FROM processed_outputs po LEFT JOIN automation_jobs aj ON aj.id=po.job_id WHERE po.deleted_at IS NULL AND aj.id IS NULL` → **0**. Same for `source_file_id` JOIN. |
| DoD-6.2 | No orphaned `cleaned_outputs` (processed_output_id) | `SELECT count(*) FROM cleaned_outputs co LEFT JOIN processed_outputs po ON po.id=co.processed_output_id WHERE po.id IS NULL` → **0**. |
| DoD-6.3 | No orphaned `vector_collection_items` (vector_collection_id or source_file_id) | `SELECT count(*) FROM vector_collection_items vci LEFT JOIN vector_collections vc ON vc.id=vci.vector_collection_id WHERE vc.id IS NULL` → **0**. |
| DoD-6.4 | No orphaned `dataset_items` (dataset_id) | `SELECT count(*) FROM dataset_items di LEFT JOIN datasets d ON d.id=di.dataset_id WHERE d.id IS NULL` → **0**. |
| DoD-6.5 | No orphaned `benchmark_results` (benchmark_session_id) | `SELECT count(*) FROM benchmark_results br LEFT JOIN benchmark_sessions bs ON bs.id=br.benchmark_session_id WHERE bs.id IS NULL` → **0**. |
| DoD-6.6 | No orphaned `model_benchmark_metrics` (model_evaluation_id) | `SELECT count(*) FROM model_benchmark_metrics m LEFT JOIN model_evaluations me ON me.id=m.model_evaluation_id WHERE me.id IS NULL` → **0**. |
| DoD-6.7 | No orphaned `automation_jobs` (batch_id) | `SELECT count(*) FROM automation_jobs aj LEFT JOIN job_batches jb ON jb.id=aj.batch_id WHERE aj.batch_id IS NOT NULL AND jb.id IS NULL` → **0**. |
| DoD-6.8 | No orphaned `integration_events` (reference_id must exist in the referenced table) | `SELECT count(*) FROM integration_events ie WHERE ie.reference_type='source_file' AND NOT EXISTS (SELECT 1 FROM source_files sf WHERE sf.id=ie.reference_id)` → **0**. Same for `automation_job`. |
| DoD-6.9 | No orphaned `feedback_logs` (output_id or model_id) | `SELECT count(*) FROM feedback_logs fl LEFT JOIN processed_outputs po ON po.id=fl.output_id WHERE fl.output_id IS NOT NULL AND po.id IS NULL` → **0**. |
| DoD-6.10 | No orphaned `service_call_logs` (service_id) | `SELECT count(*) FROM service_call_logs scl LEFT JOIN service_registry sr ON sr.id=scl.service_id WHERE sr.id IS NULL` → **0**. |

---

## 3. Read-Only Views & Reference Data

### 3.1 View Correctness

| # | Item | Pass/Fail Criteria | Verification |
|---|---|---|---|
| DoD-7.1 | `v_latest_outputs` reflects latest (non-superseded) outputs | `SELECT count(*) FROM v_latest_outputs` ≥ `SELECT count(*) FROM processed_outputs WHERE is_latest=true AND deleted_at IS NULL`. Every row in the view has a matching `processed_outputs` row with `is_latest=true`. |
| DoD-7.2 | `v_execution_matrix` reflects job × output combinations | `SELECT count(*) FROM v_execution_matrix` ≥ number of non-deleted `processed_outputs` rows. Each row traces to a real `source_file_id` + `job_id` + `output_type_id`. |
| DoD-7.3 | `v_benchmark_comparison` reflects benchmark results | `SELECT count(*) FROM v_benchmark_comparison` = `SELECT count(*) FROM benchmark_results`. Every row in the view has a matching `benchmark_results.id`. |
| DoD-7.4 | Views are created by migration `2026_09_17_000025_create_factory_views.php` | `SELECT migration FROM migrations WHERE migration LIKE '%factory_views%'` → 1 row. |

### 3.2 Reference / Seed Data

| # | Item | Pass/Fail Criteria | Verification |
|---|---|---|---|
| DoD-8.1 | `source_types` has ≥ 8 rows (audio, video, pdf, docx, xlsx, pptx, image, text) | `SELECT count(*) FROM source_types` → ≥ 8. Specific codes: `audio` (id 1), `pdf` (id 3), `text` (id 8) exist. |
| DoD-8.2 | `output_types` has ≥ 5 rows | `SELECT count(*) FROM output_types` → ≥ 5. Specific codes: `lecture-transcript` (1), `summary` (4), `cleaned-text` (5), `full-text` (7), `audio-summary` (8) exist. |
| DoD-8.3 | `automation_actions` has ≥ 6 rows | `SELECT count(*) FROM automation_actions` → ≥ 6. Specific codes: `extract-transcript` (1), `refine-text` (5), `clean-text` (6), `extract-full-text` (9), `correct-full-text` (10) exist. |
| DoD-8.4 | `models` has ≥ 7 rows | `SELECT count(*) FROM models` → 7. Specific codes: `deepseek-chat-v3` (1), `gpt-4o` (2), `gpt-4o-mini` (3), `bge-m3` (4), `asr-ismc` (5), `whisper-large-v3` (6), `whisper-persian-v4` (7) exist. |
| DoD-8.5 | `service_registry` has ≥ 3 rows (LLM Gateway, Vector Store, Training Service + LLMHub + NLO) | `SELECT count(*) FROM service_registry` → ≥ 3. LLMHub (id 20, `llm-gateway`, healthy) and NLO (id 21, `audio-podcast`, healthy) exist. |
| DoD-8.6 | `projects` has ≥ 2 rows | `SELECT count(*) FROM projects` → 2. `مجمع حکمت خراسانی` and `سمائه` exist. |
| DoD-8.7 | `automation_flows` has ≥ 2 rows | `SELECT count(*) FROM automation_flows` → 2. |
| DoD-8.8 | `vector_collections` baseline has ≥ 4 rows | `SELECT count(*) FROM vector_collections` → 4. Audio-transcripts (chromadb), book-corpus (chromadb), US4 Audio (pgvector), US4 Book (pgvector) exist. |
| DoD-8.9 | `prompts` baseline has ≥ 36 non-deleted rows | `SELECT count(*) FROM prompts WHERE deleted_at IS NULL` → ≥ 36. Text cleaning prompt `01a25bcc-9d3d-72aa-a59a-c7f222669a6c` exists. |

---

## 4. Lineage, Attribution & Versioning

### 4.1 Version Lineage (parent-child, superseded_by_id, is_latest)

| # | Item | Pass/Fail Criteria | Verification |
|---|---|---|---|
| DoD-9.1 | `processed_outputs` version chain is intact | For every output with `superseded_by_id IS NOT NULL`: the superseding row exists, `superseded_by_id` matches, and the superseded row has `is_latest=false` while the superseding row has `is_latest=true`. `SELECT count(*) FROM processed_outputs po1 WHERE po1.superseded_by_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM processed_outputs po2 WHERE po2.id=po1.superseded_by_id AND po2.is_latest=true AND po1.is_latest=false)` → **0**. |
| DoD-9.2 | `prompts` version lineage via `parent_prompt_id` | For every prompt with `parent_prompt_id IS NOT NULL`: the parent exists and has a lower `version`. `SELECT count(*) FROM prompts p WHERE p.parent_prompt_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM prompts pp WHERE pp.id=p.parent_prompt_id)` → **0**. |
| DoD-9.3 | `datasets` version chain via `previous_dataset_id` | For every dataset with `previous_dataset_id IS NOT NULL`: the previous dataset exists. `SELECT count(*) FROM datasets d WHERE d.previous_dataset_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM datasets dp WHERE dp.id=d.previous_dataset_id)` → **0**. |
| DoD-9.4 | `cleaned_outputs` linked to a real `processed_output_id` | `SELECT count(*) FROM cleaned_outputs co WHERE co.processed_output_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM processed_outputs po WHERE po.id=co.processed_output_id)` → **0**. |

### 4.2 Exact Attribution (MM:SS timestamps and page numbers)

| # | Item | Pass/Fail Criteria | Verification |
|---|---|---|---|
| DoD-10.1 | Audio attribution in `vector_collection_items.chunk_ref` | For items with `chunk_ref->>'type' = 'audio'`: `start_timestamp`, `end_timestamp`, `start_seconds`, `end_seconds` are all present and `start_seconds < end_seconds`. `SELECT count(*) FROM vector_collection_items WHERE chunk_ref->>'type'='audio' AND (chunk_ref->>'start_seconds')::int >= (chunk_ref->>'end_seconds')::int` → **0**. |
| DoD-10.2 | Page attribution in `vector_collection_items.chunk_ref` | For items with `chunk_ref->>'type' = 'page'`: `page_number`, `start_page`, `end_page` are all present and `start_page ≤ end_page`. `SELECT count(*) FROM vector_collection_items WHERE chunk_ref->>'type'='page' AND (chunk_ref->>'start_page')::int > (chunk_ref->>'end_page')::int` → **0**. |
| DoD-10.3 | `processed_outputs.chunk_refs` (plural) carries the same attribution data | For every `processed_output` linked to a `vector_collection_item`: the `chunk_refs` array contains the same `type`, timestamps, or page numbers. Spot-check via `SELECT po.id, po.chunk_refs, vci.chunk_ref FROM processed_outputs po JOIN vector_collection_items vci ON vci.processed_output_id=po.id LIMIT 5`. |
| DoD-10.4 | `cleaned_outputs` preserve the source output's attribution | `SELECT co.id, co.processed_output_id, po.chunk_refs FROM cleaned_outputs co JOIN processed_outputs po ON po.id=co.processed_output_id` — `chunk_refs` are non-null for all rows where the parent output has them. |

### 4.3 Human Approval & Learning

| # | Item | Pass/Fail Criteria | Verification |
|---|---|---|---|
| DoD-11.1 | `source_files.human_approved` + `human_approved_by` + `human_approval_note` are set together | `SELECT count(*) FROM source_files WHERE human_approved=true AND (human_approved_by IS NULL OR human_approval_note IS NULL)` → **0**. |
| DoD-11.2 | Learned prompt version references its parent | `SELECT count(*) FROM prompts WHERE parent_prompt_id IS NOT NULL AND version IS NULL` → **0**. Every learned prompt has a version and a parent. |
| DoD-11.3 | `human_ground_truth.based_on_output_id` references a real `processed_output` | `SELECT count(*) FROM human_ground_truth gt WHERE gt.based_on_output_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM processed_outputs po WHERE po.id=gt.based_on_output_id)` → **0**. |

---

## 5. Test Isolation, Cleanup & Baseline Preservation

| # | Item | Pass/Fail Criteria | Verification |
|---|---|---|---|
| DoD-12.1 | Test suite uses `RefreshDatabase` (fresh migration per test) | `phpunit.xml` has `<env name="DB_CONNECTION" value="sqlite"/>` and `<env name="DB_DATABASE" value=":memory:"/>`. Every test in `tests/Feature/` uses `RefreshDatabase`. |
| DoD-12.2 | Test suite uses `QUEUE_CONNECTION=sync` | `phpunit.xml` has `<env name="QUEUE_CONNECTION" value="sync"/>`. No real queue jobs dispatched during tests. |
| DoD-12.3 | File uploads in tests use `Storage::fake('local')` | `FileUploadTest` and `PipelineE2eTest` call `Storage::fake('local')` in `setUp()`. No real disk writes. |
| DoD-12.4 | No test creates rows in the staging database | All tests run against SQLite `:memory:`. `SELECT count(*) FROM api_keys` in staging is unchanged after running the test suite. |
| DoD-12.5 | Baseline preservation after any manual/staging verification | After any staging test: (a) all created test rows are deleted in strict reverse-dependency order, (b) API keys created for the test are revoked, (c) baseline counts (projects=2, source_types=8, output_types=8, models=7, services=5, vector_collections=4) are verified unchanged via `SELECT count(*)`. |
| DoD-12.6 | Zero orphans after cleanup | After any cleanup: the 20 orphan checks from `orphan_after_cleanup.sql` all return 0. |
| DoD-12.7 | Full test suite is green | `php artisan test --compact` → **198 passed, 652 assertions** (or higher). No failures, no errors. |
| DoD-12.8 | Code style is clean | `vendor/bin/pint --dirty --format agent` → no fixes applied (0 files changed). |

---

## 6. Observability & Documentation

| # | Item | Pass/Fail Criteria | Verification |
|---|---|---|---|
| DoD-13.1 | Every table has a corresponding Eloquent model | 32 models exist in `app/Models/`. All 40 tables are covered (7 Laravel infra tables share models or have no model by design). `ls app/Models/*.php | wc -l` → 32. |
| DoD-13.2 | Every domain table has a migration file | 40 migration files in `database/migrations/`. Each domain table has a `create_{table}_table.php` or an `add_*` migration. |
| DoD-13.3 | Every routed table has a controller | 28 controllers in `app/Http/Controllers/Api/V1/`. Every `apiResource` route maps to a controller with `index`, `store`, `show`, `update`, `destroy` methods. |
| DoD-13.4 | Enum values are documented in Form Requests | `StoreSourceFileRequest`, `StoreMasterPromptRequest`, `StoreFeedbackLogRequest`, `StoreBenchmarkSessionRequest`, `StoreProcessedOutputRequest` — every `Rule::in([...])` enum is listed in the code with a comment or docblock. |
| DoD-13.5 | OpenAPI spec reflects all routes | `GET /openapi.json` → 63 paths. Every route in `routes/api.php` has a corresponding path in the spec. |
| DoD-13.6 | DoD, AC, and User Journey documents exist and are current | `plans/specs/dod.md` (this file), `plans/specs/acceptance-criteria.md`, `plans/specs/user-journeys.md`, `plans/specs/spec-completion-summary.md` all exist and reference verified staging data. |

---

## 7. Gap Flags (Known Gaps — NOT YET DONE)

These items are flagged as **GAP** — they are not yet met and represent future work:

| # | Gap | Impact | Proposed Fix |
|---|---|---|---|
| GAP-1 | `api_keys` has no REST route | Key management requires SSH + artisan | Add `GET/POST/DELETE /api/v1/api-keys` routes + `ApiKeyController` |
| GAP-2 | `users` has no REST route | No user management via API | Add `GET/POST /api/v1/users` routes + `UserController` |
| GAP-3 | 3 views have no REST route | Views only accessible via psql | Add `GET /api/v1/views/{view-name}` read-only routes (optional) |
| GAP-4 | `model_evaluations.baseline_model_id` has no strict FK to `models` | Dangling reference possible | Add FK constraint migration |
| GAP-5 | No in-app job worker | `config('ai-factory.processor') = 'sim'` is a placeholder | Implement `SimProcessor` + `ProcessAutomationJob` queue job (Phase 3 of delivery plan) |
| GAP-6 | No dataset `generate`/`export` endpoints | Dataset building is manual | Add `POST /datasets/{id}/generate` + `GET /datasets/{id}/export` (Phase 5) |
| GAP-7 | No training/benchmark `run` endpoints | Training/benchmark are recorded but not executed | Add `POST /training-jobs/{id}/run` + `POST /benchmark-sessions/{id}/run` (Phase 6) |
| GAP-8 | No lineage query endpoints | Lineage must be queried manually | Add `GET /files/{id}/lineage`, `GET /outputs/{id}/lineage` (Phase 7) |
| GAP-9 | No CI/CD pipeline | Tests run manually | Add CI config (GitHub Actions / GitLab CI) running `composer run test` + `vendor/bin/pint --test` |
| GAP-10 | No code coverage threshold | Coverage unknown | Add `--coverage-clover` with 80% threshold in CI |

---

*DoD version 1.0 — 2026-12-11. All items verified against staging `172.30.0.133` and local codebase. No mutations made.*

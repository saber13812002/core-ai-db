# Step 3 - Enforcement & E2E Audit Report (v3, API-first)

- Generated: 2026-12-09 20:46:49
- Target: core-ai-db staging (docker core-ai-db-staging-db-1)
- DB: core_ai_db_staging / core_ai
- API base: http://172.30.0.133:8160/api/v1
- Server: 172.30.0.133
- Charter: docs/agent-job-enforcement-charter.md

## Summary

- Failures: 0
- Warnings: 0
- Total records created (this run): 149
- API-verified assertions (REST 200/201): 292
- SQL-verified assertions (read-only): 27
- Total API requests: 292
- SQL bypasses (logged with reason): 1

## Enforcement Rules Added (Part A) + Script Fixes (Part B)

Charter: docs/agent-job-enforcement-charter.md (API-First Write Policy,
Lineage & Versioning Integrity, Exact Source Attribution, Metadata Audit /
Human Learning / Large Queues / Inbox Alerts, Pre-flight & Post-flight Assertions,
Agent + Job Contract templates).

Script fixes vs v2 (SQL-first):

1. **api_keys** - temp key now inserted with `key_hash = sha256(plain)` and a pre-generated uuid (the middleware compares `key_hash`, not a plain `key` column; v3 source's `key` column would have 401'd every call).
2. **ground-truth** - table is `human_ground_truth`; payload uses `approved_by` (uuid), `confidence_level` in [high,medium,low], required `output_type_id` (v3 source used `annotator_id`/`confidence`).
3. **benchmark_results** - FK is `benchmark_session_id` (not `session_id`); scores via `overall_score`/`quality_rate`/`is_candidate_better` (not `metric_name`/`score`).
4. **vector_collection_items** - FK is `vector_collection_id` (not `collection_id`).
5. **service-call-logs** - `http_method`/`http_status` (not `method`/`status_code`).
6. **feedbacks** - `feedback_type` in [like,dislike,correction,flag]; `user_id` is a string (not `rating`).
7. **datasets** - `purpose` (required) + `target_model_type` (not `base_model_code`).
8. **training-jobs** - `training_config` array; no `name`/`epochs` (moved into config).
9. **benchmark-sessions** - `benchmark_type` (required, ab|vs-ground-truth) (not `model_code`).
10. **services** - `service_type` (required) + `base_url` (not `service_code`/`endpoint`).
11. **vector-collections** - `vector_db` (chromadb/pgvector/qdrant) + `search_mode` (not `vector_model`/`dimension`).
12. **human correction** - field is `human_approval_note` (companion `human_approved`/`_by`/`_at`), NOT `human_correction_note`.
13. **orphan fix** - jobs deleted BEFORE their job_batches (FK `automation_jobs.batch_id -> job_batches` is NO ACTION; v1/v2 deleted the batch and left orphan jobs).
14. **integration events** - created/listed under `/webhooks/integration-events` (v2 called `GET /integration-events` -> false 404).

## FAILURES

(none)

## WARNINGS

(none)

## Per-User-Story Assertion Breakdown (API vs SQL)

### US1

| Assertion | Method | Count | Note |
| --- | --- | --- | --- |
| metadata_schemas | [API] | 1 | GET /metadata-schemas/3cff4bb2-66c5-4cf4-b4b2-3f57b0e81ab7 200, fields present [inspect staging audio schema (body is malformed fields-array)] |
| prompts | [API] | 1 | POST /prompts -> 201 [base family anchor prompt (unique family_id)] |
| source_files | [API] | 1 | POST /files -> 201 [new audio source file (no malformed schema pinned)] |
| source_files | [API] | 1 | GET /files/01a25bd1-f0cd-738c-858f-8652f74d8bd2 200, fields present |
| prompts | [API] | 1 | POST /prompts -> 201 [audit prompt v1 (unique family_id)] |
| job_batches | [API] | 1 | POST /job-batches -> 201 [metadata audit batch] |
| jobs | [API] | 1 | POST /jobs -> 201 [metadata audit job] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd1-f2c6-7140-b336-f32ef90b3cb0 -> 200 [complete audit job] |
| processed_outputs | [API] | 1 | POST /outputs -> 201 [metadata audit output] |
| source_files | [API] | 1 | PATCH /files/01a25bd1-f0cd-738c-858f-8652f74d8bd2 -> 200 [human approval + human_approval_note] |
| prompts | [API] | 1 | POST /prompts -> 201 [learned prompt v2 (same family, parent=v1)] |
| prompts | [API] | 1 | GET /prompts/01a25bd1-f4ec-70ec-842d-8d3283e85b69 200, fields present |

### US2

| Assertion | Method | Count | Note |
| --- | --- | --- | --- |
| job_batches | [API] | 1 | POST /job-batches -> 201 [large queue batch] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 1] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd1-f755-73fe-bb36-4a06fbcced30 -> 200 [complete queue job 1] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 2] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd1-f895-72e9-b575-3bfe1ab9198c -> 200 [complete queue job 2] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 3] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd1-f9c2-703a-a9fa-d8f113eaa0a9 -> 200 [complete queue job 3] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 4] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd1-fadf-71fd-a652-3abd102e52cb -> 200 [complete queue job 4] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 5] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd1-fc07-70d8-af2a-e62ea53903a4 -> 200 [complete queue job 5] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 6] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd1-fd47-7020-b63c-1d9a1274644e -> 200 [complete queue job 6] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 7] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd1-fe76-704b-95f9-31026df7ff7c -> 200 [complete queue job 7] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 8] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd1-ff6a-73df-89c6-ab060d0c4a42 -> 200 [complete queue job 8] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 9] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-008c-7005-9cc3-ba58d20ac28b -> 200 [complete queue job 9] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 10] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-01d8-7206-8c43-9377141b2fb2 -> 200 [complete queue job 10] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 11] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-02ec-72b0-91a4-bce5b0347b01 -> 200 [complete queue job 11] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 12] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-0402-7133-95bb-07b6b68d64d0 -> 200 [complete queue job 12] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 13] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-051c-71b9-9b22-36a4ae96835e -> 200 [complete queue job 13] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 14] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-0612-70c9-9c32-2dcfef29cd39 -> 200 [complete queue job 14] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 15] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-0751-7075-b6cb-12c6f491f849 -> 200 [complete queue job 15] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 16] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-089b-7030-a216-cef6b1061eb3 -> 200 [complete queue job 16] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 17] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-0991-7081-939d-68e72b008668 -> 200 [complete queue job 17] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 18] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-0a7b-7031-b671-5b12df75f466 -> 200 [complete queue job 18] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 19] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-0b87-71de-911d-41dacda5616a -> 200 [complete queue job 19] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 20] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-0ca4-70b7-aa5c-5852bfa8421c -> 200 [complete queue job 20] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 21] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-0d9e-700d-a0c5-86f9a1d6618d -> 200 [complete queue job 21] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 22] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-0e8d-73c6-8915-2f58a346117c -> 200 [complete queue job 22] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 23] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-107d-70df-8243-4149ca8900f5 -> 200 [complete queue job 23] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 24] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-11a7-7345-aa07-bf30808a1c68 -> 200 [complete queue job 24] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 25] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-1298-7273-94c3-09d334c3a09b -> 200 [complete queue job 25] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 26] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-13b0-72a1-9242-54c86d20a32e -> 200 [complete queue job 26] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 27] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-14c4-73c9-93c0-8d17b8745439 -> 200 [complete queue job 27] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 28] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-15bd-7086-8a8d-70cc55f5a864 -> 200 [complete queue job 28] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 29] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-16c1-71b7-a932-001319499732 -> 200 [complete queue job 29] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 30] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-17a7-7364-8f16-2b2aeb02bfb3 -> 200 [complete queue job 30] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 31] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-189d-7154-a250-2d2a763120b0 -> 200 [complete queue job 31] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 32] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-19a5-70f0-938f-36dbd9ff7518 -> 200 [complete queue job 32] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 33] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-1ac3-72d6-a00f-29caa986edee -> 200 [complete queue job 33] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 34] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-1be9-70a6-be89-db1715c5805c -> 200 [complete queue job 34] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 35] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-1d0f-7205-8e8d-b4acf1592385 -> 200 [complete queue job 35] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 36] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-1e45-73f3-b869-7fd4ae50adb8 -> 200 [complete queue job 36] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 37] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-1f34-73e6-a9ad-a94b4e1874bb -> 200 [complete queue job 37] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 38] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-2056-71e3-bdb0-6243a9c58eea -> 200 [complete queue job 38] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 39] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-227f-7227-8850-b4d8a8dc41c0 -> 200 [complete queue job 39] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 40] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-2390-7117-a549-7b0be4e8f74e -> 200 [complete queue job 40] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 41] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-24b5-70ad-9e4c-6fa62bf65654 -> 200 [complete queue job 41] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 42] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-25b1-7147-bbb6-ee687f7aa54e -> 200 [complete queue job 42] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 43] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-26b3-70dc-9a48-4049f6dfd9cc -> 200 [complete queue job 43] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 44] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-2807-70b9-9fb8-f432b82d59b9 -> 200 [complete queue job 44] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 45] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-2916-73d1-a4a8-af23595c2dc2 -> 200 [complete queue job 45] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 46] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-2a09-730d-9e48-0104a2b8438d -> 200 [complete queue job 46] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 47] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-2af9-7312-9424-1b2d12d8e608 -> 200 [complete queue job 47] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 48] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-2c03-7321-a6ae-c2691e4914ce -> 200 [complete queue job 48] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 49] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-2efe-71b3-a79f-248fcec1c19d -> 200 [complete queue job 49] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 50] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-3018-7013-9a82-4d360568717e -> 200 [complete queue job 50] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 51] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-313e-7094-ba50-42950972775b -> 200 [complete queue job 51] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 52] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-325f-73f9-a0d6-15348a4060a2 -> 200 [complete queue job 52] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 53] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-338b-738d-81a0-ca19343db8aa -> 200 [complete queue job 53] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 54] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-349c-715d-a16f-96cccbeb5aba -> 200 [complete queue job 54] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 55] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-35d1-7159-8433-d1b52986b409 -> 200 [complete queue job 55] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 56] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-3700-7229-a7f2-730f0eff7514 -> 200 [complete queue job 56] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 57] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-37e4-724d-94bb-cdf49237972a -> 200 [complete queue job 57] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 58] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-38d7-70e5-bd1e-d7b675916db8 -> 200 [complete queue job 58] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 59] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-39f0-72f0-abd1-9736fec884d8 -> 200 [complete queue job 59] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 60] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-3b06-72ff-b6bf-fda6d71561b1 -> 200 [complete queue job 60] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 61] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-3c52-7192-858a-6c1aa0f6407e -> 200 [complete queue job 61] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 62] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-3d9f-73bd-bcb8-3df7f1545c49 -> 200 [complete queue job 62] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 63] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-3eaf-730f-aa28-98d82ed41c88 -> 200 [complete queue job 63] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 64] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-3fb7-70cc-b165-2ed91c0eef1e -> 200 [complete queue job 64] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 65] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-40c1-71ab-9f97-805e9c70d75a -> 200 [complete queue job 65] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 66] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-4234-7202-8f0d-765fe56f29ab -> 200 [complete queue job 66] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 67] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-436b-7051-a9ea-fb87d48eb444 -> 200 [complete queue job 67] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 68] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-4594-72c7-9a47-125b5dbabf95 -> 200 [complete queue job 68] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 69] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-46d9-7041-b24b-46e04bdc51eb -> 200 [complete queue job 69] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 70] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-47ff-700c-ac2a-46c7a88f5198 -> 200 [complete queue job 70] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 71] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-4928-7153-9067-69d9e01d80df -> 200 [complete queue job 71] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 72] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-4a53-73a9-beeb-c82781e819df -> 200 [complete queue job 72] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 73] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-4b69-7198-bc08-f5c12759d5b8 -> 200 [complete queue job 73] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 74] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-4c66-7336-8e4c-620ddeef14a9 -> 200 [complete queue job 74] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 75] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-4d8c-70b5-a5e6-8b372390b6e5 -> 200 [complete queue job 75] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 76] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-4eb8-704d-b835-22ce3529963b -> 200 [complete queue job 76] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 77] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-50b3-73a5-b7ef-ffc98ac6f153 -> 200 [complete queue job 77] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 78] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-51e3-7177-8568-e689a373c437 -> 200 [complete queue job 78] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 79] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-5323-73be-9b04-34de1b27f73d -> 200 [complete queue job 79] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 80] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-543f-72c9-8955-ef1eb33a6e36 -> 200 [complete queue job 80] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 81] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-556c-73a9-89a9-5e04867000e6 -> 200 [complete queue job 81] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 82] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-57a7-72f5-980d-7f4080539610 -> 200 [complete queue job 82] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 83] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-58da-7001-9f9d-81611caed2fb -> 200 [complete queue job 83] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 84] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-59e4-72d6-9fdd-61af34c9e7af -> 200 [complete queue job 84] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 85] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-5c0e-7210-bef6-f72cbcf4d4e2 -> 200 [complete queue job 85] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 86] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-5d3c-7066-a78a-608dc8c9f44a -> 200 [complete queue job 86] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 87] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-5e66-73bc-9ffc-4ed94572fb23 -> 200 [complete queue job 87] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 88] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-5f78-722a-a3a6-e76d5088b0f4 -> 200 [complete queue job 88] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 89] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-607f-724d-9862-51ce3be5223a -> 200 [complete queue job 89] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 90] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-61a0-7197-b5b6-8bfbabb33bf0 -> 200 [complete queue job 90] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 91] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-63ad-7052-9eea-a22e7dac0503 -> 200 [complete queue job 91] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 92] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-64c1-72a7-b9a7-9171e6eb292c -> 200 [complete queue job 92] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 93] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-65ff-7220-a993-e6e42c0c18ca -> 200 [complete queue job 93] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 94] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-6730-727c-8e43-baca0274ffdb -> 200 [complete queue job 94] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 95] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-6953-71a1-ad3a-879277e043b9 -> 200 [complete queue job 95] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 96] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-6a86-70c3-90f3-b92186e72ac7 -> 200 [complete queue job 96] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 97] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-6bd1-71ed-adbd-9598462e6cac -> 200 [complete queue job 97] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 98] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-6caa-73d4-aada-8e24b2e7c094 -> 200 [complete queue job 98] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 99] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-6dc7-71df-a621-b6bb0075ea30 -> 200 [complete queue job 99] |
| jobs | [API] | 1 | POST /jobs -> 201 [queue job 100] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-6ec5-73d4-9821-729dc932a777 -> 200 [complete queue job 100] |
| jobs | [API] | 1 | POST /jobs -> 201 [post-batch consolidation job] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-6fab-73ba-a5c3-55ae5041371a -> 200 [complete consolidation job] |
| job_batches | [API] | 1 | close-out actual_total_tokens == SUM(jobs.token_count)=19950 |
| job_batches | [API] | 1 | close-out actual_duration_seconds == SUM(jobs.actual_duration_sec)=610 |
| job_batches | [API] | 1 | close-out status=completed (all 101 jobs completed) |
| integration_events | [API] | 1 | POST /webhooks/integration-events -> 201 [inbox_alert event] |
| integration_events | [API] | 1 | GET /webhooks/integration-events?reference_id=01a25bd1-f6cb-7133-8001-90664dd44f08 returns inbox_alert id=25 |

### US3

| Assertion | Method | Count | Note |
| --- | --- | --- | --- |
| source_files | [API] | 1 | POST /files -> 201 [book pdf] |
| source_files | [API] | 1 | POST /files -> 201 [scanned book pdf] |
| job_batches | [API] | 1 | POST /job-batches -> 201 [corpus batch] |
| jobs | [API] | 1 | POST /jobs -> 201 [extract-full-text job (book)] |
| jobs | [API] | 1 | POST /jobs -> 201 [extract-transcript job (scanned)] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-73b4-71d4-af5e-7c1eca2d03e1 -> 200 [complete corpus job] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-744c-72df-af3c-e7289ddf7962 -> 200 [complete corpus job] |
| processed_outputs | [API] | 1 | POST /outputs -> 201 [book output v1] |
| processed_outputs | [API] | 1 | POST /outputs -> 201 [scanned output] |
| processed_outputs | [API] | 1 | POST /outputs -> 201 [book output v2] |
| processed_outputs | [API] | 1 | PATCH /outputs/01a25bd2-7625-7390-9eb3-bfd78fd9aba2 -> 200 [mark v1 superseded by v2] |
| processed_outputs | [API] | 1 | GET /outputs/01a25bd2-7625-7390-9eb3-bfd78fd9aba2 200, fields present |
| processed_outputs | [API] | 1 | GET /outputs/01a25bd2-7774-72a2-886a-fc3fb9c1cbc0 200, fields present |
| prompts | [API] | 1 | POST /prompts -> 201 [cleaning prompt (prompt_type=cleaning, unique family_id)] |
| cleaned_outputs | [API] | 1 | POST /cleaned-outputs -> 201 [cleaned output for book v2] |

### US4

| Assertion | Method | Count | Note |
| --- | --- | --- | --- |
| vector_collections | [API] | 1 | POST /vector-collections -> 201 [audio collection] |
| vector_collections | [API] | 1 | POST /vector-collections -> 201 [book collection] |
| vector_collection_items | [API] | 1 | POST /vector-collections/01a25bd2-7be5-71f5-8b81-53a4ee5e378b/items -> 201 [audio item 1] |
| vector_collection_items | [API] | 1 | POST /vector-collections/01a25bd2-7be5-71f5-8b81-53a4ee5e378b/items -> 201 [audio item 2] |
| vector_collection_items | [API] | 1 | POST /vector-collections/01a25bd2-7c66-731a-80d6-d15420714681/items -> 201 [book item 1] |
| vector_collections | [API] | 1 | PATCH /vector-collections/01a25bd2-7be5-71f5-8b81-53a4ee5e378b -> 200 [audio collection ready] |
| vector_collections | [API] | 1 | PATCH /vector-collections/01a25bd2-7c66-731a-80d6-d15420714681 -> 200 [book collection ready] |
| vector_collections | [API] | 1 | GET /vector-collections/01a25bd2-7be5-71f5-8b81-53a4ee5e378b 200, fields present |
| vector_collections | [API] | 1 | GET /vector-collections/01a25bd2-7c66-731a-80d6-d15420714681 200, fields present |
| vector_collection_items | [SQL] | 1 | chunk_ref JSON attribution present on 3/3 items |

### US5

| Assertion | Method | Count | Note |
| --- | --- | --- | --- |
| service_call_logs | [API] | 1 | POST /service-call-logs -> 201 [LLMHub service call 1] |
| service_call_logs | [API] | 1 | POST /service-call-logs -> 201 [LLM Gateway service call 2] |
| feedback_logs | [API] | 1 | POST /feedbacks -> 201 [like feedback] |
| feedback_logs | [API] | 1 | POST /feedbacks -> 201 [dislike feedback] |
| feedback_logs | [API] | 1 | POST /feedbacks -> 201 [correction feedback] |
| job_batches | [API] | 1 | POST /job-batches -> 201 [NLO podcast batch] |
| jobs | [API] | 1 | POST /jobs -> 201 [NLO podcast job (summarize-fa)] |
| jobs | [API] | 1 | PATCH /jobs/01a25bd2-845a-7136-bc4e-5fc24468a646 -> 200 [complete NLO job] |
| processed_outputs | [API] | 1 | POST /outputs -> 201 [NLO podcast output] |
| integration_events | [API] | 1 | POST /webhooks/integration-events -> 201 [NLO media_ready event] |

### US6

| Assertion | Method | Count | Note |
| --- | --- | --- | --- |
| human_ground_truth | [API] | 1 | POST /ground-truth -> 201 [human ground truth] |
| datasets | [API] | 1 | POST /datasets -> 201 [dataset] |
| dataset_items | [API] | 1 | POST /dataset-items -> 201 [dataset item 1 (train)] |
| dataset_items | [API] | 1 | POST /dataset-items -> 201 [dataset item 2 (train)] |
| dataset_items | [API] | 1 | POST /dataset-items -> 201 [dataset item 3 (train)] |
| dataset_items | [API] | 1 | POST /dataset-items -> 201 [dataset item 4 (train)] |
| dataset_items | [API] | 1 | POST /dataset-items -> 201 [dataset item 5 (train)] |
| dataset_items | [API] | 1 | POST /dataset-items -> 201 [dataset item 6 (test)] |
| dataset_items | [API] | 1 | POST /dataset-items -> 201 [dataset item 7 (test)] |
| dataset_items | [API] | 1 | POST /dataset-items -> 201 [dataset item 8 (validation)] |
| training_jobs | [API] | 1 | POST /training-jobs -> 201 [training job] |
| trained_models | [API] | 1 | POST /trained-models -> 201 [trained model (unique name/version)] |
| benchmark_sessions | [API] | 1 | POST /benchmark-sessions -> 201 [benchmark session] |
| benchmark_results | [API] | 1 | POST /benchmark-results -> 201 [benchmark result (candidate vs baseline)] |
| model_evaluations | [API] | 1 | POST /model-evaluations -> 201 [model evaluation] |
| v_benchmark_comparison | [SQL] | 1 | COUNT v_benchmark_comparison = 4 |

### US7

| Assertion | Method | Count | Note |
| --- | --- | --- | --- |
| source_files | [API] | 1 | GET /files/01a25bd1-f0cd-738c-858f-8652f74d8bd2 200, fields present [US7 REST verify] |
| source_files | [API] | 1 | GET /files/01a25bd2-720e-725b-84b6-62a36c188d7f 200, fields present [US7 REST verify] |
| source_files | [API] | 1 | GET /files/01a25bd2-729b-72de-aa25-136e4bc3c1dd 200, fields present [US7 REST verify] |
| prompts | [API] | 1 | GET /prompts/01a25bd1-f1c2-720b-bd24-e51089753011 200, fields present [US7 REST verify] |
| prompts | [API] | 1 | GET /prompts/01a25bd1-f4ec-70ec-842d-8d3283e85b69 200, fields present [US7 REST verify] |
| job_batches | [API] | 1 | GET /job-batches/01a25bd1-f240-7033-aea6-f2dcd04fda2f 200, fields present [US7 REST verify] |
| jobs | [API] | 1 | GET /jobs/01a25bd1-f2c6-7140-b336-f32ef90b3cb0 200, fields present [US7 REST verify] |
| processed_outputs | [API] | 1 | GET /outputs/01a25bd1-f3e6-702c-8e2a-b00c97e29bbe 200, fields present [US7 REST verify] |
| job_batches | [API] | 1 | GET /job-batches/01a25bd1-f6cb-7133-8001-90664dd44f08 200, fields present [US7 REST verify] |
| job_batches | [API] | 1 | GET /job-batches/01a25bd2-7321-72e4-af83-9716db60a476 200, fields present [US7 REST verify] |
| processed_outputs | [API] | 1 | GET /outputs/01a25bd2-7625-7390-9eb3-bfd78fd9aba2 200, fields present [US7 REST verify] |
| processed_outputs | [API] | 1 | GET /outputs/01a25bd2-7774-72a2-886a-fc3fb9c1cbc0 200, fields present [US7 REST verify] |
| cleaned_outputs | [API] | 1 | GET /cleaned-outputs/01a25bd2-7b48-717a-9d54-458135d7d0be 200, fields present [US7 REST verify] |
| vector_collections | [API] | 1 | GET /vector-collections/01a25bd2-7be5-71f5-8b81-53a4ee5e378b 200, fields present [US7 REST verify] |
| vector_collections | [API] | 1 | GET /vector-collections/01a25bd2-7c66-731a-80d6-d15420714681 200, fields present [US7 REST verify] |
| job_batches | [API] | 1 | GET /job-batches/01a25bd2-83c8-7125-8481-4b6c50b3e6fe 200, fields present [US7 REST verify] |
| jobs | [API] | 1 | GET /jobs/01a25bd2-845a-7136-bc4e-5fc24468a646 200, fields present [US7 REST verify] |
| processed_outputs | [API] | 1 | GET /outputs/01a25bd2-8587-724a-bef6-56a0e1508b0a 200, fields present [US7 REST verify] |
| human_ground_truth | [API] | 1 | GET /ground-truth/01a25bd2-869b-7234-9689-02f57c6a439a 200, fields present [US7 REST verify] |
| datasets | [API] | 1 | GET /datasets/01a25bd2-872b-7363-96c7-9cd60e5531dd 200, fields present [US7 REST verify] |
| training_jobs | [API] | 1 | GET /training-jobs/01a25bd2-8c8a-70e7-9fb1-31b75278e535 200, fields present [US7 REST verify] |
| trained_models | [API] | 1 | GET /trained-models/01a25bd2-8d3a-7197-aae0-8eb5036a8b2b 200, fields present [US7 REST verify] |
| benchmark_sessions | [API] | 1 | GET /benchmark-sessions/01a25bd2-8de4-70a7-8a38-c8018409a580 200, fields present [US7 REST verify] |
| source_files | [SQL] | 1 | COUNT source_files = 27 |
| prompts | [SQL] | 1 | COUNT prompts = 61 |
| job_batches | [SQL] | 1 | COUNT job_batches = 13 |
| automation_jobs | [SQL] | 1 | COUNT automation_jobs = 477 |
| processed_outputs | [SQL] | 1 | COUNT processed_outputs = 44 |
| cleaned_outputs | [SQL] | 1 | COUNT cleaned_outputs = 9 |
| vector_collections | [SQL] | 1 | COUNT vector_collections = 6 |
| vector_collection_items | [SQL] | 1 | COUNT vector_collection_items = 12 |
| datasets | [SQL] | 1 | COUNT datasets = 3 |
| dataset_items | [SQL] | 1 | COUNT dataset_items = 24 |
| training_jobs | [SQL] | 1 | COUNT training_jobs = 3 |
| trained_models | [SQL] | 1 | COUNT trained_models = 3 |
| benchmark_sessions | [SQL] | 1 | COUNT benchmark_sessions = 3 |
| benchmark_results | [SQL] | 1 | COUNT benchmark_results = 4 |
| model_evaluations | [SQL] | 1 | COUNT model_evaluations = 3 |
| human_ground_truth | [SQL] | 1 | COUNT human_ground_truth = 3 |
| automation_jobs | [SQL] | 1 | orphan check scoped to this run = 0 |
| processed_outputs | [SQL] | 1 | orphan check scoped to this run = 0 |
| dataset_items | [SQL] | 1 | orphan check scoped to this run = 0 |
| benchmark_results | [SQL] | 1 | orphan check scoped to this run = 0 |
| model_evaluations | [SQL] | 1 | orphan check scoped to this run = 0 |
| vector_collection_items | [SQL] | 1 | orphan check scoped to this run = 0 |
| v_benchmark_comparison | [SQL] | 1 | COUNT v_benchmark_comparison = 4 |
| v_execution_matrix | [SQL] | 1 | COUNT v_execution_matrix = 73 |
| v_latest_outputs | [SQL] | 1 | COUNT v_latest_outputs = 18 |

### CLEANUP

| Assertion | Method | Count | Note |
| --- | --- | --- | --- |
| (no assertions recorded) | - | - | - |

## Table-by-Table Created IDs

- **benchmark_results** (1): 01a25bd2-8f5d-7151-a3b7-f457ba03c49c
- **benchmark_sessions** (1): 01a25bd2-8de4-70a7-8a38-c8018409a580
- **cleaned_outputs** (1): 01a25bd2-7b48-717a-9d54-458135d7d0be
- **dataset_items** (8): 01a25bd2-87b9-7345-9001-a50e7ddb3f1d, 01a25bd2-8854-7365-b63e-cb8a31898e60, 01a25bd2-88e9-73ec-bf2c-0df7aff38470, 01a25bd2-898e-7319-8617-28be2c7e1e73, 01a25bd2-8a13-72aa-a0c1-adeca015e02b, 01a25bd2-8aa0-7185-baab-f393f92797cd, 01a25bd2-8b40-71ee-84b0-6293b2768323, 01a25bd2-8bd3-70d1-9888-46e92d6a7928
- **datasets** (1): 01a25bd2-872b-7363-96c7-9cd60e5531dd
- **feedback_logs** (3): 37, 38, 39
- **human_ground_truth** (1): 01a25bd2-869b-7234-9689-02f57c6a439a
- **integration_events** (2): 25, 26
- **job_batches** (4): 01a25bd1-f240-7033-aea6-f2dcd04fda2f, 01a25bd1-f6cb-7133-8001-90664dd44f08, 01a25bd2-7321-72e4-af83-9716db60a476, 01a25bd2-83c8-7125-8481-4b6c50b3e6fe
- **jobs** (105): 01a25bd1-f2c6-7140-b336-f32ef90b3cb0, 01a25bd1-f755-73fe-bb36-4a06fbcced30, 01a25bd1-f895-72e9-b575-3bfe1ab9198c, 01a25bd1-f9c2-703a-a9fa-d8f113eaa0a9, 01a25bd1-fadf-71fd-a652-3abd102e52cb, 01a25bd1-fc07-70d8-af2a-e62ea53903a4, 01a25bd1-fd47-7020-b63c-1d9a1274644e, 01a25bd1-fe76-704b-95f9-31026df7ff7c, 01a25bd1-ff6a-73df-89c6-ab060d0c4a42, 01a25bd2-008c-7005-9cc3-ba58d20ac28b, 01a25bd2-01d8-7206-8c43-9377141b2fb2, 01a25bd2-02ec-72b0-91a4-bce5b0347b01, 01a25bd2-0402-7133-95bb-07b6b68d64d0, 01a25bd2-051c-71b9-9b22-36a4ae96835e, 01a25bd2-0612-70c9-9c32-2dcfef29cd39, 01a25bd2-0751-7075-b6cb-12c6f491f849, 01a25bd2-089b-7030-a216-cef6b1061eb3, 01a25bd2-0991-7081-939d-68e72b008668, 01a25bd2-0a7b-7031-b671-5b12df75f466, 01a25bd2-0b87-71de-911d-41dacda5616a ... (+85 more)
- **model_evaluations** (1): 01a25bd2-8ff6-714c-9e94-bcd66fb0e0bf
- **processed_outputs** (5): 01a25bd1-f3e6-702c-8e2a-b00c97e29bbe, 01a25bd2-7625-7390-9eb3-bfd78fd9aba2, 01a25bd2-76cf-72db-b105-b5f4c19b8961, 01a25bd2-7774-72a2-886a-fc3fb9c1cbc0, 01a25bd2-8587-724a-bef6-56a0e1508b0a
- **prompts** (4): 01a25bd1-f01a-72d0-ad7e-390eb70ee466, 01a25bd1-f1c2-720b-bd24-e51089753011, 01a25bd1-f4ec-70ec-842d-8d3283e85b69, 01a25bd2-7aac-712a-9bb1-750ce6e5ab6a
- **service_call_logs** (2): 23, 24
- **source_files** (3): 01a25bd1-f0cd-738c-858f-8652f74d8bd2, 01a25bd2-720e-725b-84b6-62a36c188d7f, 01a25bd2-729b-72de-aa25-136e4bc3c1dd
- **trained_models** (1): 01a25bd2-8d3a-7197-aae0-8eb5036a8b2b
- **training_jobs** (1): 01a25bd2-8c8a-70e7-9fb1-31b75278e535
- **vector_collection_items** (3): 01a25bd2-7cd2-7060-ba10-ce6eac09fa27, 01a25bd2-7d54-72e2-8966-0403a5d88a14, 01a25bd2-7dd7-73be-8fd4-a931e337f820
- **vector_collections** (2): 01a25bd2-7be5-71f5-8b81-53a4ee5e378b, 01a25bd2-7c66-731a-80d6-d15420714681

## API-verified vs SQL-verified (full list)

| Story | Table | Count | Method | Note |
| --- | --- | --- | --- | --- |
| US1 | metadata_schemas | 1 | API | GET /metadata-schemas/3cff4bb2-66c5-4cf4-b4b2-3f57b0e81ab7 200, fields present [inspect staging audio schema (body is malformed fields-array)] |
| US1 | prompts | 1 | API | POST /prompts -> 201 [base family anchor prompt (unique family_id)] |
| US1 | source_files | 1 | API | POST /files -> 201 [new audio source file (no malformed schema pinned)] |
| US1 | source_files | 1 | API | GET /files/01a25bd1-f0cd-738c-858f-8652f74d8bd2 200, fields present |
| US1 | prompts | 1 | API | POST /prompts -> 201 [audit prompt v1 (unique family_id)] |
| US1 | job_batches | 1 | API | POST /job-batches -> 201 [metadata audit batch] |
| US1 | jobs | 1 | API | POST /jobs -> 201 [metadata audit job] |
| US1 | jobs | 1 | API | PATCH /jobs/01a25bd1-f2c6-7140-b336-f32ef90b3cb0 -> 200 [complete audit job] |
| US1 | processed_outputs | 1 | API | POST /outputs -> 201 [metadata audit output] |
| US1 | source_files | 1 | API | PATCH /files/01a25bd1-f0cd-738c-858f-8652f74d8bd2 -> 200 [human approval + human_approval_note] |
| US1 | prompts | 1 | API | POST /prompts -> 201 [learned prompt v2 (same family, parent=v1)] |
| US1 | prompts | 1 | API | GET /prompts/01a25bd1-f4ec-70ec-842d-8d3283e85b69 200, fields present |
| US2 | job_batches | 1 | API | POST /job-batches -> 201 [large queue batch] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 1] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd1-f755-73fe-bb36-4a06fbcced30 -> 200 [complete queue job 1] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 2] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd1-f895-72e9-b575-3bfe1ab9198c -> 200 [complete queue job 2] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 3] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd1-f9c2-703a-a9fa-d8f113eaa0a9 -> 200 [complete queue job 3] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 4] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd1-fadf-71fd-a652-3abd102e52cb -> 200 [complete queue job 4] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 5] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd1-fc07-70d8-af2a-e62ea53903a4 -> 200 [complete queue job 5] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 6] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd1-fd47-7020-b63c-1d9a1274644e -> 200 [complete queue job 6] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 7] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd1-fe76-704b-95f9-31026df7ff7c -> 200 [complete queue job 7] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 8] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd1-ff6a-73df-89c6-ab060d0c4a42 -> 200 [complete queue job 8] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 9] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-008c-7005-9cc3-ba58d20ac28b -> 200 [complete queue job 9] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 10] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-01d8-7206-8c43-9377141b2fb2 -> 200 [complete queue job 10] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 11] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-02ec-72b0-91a4-bce5b0347b01 -> 200 [complete queue job 11] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 12] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-0402-7133-95bb-07b6b68d64d0 -> 200 [complete queue job 12] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 13] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-051c-71b9-9b22-36a4ae96835e -> 200 [complete queue job 13] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 14] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-0612-70c9-9c32-2dcfef29cd39 -> 200 [complete queue job 14] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 15] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-0751-7075-b6cb-12c6f491f849 -> 200 [complete queue job 15] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 16] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-089b-7030-a216-cef6b1061eb3 -> 200 [complete queue job 16] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 17] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-0991-7081-939d-68e72b008668 -> 200 [complete queue job 17] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 18] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-0a7b-7031-b671-5b12df75f466 -> 200 [complete queue job 18] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 19] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-0b87-71de-911d-41dacda5616a -> 200 [complete queue job 19] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 20] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-0ca4-70b7-aa5c-5852bfa8421c -> 200 [complete queue job 20] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 21] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-0d9e-700d-a0c5-86f9a1d6618d -> 200 [complete queue job 21] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 22] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-0e8d-73c6-8915-2f58a346117c -> 200 [complete queue job 22] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 23] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-107d-70df-8243-4149ca8900f5 -> 200 [complete queue job 23] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 24] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-11a7-7345-aa07-bf30808a1c68 -> 200 [complete queue job 24] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 25] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-1298-7273-94c3-09d334c3a09b -> 200 [complete queue job 25] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 26] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-13b0-72a1-9242-54c86d20a32e -> 200 [complete queue job 26] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 27] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-14c4-73c9-93c0-8d17b8745439 -> 200 [complete queue job 27] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 28] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-15bd-7086-8a8d-70cc55f5a864 -> 200 [complete queue job 28] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 29] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-16c1-71b7-a932-001319499732 -> 200 [complete queue job 29] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 30] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-17a7-7364-8f16-2b2aeb02bfb3 -> 200 [complete queue job 30] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 31] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-189d-7154-a250-2d2a763120b0 -> 200 [complete queue job 31] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 32] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-19a5-70f0-938f-36dbd9ff7518 -> 200 [complete queue job 32] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 33] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-1ac3-72d6-a00f-29caa986edee -> 200 [complete queue job 33] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 34] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-1be9-70a6-be89-db1715c5805c -> 200 [complete queue job 34] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 35] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-1d0f-7205-8e8d-b4acf1592385 -> 200 [complete queue job 35] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 36] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-1e45-73f3-b869-7fd4ae50adb8 -> 200 [complete queue job 36] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 37] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-1f34-73e6-a9ad-a94b4e1874bb -> 200 [complete queue job 37] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 38] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-2056-71e3-bdb0-6243a9c58eea -> 200 [complete queue job 38] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 39] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-227f-7227-8850-b4d8a8dc41c0 -> 200 [complete queue job 39] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 40] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-2390-7117-a549-7b0be4e8f74e -> 200 [complete queue job 40] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 41] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-24b5-70ad-9e4c-6fa62bf65654 -> 200 [complete queue job 41] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 42] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-25b1-7147-bbb6-ee687f7aa54e -> 200 [complete queue job 42] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 43] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-26b3-70dc-9a48-4049f6dfd9cc -> 200 [complete queue job 43] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 44] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-2807-70b9-9fb8-f432b82d59b9 -> 200 [complete queue job 44] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 45] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-2916-73d1-a4a8-af23595c2dc2 -> 200 [complete queue job 45] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 46] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-2a09-730d-9e48-0104a2b8438d -> 200 [complete queue job 46] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 47] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-2af9-7312-9424-1b2d12d8e608 -> 200 [complete queue job 47] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 48] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-2c03-7321-a6ae-c2691e4914ce -> 200 [complete queue job 48] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 49] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-2efe-71b3-a79f-248fcec1c19d -> 200 [complete queue job 49] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 50] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-3018-7013-9a82-4d360568717e -> 200 [complete queue job 50] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 51] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-313e-7094-ba50-42950972775b -> 200 [complete queue job 51] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 52] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-325f-73f9-a0d6-15348a4060a2 -> 200 [complete queue job 52] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 53] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-338b-738d-81a0-ca19343db8aa -> 200 [complete queue job 53] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 54] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-349c-715d-a16f-96cccbeb5aba -> 200 [complete queue job 54] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 55] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-35d1-7159-8433-d1b52986b409 -> 200 [complete queue job 55] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 56] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-3700-7229-a7f2-730f0eff7514 -> 200 [complete queue job 56] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 57] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-37e4-724d-94bb-cdf49237972a -> 200 [complete queue job 57] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 58] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-38d7-70e5-bd1e-d7b675916db8 -> 200 [complete queue job 58] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 59] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-39f0-72f0-abd1-9736fec884d8 -> 200 [complete queue job 59] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 60] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-3b06-72ff-b6bf-fda6d71561b1 -> 200 [complete queue job 60] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 61] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-3c52-7192-858a-6c1aa0f6407e -> 200 [complete queue job 61] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 62] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-3d9f-73bd-bcb8-3df7f1545c49 -> 200 [complete queue job 62] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 63] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-3eaf-730f-aa28-98d82ed41c88 -> 200 [complete queue job 63] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 64] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-3fb7-70cc-b165-2ed91c0eef1e -> 200 [complete queue job 64] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 65] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-40c1-71ab-9f97-805e9c70d75a -> 200 [complete queue job 65] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 66] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-4234-7202-8f0d-765fe56f29ab -> 200 [complete queue job 66] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 67] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-436b-7051-a9ea-fb87d48eb444 -> 200 [complete queue job 67] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 68] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-4594-72c7-9a47-125b5dbabf95 -> 200 [complete queue job 68] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 69] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-46d9-7041-b24b-46e04bdc51eb -> 200 [complete queue job 69] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 70] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-47ff-700c-ac2a-46c7a88f5198 -> 200 [complete queue job 70] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 71] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-4928-7153-9067-69d9e01d80df -> 200 [complete queue job 71] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 72] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-4a53-73a9-beeb-c82781e819df -> 200 [complete queue job 72] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 73] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-4b69-7198-bc08-f5c12759d5b8 -> 200 [complete queue job 73] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 74] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-4c66-7336-8e4c-620ddeef14a9 -> 200 [complete queue job 74] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 75] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-4d8c-70b5-a5e6-8b372390b6e5 -> 200 [complete queue job 75] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 76] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-4eb8-704d-b835-22ce3529963b -> 200 [complete queue job 76] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 77] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-50b3-73a5-b7ef-ffc98ac6f153 -> 200 [complete queue job 77] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 78] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-51e3-7177-8568-e689a373c437 -> 200 [complete queue job 78] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 79] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-5323-73be-9b04-34de1b27f73d -> 200 [complete queue job 79] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 80] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-543f-72c9-8955-ef1eb33a6e36 -> 200 [complete queue job 80] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 81] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-556c-73a9-89a9-5e04867000e6 -> 200 [complete queue job 81] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 82] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-57a7-72f5-980d-7f4080539610 -> 200 [complete queue job 82] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 83] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-58da-7001-9f9d-81611caed2fb -> 200 [complete queue job 83] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 84] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-59e4-72d6-9fdd-61af34c9e7af -> 200 [complete queue job 84] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 85] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-5c0e-7210-bef6-f72cbcf4d4e2 -> 200 [complete queue job 85] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 86] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-5d3c-7066-a78a-608dc8c9f44a -> 200 [complete queue job 86] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 87] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-5e66-73bc-9ffc-4ed94572fb23 -> 200 [complete queue job 87] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 88] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-5f78-722a-a3a6-e76d5088b0f4 -> 200 [complete queue job 88] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 89] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-607f-724d-9862-51ce3be5223a -> 200 [complete queue job 89] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 90] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-61a0-7197-b5b6-8bfbabb33bf0 -> 200 [complete queue job 90] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 91] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-63ad-7052-9eea-a22e7dac0503 -> 200 [complete queue job 91] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 92] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-64c1-72a7-b9a7-9171e6eb292c -> 200 [complete queue job 92] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 93] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-65ff-7220-a993-e6e42c0c18ca -> 200 [complete queue job 93] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 94] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-6730-727c-8e43-baca0274ffdb -> 200 [complete queue job 94] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 95] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-6953-71a1-ad3a-879277e043b9 -> 200 [complete queue job 95] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 96] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-6a86-70c3-90f3-b92186e72ac7 -> 200 [complete queue job 96] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 97] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-6bd1-71ed-adbd-9598462e6cac -> 200 [complete queue job 97] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 98] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-6caa-73d4-aada-8e24b2e7c094 -> 200 [complete queue job 98] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 99] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-6dc7-71df-a621-b6bb0075ea30 -> 200 [complete queue job 99] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [queue job 100] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-6ec5-73d4-9821-729dc932a777 -> 200 [complete queue job 100] |
| US2 | jobs | 1 | API | POST /jobs -> 201 [post-batch consolidation job] |
| US2 | jobs | 1 | API | PATCH /jobs/01a25bd2-6fab-73ba-a5c3-55ae5041371a -> 200 [complete consolidation job] |
| US2 | job_batches | 1 | API | close-out actual_total_tokens == SUM(jobs.token_count)=19950 |
| US2 | job_batches | 1 | API | close-out actual_duration_seconds == SUM(jobs.actual_duration_sec)=610 |
| US2 | job_batches | 1 | API | close-out status=completed (all 101 jobs completed) |
| US2 | integration_events | 1 | API | POST /webhooks/integration-events -> 201 [inbox_alert event] |
| US2 | integration_events | 1 | API | GET /webhooks/integration-events?reference_id=01a25bd1-f6cb-7133-8001-90664dd44f08 returns inbox_alert id=25 |
| US3 | source_files | 1 | API | POST /files -> 201 [book pdf] |
| US3 | source_files | 1 | API | POST /files -> 201 [scanned book pdf] |
| US3 | job_batches | 1 | API | POST /job-batches -> 201 [corpus batch] |
| US3 | jobs | 1 | API | POST /jobs -> 201 [extract-full-text job (book)] |
| US3 | jobs | 1 | API | POST /jobs -> 201 [extract-transcript job (scanned)] |
| US3 | jobs | 1 | API | PATCH /jobs/01a25bd2-73b4-71d4-af5e-7c1eca2d03e1 -> 200 [complete corpus job] |
| US3 | jobs | 1 | API | PATCH /jobs/01a25bd2-744c-72df-af3c-e7289ddf7962 -> 200 [complete corpus job] |
| US3 | processed_outputs | 1 | API | POST /outputs -> 201 [book output v1] |
| US3 | processed_outputs | 1 | API | POST /outputs -> 201 [scanned output] |
| US3 | processed_outputs | 1 | API | POST /outputs -> 201 [book output v2] |
| US3 | processed_outputs | 1 | API | PATCH /outputs/01a25bd2-7625-7390-9eb3-bfd78fd9aba2 -> 200 [mark v1 superseded by v2] |
| US3 | processed_outputs | 1 | API | GET /outputs/01a25bd2-7625-7390-9eb3-bfd78fd9aba2 200, fields present |
| US3 | processed_outputs | 1 | API | GET /outputs/01a25bd2-7774-72a2-886a-fc3fb9c1cbc0 200, fields present |
| US3 | prompts | 1 | API | POST /prompts -> 201 [cleaning prompt (prompt_type=cleaning, unique family_id)] |
| US3 | cleaned_outputs | 1 | API | POST /cleaned-outputs -> 201 [cleaned output for book v2] |
| US4 | vector_collections | 1 | API | POST /vector-collections -> 201 [audio collection] |
| US4 | vector_collections | 1 | API | POST /vector-collections -> 201 [book collection] |
| US4 | vector_collection_items | 1 | API | POST /vector-collections/01a25bd2-7be5-71f5-8b81-53a4ee5e378b/items -> 201 [audio item 1] |
| US4 | vector_collection_items | 1 | API | POST /vector-collections/01a25bd2-7be5-71f5-8b81-53a4ee5e378b/items -> 201 [audio item 2] |
| US4 | vector_collection_items | 1 | API | POST /vector-collections/01a25bd2-7c66-731a-80d6-d15420714681/items -> 201 [book item 1] |
| US4 | vector_collections | 1 | API | PATCH /vector-collections/01a25bd2-7be5-71f5-8b81-53a4ee5e378b -> 200 [audio collection ready] |
| US4 | vector_collections | 1 | API | PATCH /vector-collections/01a25bd2-7c66-731a-80d6-d15420714681 -> 200 [book collection ready] |
| US4 | vector_collections | 1 | API | GET /vector-collections/01a25bd2-7be5-71f5-8b81-53a4ee5e378b 200, fields present |
| US4 | vector_collections | 1 | API | GET /vector-collections/01a25bd2-7c66-731a-80d6-d15420714681 200, fields present |
| US4 | vector_collection_items | 1 | SQL | chunk_ref JSON attribution present on 3/3 items |
| US5 | service_call_logs | 1 | API | POST /service-call-logs -> 201 [LLMHub service call 1] |
| US5 | service_call_logs | 1 | API | POST /service-call-logs -> 201 [LLM Gateway service call 2] |
| US5 | feedback_logs | 1 | API | POST /feedbacks -> 201 [like feedback] |
| US5 | feedback_logs | 1 | API | POST /feedbacks -> 201 [dislike feedback] |
| US5 | feedback_logs | 1 | API | POST /feedbacks -> 201 [correction feedback] |
| US5 | job_batches | 1 | API | POST /job-batches -> 201 [NLO podcast batch] |
| US5 | jobs | 1 | API | POST /jobs -> 201 [NLO podcast job (summarize-fa)] |
| US5 | jobs | 1 | API | PATCH /jobs/01a25bd2-845a-7136-bc4e-5fc24468a646 -> 200 [complete NLO job] |
| US5 | processed_outputs | 1 | API | POST /outputs -> 201 [NLO podcast output] |
| US5 | integration_events | 1 | API | POST /webhooks/integration-events -> 201 [NLO media_ready event] |
| US6 | human_ground_truth | 1 | API | POST /ground-truth -> 201 [human ground truth] |
| US6 | datasets | 1 | API | POST /datasets -> 201 [dataset] |
| US6 | dataset_items | 1 | API | POST /dataset-items -> 201 [dataset item 1 (train)] |
| US6 | dataset_items | 1 | API | POST /dataset-items -> 201 [dataset item 2 (train)] |
| US6 | dataset_items | 1 | API | POST /dataset-items -> 201 [dataset item 3 (train)] |
| US6 | dataset_items | 1 | API | POST /dataset-items -> 201 [dataset item 4 (train)] |
| US6 | dataset_items | 1 | API | POST /dataset-items -> 201 [dataset item 5 (train)] |
| US6 | dataset_items | 1 | API | POST /dataset-items -> 201 [dataset item 6 (test)] |
| US6 | dataset_items | 1 | API | POST /dataset-items -> 201 [dataset item 7 (test)] |
| US6 | dataset_items | 1 | API | POST /dataset-items -> 201 [dataset item 8 (validation)] |
| US6 | training_jobs | 1 | API | POST /training-jobs -> 201 [training job] |
| US6 | trained_models | 1 | API | POST /trained-models -> 201 [trained model (unique name/version)] |
| US6 | benchmark_sessions | 1 | API | POST /benchmark-sessions -> 201 [benchmark session] |
| US6 | benchmark_results | 1 | API | POST /benchmark-results -> 201 [benchmark result (candidate vs baseline)] |
| US6 | model_evaluations | 1 | API | POST /model-evaluations -> 201 [model evaluation] |
| US6 | v_benchmark_comparison | 1 | SQL | COUNT v_benchmark_comparison = 4 |
| US7 | source_files | 1 | API | GET /files/01a25bd1-f0cd-738c-858f-8652f74d8bd2 200, fields present [US7 REST verify] |
| US7 | source_files | 1 | API | GET /files/01a25bd2-720e-725b-84b6-62a36c188d7f 200, fields present [US7 REST verify] |
| US7 | source_files | 1 | API | GET /files/01a25bd2-729b-72de-aa25-136e4bc3c1dd 200, fields present [US7 REST verify] |
| US7 | prompts | 1 | API | GET /prompts/01a25bd1-f1c2-720b-bd24-e51089753011 200, fields present [US7 REST verify] |
| US7 | prompts | 1 | API | GET /prompts/01a25bd1-f4ec-70ec-842d-8d3283e85b69 200, fields present [US7 REST verify] |
| US7 | job_batches | 1 | API | GET /job-batches/01a25bd1-f240-7033-aea6-f2dcd04fda2f 200, fields present [US7 REST verify] |
| US7 | jobs | 1 | API | GET /jobs/01a25bd1-f2c6-7140-b336-f32ef90b3cb0 200, fields present [US7 REST verify] |
| US7 | processed_outputs | 1 | API | GET /outputs/01a25bd1-f3e6-702c-8e2a-b00c97e29bbe 200, fields present [US7 REST verify] |
| US7 | job_batches | 1 | API | GET /job-batches/01a25bd1-f6cb-7133-8001-90664dd44f08 200, fields present [US7 REST verify] |
| US7 | job_batches | 1 | API | GET /job-batches/01a25bd2-7321-72e4-af83-9716db60a476 200, fields present [US7 REST verify] |
| US7 | processed_outputs | 1 | API | GET /outputs/01a25bd2-7625-7390-9eb3-bfd78fd9aba2 200, fields present [US7 REST verify] |
| US7 | processed_outputs | 1 | API | GET /outputs/01a25bd2-7774-72a2-886a-fc3fb9c1cbc0 200, fields present [US7 REST verify] |
| US7 | cleaned_outputs | 1 | API | GET /cleaned-outputs/01a25bd2-7b48-717a-9d54-458135d7d0be 200, fields present [US7 REST verify] |
| US7 | vector_collections | 1 | API | GET /vector-collections/01a25bd2-7be5-71f5-8b81-53a4ee5e378b 200, fields present [US7 REST verify] |
| US7 | vector_collections | 1 | API | GET /vector-collections/01a25bd2-7c66-731a-80d6-d15420714681 200, fields present [US7 REST verify] |
| US7 | job_batches | 1 | API | GET /job-batches/01a25bd2-83c8-7125-8481-4b6c50b3e6fe 200, fields present [US7 REST verify] |
| US7 | jobs | 1 | API | GET /jobs/01a25bd2-845a-7136-bc4e-5fc24468a646 200, fields present [US7 REST verify] |
| US7 | processed_outputs | 1 | API | GET /outputs/01a25bd2-8587-724a-bef6-56a0e1508b0a 200, fields present [US7 REST verify] |
| US7 | human_ground_truth | 1 | API | GET /ground-truth/01a25bd2-869b-7234-9689-02f57c6a439a 200, fields present [US7 REST verify] |
| US7 | datasets | 1 | API | GET /datasets/01a25bd2-872b-7363-96c7-9cd60e5531dd 200, fields present [US7 REST verify] |
| US7 | training_jobs | 1 | API | GET /training-jobs/01a25bd2-8c8a-70e7-9fb1-31b75278e535 200, fields present [US7 REST verify] |
| US7 | trained_models | 1 | API | GET /trained-models/01a25bd2-8d3a-7197-aae0-8eb5036a8b2b 200, fields present [US7 REST verify] |
| US7 | benchmark_sessions | 1 | API | GET /benchmark-sessions/01a25bd2-8de4-70a7-8a38-c8018409a580 200, fields present [US7 REST verify] |
| US7 | source_files | 1 | SQL | COUNT source_files = 27 |
| US7 | prompts | 1 | SQL | COUNT prompts = 61 |
| US7 | job_batches | 1 | SQL | COUNT job_batches = 13 |
| US7 | automation_jobs | 1 | SQL | COUNT automation_jobs = 477 |
| US7 | processed_outputs | 1 | SQL | COUNT processed_outputs = 44 |
| US7 | cleaned_outputs | 1 | SQL | COUNT cleaned_outputs = 9 |
| US7 | vector_collections | 1 | SQL | COUNT vector_collections = 6 |
| US7 | vector_collection_items | 1 | SQL | COUNT vector_collection_items = 12 |
| US7 | datasets | 1 | SQL | COUNT datasets = 3 |
| US7 | dataset_items | 1 | SQL | COUNT dataset_items = 24 |
| US7 | training_jobs | 1 | SQL | COUNT training_jobs = 3 |
| US7 | trained_models | 1 | SQL | COUNT trained_models = 3 |
| US7 | benchmark_sessions | 1 | SQL | COUNT benchmark_sessions = 3 |
| US7 | benchmark_results | 1 | SQL | COUNT benchmark_results = 4 |
| US7 | model_evaluations | 1 | SQL | COUNT model_evaluations = 3 |
| US7 | human_ground_truth | 1 | SQL | COUNT human_ground_truth = 3 |
| US7 | automation_jobs | 1 | SQL | orphan check scoped to this run = 0 |
| US7 | processed_outputs | 1 | SQL | orphan check scoped to this run = 0 |
| US7 | dataset_items | 1 | SQL | orphan check scoped to this run = 0 |
| US7 | benchmark_results | 1 | SQL | orphan check scoped to this run = 0 |
| US7 | model_evaluations | 1 | SQL | orphan check scoped to this run = 0 |
| US7 | vector_collection_items | 1 | SQL | orphan check scoped to this run = 0 |
| US7 | v_benchmark_comparison | 1 | SQL | COUNT v_benchmark_comparison = 4 |
| US7 | v_execution_matrix | 1 | SQL | COUNT v_execution_matrix = 73 |
| US7 | v_latest_outputs | 1 | SQL | COUNT v_latest_outputs = 18 |

## Reconciliation vs v2 (full-e2e-scenarios-report.md)

| Area | v2 (SQL-first / gap) | v3 (API-first / fixed) |
| --- | --- | --- |
| Source file creation | SQL INSERT into source_files | POST /files -> 201; GET /files/{id} -> 200 |
| Prompts | SQL INSERT | POST /prompts -> 201 (learned v2 via parent_prompt_id) |
| Job batches / jobs | SQL INSERT | POST /job-batches, POST /jobs -> 201; PATCH to complete |
| Batch aggregation | manual SQL SUM | POST /job-batches/{id}/close-out -> 200 (SUM of child job token_count / actual_duration_sec) |
| Processed / cleaned outputs | SQL INSERT | POST /outputs, POST /cleaned-outputs -> 201 |
| Vector collections + items | SQL INSERT | POST /vector-collections, POST .../items -> 201 (vector_db/search_mode) |
| Ground truth | v2 assumed no route (false gap) | POST /ground-truth -> 201 (route EXISTS; table human_ground_truth) |
| Integration events | v2 called GET /integration-events -> 404 (FALSE positive) | POST /webhooks/integration-events -> 201; GET /webhooks/integration-events -> 200 |
| Human correction field | human_correction_note (wrong) | human_approval_note (correct) |
| Orphaned v1 jobs | v1 deleted the batch, left orphan jobs (NO ACTION FK) | v3 deletes jobs BEFORE batches; post-cleanup scoped check = 0 |
| v_execution_matrix coverage | not exercised | US7 counts v_execution_matrix + v_latest_outputs + v_benchmark_comparison |

Orphaned v1 jobs still in DB (pre-existing, NOT from this run): **156**. They persist because v1 deleted the job_batch but left its child automation_jobs (NO ACTION FK on automation_jobs.batch_id). Out of scope for this run; must be cleaned separately.

## Ready-to-Run curl Commands (key records)

```bash
# US1 audio file (human_approved + human_approval_note)
curl -s -H "X-API-Key: sk_live_e2e_v3_7ca05e9a869f48d5" "http://172.30.0.133:8160/api/v1/files/01a25bd1-f0cd-738c-858f-8652f74d8bd2"
# US3 book output v2 (latest)
curl -s -H "X-API-Key: sk_live_e2e_v3_7ca05e9a869f48d5" "http://172.30.0.133:8160/api/v1/outputs/01a25bd2-7774-72a2-886a-fc3fb9c1cbc0"
# US4 audio vector collection
curl -s -H "X-API-Key: sk_live_e2e_v3_7ca05e9a869f48d5" "http://172.30.0.133:8160/api/v1/vector-collections/01a25bd2-7be5-71f5-8b81-53a4ee5e378b"
# US2 large-queue batch (close-out metrics)
curl -s -H "X-API-Key: sk_live_e2e_v3_7ca05e9a869f48d5" "http://172.30.0.133:8160/api/v1/job-batches/01a25bd1-f6cb-7133-8001-90664dd44f08"
curl -s -H "X-API-Key: sk_live_e2e_v3_7ca05e9a869f48d5" "http://172.30.0.133:8160/api/v1/webhooks/integration-events?reference_id=01a25bd1-f6cb-7133-8001-90664dd44f08"
# US6 trained model
curl -s -H "X-API-Key: sk_live_e2e_v3_7ca05e9a869f48d5" "http://172.30.0.133:8160/api/v1/trained-models/01a25bd2-8d3a-7197-aae0-8eb5036a8b2b"
```

## SQL SELECT Audit Queries (lineage + orphan checks)

```sql
-- US1 human approval (human_approval_note, NOT human_correction_note)
SELECT id, human_approved, human_approved_by, human_approved_at, human_approval_note FROM source_files WHERE id = 01a25bd1-f0cd-738c-858f-8652f74d8bd2;
-- US1 prompt lineage v1 -> v2 (learned, parent_prompt_id)
SELECT id, name, version, parent_prompt_id FROM prompts WHERE id IN (01a25bd1-f1c2-720b-bd24-e51089753011, 01a25bd1-f4ec-70ec-842d-8d3283e85b69);
-- US3 book output version chain (v1 superseded by v2)
SELECT id, version_number, is_latest, superseded_by_id FROM processed_outputs WHERE id IN (01a25bd2-7625-7390-9eb3-bfd78fd9aba2, 01a25bd2-7774-72a2-886a-fc3fb9c1cbc0) ORDER BY version_number;
-- US2 large-queue batch -> child jobs
SELECT id, batch_id, action_id, model_id, status, token_count, actual_duration_sec FROM automation_jobs WHERE batch_id = 01a25bd1-f6cb-7133-8001-90664dd44f08 ORDER BY id;
-- US2 aggregate (should equal close-out actual_total_tokens / actual_duration_seconds)
SELECT SUM(token_count) AS total_tokens, SUM(actual_duration_sec) AS total_dur FROM automation_jobs WHERE batch_id = 01a25bd1-f6cb-7133-8001-90664dd44f08;
-- US2 batch close-out row
SELECT id, actual_total_tokens, actual_duration_seconds, status, completed_at FROM job_batches WHERE id = 01a25bd1-f6cb-7133-8001-90664dd44f08;
-- US4 chunk_ref JSON attribution (audio seconds / book pages)
SELECT id, external_vector_id, chunk_ref FROM vector_collection_items WHERE id IN ('01a25bd2-7cd2-7060-ba10-ce6eac09fa27','01a25bd2-7d54-72e2-8966-0403a5d88a14','01a25bd2-7dd7-73be-8fd4-a931e337f820');
-- Orphan check (this run's jobs only) - must be 0
SELECT COUNT(*) FROM automation_jobs aj LEFT JOIN job_batches jb ON aj.batch_id=jb.id WHERE jb.id IS NULL AND aj.id IN ('01a25bd1-f2c6-7140-b336-f32ef90b3cb0','01a25bd1-f755-73fe-bb36-4a06fbcced30','01a25bd1-f895-72e9-b575-3bfe1ab9198c','01a25bd1-f9c2-703a-a9fa-d8f113eaa0a9','01a25bd1-fadf-71fd-a652-3abd102e52cb','01a25bd1-fc07-70d8-af2a-e62ea53903a4','01a25bd1-fd47-7020-b63c-1d9a1274644e','01a25bd1-fe76-704b-95f9-31026df7ff7c','01a25bd1-ff6a-73df-89c6-ab060d0c4a42','01a25bd2-008c-7005-9cc3-ba58d20ac28b','01a25bd2-01d8-7206-8c43-9377141b2fb2','01a25bd2-02ec-72b0-91a4-bce5b0347b01','01a25bd2-0402-7133-95bb-07b6b68d64d0','01a25bd2-051c-71b9-9b22-36a4ae96835e','01a25bd2-0612-70c9-9c32-2dcfef29cd39','01a25bd2-0751-7075-b6cb-12c6f491f849','01a25bd2-089b-7030-a216-cef6b1061eb3','01a25bd2-0991-7081-939d-68e72b008668','01a25bd2-0a7b-7031-b671-5b12df75f466','01a25bd2-0b87-71de-911d-41dacda5616a','01a25bd2-0ca4-70b7-aa5c-5852bfa8421c','01a25bd2-0d9e-700d-a0c5-86f9a1d6618d','01a25bd2-0e8d-73c6-8915-2f58a346117c','01a25bd2-107d-70df-8243-4149ca8900f5','01a25bd2-11a7-7345-aa07-bf30808a1c68','01a25bd2-1298-7273-94c3-09d334c3a09b','01a25bd2-13b0-72a1-9242-54c86d20a32e','01a25bd2-14c4-73c9-93c0-8d17b8745439','01a25bd2-15bd-7086-8a8d-70cc55f5a864','01a25bd2-16c1-71b7-a932-001319499732','01a25bd2-17a7-7364-8f16-2b2aeb02bfb3','01a25bd2-189d-7154-a250-2d2a763120b0','01a25bd2-19a5-70f0-938f-36dbd9ff7518','01a25bd2-1ac3-72d6-a00f-29caa986edee','01a25bd2-1be9-70a6-be89-db1715c5805c','01a25bd2-1d0f-7205-8e8d-b4acf1592385','01a25bd2-1e45-73f3-b869-7fd4ae50adb8','01a25bd2-1f34-73e6-a9ad-a94b4e1874bb','01a25bd2-2056-71e3-bdb0-6243a9c58eea','01a25bd2-227f-7227-8850-b4d8a8dc41c0','01a25bd2-2390-7117-a549-7b0be4e8f74e','01a25bd2-24b5-70ad-9e4c-6fa62bf65654','01a25bd2-25b1-7147-bbb6-ee687f7aa54e','01a25bd2-26b3-70dc-9a48-4049f6dfd9cc','01a25bd2-2807-70b9-9fb8-f432b82d59b9','01a25bd2-2916-73d1-a4a8-af23595c2dc2','01a25bd2-2a09-730d-9e48-0104a2b8438d','01a25bd2-2af9-7312-9424-1b2d12d8e608','01a25bd2-2c03-7321-a6ae-c2691e4914ce','01a25bd2-2efe-71b3-a79f-248fcec1c19d','01a25bd2-3018-7013-9a82-4d360568717e','01a25bd2-313e-7094-ba50-42950972775b','01a25bd2-325f-73f9-a0d6-15348a4060a2','01a25bd2-338b-738d-81a0-ca19343db8aa','01a25bd2-349c-715d-a16f-96cccbeb5aba','01a25bd2-35d1-7159-8433-d1b52986b409','01a25bd2-3700-7229-a7f2-730f0eff7514','01a25bd2-37e4-724d-94bb-cdf49237972a','01a25bd2-38d7-70e5-bd1e-d7b675916db8','01a25bd2-39f0-72f0-abd1-9736fec884d8','01a25bd2-3b06-72ff-b6bf-fda6d71561b1','01a25bd2-3c52-7192-858a-6c1aa0f6407e','01a25bd2-3d9f-73bd-bcb8-3df7f1545c49','01a25bd2-3eaf-730f-aa28-98d82ed41c88','01a25bd2-3fb7-70cc-b165-2ed91c0eef1e','01a25bd2-40c1-71ab-9f97-805e9c70d75a','01a25bd2-4234-7202-8f0d-765fe56f29ab','01a25bd2-436b-7051-a9ea-fb87d48eb444','01a25bd2-4594-72c7-9a47-125b5dbabf95','01a25bd2-46d9-7041-b24b-46e04bdc51eb','01a25bd2-47ff-700c-ac2a-46c7a88f5198','01a25bd2-4928-7153-9067-69d9e01d80df','01a25bd2-4a53-73a9-beeb-c82781e819df','01a25bd2-4b69-7198-bc08-f5c12759d5b8','01a25bd2-4c66-7336-8e4c-620ddeef14a9','01a25bd2-4d8c-70b5-a5e6-8b372390b6e5','01a25bd2-4eb8-704d-b835-22ce3529963b','01a25bd2-50b3-73a5-b7ef-ffc98ac6f153','01a25bd2-51e3-7177-8568-e689a373c437','01a25bd2-5323-73be-9b04-34de1b27f73d','01a25bd2-543f-72c9-8955-ef1eb33a6e36','01a25bd2-556c-73a9-89a9-5e04867000e6','01a25bd2-57a7-72f5-980d-7f4080539610','01a25bd2-58da-7001-9f9d-81611caed2fb','01a25bd2-59e4-72d6-9fdd-61af34c9e7af','01a25bd2-5c0e-7210-bef6-f72cbcf4d4e2','01a25bd2-5d3c-7066-a78a-608dc8c9f44a','01a25bd2-5e66-73bc-9ffc-4ed94572fb23','01a25bd2-5f78-722a-a3a6-e76d5088b0f4','01a25bd2-607f-724d-9862-51ce3be5223a','01a25bd2-61a0-7197-b5b6-8bfbabb33bf0','01a25bd2-63ad-7052-9eea-a22e7dac0503','01a25bd2-64c1-72a7-b9a7-9171e6eb292c','01a25bd2-65ff-7220-a993-e6e42c0c18ca','01a25bd2-6730-727c-8e43-baca0274ffdb','01a25bd2-6953-71a1-ad3a-879277e043b9','01a25bd2-6a86-70c3-90f3-b92186e72ac7','01a25bd2-6bd1-71ed-adbd-9598462e6cac','01a25bd2-6caa-73d4-aada-8e24b2e7c094','01a25bd2-6dc7-71df-a621-b6bb0075ea30','01a25bd2-6ec5-73d4-9821-729dc932a777','01a25bd2-6fab-73ba-a5c3-55ae5041371a','01a25bd2-73b4-71d4-af5e-7c1eca2d03e1','01a25bd2-744c-72df-af3c-e7289ddf7962','01a25bd2-845a-7136-bc4e-5fc24468a646');
SELECT COUNT(*) FROM processed_outputs po WHERE po.job_id IS NULL AND po.id IN ('01a25bd1-f3e6-702c-8e2a-b00c97e29bbe','01a25bd2-7625-7390-9eb3-bfd78fd9aba2','01a25bd2-76cf-72db-b105-b5f4c19b8961','01a25bd2-7774-72a2-886a-fc3fb9c1cbc0','01a25bd2-8587-724a-bef6-56a0e1508b0a');
-- v1 pre-existing orphans (out of scope, left by v1 batch-delete bug)
SELECT COUNT(*) FROM automation_jobs aj LEFT JOIN job_batches jb ON aj.batch_id=jb.id WHERE jb.id IS NULL;
-- views
SELECT count(*) FROM v_benchmark_comparison;
SELECT count(*) FROM v_execution_matrix;
SELECT count(*) FROM v_latest_outputs;
```

## SQL Bypasses (reasons) - API-First policy exceptions

1. [step0] api_keys : temp API key created via SQL (key_hash=sha256(plain)); no create endpoint exists

## Known Gaps & Limitations

- output_type_id values are resolved at runtime from output_types (code/name_fa). A specific semantic type may not exist; the best available match is used and the chosen id is recorded in this run's IDs.
- The cleaning prompt is created via POST /prompts (prompt_type=clean) rather than referencing a fixed pre-existing cleaning prompt id.
- Temp API key is created/deleted via SQL (key_hash=sha256(plain)); no create/delete endpoint exists for api_keys.
- vector_collection_items, feedback_logs, service_call_logs, integration_events use SQL teardown (bigint-PK children / no DELETE endpoint).
- Reference/seed data (Mesbah file, base prompts, metadata schema, base service_registry rows 1-3, projects, source_types, output_types, automation_actions, models) is intentionally NOT deleted.
- service_registry rows only deleted if created by this run (id not in 1,2,3).
- The v_benchmark_comparison / v_execution_matrix / v_latest_outputs views are counted; if a view is missing the count is recorded as a failure.

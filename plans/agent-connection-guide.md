# Core AI DB — Agent Connection Guide

A short, self-contained brief for AI agents (or humans) who need to **connect to and use the Core AI DB API** from another project. Everything needed to start curling the API is here; see [`README.md`](../README.md) for the full domain-model documentation.

## At a glance

| | |
|---|---|
| Base URL (local dev) | `http://localhost:8000/api/v1` |
| Protocol | REST, JSON |
| Auth | API key in `X-API-Key` header (or `Authorization: Bearer <key>`) |
| API version | `v1` (all routes live under `/api/v1`) |
| Pagination | `?per_page=N` on `index` (default 15) — response wraps items in `data` with `meta` |
| Standard codes | `200`, `201`, `204`, `401`, `404`, `413`, `415`, `422` |

## 1. Get an API key

Keys are created server-side (the plaintext is shown **once** and only the SHA-256 hash is stored):

```bash
# on the machine running core-ai-db
php artisan api-key:create "my-external-project"          # full access
php artisan api-key:create "read-only-svc" --scopes="files,jobs"   # scoped
php artisan api-key:list
php artisan api-key:revoke <id>
```

The output includes the `sk_live_...` plaintext — save it in your project's environment, e.g. `CORE_AI_DB_API_KEY`.

## 2. Minimal connection (curl)

```bash
export CORE_AI_DB_API_KEY="sk_live_..."
export CORE_AI_DB_URL="http://localhost:8000/api/v1"

# health check — list source files (proves auth works)
curl -s "$CORE_AI_DB_URL/files?per_page=1" \
  -H "X-API-Key: $CORE_AI_DB_API_KEY" \
  -H "Accept: application/json"
```

Expected: `{"data":[...],"meta":{...}}` with HTTP 200. A 401 with `error.code` of `unauthenticated` (no key) or `invalid_api_key` (bad/revoked key) means the key is missing or wrong.

### Other common clients

```bash
# Python
curl -s "$CORE_AI_DB_URL/models" -H "X-API-Key: $CORE_AI_DB_API_KEY" | python -m json.tool
```

```js
// Node / fetch
const res = await fetch('http://localhost:8000/api/v1/models', {
  headers: { 'X-API-Key': process.env.CORE_AI_DB_API_KEY, Accept: 'application/json' },
});
const { data, meta } = await res.json();
```

```php
// Laravel HTTP client
use Illuminate\Support\Facades\Http;
$res = Http::withTokenHeaders()->withToken($key)->acceptJson()
    ->get('http://localhost:8000/api/v1/files');
```

## 3. Available resources (124 endpoints)

Full CRUD (`GET/POST` collection, `GET/PATCH/DELETE` item) on:

`files` · `projects` · `source-types` · `metadata-schemas` · `output-types` · `automation-actions` · `prompts` · `models` · `automation-flows` · `services` · `jobs` · `job-batches` · `outputs` · `cleaned-outputs` · `ground-truth` · `benchmark-sessions` · `benchmark-results` · `datasets` · `dataset-items` · `training-jobs` · `trained-models` · `model-evaluations` (+ `model-evaluations/{id}/metrics` sub-resource) · `model-releases` · `release-reports` · `vector-collections` (+ `vector-collections/{id}/items` sub-resource) · `feedbacks` · `service-call-logs`

Extras:

- `POST /files/upload` — multipart binary upload (doc/docx/pdf/txt/xlsx/mp3/wav/mp4, max 512 MB), deduped by SHA-256.
- `GET /files/{file}/download` — streamed download.
- `POST /job-batches/{jobBatch}/close-out`.
- `POST /webhooks/integration-events` + `GET /webhooks/integration-events` + `GET /integration-events/{referenceType}/{referenceId}` — external services report status here using UUIDs we own.

## 4. Typical workflows

### Register a source file, then trigger an action

```bash
# create the source-file record (metadata)
curl -s -X POST "$CORE_AI_DB_URL/files" \
  -H "X-API-Key: $CORE_AI_DB_API_KEY" -H "Content-Type: application/json" -H "Accept: application/json" \
  -d '{"external_ref":"lecture-001","file_type":"pdf","original_filename":"lecture.pdf","storage_path":"files/lecture.pdf","checksum":"abc123"}'

# upload the binary (multipart) — server computes checksum
curl -s -X POST "$CORE_AI_DB_URL/files/upload" \
  -H "X-API-Key: $CORE_AI_DB_API_KEY" \
  -F "file=@/path/to/lecture.pdf"

# create an automation job (file × action × model × prompt)
curl -s -X POST "$CORE_AI_DB_URL/jobs" \
  -H "X-API-Key: $CORE_AI_DB_API_KEY" -H "Content-Type: application/json" \
  -d '{"source_file_id":"<file-uuid>","automation_action_id":"<id>","ai_model_id":"<id>","master_prompt_id":"<id>"}'

# poll job, then fetch the produced output
curl -s "$CORE_AI_DB_URL/jobs/<job-uuid>" -H "X-API-Key: $CORE_AI_DB_API_KEY"
curl -s "$CORE_AI_DB_URL/outputs?automation_job_id=<job-uuid>" -H "X-API-Key: $CORE_AI_DB_API_KEY"
```

> Every `ProcessedOutput` is the product of `SourceFile × AutomationAction × AiModel × MasterPrompt`. The four foreign keys above are the identity of a job's result — don't store results without all four.

### Discover reference data before creating records

Before `store` on a job/output/etc., fetch the reference collections to learn valid IDs and codes:

```bash
for r in output-types automation-actions models prompts source-types services; do
  curl -s "$CORE_AI_DB_URL/$r?per_page=100" -H "X-API-Key: $CORE_AI_DB_API_KEY" | python -m json.tool
done
```

## 5. Conventions you must follow

- **Auth on every request.** The `EnsureApiKey` middleware rejects anything without a valid key. The resolved key auto-fills `created_by` on created rows and binds idempotency.
- **Idempotency.** You may send an `Idempotency-Key` header on `POST` — replays within 24h return the originally created resource instead of duplicating it.
- **Partial updates.** `PATCH` accepts any subset of the store fields; omitted fields are untouched.
- **Validation errors** come back as standard Laravel 422 with a `message` map keyed by field.
- **Soft deletes** (404 after delete, not 410) exist on `source_files`, `prompts`, `processed_outputs`, `cleaned_outputs` only. Other resources are hard-deleted.
- **Never overwrite** stored outputs: re-running an action with any changed factor creates a new output row; the old one is kept (with `superseded_by_id` linking them).
- **Metadata validation.** `files` may carry `metadata` (JSONB) validated against a `metadata-schemas` entry when `metadata_schema_id` is set.
- **Sub-resources are scoped**: `vector-collections/{id}/items` and `model-evaluations/{id}/metrics` always resolve inside their parent.

## 6. Local development setup (when running core-ai-db yourself)

```bash
# database: PostgreSQL 16 — dev runs in WSL distro `coreaipg`, trust auth
#   role: root, db: core_ai_db, at 127.0.0.1:5432
cp .env.example .env          # DB_CONNECTION=pgsql, DB_HOST=127.0.0.1, DB_PORT=5432, DB_DATABASE=core_ai_db, DB_USERNAME=root
composer install
php artisan migrate:fresh --seed   # seeds reference data idempotently
php artisan serve                  # or: npm run dev
php artisan api-key:create "dev"   # grab the printed sk_live_ key
```

Tests run on SQLite `:memory:` (157 feature tests, `php artisan test`).

## 7. Debugging checklist

| Symptom | Likely cause |
|---|---|
| `401 unauthenticated` | Missing `X-API-Key` / `Authorization` header |
| `401 invalid_api_key` | Wrong key, or revoked (`is_active=false`) |
| `422` | Field validation failure — read `message` map |
| `413` | Uploaded file exceeds 512 MB |
| `415` | Uploaded extension not in whitelist (doc/docx/pdf/txt/xlsx/mp3/wav/mp4) |
| `404` | UUID not found, or row is soft-deleted |

OpenAPI spec generation lives in [`deploy/openapi/generate-openapi.php`](../deploy/openapi/generate-openapi.php) — run it for machine-readable docs.

# Core AI DB — Usage Guide

Everything you need to **use** the Core AI DB service. No setup instructions — just connect and go.

## Endpoints at a glance

| Service | URL |
|---|---|
| **REST API** | `http://172.30.0.133:8160/api/v1` |
| **Swagger / OpenAPI UI** | `http://172.30.0.133:8161` |
| **PostgreSQL (direct)** | `172.30.0.133:55440` (bound to `127.0.0.1` on the server) |
| **Grafana dashboard** | `http://172.30.0.133:3001` (dashboard: *Core AI DB — Staging*) |

> The DB port `55440` is only reachable from **on server 133** (bound to `127.0.0.1`). From outside, use the API or SSH-tunnel:
> ```bash
> ssh -L 5433:127.0.0.1:55440 saber@172.30.0.133
> ```
> Then connect to `localhost:5433`.

## 1. Connect to the API

### Auth

Every request needs an API key. Two equivalent ways:

```bash
-H "X-API-Key: sk_live_..."
# or
-H "Authorization: Bearer sk_live_..."
```

### Quick smoke test

```bash
export KEY="sk_live_..."
export BASE="http://172.30.0.133:8160/api/v1"

# list source files (proves auth works)
curl -s "$BASE/files?per_page=3" -H "X-API-Key: $KEY" -H "Accept: application/json"
```

### Read a record

```bash
# single file by UUID
curl -s "$BASE/files/<uuid>" -H "X-API-Key: $KEY"

# list outputs for a job
curl -s "$BASE/outputs?automation_job_id=<job-uuid>&per_page=50" -H "X-API-Key: $KEY"

# browse reference data (small, safe to fetch all)
for r in source-types output-types models prompts automation-actions services projects; do
  echo "=== $r ==="
  curl -s "$BASE/$r?per_page=100" -H "X-API-Key: $KEY" | python -m json.tool
done
```

### Write a record

```bash
# create a source-file record
curl -s -X POST "$BASE/files" \
  -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
  -d '{"external_ref":"report-042","file_type":"pdf","original_filename":"q2-report.pdf"}'

# create an automation job
curl -s -X POST "$BASE/jobs" \
  -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
  -d '{"source_file_id":"<file-uuid>","action_id":1,"model_id":1,"prompt_id":"<prompt-uuid>"}'
```

### Pagination & filters

All `GET` list endpoints accept `?per_page=N` (default 15). Most also accept filter params matching column names, e.g.:

```bash
curl -s "$BASE/outputs?job_id=<uuid>&is_latest=true" -H "X-API-Key: $KEY"
```

## 2. Connect to the database directly

### From server 133

```bash
docker exec -it core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging
```

### From your laptop (SSH tunnel)

```bash
# open the tunnel (keep this terminal open)
ssh -L 5433:127.0.0.1:55440 saber@172.30.0.133

# then in another terminal:
psql "postgresql://core_ai:core_ai_2026@localhost:5433/core_ai_db_staging"
```

> **Credentials:** user `core_ai`, password `core_ai_2026`, database `core_ai_db_staging`.
> For **read-only** access (safe for dashboards / reporting): user `grafana_ro`, password `coreAIGrafanaRo2026`.

### Browse records

```sql
-- see all tables
\dt

-- quick row counts
SELECT relname, n_live_tup FROM pg_stat_user_tables ORDER BY n_live_tup DESC;

-- sample source files
SELECT id, external_ref, file_type, original_filename, file_size_bytes, processing_status, created_at
FROM source_files WHERE deleted_at IS NULL ORDER BY created_at DESC LIMIT 20;

-- latest outputs (the "current" version of each result)
SELECT created_at, output_type_id, job_id, char_count, quality_score, is_human_approved
FROM v_latest_outputs ORDER BY created_at DESC LIMIT 20;

-- execution matrix: which file got which action with which model
SELECT file_ref, file_type, action_code, model_code, job_status, quality_score
FROM v_execution_matrix LIMIT 50;

-- benchmark comparison
SELECT session_name, file_ref, overall_score, quality_rate, improvement_percent, is_candidate_better
FROM v_benchmark_comparison ORDER BY created_at DESC LIMIT 20;

-- job status breakdown
SELECT status, count(*) FROM automation_jobs GROUP BY 1 ORDER BY 2 DESC;

-- service call health
SELECT s.name, count(*) AS calls,
       round(100.0 * count(*) FILTER (WHERE scl.http_status BETWEEN 200 AND 299) / nullif(count(*),0), 1) AS success_pct
FROM service_call_logs scl JOIN service_registry s ON s.id = scl.service_id
GROUP BY 1 ORDER BY 2 DESC;
```

### Useful views (pre-built)

| View | What it gives you |
|---|---|
| `v_latest_outputs` | Only the current (non-superseded) processed outputs |
| `v_execution_matrix` | Every file × action × model combination with its job status & quality score |
| `v_benchmark_comparison` | Candidate vs baseline benchmark results in one flat table |

## 3. Grafana dashboard

**URL:** `http://172.30.0.133:3001` (admin / admin — or use your Grafana credentials)

Dashboard name: **Core AI DB — Staging (Pipeline & Benchmark)**

Rows:

| Row | Panels |
|---|---|
| **Overview** | Row counts per stage (files, jobs, outputs, batches, datasets, models), rows-per-table bar chart, view row counts |
| **Pipeline** | Files by type, outputs by type & job status, execution matrix table, latest outputs table |
| **Benchmarks** | Benchmark comparison table, model evaluation scores by metric, model releases |
| **Quality** | Ground truth by output type, feedback by type, cleaned outputs by cleaning type |
| **Integrations** | Service call logs by service (with success %), integration events, vector collections |
| **Activity** | Daily files/jobs/outputs created (timeseries), API keys & last-used |

## 4. API resources (124 endpoints)

Full CRUD under `/api/v1` for:

`files` · `projects` · `source-types` · `metadata-schemas` · `output-types` · `automation-actions` · `prompts` · `models` · `automation-flows` · `services` · `jobs` · `job-batches` · `outputs` · `cleaned-outputs` · `ground-truth` · `benchmark-sessions` · `benchmark-results` · `datasets` · `dataset-items` · `training-jobs` · `trained-models` · `model-evaluations` · `model-releases` · `release-reports` · `vector-collections` · `feedbacks` · `service-call-logs`

Special endpoints:

| Method & path | Purpose |
|---|---|
| `POST /files/upload` | Multipart binary upload (doc, pdf, xlsx, mp3, wav, mp4 … max 512 MB) |
| `GET /files/{id}/download` | Streamed file download |
| `POST /job-batches/{id}/close-out` | Finalize a job batch |
| `POST /webhooks/integration-events` | External services report status here |
| `GET /integration-events/{type}/{id}` | Look up events by reference |

## 5. Conventions

- **Auth on every request.** 401 without a valid key.
- **Idempotency:** send `Idempotency-Key` header on POST — replays within 24 h return the original resource.
- **Partial updates:** `PATCH` accepts any subset; omitted fields are untouched.
- **Soft deletes** on `source_files`, `prompts`, `processed_outputs`, `cleaned_outputs` — 404 after delete.
- **Never overwrite outputs.** Re-running creates a new row; the old one gets `superseded_by_id`.
- **`created_by`** is auto-filled from the API key.

## 6. Quick reference

| Thing | Value |
|---|---|
| API base | `http://172.30.0.133:8160/api/v1` |
| Swagger UI | `http://172.30.0.133:8161` |
| DB host (on 133) | `127.0.0.1:55440` |
| DB host (tunnel) | `localhost:5433` (via `ssh -L 5433:127.0.0.1:55440 saber@172.30.0.133`) |
| DB name | `core_ai_db_staging` |
| DB user (rw) | `core_ai` / `core_ai_2026` |
| DB user (ro) | `grafana_ro` / `coreAIGrafanaRo2026` |
| Grafana | `http://172.30.0.133:3001` |
| Docker compose | `docker compose -f /opt/core-ai-db-staging/docker-compose.yml` (on 133) |
| Containers | `core-ai-db-staging-{web,db,redis,worker,swagger}-1` |

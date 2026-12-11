# Scenario 2: Book & Scanned Book Corpus Ingestion, Extraction/OCR, Versioning & Exact Page Attribution

**Date:** 2026-12-11  
**Environment:** core-ai-db staging (`172.30.0.133`)  
**API:** `http://172.30.0.133:8160/api/v1`  
**DB:** `core_ai_db_staging` in container `core-ai-db-staging-db-1`  
**Project:** `01a22555-22dc-7332-a44a-d3ad9b67e7e2` (مجمع حکمت خراسانی)  
**API Key:** `sk_live_REDACTED`

---

## Step 1: Discovery & Auth

- `GET /api/v1/source-types` → **HTTP 200**
- Schema inspected: `source_files`, `job_batches`, `automation_jobs`, `processed_outputs`, `cleaned_outputs`, `vector_collections`, `vector_collection_items`
- Source types: 1=audio, 3=pdf, 8=text
- Actions: 9=extract-full-text, 10=correct-full-text
- Output types: 7=full-text, 5=cleaned-text

## Step 2: Digital Book + Scanned Book Ingestion

### Created Records

| Table | ID | Details | HTTP |
|-------|-----|---------|------|
| source_files | `01a2644e-e80e-7041-80ae-2f7c9507ef4e` | usrul_al_khoda_majlesi_digital.pdf (pdf, 412pg, digital) | 201 |
| source_files | `01a2644f-06e3-70b3-b98d-b80bd75c3a82` | nahj_al_balagha_vol1_scanned.pdf (pdf, 388pg, scanned) | 201 |

### API Proof
```bash
# Digital book
curl -X POST -H 'X-API-Key: sk_live_REDACTED' \
  -H 'Content-Type: application/json' --data-binary @/tmp/payload_book1.json \
  http://172.30.0.133:8160/api/v1/files
# → HTTP 201, id: 01a2644e-e80e-7041-80ae-2f7c9507ef4e

# Scanned book
curl -X POST -H 'X-API-Key: sk_live_REDACTED' \
  -H 'Content-Type: application/json' --data-binary @/tmp/payload_book2.json \
  http://172.30.0.133:8160/api/v1/files
# → HTTP 201, id: 01a2644f-06e3-70b3-b98d-b80bd75c3a82
```

### DB Proof
```sql
SELECT id, original_filename, file_type, project_id,
       metadata->>'title' AS title,
       metadata->>'page_count' AS pages,
       metadata->>'book_kind' AS kind
FROM source_files
WHERE id IN ('01a2644e-e80e-7041-80ae-2f7c9507ef4e',
             '01a2644f-06e3-70b3-b98d-b80bd75c3a82');
-- 2 rows: digital(412pg) + scanned(388pg) under project 01a22555-22dc
```

## Step 3: Extraction/OCR Jobs + Outputs + Cleaning

### Created Records

| Table | ID | Details | HTTP |
|-------|-----|---------|------|
| job_batches | `01a2644f-1cbf-7304-bd30-f8b803464ed1` | Book processing batch | 201 |
| automation_jobs | `01a2644f-477b-7308-8358-6dad89162ae0` | Digital extraction (action 9, extract-full-text) | 201 |
| automation_jobs | `01a2644f-4797-71b1-9b9c-181bb92d4784` | Scanned OCR (action 10, correct-full-text) | 201 |
| processed_outputs | `01a2644f-8133-701b-9cf0-fd6c45bf8072` | Digital v1 (out_type 7, chunk_refs page 1-412) | 201 |
| processed_outputs | `01a2644f-b8a7-72c3-a76e-c1dee1384711` | Scanned OCR (v1, quality 64.00) | 201 |
| cleaned_outputs | `01a2644f-f0fb-70e8-abe3-b03902438db8` | Normalized (quality 88.50, prompt 01a25bcc-9d3d) | 201 |

### DB Proof
```sql
-- Digital v1 with page attribution
SELECT id, job_id, source_file_id, output_type_id, version_number,
       is_latest, quality_score, chunk_refs
FROM processed_outputs
WHERE id = '01a2644f-8133-701b-9cf0-fd6c45bf8072';
-- chunk_refs: [{"type":"page","end_page":412,"start_page":1,"page_number":1}]

-- Scanned OCR
SELECT id, job_id, source_file_id, version_number, quality_score
FROM processed_outputs
WHERE id = '01a2644f-b8a7-72c3-a76e-c1dee1384711';
-- v1, quality 64.00

-- Cleaned output linked to digital v1
SELECT id, processed_output_id, source_file_id, cleaning_prompt_id,
       quality_score, is_latest
FROM cleaned_outputs
WHERE id = '01a2644f-f0fb-70e8-abe3-b03902438db8';
-- processed_output_id=01a2644f-8133-701b-9cf0-fd6c45bf8072 ✓
```

## Step 4: Version Lineage v1→v2

### Created Records

| Table | ID | Details | HTTP |
|-------|-----|---------|------|
| processed_outputs | `01a26450-2c9e-7005-9cbe-dc9920c90d41` | Digital v2 (quality 93.0, is_latest=true) | 201 |

### Version Chain (DB Proof)
```sql
SELECT id, version_number, is_latest, superseded_by_id, quality_score
FROM processed_outputs
WHERE id IN ('01a2644f-8133-701b-9cf0-fd6c45bf8072',
             '01a2644f-b8a7-72c3-a76e-c1dee1384711',
             '01a26450-2c9e-7005-9cbe-dc9920c90d41');

-- 01a2644f-8133: v1, is_latest=f, superseded_by=01a26450-2c9e, quality 85.0
-- 01a2644f-b8a7: v1, is_latest=t, superseded_by=NULL, quality 64.0
-- 01a26450-2c9e: v2, is_latest=t, superseded_by=NULL, quality 93.0
-- Chain: v1.is_latest=f, v1.superseded_by_id=v2.id, v2.is_latest=t ✓
```

### API Proof (PATCH v1 to mark superseded)
```bash
curl -X PATCH -H 'X-API-Key: sk_live_REDACTED' \
  -H 'Content-Type: application/json' \
  -d '{"is_latest":false,"superseded_by_id":"01a26450-2c9e-7005-9cbe-dc9920c90d41"}' \
  http://172.30.0.133:8160/api/v1/outputs/01a2644f-8133-701b-9cf0-fd6c45bf8072
# → HTTP 200
```

## Step 5: Corpus Vector Collection + Exact Page Attribution

### Created Records

| Table | ID | Details | HTTP |
|-------|-----|---------|------|
| vector_collections | `01a26452-ec9d-7031-b902-3f1afee0cdba` | SC2-Book-Corpus (chromadb, status=ready, total_items=2) | 201→200 |
| vector_collection_items | `01a26453-2d59-7239-a0db-66339550fd42` | Book1 → v2 output + cleaned, page 1-412 | 201 |
| vector_collection_items | `01a26453-2d74-7091-9413-b96786353dd4` | Book2 → OCR output, page 1-388 | 201 |

### DB Proof (page attribution)
```sql
SELECT vci.id, sf.original_filename,
       vci.chunk_ref->>'type' AS chunk_type,
       vci.chunk_ref->>'page_number' AS page_number,
       vci.chunk_ref->>'start_page' AS start_page,
       vci.chunk_ref->>'end_page' AS end_page
FROM vector_collection_items vci
JOIN source_files sf ON sf.id = vci.source_file_id
WHERE vci.vector_collection_id = '01a26452-ec9d-7031-b902-3f1afee0cdba';

-- book1: type=page, page_number=1, start_page=1, end_page=412 ✓
-- book2: type=page, page_number=1, start_page=1, end_page=388 ✓
```

### Collection Status (DB Proof)
```sql
SELECT id, name, vector_db, status, total_items, is_active
FROM vector_collections
WHERE id = '01a26452-ec9d-7031-b902-3f1afee0cdba';
-- status=ready, total_items=2, is_active=t ✓
```

## Step 6: Assertions & Gap Check

### Orphan Check (Zero New Orphans)
```
MY_BATCH_EXISTS=1
MY_JOB_ORPHANS=0
MY_OUTPUT_ORPHANS=0
MY_CLEAN_ORPHANS=0
MY_VCI_ORPHANS=0
MY_FILES_EXIST=2
```

### View Visibility
```sql
SELECT count(*) FROM v_latest_outputs; -- 19 (includes both books' latest outputs)
SELECT count(*) FROM v_execution_matrix; -- 82 (includes book jobs)
```

### Gaps/Warnings
1. **`chunk_refs` (plural)** on `processed_outputs` — easy to confuse with `chunk_ref` on `vector_collection_items`
2. **No dedicated "book" source_type** — used `pdf` (id 3) for both digital and scanned
3. **No OCR-specific output_type** — used `full-text` (id 7) for both digital extraction and scanned OCR
4. **View counts include baseline data** — cannot isolate "my" rows without source_file_id filter

---

## Ready-to-Run Verification Commands

### curl
```bash
# Auth check
curl -s -o /dev/null -w '%{http_code}' -H 'X-API-Key: sk_live_REDACTED' \
  http://172.30.0.133:8160/api/v1/source-types

# Get digital book
curl -s -H 'X-API-Key: sk_live_REDACTED' \
  http://172.30.0.133:8160/api/v1/files/01a2644e-e80e-7041-80ae-2f7c9507ef4e

# Get v2 output
curl -s -H 'X-API-Key: sk_live_REDACTED' \
  http://172.30.0.133:8160/api/v1/outputs/01a26450-2c9e-7005-9cbe-dc9920c90d41

# Get vector collection
curl -s -H 'X-API-Key: sk_live_REDACTED' \
  http://172.30.0.133:8160/api/v1/vector-collections/01a26452-ec9d-7031-b902-3f1afee0cdba
```

### psql
```bash
ssh -i ~/.ssh/id_53 saber@172.30.0.133 "docker exec -e PGUSER=core_ai -e PGPASSWORD=573b3284d88c3085c979e7464d9366bd -e PGDATABASE=core_ai_db_staging core-ai-db-staging-db-1 psql -h 127.0.0.1 -c \"
SELECT id, original_filename, file_type, metadata->>'page_count' AS pages,
       metadata->>'book_kind' AS kind
FROM source_files
WHERE id IN ('01a2644e-e80e-7041-80ae-2f7c9507ef4e','01a2644f-06e3-70b3-b98d-b80bd75c3a82');
\""
```

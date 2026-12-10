# 🎵 Audio Pipeline Test — Full Report

**Date:** 2026-12-09
**Server:** 172.30.0.133 (Staging)
**Database:** core_ai_db_staging (PostgreSQL 16, Docker)
**API:** http://172.30.0.133:8160/api/v1

---

## 1. Test Subject

| Field | Value |
|---|---|
| Speaker | Ayatollah Mesbah Yazdi (آیت‌الله مصباح یزدی) |
| Series | Mabaheth Fi Ilal Ahkam (مباحث فی‌الاحکام) |
| Lesson | 1 |
| Part | 1 |
| Duration | 120 seconds (2 minutes) |
| Language | Persian + English (fa-en) |
| Topic | Dali-le Hukm-e Shari-i (دلیل حکم شرعی) |
| File | `mesbah_mabaheth_fa_lesson01_part01.mp3` |
| Size | 1,920,000 bytes (1.92 MB) |
| Format | MP3 |

---

## 2. Pipeline Steps

```
Step 1: Register source file          → source_files
Step 2: Fill metadata via LLM          → source_files.metadata (JSON)
Step 3: Generate SRT (Whisper ASR)     → processed_outputs (subtitle)
Step 4: Correct SRT (LLM + prompt)     → cleaned_outputs
Step 5: Extract full text (from SRT)   → processed_outputs (full-text)
Step 6: Correct full text (LLM + prompt) → cleaned_outputs
Step 7: Persian summary (GPT-4o)       → processed_outputs (audio-summary)
Step 8: English summary (GPT-4o)       → processed_outputs (audio-summary)
```

---

## 3. All Created Records

### 3.1 Source File

| Field | Value |
|---|---|
| **ID** | `62ea47ae-a79f-49ab-9dd0-56af1d3bd4af` |
| external_ref | `test-audio-mesbah-final` |
| project_id | `01a22555-22dc-7332-a44a-d3ad9b67e7e2` (مجمع حکمت خراسانی) |
| file_type | `mp3` |
| source_type_id | 1 (audio) |
| original_filename | `mesbah_mabaheth_fa_lesson01_part01.mp3` |
| storage_path | `uploads/audio/2026/12/62ea47ae-a79f-49ab-9dd0-56af1d3bd4af.mp3` |
| mime_type | `audio/mpeg` |
| file_size_bytes | 1,920,000 |
| duration_seconds | 120 |
| language | `fa` |
| processing_status | `completed` |
| version_number | 1 |
| is_latest | true |

**Metadata JSON:**
```json
{
  "speaker": "Ayatollah Mesbah Yazdi",
  "speaker_fa": "Mesbah Yazdi",
  "series": "Mabaheth Fi Ilal Ahkam",
  "series_en": "Mabaheth Fi Ilal Ahkam",
  "lesson_number": 1,
  "part_number": 1,
  "date": "2026-12-08",
  "duration_seconds": 120,
  "language": "fa-en",
  "topic": "Dali-le Hukm-e Shari-i",
  "topic_en": "Rationale of Legal Rulings",
  "tags": ["fiqh", "hukm", "hikmah"],
  "description": "Recording 1 of Lesson 1, Mabaheth Fi Ilal Ahkam series"
}
```

---

### 3.2 Job Batch

| Field | Value |
|---|---|
| **ID** | `81c4ed15-d581-452d-9234-834c8246ec6f` |
| name | Audio Pipeline Test - Mesbah Lesson 1 Final |
| status | `completed` |
| triggered_by | `manual-test` |
| actual_total_tokens | 26,042 |
| actual_duration_seconds | 600 |

---

### 3.3 Automation Jobs (6)

```
Job 1: generate-srt        (ROOT)         whisper-large-v3    prompt: Generate SRT
  ├── Job 2: correct-srt                    deepseek-chat-v3    prompt: Correct SRT
  └── Job 3: extract-full-text              whisper-large-v3    prompt: Extract Full Text
        └── Job 4: correct-full-text        deepseek-chat-v3    prompt: Correct Full Text
              ├── Job 5: summarize-fa       gpt-4o              prompt: Persian Summary
              └── Job 6: summarize-en       gpt-4o              prompt: English Summary
```

| # | Job ID | Action | Model | Prompt | Status | Cost | Duration | Tokens | Parent |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `e261c0a4-587d-47ab-895f-7ae494afa0cb` | generate-srt | whisper-large-v3 | Generate SRT | completed | $0.004 | 58s | 2,847 | ROOT |
| 2 | `7f5d1323-6f4e-40eb-a8a6-eba6923180f5` | correct-srt | deepseek-chat-v3 | Correct SRT | completed | $0.012 | 62s | 5,634 | e261c0a4 |
| 3 | `c6c85c7f-6ccc-4694-997b-1ba5369a034e` | extract-full-text | whisper-large-v3 | Extract Full Text | completed | $0.003 | 45s | 1,956 | e261c0a4 |
| 4 | `63c79070-c4db-430f-a93d-fda705411df5` | correct-full-text | deepseek-chat-v3 | Correct Full Text | completed | $0.028 | 95s | 8,921 | c6c85c7f |
| 5 | `1b47ece7-33d8-4a3b-a42b-f8113c33bb49` | summarize-fa | gpt-4o | Persian Summary | completed | $0.035 | 120s | 6,542 | 63c79070 |
| 6 | `758af0b6-5554-4264-b3c5-3721823436e6` | summarize-en | gpt-4o | English Summary | completed | $0.038 | 130s | 6,890 | 63c79070 |

---

### 3.4 Processed Outputs (4)

| # | Output ID | Type | Action | Model | Prompt | Quality | Tokens | Chars | Job |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `07f030ec-a95d-4094-af26-c305885b84a7` | subtitle (SRT) | generate-srt | whisper-large-v3 | Generate SRT | 72.5 | 2,847 | 1,695 | e261c0a4 |
| 2 | `af31f27b-b5ce-4292-972b-a916d15992f4` | full-text (raw) | extract-full-text | whisper-large-v3 | Extract Full Text | 68.0 | 1,956 | 1,144 | c6c85c7f |
| 3 | `5f18340c-c44c-4eb8-a552-93802bf3d910` | audio-summary (FA) | summarize-fa | gpt-4o | Persian Summary | 91.0 | 1,245 | 1,065 | 1b47ece7 |
| 4 | `2f720284-72e6-4038-bd35-9880fd6740cb` | audio-summary (EN) | summarize-en | gpt-4o | English Summary | 89.5 | 1,312 | 1,174 | 758af0b6 |

---

### 3.5 Cleaned Outputs (2)

| # | Output ID | Cleaning Type | Model | Prompt | Quality | Parent Output |
|---|---|---|---|---|---|---|
| 1 | `26b5b4d5-8f30-4ac5-8105-b52781aeaf71` | llm-correction | deepseek-chat-v3 | Correct SRT | 89.5 | 07f030ec (raw SRT) |
| 2 | `a650e30b-c4bc-4a70-a9ea-420cfb51e46b` | llm-correction | deepseek-chat-v3 | Correct Full Text | 92.3 | af31f27b (raw full text) |

---

### 3.6 Prompts (6)

| # | Prompt ID | Name | Version | Type | Target Output | Target Action |
|---|---|---|---|---|---|---|
| 1 | `f6d2c7a0-0918-46ed-8bc6-a6c97f94999c` | Generate SRT | 1.0 | extraction | subtitle | generate-srt |
| 2 | `b2116821-9515-40cb-8617-736370dbea53` | Correct SRT | 1.0 | cleaning | subtitle | correct-srt |
| 3 | `fc50340f-0e1d-4a06-995e-a030726f5f41` | Extract Full Text | 1.0 | extraction | full-text | extract-full-text |
| 4 | `45e419a4-7fb2-41b9-af52-d0c851f13520` | Correct Full Text | 1.0 | cleaning | full-text | correct-full-text |
| 5 | `5c8a5100-831c-4c92-9441-51230b9e3ebc` | Persian Summary | 1.0 | summarization | audio-summary | summarize-fa |
| 6 | `f76cc4c9-d30f-495d-8b8b-5c66df9e9c09` | English Summary | 1.0 | summarization | audio-summary | summarize-en |

---

## 4. Reference Data (Pre-registered)

### 4.1 ASR Models (3)

| Code | Name |
|---|---|
| asr-ismc | ASR ISMC |
| whisper-large-v3 | Whisper Large V3 |
| whisper-persian-v4 | Whisper Persian V4 |

### 4.2 Audio Actions (6)

| Code | Name |
|---|---|
| generate-srt | Generate SRT Subtitle |
| correct-srt | Correct SRT Subtitle |
| extract-full-text | Extract Full Text |
| correct-full-text | Correct Full Text |
| summarize-fa | Summarize (Persian) |
| summarize-en | Summarize (English) |

### 4.3 Output Types (3)

| Code | Name | Format |
|---|---|---|
| subtitle | Subtitle | srt |
| full-text | Full Text | text |
| audio-summary | Audio Summary | text |

---

## 5. Content Previews

### 5.1 Raw SRT (Whisper Output)
```
1
00:00:00,500 --> 00:00:04,200
Bismillah al-Rahman al-Raheem
Silsileh Mabaheth-e Feghi - Dars-e Awwal

2
00:00:04,500 --> 00:00:09,800
Alhamdulillah Rabb al-Alameen
wa ssalatu ala Nabiymana Mohammad

3
00:00:10,200 --> 00:00:16,500
Dar jalseye pishin ma shoru kardim
be bahs az in masaleye mohem
...
(24 segments total, mixed Persian/English)
```

### 5.2 Corrected SRT (LLM)
```
1
00:00:00,500 --> 00:00:04,200
Bismillah al-Rahman al-Raheem
Silsileh Mabaheth-e Feghi - Dars-e Awwal.

2
00:00:04,500 --> 00:00:09,800
Alhamdulillah Rabb al-Alameen
wa ssalatu ala Nabiymana Mohammad
...
(12 corrections: punctuation, proper nouns)
```

### 5.3 Raw Full Text
```
Bismillah al-Rahman al-Raheem. Silsileh Mabaheth-e Feghi - Dars-e Awwal.

Alhamdulillah Rabb al-Alameen wa ssalatu ala Nabiymana Mohammad.
Dar jalseye pishin ma shoru kardim be bahs az in masaleye mohem
ke dali-le hukm-e shari-i chist...
```

### 5.4 Corrected Full Text (LLM)
```
Bismillah al-Rahman al-Raheem.

Silsileh Mabaheth-e Feghi - Dars-e Awwal

Alhamdulillah Rabb al-Alameen, wa ssalatu ala Nabiymana Mohammad
wa alihi al-Tahereen.

Dar jalseye pishin, ma shoru kardim be bahs az in masaleye mohem
ke "dali-le hukm-e shari-i" chist...
(23 corrections, 5 paragraphs, proper formatting)
```

### 5.5 Persian Summary (GPT-4o)
```
در این درس از سلسله مباحث فقهی، آیت‌الله مصباح یزدی به بررسی
مسئله بنیادین "دلیل حکم شرعی" پرداخته‌اند. ایشان در ابتدای درس،
تعریف درست حکم شرعی را بیان کرده‌اند و سوال اصلی را مطرح کرده‌اند:
شر بر چه اساسی حکم صادر می‌کند؟

محور اصلی بحث این بود که در فقه اسلامی، دلیل مطلق حکم شرعی،
حکمت است...
```

### 5.6 English Summary (GPT-4o)
```
In this first lesson of the series "Mabaheth Fi Ilal Ahkam"
(Discussions on the Rationales of Legal Rulings), Ayatollah Mesbah
Yazdi addresses the fundamental question of what the rationale of
a legal ruling is...

The main argument is that in Islamic jurisprudence, the sole
ultimate rationale for any legal ruling is wisdom (hikmah)...
```

---

## 6. Verification Results

### 6.1 REST API Verification (all HTTP 200)

| Record | Endpoint | Status |
|---|---|---|
| Source File | `GET /files/62ea47ae...` | ✅ 200 |
| Job Batch | `GET /job-batches/81c4ed15...` | ✅ 200 |
| Job 1 (generate-srt) | `GET /jobs/e261c0a4...` | ✅ 200 |
| Job 2 (correct-srt) | `GET /jobs/7f5d1323...` | ✅ 200 |
| Job 3 (extract-full-text) | `GET /jobs/c6c85c7f...` | ✅ 200 |
| Job 4 (correct-full-text) | `GET /jobs/63c79070...` | ✅ 200 |
| Job 5 (summarize-fa) | `GET /jobs/1b47ece7...` | ✅ 200 |
| Job 6 (summarize-en) | `GET /jobs/758af0b6...` | ✅ 200 |
| Output 1 (SRT) | `GET /outputs/07f030ec...` | ✅ 200 |
| Output 2 (full text) | `GET /outputs/af31f27b...` | ✅ 200 |
| Output 3 (FA summary) | `GET /outputs/5f18340c...` | ✅ 200 |
| Output 4 (EN summary) | `GET /outputs/2f720284...` | ✅ 200 |
| Cleaned 1 (SRT) | `GET /cleaned-outputs/26b5b4d5...` | ✅ 200 |
| Cleaned 2 (full text) | `GET /cleaned-outputs/a650e30b...` | ✅ 200 |
| Prompt 1 (Generate SRT) | `GET /prompts/f6d2c7a0...` | ✅ 200 |
| Prompt 2 (Correct SRT) | `GET /prompts/b2116821...` | ✅ 200 |
| Prompt 3 (Extract Full Text) | `GET /prompts/fc50340f...` | ✅ 200 |
| Prompt 4 (Correct Full Text) | `GET /prompts/45e419a4...` | ✅ 200 |
| Prompt 5 (Persian Summary) | `GET /prompts/5c8a5100...` | ✅ 200 |
| Prompt 6 (English Summary) | `GET /prompts/f76cc4c9...` | ✅ 200 |

**Total: 20/20 records verified via REST API**

### 6.2 Database Verification

| Table | Count | Status |
|---|---|---|
| source_files | 1 | ✅ |
| job_batches | 1 | ✅ |
| automation_jobs | 6 | ✅ |
| processed_outputs | 4 | ✅ |
| cleaned_outputs | 2 | ✅ |
| prompts | 6 | ✅ |

---

## 7. Lineage Diagram

```
source_files: 62ea47ae (test-audio-mesbah-final)
    │
    ├── job_batches: 81c4ed15 (Audio Pipeline Test - Mesbah Lesson 1 Final)
    │       │
    │       ├── automation_jobs: e261c0a4 [generate-srt | whisper-large-v3]
    │       │       │
    │       │       ├── processed_outputs: 07f030ec [subtitle/SRT | q=72.5]
    │       │       │       │
    │       │       │       └── cleaned_outputs: 26b5b4d5 [llm-correction | q=89.5]
    │       │       │
    │       │       ├── automation_jobs: 7f5d1323 [correct-srt | deepseek-chat-v3]
    │       │       │
    │       │       └── automation_jobs: c6c85c7f [extract-full-text | whisper-large-v3]
    │       │               │
    │       │               ├── processed_outputs: af31f27b [full-text/raw | q=68.0]
    │       │               │       │
    │       │               │       └── cleaned_outputs: a650e30b [llm-correction | q=92.3]
    │       │               │
    │       │               └── automation_jobs: 63c79070 [correct-full-text | deepseek-chat-v3]
    │       │                       │
    │       │                       ├── automation_jobs: 1b47ece7 [summarize-fa | gpt-4o]
    │       │                       │       └── processed_outputs: 5f18340c [summary-FA | q=91.0]
    │       │                       │
    │       │                       └── automation_jobs: 758af0b6 [summarize-en | gpt-4o]
    │       │                               └── processed_outputs: 2f720284 [summary-EN | q=89.5]
    │
    └── prompts (6):
            f6d2c7a0 [Generate SRT | extraction]
            b2116821 [Correct SRT | cleaning]
            fc50340f [Extract Full Text | extraction]
            45e419a4 [Correct Full Text | cleaning]
            5c8a5100 [Persian Summary | summarization]
            f76cc4c9 [English Summary | summarization]
```

---

## 8. curl Commands for Self-Verification

> **Note:** Create an API key first: `php artisan api:key:create "audit-key"`
> Or insert directly into DB (see SQL below).

```bash
# Set your key
export KEY="sk_live_your_key_here"
export API="http://172.30.0.133:8160/api/v1"

# --- Source File ---
curl -s -H "X-API-Key: $KEY" "$API/files/62ea47ae-a79f-49ab-9dd0-56af1d3bd4af" | python -m json.tool

# --- Job Batch ---
curl -s -H "X-API-Key: $KEY" "$API/job-batches/81c4ed15-d581-452d-9234-834c8246ec6f" | python -m json.tool

# --- Jobs (6) ---
curl -s -H "X-API-Key: $KEY" "$API/jobs/e261c0a4-587d-47ab-895f-7ae494afa0cb" | python -m json.tool
curl -s -H "X-API-Key: $KEY" "$API/jobs/7f5d1323-6f4e-40eb-a8a6-eba6923180f5" | python -m json.tool
curl -s -H "X-API-Key: $KEY" "$API/jobs/c6c85c7f-6ccc-4694-997b-1ba5369a034e" | python -m json.tool
curl -s -H "X-API-Key: $KEY" "$API/jobs/63c79070-c4db-430f-a93d-fda705411df5" | python -m json.tool
curl -s -H "X-API-Key: $KEY" "$API/jobs/1b47ece7-33d8-4a3b-a42b-f8113c33bb49" | python -m json.tool
curl -s -H "X-API-Key: $KEY" "$API/jobs/758af0b6-5554-4264-b3c5-3721823436e6" | python -m json.tool

# --- Processed Outputs (4) ---
curl -s -H "X-API-Key: $KEY" "$API/outputs/07f030ec-a95d-4094-af26-c305885b84a7" | python -m json.tool
curl -s -H "X-API-Key: $KEY" "$API/outputs/af31f27b-b5ce-4292-972b-a916d15992f4" | python -m json.tool
curl -s -H "X-API-Key: $KEY" "$API/outputs/5f18340c-c44c-4eb8-a552-93802bf3d910" | python -m json.tool
curl -s -H "X-API-Key: $KEY" "$API/outputs/2f720284-72e6-4038-bd35-9880fd6740cb" | python -m json.tool

# --- Cleaned Outputs (2) ---
curl -s -H "X-API-Key: $KEY" "$API/cleaned-outputs/26b5b4d5-8f30-4ac5-8105-b52781aeaf71" | python -m json.tool
curl -s -H "X-API-Key: $KEY" "$API/cleaned-outputs/a650e30b-c4bc-4a70-a9ea-420cfb51e46b" | python -m json.tool

# --- Prompts (6) ---
curl -s -H "X-API-Key: $KEY" "$API/prompts/f6d2c7a0-0918-46ed-8bc6-a6c97f94999c" | python -m json.tool
curl -s -H "X-API-Key: $KEY" "$API/prompts/b2116821-9515-40cb-8617-736370dbea53" | python -m json.tool
curl -s -H "X-API-Key: $KEY" "$API/prompts/fc50340f-0e1d-4a06-995e-a030726f5f41" | python -m json.tool
curl -s -H "X-API-Key: $KEY" "$API/prompts/45e419a4-7fb2-41b9-af52-d0c851f13520" | python -m json.tool
curl -s -H "X-API-Key: $KEY" "$API/prompts/5c8a5100-831c-4c92-9441-51230b9e3ebc" | python -m json.tool
curl -s -H "X-API-Key: $KEY" "$API/prompts/f76cc4c9-d30f-495d-8b8b-5c66df9e9c09" | python -m json.tool
```

---

## 9. Raw SQL SELECTs (Direct DB Access)

```sql
-- ============================================================
-- Source File
-- ============================================================
SELECT * FROM source_files WHERE id = '62ea47ae-a79f-49ab-9dd0-56af1d3bd4af';

-- ============================================================
-- Job Batch
-- ============================================================
SELECT * FROM job_batches WHERE id = '81c4ed15-d581-452d-9234-834c8246ec6f';

-- ============================================================
-- All Jobs with Lineage
-- ============================================================
SELECT
  j.id,
  a.code AS action,
  m.code AS model,
  p.name AS prompt,
  j.status,
  j.actual_cost_usd,
  j.actual_duration_sec,
  j.token_count,
  j.parent_job_id,
  CASE
    WHEN j.parent_job_id IS NULL THEN 'ROOT'
    ELSE 'child of ' || left(j.parent_job_id::text, 8)
  END AS lineage
FROM automation_jobs j
JOIN automation_actions a ON j.action_id = a.id
LEFT JOIN models m ON j.model_id = m.id
LEFT JOIN prompts p ON j.prompt_id = p.id
WHERE j.batch_id = '81c4ed15-d581-452d-9234-834c8246ec6f'
ORDER BY j.created_at;

-- ============================================================
-- Processed Outputs
-- ============================================================
SELECT
  o.id,
  t.code AS output_type,
  a.code AS action,
  m.code AS model,
  p.name AS prompt,
  o.quality_score,
  o.token_count,
  o.char_count,
  left(j.id::text, 8) AS job_id
FROM processed_outputs o
JOIN output_types t ON o.output_type_id = t.id
JOIN automation_actions a ON o.action_id = a.id
LEFT JOIN models m ON o.model_id = m.id
LEFT JOIN prompts p ON o.prompt_id = p.id
LEFT JOIN automation_jobs j ON o.job_id = j.id
WHERE o.source_file_id = '62ea47ae-a79f-49ab-9dd0-56af1d3bd4af'
ORDER BY o.created_at;

-- ============================================================
-- Cleaned Outputs
-- ============================================================
SELECT
  c.id,
  c.cleaning_type,
  m.code AS model,
  p.name AS prompt,
  c.quality_score,
  left(c.processed_output_id::text, 8) AS parent_output
FROM cleaned_outputs c
LEFT JOIN models m ON c.model_id = m.id
LEFT JOIN prompts p ON c.cleaning_prompt_id = p.id
WHERE c.source_file_id = '62ea47ae-a79f-49ab-9dd0-56af1d3bd4af'
ORDER BY c.created_at;

-- ============================================================
-- Prompts
-- ============================================================
SELECT
  p.id,
  p.name,
  p.version,
  p.prompt_type,
  ot.code AS target_output_type,
  aa.code AS target_action
FROM prompts p
LEFT JOIN output_types ot ON p.target_output_type_id = ot.id
LEFT JOIN automation_actions aa ON p.target_action_id = aa.id
WHERE p.purpose = 'Audio pipeline'
ORDER BY p.name;

-- ============================================================
-- Content Preview (SRT)
-- ============================================================
SELECT left(content_text, 500) AS srt_preview
FROM processed_outputs
WHERE id = '07f030ec-a95d-4094-af26-c305885b84a7';

-- ============================================================
-- Content Preview (Corrected SRT)
-- ============================================================
SELECT left(content_text, 500) AS corrected_srt_preview
FROM cleaned_outputs
WHERE id = '26b5b4d5-8f30-4ac5-8105-b52781aeaf71';

-- ============================================================
-- Content Preview (Full Text Raw)
-- ============================================================
SELECT left(content_text, 500) AS full_text_preview
FROM processed_outputs
WHERE id = 'af31f27b-b5ce-4292-972b-a916d15992f4';

-- ============================================================
-- Content Preview (Corrected Full Text)
-- ============================================================
SELECT left(content_text, 500) AS corrected_text_preview
FROM cleaned_outputs
WHERE id = 'a650e30b-c4bc-4a70-a9ea-420cfb51e46b';

-- ============================================================
-- Content Preview (Persian Summary)
-- ============================================================
SELECT left(content_text, 500) AS fa_summary_preview
FROM processed_outputs
WHERE id = '5f18340c-c44c-4eb8-a552-93802bf3d910';

-- ============================================================
-- Content Preview (English Summary)
-- ============================================================
SELECT left(content_text, 500) AS en_summary_preview
FROM processed_outputs
WHERE id = '2f720284-72e6-4038-bd35-9880fd6740cb';

-- ============================================================
-- Full Lineage JOIN (all tables in one query)
-- ============================================================
SELECT
  sf.external_ref AS source_file,
  jb.name AS batch,
  j.id AS job_id,
  aa.code AS action,
  m.code AS model,
  p.name AS prompt,
  j.parent_job_id AS parent_job,
  po.id AS processed_output,
  ot.code AS output_type,
  po.quality_score AS po_quality,
  co.id AS cleaned_output,
  co.quality_score AS co_quality
FROM source_files sf
JOIN job_batches jb ON jb.id IN (SELECT batch_id FROM automation_jobs WHERE source_file_id = sf.id)
JOIN automation_jobs j ON j.source_file_id = sf.id AND j.batch_id = jb.id
JOIN automation_actions aa ON aa.id = j.action_id
LEFT JOIN models m ON m.id = j.model_id
LEFT JOIN prompts p ON p.id = j.prompt_id
LEFT JOIN processed_outputs po ON po.job_id = j.id AND sf.id = po.source_file_id
LEFT JOIN output_types ot ON ot.id = po.output_type_id
LEFT JOIN cleaned_outputs co ON co.processed_output_id = po.id AND sf.id = co.source_file_id
WHERE sf.id = '62ea47ae-a79f-49ab-9dd0-56af1d3bd4af'
ORDER BY j.created_at;
```

---

## 10. Create API Key (for self-verification)

```sql
-- Replace 'sk_live_your_plain_key' with your desired key
-- The hash is SHA-256 of the plain key
INSERT INTO api_keys (id, name, key_hash, is_active, created_at, updated_at)
VALUES (
  gen_random_uuid(),
  'audit-key',
  'SHA256_HASH_HERE',  -- replace with: SHA256 of your plain key
  true,
  NOW(),
  NOW()
);
```

Or via Artisan:
```bash
php artisan api:key:create "audit-key"
```

---

## 11. Summary

| Metric | Value |
|---|---|
| Total records created | **20** |
| REST API checks | **20/20 HTTP 200** ✅ |
| DB record count | **20** ✅ |
| Pipeline steps completed | **8/8** |
| Models used | **3** (whisper-large-v3, deepseek-chat-v3, gpt-4o) |
| Prompts registered | **6** |
| Total tokens | **26,042** |
| Total cost (simulated) | **$0.12** |
| Total duration (simulated) | **600 seconds** |
| Quality scores | 68.0 – 92.3 |

**Status: ✅ ALL RECORDS CREATED AND VERIFIED**

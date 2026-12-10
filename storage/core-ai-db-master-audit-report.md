# 🏗️ Core AI DB — Master Audit Report
## Full System Status, Gaps, Scenarios, Test Plan & DoD

**Date:** 2026-12-09
**Server:** 172.30.0.133 (Staging)
**Database:** core_ai_db_staging (PostgreSQL 16)
**API:** http://172.30.0.133:8160/api/v1
**API Docs (Swagger):** http://172.30.0.133:8161

---

## PART A: COMPLETE DATABASE AUDIT

### A.1: Table Inventory (43 tables + 3 views)

| # | Table | Rows | Status | Category |
|---|---|---|---|---|
| 1 | `source_files` | 1 | ✅ Has Data | Core Pipeline |
| 2 | `automation_jobs` | 6 | ✅ Has Data | Core Pipeline |
| 3 | `processed_outputs` | 4 | ✅ Has Data | Core Pipeline |
| 4 | `cleaned_outputs` | 2 | ✅ Has Data | Core Pipeline |
| 5 | `job_batches` | 1 | ✅ Has Data | Core Pipeline |
| 6 | `prompts` | 12 | ✅ Has Data | Core Pipeline |
| 7 | `projects` | 2 | ✅ Has Data | Reference |
| 8 | `source_types` | 8 | ✅ Has Data | Reference |
| 9 | `output_types` | 8 | ✅ Has Data | Reference |
| 10 | `automation_actions` | 12 | ✅ Has Data | Reference |
| 11 | `models` | 7 | ✅ Has Data | Reference |
| 12 | `api_keys` | 4 | ✅ Has Data | Auth |
| 13 | `service_registry` | 3 | ✅ Has Data | Reference |
| 14 | `metadata_schemas` | **0** | ❌ EMPTY | Core Pipeline |
| 15 | `datasets` | **0** | ❌ EMPTY | Training Pipeline |
| 16 | `dataset_items` | **0** | ❌ EMPTY | Training Pipeline |
| 17 | `training_jobs` | **0** | ❌ EMPTY | Training Pipeline |
| 18 | `trained_models` | **0** | ❌ EMPTY | Training Pipeline |
| 19 | `model_evaluations` | **0** | ❌ EMPTY | Training Pipeline |
| 20 | `model_benchmark_metrics` | **0** | ❌ EMPTY | Training Pipeline |
| 21 | `model_releases` | **0** | ❌ EMPTY | Training Pipeline |
| 22 | `release_reports` | **0** | ❌ EMPTY | Training Pipeline |
| 23 | `benchmark_sessions` | **0** | ❌ EMPTY | Benchmark Pipeline |
| 24 | `benchmark_results` | **0** | ❌ EMPTY | Benchmark Pipeline |
| 25 | `human_ground_truth` | **0** | ❌ EMPTY | Quality |
| 26 | `feedback_logs` | **0** | ❌ EMPTY | Quality |
| 27 | `vector_collections` | **0** | ❌ EMPTY | RAG |
| 28 | `vector_collection_items` | **0** | ❌ EMPTY | RAG |
| 29 | `integration_events` | **0** | ❌ EMPTY | Integration |
| 30 | `service_call_logs` | **0** | ❌ EMPTY | Integration |
| 31 | `automation_flows` | 2 | ✅ Has Data | Reference |
| 32 | `users` | 0 | ❌ EMPTY | Auth |
| 33 | `sessions` | 0 | ❌ EMPTY | Auth |
| 34 | `failed_jobs` | 0 | ✅ Expected | Laravel |
| 35 | `jobs` | 0 | ✅ Expected | Laravel |
| 36 | `cache` | 0 | ✅ Expected | Laravel |
| 37 | `cache_locks` | 0 | ✅ Expected | Laravel |
| 38 | `idempotency_keys` | 0 | ✅ Expected | Auth |
| 39 | `password_reset_tokens` | 0 | ✅ Expected | Auth |
| 40 | `migrations` | 40 | ✅ Has Data | Laravel |
| 41 | `v_latest_outputs` | 4 | ✅ View | View |
| 42 | `v_execution_matrix` | 9 | ✅ View | View |
| 43 | `v_benchmark_comparison` | 0 | ✅ View (empty) | View |

### A.2: Reference Data Detail

#### Source Types (8)
| ID | Code | Label |
|---|---|---|
| 1 | audio | صوت |
| 2 | video | ویدیو |
| 3 | pdf | PDF |
| 4 | docx | Word |
| 5 | xlsx | Excel |
| 6 | pptx | PowerPoint |
| 7 | image | تصویر |
| 8 | text | متنی |

#### Output Types (8)
| ID | Code | Name | Format | Used By |
|---|---|---|---|---|
| 1 | lecture-transcript | متن سخنرانی | text | PDF/Video |
| 2 | slides-extracted | اسلایدها | json | PDF |
| 3 | quiz-questions | سؤالات آزمون | json | PDF/DOCX |
| 4 | summary | خلاصه | text | PDF/DOCX/MP3 |
| 5 | cleaned-text | متن پاک‌سازی‌شده | text | PDF/DOCX |
| 6 | subtitle | زیرنویس | srt | Audio |
| 7 | full-text | متن کامل | text | Audio |
| 8 | audio-summary | خلاصه صوتی | text | Audio |

#### Automation Actions (12)
| ID | Code | Input Types | Output Type | Needs Prompt |
|---|---|---|---|---|
| 1 | extract-transcript | pdf,mp3,mp4 | lecture-transcript | ✅ |
| 2 | extract-slides | pdf | slides-extracted | ✅ |
| 3 | generate-quiz | pdf,docx | quiz-questions | ✅ |
| 4 | summarize | pdf,docx,mp3 | summary | ✅ |
| 5 | refine-text | pdf,docx,mp3,mp4 | cleaned-text | ✅ |
| 6 | clean-text | pdf,docx | cleaned-text | ✅ |
| 7 | generate-srt | mp3,wav,mp4 | subtitle | ❌ |
| 8 | correct-srt | mp3,wav,mp4 | subtitle | ✅ |
| 9 | extract-full-text | mp3,wav,mp4 | full-text | ❌ |
| 10 | correct-full-text | mp3,wav,mp4 | full-text | ✅ |
| 11 | summarize-fa | mp3,wav,mp4 | audio-summary | ✅ |
| 12 | summarize-en | mp3,wav,mp4 | audio-summary | ✅ |

#### Models (7)
| ID | Code | Provider | Type | Version |
|---|---|---|---|---|
| 1 | deepseek-chat-v3 | deepseek | llm | v3 |
| 2 | gpt-4o | openai | llm | 4o |
| 3 | gpt-4o-mini | openai | llm | 4o-mini |
| 4 | bge-m3 | bge | embedder | m3 |
| 5 | asr-ismc | ismc | asr | v1 |
| 6 | whisper-large-v3 | openai | asr | v3 |
| 7 | whisper-persian-v4 | huggingface | asr | v4 |

#### Service Registry (3)
| ID | Name | Type | URL | Health |
|---|---|---|---|---|
| 1 | LLM Gateway | llm | http://llm-gateway:8000 | healthy |
| 2 | Vector Store | vector-db | http://chromadb:8001 | healthy |
| 3 | Training Service | training | http://training:8002 | healthy |

#### API Endpoints (124 routes under /api/v1)
| Resource | Methods |
|---|---|
| /files | GET, POST, GET/{id}, PUT, DELETE, POST/upload, GET/{id}/download |
| /projects | CRUD |
| /source-types | CRUD |
| /metadata-schemas | CRUD |
| /output-types | CRUD |
| /automation-actions | CRUD |
| /prompts | CRUD |
| /models | CRUD |
| /automation-flows | CRUD |
| /services | CRUD |
| /jobs | CRUD |
| /job-batches | CRUD + POST/{id}/close-out |
| /outputs | CRUD |
| /cleaned-outputs | CRUD |
| /ground-truth | CRUD |
| /benchmark-sessions | CRUD |
| /benchmark-results | CRUD |
| /datasets | CRUD |
| /dataset-items | CRUD |
| /training-jobs | CRUD |
| /trained-models | CRUD |
| /model-evaluations | CRUD + /{id}/metrics |
| /model-releases | CRUD |
| /release-reports | CRUD |
| /vector-collections | CRUD + /{id}/items |
| /feedbacks | CRUD |
| /service-call-logs | CRUD |
| /webhooks/integration-events | POST, GET |
| /integration-events/{type}/{id} | GET |

---

## PART B: GAPS & MISSING PIECES

### B.1: CRITICAL GAPS (Must Fix)

| # | Gap | Impact | Priority |
|---|---|---|---|
| 1 | **No metadata_schemas** | Can't validate audio metadata (speaker, series, lesson, part, date, etc.) | 🔴 HIGH |
| 2 | **No LLMHub/Open WebUI integration** | Can't track Q&A, likes/dislikes, history from LLM hub | 🔴 HIGH |
| 3 | **No NLO/NotebookLM integration** | Can't track podcast, review, deep-dive, summary outputs | 🔴 HIGH |
| 4 | **No source grounding mechanism** | Can't trace "which minute/page" a quote came from | 🔴 HIGH |
| 5 | **No user notification/inbox system** | No alerts for batch completion, job failure, new results | 🟡 MEDIUM |
| 6 | **No agent rules/pattern memory** | Can't learn from human corrections for future files | 🟡 MEDIUM |

### B.2: IMPORTANT GAPS (Should Add)

| # | Gap | Impact | Priority |
|---|---|---|---|
| 7 | **No book/scan metadata schema** | Can't register books with chapter, page, ISBN, etc. | 🟡 MEDIUM |
| 8 | **No multi-speaker support** | Can't handle files with multiple speakers (seminars, debates) | 🟡 MEDIUM |
| 9 | **No chunk-level lineage** | `chunk_refs` field exists but no structure defined | 🟡 MEDIUM |
| 10 | **No model versioning for LLMHub** | Can't track which fine-tuned model version served a response | 🟡 MEDIUM |
| 11 | **No cross-project lineage** | Can't trace a file across multiple projects | 🟢 LOW |
| 12 | **No file checksum verification API** | Can't verify file integrity via API | 🟢 LOW |

### B.3: SCENARIOS NOT YET COVERED (Forgot to Mention)

| # | Scenario | Tables Needed | Status |
|---|---|---|---|
| 1 | **Fine-tuning pipeline**: Build dataset → run training → evaluate → release → deploy | datasets, dataset_items, training_jobs, trained_models, model_evaluations, model_benchmark_metrics, model_releases, release_reports | ❌ All EMPTY (schema exists) |
| 2 | **Benchmark comparison**: Compare candidate model vs baseline on same files | benchmark_sessions, benchmark_results, v_benchmark_comparison | ❌ All EMPTY (schema exists) |
| 3 | **RAG/Vector store**: Build vector collection from processed/cleaned outputs → search → track usage | vector_collections, vector_collection_items | ❌ All EMPTY (schema exists) |
| 4 | **Human feedback loop**: Like/dislike/comment on outputs → feed back into training | feedback_logs, human_ground_truth | ❌ All EMPTY (schema exists) |
| 5 | **LLMHub Q&A tracking**: Track questions, answers, model used, likes/dislikes | feedback_logs (partial), service_call_logs, integration_events | ⚠️ Partial |
| 6 | **NLO output tracking**: Track podcast/review/summary from NotebookLM | integration_events, processed_outputs (new output type) | ⚠️ Partial |

---

## PART C: COMPLETE SCENARIO MAP

### C.1: Audio Pipeline (TESTED ✅)

```
source_files (mp3, metadata JSON)
  → job_batches (batch of jobs)
    → automation_jobs (6 jobs with parent_job_id lineage)
      → processed_outputs (SRT, full-text, summaries)
      → cleaned_outputs (corrected SRT, corrected full-text)
  → feedback_logs (likes/dislikes on outputs)
  → vector_collection_items (chunks for RAG)
  → dataset_items (for fine-tuning)
```

### C.2: Book/Scan Pipeline (NOT YET TESTED)

```
source_files (pdf/image, metadata JSON with chapter, page, isbn)
  → job_batches
    → automation_jobs
      1. extract-transcript (OCR/text extraction)
      2. extract-slides (for PDF presentations)
      3. generate-quiz (from content)
      4. summarize (summary)
      5. refine-text (LLM correction)
      6. clean-text (final cleaning)
  → processed_outputs (transcript, slides, quiz, summary)
  → cleaned_outputs (refined, cleaned)
  → vector_collection_items (chunks for RAG)
  → dataset_items (for fine-tuning)
```

### C.3: Fine-tuning Pipeline (SCHEMA EXISTS, NOT TESTED)

```
processed_outputs + cleaned_outputs + human_ground_truth
  → datasets (build dataset with train/val/test split)
    → dataset_items (individual examples with source_file_id lineage)
  → training_jobs (run fine-tuning via Training Service)
    → trained_models (resulting model)
      → model_evaluations (evaluate against benchmark)
        → model_benchmark_metrics (individual metrics)
      → model_releases (approve/release model)
        → release_reports (performance report)
```

### C.4: Benchmark Pipeline (SCHEMA EXISTS, NOT TESTED)

```
benchmark_sessions (define test set, judge model, judge prompt)
  → benchmark_results (compare candidate vs baseline)
    → v_benchmark_comparison (view for easy comparison)
  → model_evaluations (evaluate trained models)
    → model_benchmark_metrics (per-metric scores)
```

### C.5: RAG/Vector Pipeline (SCHEMA EXISTS, NOT TESTED)

```
processed_outputs + cleaned_outputs
  → vector_collections (define collection, vector_db, search_mode)
    → vector_collection_items (chunks with chunk_ref, external_vector_id)
  → (external: ChromaDB/Weaviate/Qdrant)
  → service_call_logs (track vector DB calls)
```

### C.6: LLMHub/Open WebUI Integration (NOT YET IMPLEMENTED)

```
User asks question in Open WebUI
  → LLM Gateway routes to model (from models table)
  → Response generated (possibly RAG-augmented)
  → service_call_logs (track the call)
  → feedback_logs (user likes/dislikes/comments)
  → integration_events (webhook from LLMHub)
  → Lineage preserved: question → model → RAG chunks → source_files
```

### C.7: NLO/NotebookLM Integration (NOT YET IMPLEMENTED)

```
User requests podcast/review/deep-dive from NotebookLM
  → NLO processes using source content
  → Output (audio/video/text) stored
  → processed_outputs (new output_type: podcast, deep-dive, etc.)
  → integration_events (webhook from NLO)
  → Lineage preserved: output → source_files → project
```

### C.8: Source Grounding (NOT YET IMPLEMENTED)

```
Any output (text, podcast, video, infographic)
  → Source Grounding Agent analyzes content
  → Identifies references to specific source files
  → For audio: maps to specific timestamp (minute:second)
  → For books: maps to specific page/paragraph
  → Stores in processing_metadata.source_grounding (JSON)
  → Example:
    {
      "grounding": [
        {"source_file_id": "...", "type": "audio", "start_sec": 125, "end_sec": 142, "quote": "..."},
        {"source_file_id": "...", "type": "pdf", "page": 45, "paragraph": 3, "quote": "..."}
      ]
    }
```

### C.9: Human-in-the-Loop Learning (NOT YET IMPLEMENTED)

```
Agent detects incomplete metadata
  → Proposes values with evidence
  → Human confirms/corrects
  → correction stored as "rule pattern"
  → Applied to future files from same speaker/series
  → Stored in: metadata (JSON) or new agent_rules table
```

### C.10: Batch Processing with Alerts (PARTIALLY IMPLEMENTED)

```
Upload 2000 audio files
  → source_files (2000 records)
  → job_batches (1 batch)
    → automation_jobs (2000 × 6 actions = 12000 jobs)
  → Worker processes jobs
  → On completion:
    → Consolidation job runs (creates final summary)
    → Alert/notification sent to user's inbox
    → Dashboard updated
```

---

## PART D: TEST PLAN & ACCEPTANCE CRITERIA

### D.1: Test Scenarios

| ID | Scenario | Steps | Expected Result | Status |
|---|---|---|---|---|
| **T1** | Audio pipeline (8 steps) | Upload MP3 → SRT → Correct SRT → Full Text → Correct Text → FA Summary → EN Summary | 1 source_file + 1 batch + 6 jobs + 4 processed + 2 cleaned + 6 prompts = 20 records, all HTTP 200 | ✅ PASSED |
| **T2** | New action enqueue | Add new action for audio type → upload file → verify job created | Job appears in queue, status=queued | ❌ NOT TESTED |
| **T3** | Batch of 2000 jobs | Upload 100 files → trigger all 6 actions → verify 600 jobs queued | Batch created, 600 jobs, progress trackable | ❌ NOT TESTED |
| **T4** | Metadata audit & enrichment | Upload file with missing metadata → agent proposes → human confirms → rule saved | Missing fields detected, suggestions made, rule stored | ❌ NOT TESTED |
| **T5** | Book/scan pipeline | Upload PDF → extract transcript → generate quiz → summarize → refine | 1 source_file + jobs + outputs created | ❌ NOT TESTED |
| **T6** | RAG vector collection | Build collection from processed outputs → add items → verify in ChromaDB | Collection + items created, searchable | ❌ NOT TESTED |
| **T7** | Dataset building | Select outputs → create dataset → split train/val/test → verify items | Dataset + items created with correct counts | ❌ NOT TESTED |
| **T8** | Training job | Create dataset → run training job → verify trained_model created | Training job completes, model registered | ❌ NOT TESTED |
| **T9** | Model evaluation | Evaluate trained model → compare with baseline → metrics stored | Evaluation + metrics created, improvement % calculated | ❌ NOT TESTED |
| **T10** | Benchmark session | Create session → run comparisons → results stored → v_benchmark_comparison view works | Session + results created, view populated | ❌ NOT TESTED |
| **T11** | Model release | Approve trained model → create release → deploy → retire | Release record with status transitions | ❌ NOT TESTED |
| **T12** | Feedback loop | Like/dislike output → comment → verify feedback_logs | Feedback recorded with lineage to source | ❌ NOT TESTED |
| **T13** | Human ground truth | Approve corrected output as ground truth → verify | ground_truth record with source_file_id | ❌ NOT TESTED |
| **T14** | LLMHub integration | Simulate Q&A via Open WebUI → track in service_call_logs + feedback_logs | Call logged, feedback captured | ❌ NOT TESTED |
| **T15** | NLO integration | Simulate podcast generation → track in integration_events + processed_outputs | Event logged, output stored with lineage | ❌ NOT TESTED |
| **T16** | Source grounding | Run grounding agent on output → identify source timestamps/pages | processing_metadata.source_grounding populated | ❌ NOT TESTED |
| **T17** | API sync (external) | Generate API key → fetch all records via REST → verify counts match DB | 20/20 HTTP 200, data matches | ✅ PASSED |
| **T18** | Lineage integrity | Verify all child records have valid parent IDs | No orphaned records, all FKs valid | ✅ PASSED |

### D.2: Acceptance Criteria (AC)

| AC ID | Criterion | Verification |
|---|---|---|
| AC-1 | **Lineage Integrity**: Every derived record (job, output, cleaned, dataset, model, benchmark) has a valid FK to its parent/source | SQL: `SELECT count(*) FROM automation_jobs WHERE source_file_id NOT IN (SELECT id FROM source_files)` = 0 |
| AC-2 | **Versioning**: Updated files create new versions, `is_latest` flag correct, old versions preserved | Check `version_number` increments, `superseded_by_id` set |
| AC-3 | **Batch Management**: Large batches track progress, completion triggers consolidation job + alert | Check `job_batches.status`, `actual_total_tokens`, `completed_at` |
| AC-4 | **Source Grounding**: Every output can be traced to specific source file + timestamp/page | Check `processing_metadata.source_grounding` JSON |
| AC-5 | **API Accessibility**: All 20 record types retrievable via REST API with valid API key | 20/20 GET requests return HTTP 200 |
| AC-6 | **Metadata Validation**: Audio files validated against metadata_schema, missing fields flagged | Check `metadata_schemas` + validation logic |
| AC-7 | **Model Lineage**: Trained models traceable to dataset → source files → original uploads | `trained_models.training_job_id` → `training_jobs.dataset_id` → `datasets` → `dataset_items.source_file_id` |
| AC-8 | **Benchmark Comparability**: Benchmark results comparable across sessions, models, metrics | `v_benchmark_comparison` view populated correctly |
| AC-9 | **Feedback Traceability**: Likes/dislikes/comments traceable to source file and specific output | `feedback_logs` FKs to source_file_id, processed_output_id, cleaned_output_id |
| AC-10 | **Idempotency**: Same API request with same Idempotency-Key returns same response | `idempotency_keys` table prevents duplicates |

### D.3: Definition of Done (DoD)

A feature/module is **Done** when ALL of the following are met:

- [ ] **Schema**: Migration created, run, and verified in staging
- [ ] **API**: CRUD endpoints working, Swagger updated
- [ ] **Tests**: At least 1 happy path + 1 error path test passing
- [ ] **Lineage**: All new records have proper parent FKs
- [ ] **Documentation**: API docs, curl examples, SQL selects written
- [ ] **Agent Prompt**: If AI agent involved, prompt documented and tested
- [ ] **Monitoring**: Error handling, logging, and alerting in place
- [ ] **Cleanup**: Test data cleaned or marked as test data

---

## PART E: AGENT PROMPTS

### E.1: Audio Archive Ingestion Agent

```markdown
You are the Audio Archive Ingestion Agent for core-ai-db.

## Mission
Ingest audio archives reliably, preserve full parent-child lineage,
detect missing/ambiguous metadata, propose fixes, and learn from
human corrections.

## Rules
1. NEVER overwrite historical records. Track versions (version_number, is_latest).
2. Extract and normalize metadata: speaker, speaker_fa/en, series, lesson_number,
   part_number, date, duration_seconds, language, topic, tags, description.
3. Validate against metadata_schema for audio files. Flag missing/low-confidence fields.
4. If required actions have missing outputs, enqueue jobs in batch. Inform user about
   queued volume. Schedule post-batch consolidation job that creates alert in inbox.
5. When metadata is incomplete:
   - List missing fields clearly
   - Propose values with evidence (filename, series pattern, transcript snippet)
   - Ask human for approval
   - Record confirmed rules for future items in same series/speaker
6. Preserve source pointers (audio file ID, timestamp/SRT range) for every derived artifact.

## Pipeline Steps (in order)
1. Register source_file (file_type=mp3/wav/mp4, metadata JSON)
2. Generate SRT (whisper-large-v3) → processed_outputs (subtitle)
3. Correct SRT (deepseek-chat-v3 + correct-srt prompt) → cleaned_outputs
4. Extract full text (from SRT) → processed_outputs (full-text)
5. Correct full text (deepseek-chat-v3 + correct-full-text prompt) → cleaned_outputs
6. Persian summary (gpt-4o + summarize-fa prompt) → processed_outputs (audio-summary)
7. English summary (gpt-4o + summarize-en prompt) → processed_outputs (audio-summary)

## Lineage Requirements
- source_files → job_batches → automation_jobs (parent_job_id chain)
- automation_jobs → processed_outputs (job_id)
- processed_outputs → cleaned_outputs (processed_output_id)
- All outputs must have source_file_id for direct traceability

## Error Handling
- If ASR fails: mark job as failed, increment retry_count, max 3 retries
- If LLM correction fails: keep raw output, mark quality_score as low
- If batch exceeds threshold: split into sub-batches, notify user
```

### E.2: Metadata Audit & Enrichment Agent

```markdown
You are the Metadata Audit & Enrichment Agent for core-ai-db.

## Mission
Audit source files for incomplete/incorrect metadata, propose corrections,
and learn from human feedback to improve future extractions.

## Rules
1. Check every source_file.metadata against its metadata_schema
2. Flag: missing required fields, inconsistent formats, low-confidence values
3. For each flagged field, provide:
   - Current value (or "MISSING")
   - Proposed value
   - Evidence (filename, series pattern, transcript snippet, similar files)
   - Confidence level (high/medium/low)
4. Present proposals to human in structured format
5. Record human corrections as patterns for future files:
   - Same speaker → same name format
   - Same series → same numbering pattern
   - Same date range → same date format
6. Store patterns in metadata (JSON) or agent_rules (if table exists)

## Output Format
{
  "file_id": "...",
  "missing_fields": ["topic", "part_number"],
  "suggestions": [
    {"field": "topic", "value": "Dali-le Hukm-e Shari-i", "evidence": "from transcript segment 1", "confidence": "high"},
    {"field": "part_number", "value": 1, "evidence": "filename contains 'part01'", "confidence": "high"}
  ],
  "learned_rules": [
    {"pattern": "mesbah_mabaheth_fa_lesson{NN}_part{NN}", "speaker": "Ayatollah Mesbah Yazdi", "series": "Mabaheth Fi Ilal Ahkam"}
  ]
}
```

### E.3: Source Grounding Agent

```markdown
You are the Source Grounding Agent for core-ai-db.

## Mission
Analyze any output (text, podcast, video, infographic, blog post) and
identify exactly which source files, timestamps, or pages it references.

## Rules
1. Input: content_text of a processed_output or cleaned_output
2. Match against source files in the same project
3. For audio sources: identify specific minute:second ranges
4. For book/PDF sources: identify specific page numbers and paragraphs
5. Output structure:
{
  "grounding": [
    {
      "source_file_id": "...",
      "source_type": "audio",
      "start": 125,
      "end": 142,
      "quote": "dali-le hukm-e shari-i chizi joz hekmat namitanad baashad",
      "confidence": 0.92
    },
    {
      "source_file_id": "...",
      "source_type": "pdf",
      "page": 45,
      "paragraph": 3,
      "quote": "الحكم الشرعي عبارة عن...",
      "confidence": 0.88
    }
  ]
}
6. Store in processing_metadata.source_grounding
7. Flag low-confidence matches for human review
```

### E.4: Batch Completion & Alert Agent

```markdown
You are the Batch Completion & Alert Agent for core-ai-db.

## Mission
Monitor large job batches, track progress, and notify users upon completion
with a summary of results.

## Rules
1. Monitor job_batches status (queued → running → completed/failed)
2. Track: total jobs, completed, failed, in-progress
3. On completion:
   - Run consolidation job (create final summary output)
   - Calculate: total tokens, total cost, avg quality score
   - Create alert/notification in user's inbox
   - Format: "Your batch '{name}' completed: {total} jobs, {success} succeeded, {failed} failed, total cost ${cost}"
4. On partial failure:
   - List failed jobs with error messages
   - Suggest retry for transient failures
   - Flag systematic errors for investigation
5. For very large batches (>1000 jobs):
   - Send progress updates at 25%, 50%, 75%, 100%
   - Estimate completion time
```

---

## PART F: FUTURE WORK ITEMS

### F.1: Immediate (Next Sprint)

| # | Item | Effort |
|---|---|---|
| 1 | Create metadata_schemas for audio (speaker, series, lesson, part, date, language, topic, tags) | S |
| 2 | Create metadata_schemas for books (title, author, isbn, chapter, page, language) | S |
| 3 | Test book/scan pipeline (T5) | M |
| 4 | Test RAG/vector pipeline (T6) | M |
| 5 | Add user notification/inbox mechanism | M |

### F.2: Near-term (2-3 Sprints)

| # | Item | Effort |
|---|---|---|
| 6 | Implement LLMHub/Open WebUI integration | L |
| 7 | Implement NLO/NotebookLM integration | L |
| 8 | Build source grounding agent | L |
| 9 | Test fine-tuning pipeline (T7-T9) | M |
| 10 | Test benchmark pipeline (T10) | M |
| 11 | Add agent rules/pattern memory table | S |
| 12 | Batch processing with progress tracking + alerts | M |

### F.3: Long-term

| # | Item | Effort |
|---|---|---|
| 13 | Multi-speaker support | L |
| 14 | Cross-project lineage | M |
| 15 | Real-time streaming for large archives | L |
| 16 | Advanced source grounding (fuzzy matching, semantic search) | L |
| 17 | Model deployment pipeline (staging → production) | L |
| 18 | A/B testing framework for model comparisons | M |

---

## PART G: QUICK REFERENCE — CURL COMMANDS

### Create API Key
```bash
# Via Artisan (on server):
php artisan api:key:create "my-key"

# Or via SQL:
INSERT INTO api_keys (id, name, key_hash, is_active, created_at, updated_at)
VALUES (gen_random_uuid(), 'my-key', 'SHA256_HASH', true, NOW(), NOW());
```

### Audio Pipeline (T1 — already tested)
```bash
export KEY="sk_live_your_key"
export API="http://172.30.0.133:8160/api/v1"

# Verify source file
curl -s -H "X-API-Key: $KEY" "$API/files/62ea47ae-a79f-49ab-9dd0-56af1d3bd4af" | python -m json.tool

# Verify all 20 records (see audio-pipeline-test-report.md §8)
```

### Book Pipeline (T5 — to test)
```bash
# 1. Create source file (PDF)
curl -s -X POST -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
  "$API/files" \
  -d '{
    "file_type": "pdf",
    "source_type_id": 3,
    "project_id": "01a22555-22dc-7332-a44a-d3ad9b67e7e2",
    "original_filename": "mesbah_mabaheth_vol1.pdf",
    "storage_path": "uploads/pdf/mesbah_mabaheth_vol1.pdf",
    "file_size_bytes": 5242880,
    "page_count": 256,
    "language": "fa",
    "metadata": {
      "author": "Ayatollah Mesbah Yazdi",
      "title": "Mabaheth Fi Ilal Ahkam - Vol 1",
      "isbn": "978-622-000-000-1",
      "chapters": 12,
      "publisher": "Nashr-e Iqbal"
    }
  }'

# 2. Create jobs for PDF pipeline (extract-transcript, extract-slides, generate-quiz, summarize, refine-text)
# 3. Process outputs
# 4. Verify via GET endpoints
```

### Dataset Building (T7 — to test)
```bash
# 1. Create dataset
curl -s -X POST -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
  "$API/datasets" \
  -d '{
    "name": "Mesbah Audio Dataset v1",
    "purpose": "fine-tuning",
    "target_model_type": "llm",
    "filter_criteria": {"source_file_type": "audio", "min_quality_score": 80},
    "status": "building"
  }'

# 2. Add dataset items (from processed/cleaned outputs)
# 3. Verify splits (train/val/test)
```

### Benchmark Session (T10 — to test)
```bash
# 1. Create benchmark session
curl -s -X POST -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
  "$API/benchmark-sessions" \
  -d '{
    "name": "Whisper vs ASR-ISM Comparison",
    "benchmark_type": "asr-quality",
    "judge_model_id": 2,
    "judge_prompt_id": "01a22555-22fb-7173-ab10-d686791267c6",
    "status": "pending",
    "total_items": 10
  }'

# 2. Run benchmark (compare candidate vs baseline)
# 3. Verify v_benchmark_comparison view
```

---

## PART H: SUMMARY DASHBOARD

| Category | Tables | Status | Test Coverage |
|---|---|---|---|
| Core Pipeline (Audio) | source_files, automation_jobs, processed_outputs, cleaned_outputs, job_batches, prompts | ✅ 20 records | T1 ✅, T17 ✅, T18 ✅ |
| Core Pipeline (Book) | Same tables + PDF-specific metadata | ❌ No data | T5 ❌ |
| Reference Data | projects, source_types, output_types, automation_actions, models, service_registry | ✅ 36 records | Verified |
| RAG/Vector | vector_collections, vector_collection_items | ❌ 0 records | T6 ❌ |
| Training | datasets, dataset_items, training_jobs, trained_models | ❌ 0 records | T7-T8 ❌ |
| Evaluation | model_evaluations, model_benchmark_metrics, model_releases, release_reports | ❌ 0 records | T9, T11 ❌ |
| Benchmark | benchmark_sessions, benchmark_results, v_benchmark_comparison | ❌ 0 records | T10 ❌ |
| Quality | human_ground_truth, feedback_logs | ❌ 0 records | T12-T13 ❌ |
| Integration | integration_events, service_call_logs | ❌ 0 records | T14-T15 ❌ |
| Auth | api_keys, idempotency_keys, users, sessions | ✅ 4 keys | T17 ✅ |
| Views | v_latest_outputs, v_execution_matrix, v_benchmark_comparison | ✅ Working | Verified |

**Overall: 18 test scenarios defined, 3 passed, 15 remaining.**

---

## PART I: FILE REFERENCES

| File | Description |
|---|---|
| `storage/audio-pipeline-test-report.md` | T1 full report with all 20 records |
| `storage/run_audio_final.py` | Working audio pipeline script |
| `storage/verify_api.py` | REST API verification script |
| `storage/db_schema_dump.txt` | Full DB schema (43 tables, 531 columns) |
| `storage/audit_db.py` | DB audit script |
| `database/migrations/` | 40 migration files |
| `database/seeders/ReferenceDataSeeder.php` | 328-line reference data seeder |
| `routes/api.php` | 124 API endpoints |

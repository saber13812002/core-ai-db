# Core AI Factory — بررسی و ممیزی کامل پروژه

> **موضوع:** بررسی جامع کل پروژه Core AI DB (پایگاه داده و REST API کارخانه هوش مصنوعی مرکزی)
> **تاریخ:** ۱۴۰۵/۰۹/۱۶
> **مطالعه‌شده:** اسکیما دیتابیس، مایگریشن‌ها، مدل‌ها، وب‌سرویس (API)، سواگر، دیپلوی‌منت Docker، معماری، تست، امنیتی

---

## ۱. خلاصهٔ پروژه (Overview)

**Core AI Factory** یک بک‌اند **Laravel 13 (PHP 8.5)** است که نقش «پایگاه داده + REST API» خط تولید محتوا و مدل‌سازی هوش مصنوعی را برعهده دارد. وظیفهٔ اصلی:

1. **تغذیه (Ingestion):** دریافت فایل‌های منبع (PDF, DOCX, XLSX, MP3, WAV, MP4, TXT) با آپلود مultipart و dedupe بر اساس SHA-256.
2. **تبدیل (Transformation):** اجرای اکشن‌های اتوماسیون AI (استخراج متن، استخراج اسلاید، تولید آزمون، خلاصه‌سازی، تمیزکاری متن) روی مدل‌های ثبت‌شده.
3. **خروجی‌های نسخه‌دار (Versioned Outputs):** هر خروجی immutable است؛ اصلاح = ردیف جدید + `superseded_by_id`.
4. **بررسی انسانی (Human Review):** تأیید انسان (human approval) + ground truth.
5. **بنچمارک (Benchmark):** مقایسهٔ کاندید در برابر baseline و/یا ground truth با judge model.
6. **داده‌سازی و آموزش (Dataset & Training):** ساخت dataset با split (train/validation/test)، اجرای fine-tune، تولید مدل آموزش‌دیده.
7. **ریلیز (Release):** چرخهٔ ریلیز مدل + گزارش.
8. **RAG (Vector Collections):** مجموعه‌های برداری + آیتم‌ها.
9. **تله‌متری (Telemetry):** لاگ بازخورد + لاگ فراخوانی سرویس‌های خارجی.

**کل خروجی:** یک **REST API نسخه‌دار** (`/api/v1`) با **۱۲۴ اندپوینت**، همه پشت **احراز هویت API-Key** (`X-API-Key`).

**معماری لایه‌ای (یک‌طرفه):**
```
Controller → Service → Repository → Eloquent (Models)
```

| لایه | تعداد | توضیح |
|---|---|---|
| Controllers (`Api/V1`) | ۳۰ | نازک؛ route-model-binding، eager-load، delegate به service، پاسخ از طریق API Resource |
| Form Requests (`Api/V1`) | ۶۲ | `Store*Request` + `Update*Request` (Update همه rules را optional می‌کند) |
| API Resources (`Api/V1`) | ۳۰ | قالب‌بندی پاسخ JSON |
| Services | ۳۲ | `BaseService` + ۲۴ service + `FileUploadService`, `IntegrationEventService`, … |
| Repositories | ۳۱ | `BaseRepository` + ۲۴ repository (Eloquent query builder) |
| Models | ۳۳ | Eloquent با relation، cast، `#[Fillable]`، `#[Table]` |
| Factories | ۳۲ | برای تست |
| Migrations | ۴۳ | ۳۹ جدول + ۴ view + framework tables |
| Seeders | ۲ | `DatabaseSeeder` + `ReferenceDataSeeder` |
| Test files | ۴۰ | feature + unit |

---

## ۲. دیتابیس‌ها و اسکیما (Databases & Schemas)

### ۲.۱. پیکربندی دیتابیس

| محیط | موتور | دیتابیس | دسترسی |
|---|---|---|---|
| **توسعه (dev)** | PostgreSQL 16 | `core_ai_db` | WSL1 distro `coreaipg` — role `root`, trust auth, `127.0.0.1:5432` |
| **staging (سرور 133)** | PostgreSQL 16 (container) | `core_ai_db_staging` | `127.0.0.1:55440` (loopback روی سرور) |
| **تست** | SQLite `:memory:` | — | `RefreshDatabase` |

**کاربرهای دیتابیس (staging):**
- `core_ai` / `core_ai_2026` — خواندنی/نوشتنی (اصلی).
- `grafana_ro` / `coreAIGrafanaRo2026` — فقط-خواندنی (برای داشبورد گرافانا).

**پشتهٔ Redis 7:** session, cache, queue — همگی `redis` client `predis`.

### ۲.۲. جدول‌ها — به تفصیل

کل جدول‌های دیتابیس (۳۹ جدول دامنه + ۳ جدول framework + ۳ view).

#### الف) داده‌های مرجع (Reference Data)

| جدول | مدل | PK | توضیحات کلیدی |
|---|---|---|---|
| `output_types` | `OutputType` | bigint | نوع خروجی AI (transcript, slides, quiz, summary, cleaned-text) — `code` unique، `json_schema` jsonb، `supports_chunk` |
| `automation_actions` | `AutomationAction` | bigint | اکشن‌های پایپلاین (extract-transcript, extract-slides, generate-quiz, summarize, …) — `input_file_types` jsonb، `output_type_id` FK، `requires_prompt` |
| `prompts` | `MasterPrompt` | uuid | پرامپت‌های نسخه‌دار master — unique `(family_id, version)`، `content_hash`، self-referencing `parent_prompt_id`، **soft delete**، `tags`/`metadata` jsonb |
| `models` | `AiModel` | bigint | مدل‌های LLM ثبت‌شده — `code` unique، `provider`, `model_type`, `version`, `endpoint`, `context_window` |
| `automation_flows` | `AutomationFlow` | uuid | فلوهای پلتفرم orchestration خارجی (Dify/n8n) — `platform`, `platform_flow_id`, `config` jsonb |
| `service_registry` | `ServiceRegistry` | bigint | رجیستری میکروسرویس‌های خارجی — `service_type`, `base_url`, `api_key_ref`, `endpoints` jsonb, `health_status` |
| `projects` | `Project` | uuid | پروژه‌های منطقی (گروه‌بندی فایل/جابچ/بچ) — `name` unique، seed: «مجمع حکمت خراسانی»، «سماه» |
| `source_types` | `SourceType` | bigint | دسته‌بندی نوع منبع — `code` unique (audio, video, pdf, docx, xlsx, pptx, image, text) |
| `metadata_schemas` | `MetadataSchema` | uuid | اسکیماهای اعتبارسنجی JSONB برای metadata فایل — `scope` (explicit/file-type/global)، `schema` jsonb |

#### ب) پایپلاین (Pipeline)

| جدول | مدل | PK | توضیحات کلیدی |
|---|---|---|---|
| `source_files` | `SourceFile` | uuid | سند منبع (immutable) — `external_ref` unique، `file_type`, `storage_path`, `checksum_sha256`, `metadata` jsonb, `metadata_schema_id` FK, `project_id` FK, `source_type_id` FK, `human_approved*`, `processing_status`, `version_number`/`is_latest`/`superseded_by_id` (self FK), **soft delete** |
| `automation_jobs` | `AutomationJob` | uuid | یک اجرای اکشن روی فایل — `source_file_id` FK (cascade), `action_id` FK (restrict), `flow_id` FK, `model_id` FK, `prompt_id` FK, `cleaning_prompt_id` FK, `batch_id` FK (job_batches), `parent_job_id`/`rerun_of_job_id` (self FK), `status`, `priority`, `progress_percent`, هزینه/مدت (estimated/actual), `token_count`, `service_id` FK, `external_job_id`, `request_payload`/`response_payload` jsonb, `retry_count`/`max_retries`, `queued_at`/`started_at`/`completed_at`, `source` (api), `is_automatic` |
| `processed_outputs` | `ProcessedOutput` | uuid | خروجی AI نسخه‌دار — `job_id` FK (cascade), `source_file_id` FK (cascade), `output_type_id` FK (restrict), `action_id` FK (restrict), `model_id` FK, `prompt_id` FK, `content_text`/`content_json`/`storage_path`/`content_hash`, `chunk_refs` jsonb, `quality_score`, `is_human_approved*`, `version_number`/`is_latest`/`superseded_by_id` (self FK), `processing_metadata` jsonb, **soft delete** |
| `cleaned_outputs` | `CleanedOutput` | uuid | نسخهٔ تمیزشدهٔ خروجی — `processed_output_id` FK (cascade), `source_file_id` FK (cascade), `cleaning_prompt_id` FK (restrict), `model_id` FK, `cleaning_type`, `quality_score`, `is_human_approved*`, versioning (self FK), **soft delete** |
| `human_ground_truth` | `HumanGroundTruth` | uuid | مرجع انسانی تأییدشده — `source_file_id` FK (cascade), `output_type_id` FK (restrict), `action_id` FK, `approved_by`, `based_on_output_id`/`based_on_cleaned_id` FK, `confidence_level` |
| `vector_collections` | `VectorCollection` | uuid | مجموعه‌های RAG — `vector_db` (chromadb), `external_collection_id`, `search_mode` (hybrid), `filter_criteria` jsonb, `total_items` |
| `vector_collection_items` | `VectorCollectionItem` | uuid | آیتم‌های داخل collection — `vector_collection_id` FK (cascade), `source_file_id` FK (cascade), `processed_output_id`/`cleaned_output_id` FK, `chunk_ref` jsonb |

#### ج) بنچمارک و آموزش (Benchmark & Training)

| جدول | مدل | PK | توضیحات کلیدی |
|---|---|---|---|
| `benchmark_sessions` | `BenchmarkSession` | uuid | سشن A/B یا vs-ground-truth — `benchmark_type`, `source_file_id` FK, `output_type_id` FK, `action_id` FK, `judge_model_id` FK, `judge_prompt_id` FK, `status`, `total_items`/`processed_items` |
| `benchmark_results` | `BenchmarkResult` | uuid | نتایج کاندید در برابر baseline/ground-truth — `benchmark_session_id` FK (cascade), `candidate_output_id`/`baseline_output_id` FK, `ground_truth_id` FK, `overall_score`, `quality_rate`, `metrics` jsonb, `is_candidate_better`, `improvement_percent`, `judge_*` FK |
| `datasets` | `Dataset` | uuid | داده‌ست fine-tune — `purpose`, `target_output_type_id` FK, `filter_criteria` jsonb, `status`, `train_count`/`validation_count`/`test_count`, **versioning** (`version_number`, `previous_dataset_id` self FK — git-like) |
| `dataset_items` | `DatasetItem` | uuid | نمونه‌های داخل dataset — `dataset_id` FK (cascade), `source_file_id` FK (cascade), `input_output_id`/`input_cleaned_id`/`ground_truth_id` FK, `split`, `sequence_order` |
| `training_jobs` | `TrainingJob` | uuid | اجرای fine-tune — `dataset_id` FK (cascade), `service_id` FK, `external_job_id`, `base_model_code`, `training_config` jsonb, `status`, `progress_percent`, هزینه (estimated/actual) |
| `trained_models` | `TrainedModel` | uuid | مدل‌های تولیدشده — `training_job_id` FK, unique `(name, version)`, `model_type`, `base_model_code`, `service_endpoint`, `status` |
| `model_evaluations` | `ModelEvaluation` | uuid | ارزیابی مدل آموزش‌دیده — `trained_model_id` FK (cascade), `benchmark_session_id` FK, `overall_score`, `metrics` jsonb, `baseline_model_id` FK, `is_better_than_baseline` |
| `model_benchmark_metrics` | `ModelBenchmarkMetric` | uuid | یک ردیف برای هر متریک — `model_evaluation_id` FK (cascade), `metric_name`, `metric_prompt_id` FK, `score`, `judge_model_id` FK |
| `model_releases` | `ModelRelease` | uuid | چرخهٔ ریلیز — `trained_model_id` FK (cascade), `version`, `status` (draft→…→deployed→retired), `approved_by`, `release_notes`, `performance_summary` jsonb, `deployed_at`/`retired_at` |
| `release_reports` | `ReleaseReport` | uuid | گزارش‌های پیوست به ریلیز — `release_id` FK, `report_type`, `content` jsonb |

#### د) تله‌متری و بچ و یکپارچه‌سازی (Telemetry / Batches / Integration)

| جدول | مدل | PK | توضیحات کلیدی |
|---|---|---|---|
| `job_batches` | `JobBatch` | uuid | گروه‌بندی جاب‌ها — `master_prompt_id` FK, `estimated_*`/`actual_*`, `status`, `triggered_by`, `completed_at` — اکشن `close-out` |
| `integration_events` | `IntegrationEvent` | bigint | رویدادهای گزارش‌شده توسط سرویس‌های خارجی — `service_id` FK, **polymorphic** `(reference_type, reference_id)`, `external_job_id`, `event_type`, `payload` jsonb |
| `feedback_logs` | `FeedbackLog` | bigint | بازخورد (like/dislike/correction/flag) — `source_file_id`/`processed_output_id`/`cleaned_output_id`/`trained_model_id`/`prompt_id`/`model_id` FK, `feedback_type`, `comment`, `context` jsonb |
| `service_call_logs` | `ServiceCallLog` | bigint | لاگ فراخوانی سرویس‌های خارجی — `service_id` FK, `source_file_id`/`job_id` FK, `endpoint`, `http_method`, `request_payload`/`response_payload` jsonb, `http_status`, `duration_ms` |

#### ه) احراز هویت و idempotency

| جدول | مدل | PK | توضیحات کلیدی |
|---|---|---|---|
| `api_keys` | `ApiKey` | uuid | کلیدهای API — `name` unique, `key_hash` unique (SHA-256), `scopes` jsonb, `is_active`, `last_used_at` |
| `idempotency_keys` | `IdempotencyKey` | bigint | کلیدهای idempotency — `api_key_id` FK, `key`, `route_path`, `reference_id`, `response_status`, `expires_at` — unique `(api_key_id, key, route_path)` |

#### و) جدول‌های framework (Laravel)

| جدول | توضیح |
|---|---|
| `users` / `password_reset_tokens` / `sessions` | هویت کاربر (برای dev/تست؛ API از API-Key استفاده می‌کند) |
| `cache` / `cache_locks` | ذخیره‌سازی cache در DB (در staging روی Redis) |
| `jobs` / `failed_jobs` | صف (در staging روی Redis) |

### ۲.۳. Views (PostgreSQL — فقط pgsql)

سه view در مایگریشن `2026_09_17_000025_create_factory_views.php` ساخته می‌شوند:

| View | خروجی |
|---|---|
| `v_latest_outputs` | فقط خروجی‌های «جاری» (نسخه‌های غیر-superseede، غیر-حذف‌شده) |
| `v_execution_matrix` | ماتریس فایل × اکشن فعال × (خروجی/جاب/مدل/پرامپت) با وضعیت و quality_score — از `CROSS JOIN LATERAL` روی `input_file_types` استفاده می‌کند |
| `v_benchmark_comparison` | نتایج بنچمارک به‌صورت صاف با join روی کدهای مدل‌ها (candidate vs baseline) |

### ۲.۴. روابط کلیدی (Foreign Keys)

نقاط اتصال مهم (جهت‌دار):

- `source_files.project_id` → `projects` (nullOnDelete)
- `source_files.source_type_id` → `source_types` (nullOnDelete)
- `source_files.metadata_schema_id` → `metadata_schemas` (nullOnDelete)
- `source_files.superseded_by_id` → `source_files` (self, nullOnDelete)
- `automation_jobs.source_file_id` → `source_files` (**cascade**)
- `automation_jobs.action_id` → `automation_actions` (**restrict**)
- `automation_jobs.model_id`/`prompt_id`/`cleaning_prompt_id` → `models`/`prompts` (nullOnDelete)
- `automation_jobs.batch_id` → `job_batches` (nullOnDelete)
- `automation_jobs.parent_job_id`/`rerun_of_job_id` → `automation_jobs` (self, nullOnDelete)
- `processed_outputs.job_id`/`source_file_id` → **cascade**
- `processed_outputs.output_type_id`/`action_id` → **restrict**
- `processed_outputs.model_id`/`prompt_id` → nullOnDelete
- `processed_outputs.superseded_by_id` → self (nullOnDelete)
- `cleaned_outputs.processed_output_id`/`source_file_id` → **cascade**
- `cleaned_outputs.cleaning_prompt_id` → **restrict**
- `human_ground_truth.source_file_id` → **cascade**
- `benchmark_results.benchmark_session_id` → **cascade**
- `datasets.previous_dataset_id` → self (git-like versioning)
- `dataset_items.dataset_id`/`source_file_id` → **cascade**
- `training_jobs.dataset_id` → **cascade**
- `trained_models.training_job_id` → nullOnDelete
- `model_evaluations.trained_model_id` → **cascade**
- `model_benchmark_metrics.model_evaluation_id` → **cascade**
- `model_releases.trained_model_id` → **cascade**
- `vector_collection_items.vector_collection_id`/`source_file_id` → **cascade**
- `feedback_logs.*` → nullOnDelete (برای همهٔ مراجع)
- `service_call_logs.service_id`/`source_file_id`/`job_id` → nullOnDelete
- `integration_events.service_id` → nullOnDelete
- `job_batches.master_prompt_id` → `prompts` (nullOnDelete)
- `idempotency_keys.api_key_id` → `api_keys` (indexed)

> **نکتهٔ طراحی:** `restrictOnDelete` روی `action_id` و `output_type_id` یعنی نمی‌توان اکشن/نوع‌خروجی را حذف کرد تا زمانی که خروجی‌ای به آن‌ها ارجاع دارد. `cascadeOnDelete` روی `source_file_id` یعنی حذف یک فایل، جاب‌ها و خروجی‌های وابسته را هم حذف می‌کند.

### ۲.۵. Soft Deletes

دقیقاً **۴ جدول** soft-delete دارند:
`source_files`، `prompts`، `processed_outputs`، `cleaned_outputs`.
بقیهٔ جدول‌ها با `DELETE` حذف سخت (hard) می‌شوند.

### ۲.۶. Indeces

تقریباً ۱۱۹ ایندکس در کل دیتابیس — شامل ایندکس‌های روی `status`، `is_latest`، `source_file_id`، `job_id`، `benchmark_session_id`، `processed_at`، `received_at`، `expires_at`، `version_number`، `feedback_type`، `event_type`، `is_active`، `metadata_schema_id`، و ایندکس‌های ترکیبی مثل `(reference_type, reference_id)`، `(dataset_id, split)`، `(family_id, version)`، `(name, version)`، `(api_key_id, key, route_path)`.

### ۲.۷. داده‌های Seed (ReferenceDataSeeder — idempotent)

با `updateOrCreate` بر اساس natural key:
- **8 source types:** audio, video, pdf, docx, xlsx, pptx, image, text
- **2 projects:** «مجمع حکمت خراسانی»، «سماه»
- **5 output types:** lecture-transcript, slides-extracted, quiz-questions, summary, cleaned-text
- **6 automation actions:** extract-transcript, extract-slides, generate-quiz, summarize, clean-text, …
- **4 models:** (deepseek-chat-v3, gpt-4o, gpt-4o-mini, bge-m3)
- **3 services:** LLM Gateway, Vector Store, Training Service
- **2 automation flows:** Dify, n8n
- **6 master prompts:** (v1.0) — برای استخراج/خلاصه/آزمون/تمیزکاری

> در entrypoint فقط `ReferenceDataSeeder` اجرا می‌شود (`--class=ReferenceDataSeeder`) تا از فراخوانی `User::factory()` در `DatabaseSeeder` (که نیاز به faker — dependency dev — دارد) اجتناب شود.

---

## ۳. وب‌سرویس / REST API (Web Service)

### ۳.۱. پیکربندی روتینگ

- **پیشوند:** `api/v1` — تعریف‌شده در `routes/api.php`.
- **میان‌افزار احراز هویت:** `EnsureApiKey` روی **همهٔ** روت‌های `api/*` (prepend در `bootstrap/app.php`).
- **render JSON:** برای درخواست‌های `api/*` یا `expectsJson()`.
- **Exception renderers سفارشی:** `FileUploadException`, `FileDownloadException`, `MetadataSchemaNotFoundException`, `MetadataValidationException`, `IntegrationEventReferenceException` — هرکدام با کد خطا اختصاصی + کد HTTP معنادار.

### ۳.۲. احراز هویت (Auth)

- **هدر:** `X-API-Key: sk_live_...` **یا** `Authorization: Bearer sk_live_...`.
- **مکانیزم:** کلید ساده ← `hash('sha256', $plainKey)` ← مقایسه با `api_keys.key_hash`.
- **کلید فقط‌یک‌بار نمایش داده می‌شود** در زمان ساخت (plaintext ذخیره نمی‌شود).
- **مدیریت:** `php artisan api-key:create | list | revoke`.
- **`created_by`** به‌صورت خودکار از id کلید API پر می‌شود.
- **`markUsed()`** — به‌روزرسانی `last_used_at` (best-effort، یک‌بار در ساعت).
- **پاسخ‌های خطا:**
  - `401` — `unauthenticated` (کلید نداشت) / `invalid_api_key` (نامعتبر/ممنوع).

### ۳.۳. لیست کامل ۱۲۴ اندپوینت

**۳۰ `apiResource`** (هرکدام `index`/`store`/`show`/`update`/`destroy`) + اندپوینت‌های خاص:

| Resource | مسیر | مدل |
|---|---|---|
| files | `/files` | SourceFile |
| projects | `/projects` | Project |
| source-types | `/source-types` | SourceType |
| metadata-schemas | `/metadata-schemas` | MetadataSchema |
| output-types | `/output-types` | OutputType |
| automation-actions | `/automation-actions` | AutomationAction |
| prompts | `/prompts` | MasterPrompt |
| models | `/models` | AiModel |
| automation-flows | `/automation-flows` | AutomationFlow |
| services | `/services` | ServiceRegistry |
| jobs | `/jobs` | AutomationJob |
| job-batches | `/job-batches` | JobBatch |
| outputs | `/outputs` | ProcessedOutput |
| cleaned-outputs | `/cleaned-outputs` | CleanedOutput |
| ground-truth | `/ground-truth` | HumanGroundTruth |
| benchmark-sessions | `/benchmark-sessions` | BenchmarkSession |
| benchmark-results | `/benchmark-results` | BenchmarkResult |
| datasets | `/datasets` | Dataset |
| dataset-items | `/dataset-items` | DatasetItem |
| training-jobs | `/training-jobs` | TrainingJob |
| trained-models | `/trained-models` | TrainedModel |
| model-evaluations | `/model-evaluations` | ModelEvaluation |
| model-releases | `/model-releases` | ModelRelease |
| release-reports | `/release-reports` | ReleaseReport |
| vector-collections | `/vector-collections` | VectorCollection |
| feedbacks | `/feedbacks` | FeedbackLog |
| service-call-logs | `/service-call-logs` | ServiceCallLog |

**Sub-resources (scope داخل parent):**
- `model-evaluations/{modelEvaluation}/metrics` → ModelBenchmarkMetric
- `vector-collections/{vectorCollection}/items` → VectorCollectionItem

**اندپوینت‌های خاص (۴):**
| Method & Path | کنترلر/متد | کار |
|---|---|---|
| `POST /files/upload` | SourceFileController@upload | آپلود مultipart (dedupe بر sha256 + external_ref) |
| `GET /files/{file}/download` | SourceFileController@download | استریم فایل (410 اگر روی دیسک نباشد) |
| `POST /job-batches/{jobBatch}/close-out` | JobBatchController@closeOut | تجمیع actuals و بستن بچ |
| `POST /webhooks/integration-events` | IntegrationEventController@store | سرویس‌های خارجی وضعیت گزارش می‌دهند |
| `GET /webhooks/integration-events` | IntegrationEventController@index | لیست رویدادها |
| `GET /integration-events/{referenceType}/{referenceId}` | IntegrationEventController@show | تاریخچهٔ رویداد یک رکورد مرجع |

> ۳۰ resource × ۵ = ۱۵۰، منهای ۲۶ متد (چند resource کمتر اندپوینت دارند + sub-resources) + ۶ اندپوینت خاص ≈ **۱۲۴ روت** که OpenAPI generator عدد آن‌ها را گزارش می‌کند.

### ۳.۴. قراردادهای پاسخ (Response Conventions)

| کد HTTP | کاربرد |
|---|---|
| `200` | فهرست / نمایش / آپلود duplicate |
| `201` | ایجاد موفق |
| `204` | حذف موفق (بدن خالی) |
| `401` | کلید API نامعتبر/غیرموجود |
| `404` | مورد یافت نشد |
| `410` | ردیف هست ولی باینری روی دیسک نیست |
| `413` | فایل بیش از حد بزرگ |
| `415` | نوع فایل پشتیبانی نمی‌شود |
| `422` | خطای اعتبارسنجی (یا خطای metadata schema) |

**قالب پاسخ:**
- **فرد:** `{ "data": { ...fields... } }`
- **فهرست (paginated):** `{ "data": [ ... ], "meta": { current_page, last_page, per_page, total, from, to } }`
- **خطا:** `{ "error": { "code": "...", "message": "..." } }` (+ `errors` برای metadata validation)

### ۳.۵. قابلیت‌های خاص API

- **Pagination:** همهٔ `GET` list ها `?per_page=N` (default 15).
- **فیلتر:** پارامترهای query مطابق نام ستون‌ها؛ مخصوصاً `/files` فیلتر روی `metadata[...]` (JSONB).
- **Partial update:** `PATCH` هر زیرمجموعه‌ای از فیلدهای store.
- **Idempotency:** هدر `Idempotency-Key` روی POST — replay در ۲۴ ساعته (پیکربندی `ai-factory.idempotency_ttl_hours`) ردیف اولیه را برمی‌گرداند.
- **Metadata schema validation:** در store/update فایل، `metadata` با اسکیما (explicit → file-type → global) اعتبارسنجی می‌شود؛ خطا به‌صورت 422 استاندارد روی `metadata` ظاهر می‌شود.
- **Dedupe آپلود:** هم `external_ref` و هم `sha256` — اگر یکی موجود باشد، ردیف موجود با `duplicate: true` و `200` برمی‌گردد.
- **File upload limit:** ۵۱۲ MB، پسوند مجاز: doc, docx, pdf, txt, xlsx, mp3, wav, mp4 (با whitelist mime).

### ۳.۶. الگوی کنترلر (نمونه: SourceFileController)

```php
public function store(StoreSourceFileRequest $request): Response
{
    $model = $this->service->create($this->withCreator($request, $request->validated()));
    $model->load($this->eagerLoad());
    return (new SourceFileResource($model))->response()->setStatusCode(201);
}
```

- **Controller** نازک است: validate (FormRequest) → `withCreator` (پر کردن `created_by`) → service → `load()` relations → Resource → response.
- **`eagerLoad()`** برای جلوگیری از N+1.
- **route-model-binding** برای `show`/`update`/`destroy`.

---

## ۴. سواگر / OpenAPI (Swagger)

### ۴.۱. معماری تولید OpenAPI

- **فایل:** `deploy/openapi/generate-openapi.php` (۴۸۸ خط) — **در زمان build** اجرا می‌شود (در Dockerfile).
- **خروجی:** `public/openapi.json` — داخل image قرار می‌گیرد.
- **مکانیزم:**
  1. Framework را bootstrap می‌کند.
  2. همهٔ روت‌های `/api/v1` را reflect می‌کند.
  3. برای هر روت، Form Request متد مربوطه را پیدا می‌کند (`formRequestFor()`) و `rules()` را می‌خواند.
  4. از `rules()` یک OpenAPI object schema می‌سازد (نوع، nullable، required، maxLength، minimum).
  5. `RESOURCE_NOTES` (نکته‌ای فارسی/انگلیسی برای هر resource) را به‌عنوان `summary`/`description` و `tags` می‌گذارد.

### ۴.۲. محتوای سند OpenAPI

- **openapi:** `3.0.3`
- **info:** title "Core AI Factory — Staging API"، version "v1"، description با Base URL، Swagger UI، Health، DB، Auth.
- **servers:** `http://172.30.0.133:8160` (staging / server52 / AI-TOOLS).
- **securitySchemes:** `apiKey` — `type: apiKey`, `in: header`, `name: X-API-Key`.
- **tags:** ۳۰ resource + توضیح هرکدام از `RESOURCE_NOTES`.
- **components.schemas:**
  - `ResourceData` — payload زیر `data` (additionalProperties: true).
  - `Paginated` — `data[]` + `meta` (current_page, last_page, per_page, total, from, to).
  - `Error` — `error.code` + `error.message`.
- **paths:** برای هر اندپوینت:
  - `operationId`, `security: [apiKey]`, `tags`, `summary`, `description`.
  - **index:** `per_page` (query), + `metadata` (فقط files), + `status` (فقط job-batches), + فیلترهای integration-events.
  - **store:** `requestBody` از FormRequest schema (required).
  - **upload:** `multipart/form-data`.
  - **download:** `application/octet-stream`.
  - **update:** `requestBody` با همهٔ فیلدها optional.
  - **responses:** 200/201/204/401/404/410/413/415/422.

### ۴.۳. دسترسی به سواگر

| چیزی | URL |
|---|---|
| **Swagger UI** | `http://172.30.0.133:8161` (container `swaggerapi/swagger-ui:latest`) |
| **OpenAPI JSON خام** | `http://172.30.0.133:8160/openapi.json` (بدون احراز هویت، CORS `*`) |

- **Nginx** `location = /openapi.json` را بدون PHP مستقیم سرو می‌کند (فایل استاتیک).
- **Swagger container** `SWAGGER_JSON` را روی `http://172.30.0.133:8160/openapi.json` تنظیم می‌کند.

---

## ۵. وب‌سرویس / دیپلوی‌منت (Web Service Infrastructure)

### ۵.۱. پشتهٔ Docker (staging — سرور 133 / AI-TOOLS)

`deploy/docker-compose.yml` — ۵ سرویس:

| سرویس | image | پورت | نقش |
|---|---|---|---|
| `db` | `postgres:16` | `127.0.0.1:55440:5432` (loopback) | دیتابیس — healthcheck `pg_isready` |
| `redis` | `redis:7-alpine` | — (internal) | session/cache/queue — healthcheck `redis-cli ping` |
| `web` | `core-ai-db-staging:latest` | `8160:80` | nginx + php-fpm — `APP_URL=http://172.30.0.133:8160` |
| `worker` | `core-ai-db-staging:latest` | — | queue worker — `ROLE=worker` |
| `swagger` | `swaggerapi/swagger-ui:latest` | `8161:8080` | Swagger UI |

**Volumes:** `dbdata` (PG data)، `storage` (storage Laravel).
**Secrets:** `DB_PASSWORD`, `APP_KEY` از `deploy/.env` روی سرور (git-ignored).
**depends_on:** web و worker منتظر health شدن db و redis.

### ۵.۲. Dockerfile (`deploy/Dockerfile`)

- **Base:** `php:8.4-fpm`.
- **نصب:** `libpq-dev` (pdo_pgsql)، `nginx`، `composer`.
- **کپی:** کل repo به `/var/www/html`.
- **ساخت storage skeleton** (چون storage repo در build excluded است).
- **`.env` build-time** (فقط برای boot شدن artisan در زمان build) — runtime values از env container.
- **`composer install --no-dev`** (production).
- **`php deploy/openapi/generate-openapi.php > public/openapi.json`** (OpenAPI در build).
- **Nginx config:** `deploy/nginx/app.conf` → `/etc/nginx/conf.d/default.conf`.
- **Entrypoint:** `/entrypoint.sh`.
- **chown:** `www-data:www-data storage bootstrap/cache public`.

### ۵.۳. Entrypoint (`deploy/entrypoint.sh`)

```sh
# 1. اگر APP_KEY نباشد → key:generate
# 2. انتظار برای PG (تا ۱۸۰ ثانیه / ۹۰ × ۲s) → php artisan migrate --force
# 3. Seed: php artisan db:seed --class=ReferenceDataSeeder --force
# 4. اگر ROLE=worker → exec php artisan queue:work redis --tries=3 --backoff=5
#    در غیر این صورت → php-fpm -D && exec nginx -g 'daemon off;'
```

> **نکته:** `--class=ReferenceDataSeeder` به‌جای `DatabaseSeeder` چون `DatabaseSeeder` از `User::factory()` استفاده می‌کند که نیاز به `fakerphp/faker` دارد (dev-only، در image production نیست).

### ۵.۴. Nginx (`deploy/nginx/app.conf`)

- `listen 80`، `root /var/www/html/public`، `client_max_body_size 200M`.
- **`/health`** (بدون احراز هویت): `return 200 '{"status":"ok","service":"core-ai-db-staging"}'`.
- **`/openapi.json`** (بدون احراز هویت، CORS `*`): استاتیک.
- **`/`** → `try_files $uri /index.php?$query_string`.
- **`.php`** → `fastcgi_pass 127.0.0.1:9000` (php-fpm).
- **حذف `.`** (except well-known).

### ۵.۵. پیکربندی App (docker-compose env)

```
APP_ENV: staging
APP_DEBUG: "false"
APP_URL: http://172.30.0.133:8160
APP_LOCALE: fa / APP_FALLBACK_LOCALE: en
DB_CONNECTION: pgsql / DB_HOST: db / DB_PORT: 5432 / DB_DATABASE: core_ai_db_staging / DB_USERNAME: core_ai
SESSION_DRIVER: redis / SESSION_LIFETIME: 120
QUEUE_CONNECTION: redis / CACHE_STORE: redis
REDIS_CLIENT: predis / REDIS_HOST: redis / REDIS_PORT: 6379
LOG_CHANNEL: stack / LOG_LEVEL: info
```

### ۵.۶. پیکربندی اختصاصی App (`config/ai-factory.php`)

| کلید | مقدار default | توضیح |
|---|---|---|
| `processor` | `sim` | درایور پردازش جاب (sim = شبیه‌ساز قطعی برای acceptance test) |
| `idempotency_ttl_hours` | `24` | مدت اعتبار Idempotency-Key (ساعت) |
| `upload.disk` | `local` | دیسک ذخیره |
| `upload.directory` | `uploads` | پوشهٔ آپلود |
| `upload.max_bytes` | `512 MB` | سقف حجم |
| `upload.allowed` | doc/docx/pdf/txt/xlsx/mp3/wav/mp4 | whitelist پسوند + mime |

### ۵.۷. سرویس‌گرایی و سروندهای جانبی

- **Grafana** (سرور 133، port 3001): داشبورد «Core AI DB — Staging (Pipeline & Benchmark)» — ۶ row، ۱۷ پنل. Datasource: `grafana_ro` فقط-خواندنی، container-to-container DNS (`core-ai-db-staging-db-1:5432`).
- **Wiki.js** (docs.ai.ismc.ir): مستندات پروژه + راهنمای اتصال (مقالهٔ «Core AI DB — راهنمای استفاده»).
- **Swagger UI** (port 8161).

### ۵.۸. آدرس‌ها (Quick Reference)

| سرویس | آدرس |
|---|---|
| REST API | `http://172.30.0.133:8160/api/v1` |
| Health (بدون auth) | `http://172.30.0.133:8160/health` |
| OpenAPI JSON | `http://172.30.0.133:8160/openapi.json` |
| Swagger UI | `http://172.30.0.133:8161` |
| PostgreSQL (loopback سرور) | `127.0.0.1:55440` |
| PostgreSQL (از بیرون، SSH tunnel) | `ssh -L 5433:127.0.0.1:55440 saber@172.30.0.133` → `localhost:5433` |
| Grafana | `http://172.30.0.133:3001` |
| Containerها | `core-ai-db-staging-{web,db,redis,worker,swagger}-1` |
| Compose (روی سرور) | `docker compose -f /opt/core-ai-db-staging/docker-compose.yml` |

---

## ۶. معماری و ساختار کد (Architecture & Code Structure)

### ۶.۱. لایه‌بندی (strict، یک‌طرفه)

```
Controller → Service → Repository → Eloquent (Models)
```

- **`BaseRepository`:** `list()` (paginate + latest)، `find()`، `findOrThrow()`، `create()` (با `refresh()` بعدی تا defaults DB دیده شوند)، `update()`، `delete()` (soft/hard بر اساس مدل).
- **`BaseService`:** wrap مستقیم repository — `list/create/find/findOrThrow/update/delete`.
- **کنترلرها** فقط: validate → `withCreator` → service → `load()` → Resource → response.

### ۶.۲. ویژگی‌های خاص مدل‌ها

- **UUID primary key** (بیشتر جدول‌ها) — `HasUuids`.
- **`#[Fillable([...])]`** و **`#[Table(name: ...)]`** attributes (Laravel 11+ style).
- **`#[WithoutTimestamps]`** برای `AutomationJob` (فقط `created_at`).
- **`SoftDeletes`** روی ۴ جدول (source_files, prompts, processed_outputs, cleaned_outputs).
- **`casts()`** برای jsonb (array)، decimal، boolean، datetime.
- **Relations:** BelongsTo / HasMany با type-hint کامل (PHPDoc `@return BelongsTo<X, $this>`).

### ۶.۳. اعتبارسنجی (Validation)

- **Form Request** برای هر store/update.
- **`Update*Request`** از `Store*Request` extend می‌کند و همهٔ rules را optional می‌کند (partial update).
- **`authorize()`** همیشه `true` (احراز هویت در middleware انجام شده).
- **Metadata schema validation** به‌صورت Closure rule (در `StoreSourceFileRequest` + `FileUploadService`).
- **`MetadataSchemaResolver`:** explicit `metadata_schema_id` → file-type scope → global.
- **`MetadataValidator`:** validate + normalize بر اساس jsonb schema.

### ۶.۴. خطاها و Exception Handling

- **`FileUploadException`:** `unsupportedExtension` (415)، `emptyFile` (422)، `tooLarge` (413)، `mimeMismatch` (415) — با `errorCode` + `httpStatus`.
- **`FileDownloadException`:** `notFound` (410).
- **`MetadataSchemaNotFoundException`:** (422).
- **`MetadataValidationException`:** با `errors` array (422).
- **`IntegrationEventReferenceException`:** (422).
- **Exception renderers** در `bootstrap/app.php` برای همهٔ این‌ها (JSON فقط برای `api/*` یا `expectsJson()`).

### ۶.۵. Idempotency

- `IdempotencyKey` table — `unique (api_key_id, key, route_path)`.
- TTL ۲۴ ساعت (پیکربندی‌پذیر).
- Replayed request → ردیف اولیه + `response_status` اولیه.

---

## ۷. تست (Testing)

### ۷.۱. پشته

- **PHPUnit** (feature tests) روی **SQLite `:memory:`** با `RefreshDatabase`.
- **۱۵۷ تست** (۴۴۱ assertion) — همه pass.
- **۴۰ فایل تست** در `tests/Feature/Api/V1`.

### ۷.۲. ساختار تست

- **`CrudApiTestCase`** (abstract): ۵ تست CRUD عمومی (list / create / show / update / delete + soft-delete handling).
- **۲۴ subclass** — یک برای هر resource: model class + table name + URL + payload overrides.
- **تست‌های سناریویی:**
  - `ApiAuthenticationTest` — احراز هویت API-key (valid/invalid/missing).
  - `FileUploadTest` — upload / download / dedupe / negative matrix (415/413/422).
  - `MetadataFilesApiTest` — فیلتر metadata + اعتبارسنجی schema.
  - `IntegrationEventApiTest` — webhook + reference lookup.
  - `PipelineE2eTest` — سناریوی end-to-end.
- **`InteractsWithApiKeys`** trait — ساخت کلید تستی.

### ۷.۳. نقشهٔ پذیرش (Acceptance Map)

- `plans/e2e-test-coverage.md` — نقشهٔ کامل هر قابلیت از ۰ تا ۱۰۰ به‌همراه تست‌های دقیق (request → expected response → visible state).
- `plans/acceptance-delivery-plan.md` — برنامهٔ فازهای بعدی (job engine, dataset/training/benchmark execution, lineage).

---

## ۸. امنیت (Security)

| کنترل | وضعیت |
|---|---|
| **API-key auth** (SHA-256 hash) | ✓ — همهٔ `/api/v1` |
| **plaintext key ذخیره نمی‌شود** | ✓ — فقط hash |
| **`created_by`** auto-fill | ✓ — از id کلید |
| **Idempotency** (24h) | ✓ |
| **Metadata schema validation** | ✓ — 422 استاندارد |
| **File upload limits** (512MB، whitelist extension+mime) | ✓ |
| **Filename sanitize** (basename + strip control chars) | ✓ |
| **Dedupe** (sha256 + external_ref) | ✓ |
| **`APP_DEBUG=false`** در staging | ✓ |
| **DB port loopback-only** (127.0.0.1:55440) | ✓ |
| **Grafana read-only user** (`grafana_ro`) | ✓ |
| **CORS** — فقط روی `/openapi.json` (`*`) | ✓ |
| **Secrets در `.env`** (git-ignored) | ✓ |

---

## ۹. وضعیت فعلی و جاده‌رو (Current State & Roadmap)

### انجام‌شده (✓)
- [x] اسکیما ۲۲ جدول design + `vector_collections`/`vector_collection_items`
- [x] مدل‌ها، repository، service، Form Request، Resource، controller
- [x] ۱۲۴ REST endpoint
- [x] احراز هویت API-key (همهٔ روت‌ها)
- [x] File upload/download + metadata schemas
- [x] ۱۵۷ تست feature (passing)
- [x] OpenAPI/Swagger (auto-generated در build)
- [x] Grafana dashboard + datasource
- [x] دیپلوی‌منت Docker (web, db, redis, worker, swagger)
- [x] مستندات (README + api-usage-guide + agent-connection-guide + wiki)

### در پیش‌رو (نظارتی / فازهای بعدی)
- [ ] اجرای واقعی AI automation (فعلاً جاب‌ها فقط از طریق API track می‌شوند)
- [ ] Dataset generate/export
- [ ] Training run
- [ ] Benchmark run
- [ ] Lineage (تراس‌سیبلیت کامل)
- [ ] Vector embedding population (collections track می‌شوند، پر نمی‌شوند)

---

## ۱۰. نکات کلیدی و توصیه‌ها (Key Findings & Recommendations)

### قوی‌ها (Strengths)
1. **معماری تمیز و لایه‌ای** — یک‌طرفه، testable، maintainable.
2. **Immutable outputs** — versioning + soft delete + `superseded_by_id` — تراس‌سیبلیت عالی.
3. **OpenAPI خودکار** — از کد تولید می‌شود، همیشه در روز است.
4. **دسته‌بندی کامل داده‌ها** — از ingress تا telemetry، همه modeling شده.
5. **Grafana + views** — داشبورد + ۳ view آماده برای گزارش‌گیری.
6. **تست‌های جامع** — ۱۵۷ تست + acceptance map.
7. **Idempotency + dedupe** — مقاوم در برابر replay و duplicate.

### موارد قابل بهبود (Improvements)
1. **`v_execution_matrix`** از `CROSS JOIN LATERAL` استفاده می‌کند — با رشد داده ممکن است کند شود؛ موقتاً index روی `input_file_types` نیست (jsonb array).
2. **`source_files.metadata`** (jsonb) فیلتر query با `metadata[...]` — بدون GIN index، روی حجم بالا کند.
3. **API-key scopes** (jsonb) در مدل هست ولی در middleware استفاده نمی‌شود — فعلاً همهٔ کلیدها همهٔ دسترسی‌ها را دارند.
4. **`created_by`** — UUID است ولی FK به `users` ندارد (polymorphic-ly).
5. **`integration_events.reference_type/reference_id`** — polymorphic بدون FK constraint (در مایگریشن اشاره شده که «referentially honest» است ولی DB constraint ندارد).
6. **`sim` processor** — هنوز شبیه‌ساز است؛ درایور واقعی (Whisper/LLM) در فاز بعدی.
7. **`service_call_logs`** — `duration_ms` و `http_status` ثبت می‌شوند ولی retry/circuit-breaker logic در API وجود ندارد.

### پیشنهادات (Recommendations)
- **GIN index** روی `source_files.metadata` و `automation_actions.input_file_types` برای فیلتر JSONB.
- **Scopes enforcement** در middleware (اگر کلیدها scope-limited می‌شوند).
- **Observability:** metrics Prometheus + alerting (الان فقط Grafana روی دیتابیس).
- **Rate limiting** بر اساس API-key (الان نیست).
- **Audit log** برای تغییرات کلیدی (چه کسی چه چیزی را چه زمانی تغییر داد) — فعلاً فقط `created_by` + `last_used_at`.

---

## ۱۱. خلاصهٔ سریع (TL;DR)

| بعد | وضعیت |
|---|---|
| **Framework** | Laravel 13 (PHP 8.5) |
| **دیتابیس** | PostgreSQL 16 — ۳۹ جدول + ۳ view |
| **API** | ۱۲۴ endpoint — `/api/v1` — API-key auth |
| **Swagger** | OpenAPI 3.0.3 — auto-generated — `:8161` |
| **Deploy** | Docker Compose — ۵ container (web, db, redis, worker, swagger) |
| **معماری** | Controller → Service → Repository → Model |
| **تست** | ۱۵۷ test (passing) — SQLite :memory: |
| **امنیت** | SHA-256 API-key، idempotency، dedupe، upload limits، loopback DB |
| **داشبورد** | Grafana — ۱۷ پنل — ۶ row |
| **مستندات** | README + api-usage-guide + agent-connection-guide + wiki |
| **وضعیت** | Core کامل و عملیاتی — فازهای بعدی (job engine, dataset/training execution, lineage) در پیش‌رو |

---

*این گزارش بر اساس بررسی مستقیم کد، مایگریشن‌ها، پیکربندی‌ها، و اسناد پروژه تهیه شده است. برای جزئیات بیشتر به فایل‌های مربوطه ارجاع دهید:*
- *اسکیما: `database/migrations/`*
- *API: `routes/api.php` + `app/Http/Controllers/Api/V1/`*
- *Swagger: `deploy/openapi/generate-openapi.php`*
- *دیپلوی‌منت: `deploy/docker-compose.yml` + `deploy/Dockerfile` + `deploy/entrypoint.sh` + `deploy/nginx/app.conf`*
- *مستندات: `README.md` + `plans/api-usage-guide.md`*

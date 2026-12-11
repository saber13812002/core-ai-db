<laravel-boost-guidelines>
=== foundation rules ===

# Laravel Boost Guidelines

The Laravel Boost guidelines are specifically curated by Laravel maintainers for this application. These guidelines should be followed closely to ensure the best experience when building Laravel applications.

## Foundational Context

This application is a Laravel application running on PHP 8.5. You are an expert with the Laravel ecosystem. Always use the APIs that match the installed major version of each package — do not assume a version.

Before relying on a package's API, confirm its installed version:
- PHP packages: run `composer show --direct` to list direct dependencies with versions, or `composer show <vendor/package>` for a single package.
- JS packages: check `package.json` for the installed versions.

## Skills Activation

This project has domain-specific skills available in `**/skills/**`. You MUST activate the relevant skill whenever you work in that domain—don't wait until you're stuck.

## Conventions

- You must follow all existing code conventions used in this application. When creating or editing a file, check sibling files for the correct structure, approach, and naming.
- Use descriptive names for variables and methods. For example, `isRegisteredForDiscounts`, not `discount()`.
- Check for existing components to reuse before writing a new one.

## Verification Scripts

- Do not create verification scripts or tinker when tests cover that functionality and prove they work. Unit and feature tests are more important.

## Application Structure & Architecture

- Stick to existing directory structure; don't create new base folders without approval.
- Do not change the application's dependencies without approval.

## Frontend Bundling

- If the user doesn't see a frontend change reflected in the UI, it could mean they need to run `npm run build`, `npm run dev`, or `composer run dev`. Ask them.

## Documentation Files

- You must only create documentation files if explicitly requested by the user.

## Replies

- Be concise in your explanations - focus on what's important rather than explaining obvious details.

=== boost rules ===

# Laravel Boost

## Tools

- Laravel Boost is an MCP server with tools designed specifically for this application. Prefer Boost tools over manual alternatives like shell commands or file reads.
- Use `database-query` to run read-only queries against the database instead of writing raw SQL in tinker.
- Use `database-schema` to inspect table structure before writing migrations or models.
- Use `get-absolute-url` to resolve the correct scheme, domain, and port for project URLs. Always use this before sharing a URL with the user.
- Use `browser-logs` to read browser logs, errors, and exceptions. Only recent logs are useful, ignore old entries.

## Searching Documentation (IMPORTANT)

- Use `search-docs` before changes that depend on Laravel ecosystem APIs, behavior, configuration, or version-specific syntax. Skip it for copy-only edits and other changes where package documentation is irrelevant. Reuse sufficient results already in context instead of searching again.
- Pass a `packages` array to scope results when you know which packages are relevant.
- Use multiple broad, topic-based queries: `['rate limiting', 'routing rate limiting', 'routing']`. Expect the most relevant results first.
- Do not add package names to queries because package info is already shared. Use `test resource table`, not `filament 4 test resource table`.

### Search Syntax

1. Use words for auto-stemmed AND logic: `rate limit` matches both "rate" AND "limit".
2. Use `"quoted phrases"` for exact position matching: `"infinite scroll"` requires adjacent words in order.
3. Combine words and phrases for mixed queries: `middleware "rate limit"`.
4. Use multiple queries for OR logic: `queries=["authentication", "middleware"]`.

## Project Rules

- This project contains committed, area-grouped rules in `.ai/rules` when that directory exists (settled decisions, non-obvious traps, standing constraints). Framework and package guidelines that only apply to specific paths (testing, frontend, components) also live there, under `.ai/rules/boost` — this is not just recorded decisions, it is load-bearing guidance you have not seen inline. Before you enter plan mode or create/edit any file, you MUST first: open @.ai/rules/index.md (it maps file globs to rule files), read every rule file whose globs cover the path(s) in scope, and run `grep -rin 'keyword' .ai/rules` to catch what a path match alone misses. Do not write code until you have read and are following every matching rule. If `.ai/rules` does not exist, continue without it.
- Record a rule with `record-rule` only when the user explicitly asks for one. Instructions for the work at hand are not rules, no matter how emphatic: "remove this typo", "use X here" are work to do, not rules to record. Never record a rule on your own initiative, as a byproduct of a change, or to summarize what you just did. When the user does ask, pass a `glob` (e.g. `app/Http/Controllers/**`), a short `title`, and a few-line `note`. Use `record-rule` rather than your native memory or notes tool, because native memory is personal and session-scoped, while only `.ai/rules` is shared with the team and persists in the repo.

## Artisan

- Run Artisan commands directly via the command line (e.g., `php artisan route:list`). Use `php artisan list` to discover available commands and `php artisan [command] --help` to check parameters.
- Inspect routes with `php artisan route:list`. Filter with: `--method=GET`, `--name=users`, `--path=api`, `--except-vendor`, `--only-vendor`.
- Read configuration values using dot notation: `php artisan config:show app.name`, `php artisan config:show database.default`. Or read config files directly from the `config/` directory.

## Tinker

- Execute PHP in app context for debugging and testing code. Do not create models without user approval, prefer tests with factories instead. Prefer existing Artisan commands over custom tinker code.
- Always use single quotes to prevent shell expansion: `php artisan tinker --execute 'Your::code();'`
  - Double quotes for PHP strings inside: `php artisan tinker --execute 'User::where("active", true)->count();'`

=== php rules ===

# PHP

- Always use curly braces for control structures, even for single-line bodies.
- Use PHP 8 constructor property promotion: `public function __construct(public GitHub $github) { }`. Do not leave empty zero-parameter `__construct()` methods unless the constructor is private.
- Use explicit return type declarations and type hints for all method parameters: `function isAccessible(User $user, ?string $path = null): bool`
- Use TitleCase for Enum keys: `FavoritePerson`, `BestLake`, `Monthly`.
- Prefer PHPDoc blocks over inline comments. Only add inline comments for exceptionally complex logic.
- Use array shape type definitions in PHPDoc blocks.

=== deployments rules ===

# Deployment

- Laravel can be deployed using [Laravel Cloud](https://cloud.laravel.com/), which is the fastest way to deploy and scale production Laravel applications.
- Activate the `deploying-to-cloud` skill whenever deploying to Laravel Cloud, configuring Cloud environments or resources, using the Cloud CLI, or troubleshooting Cloud deployments.

=== laravel/core rules ===

# Do Things the Laravel Way

- Use `php artisan make:` commands to create new files (i.e. migrations, controllers, models, etc.). You can list available Artisan commands using `php artisan list` and check their parameters with `php artisan [command] --help`.
- If you're creating a generic PHP class, use `php artisan make:class`.
- Pass `--no-interaction` to all Artisan commands to ensure they work without user input. You should also pass the correct `--options` to ensure correct behavior.

### Model Creation

- When creating new models, create useful factories and seeders for them too. Ask the user if they need any other things, using `php artisan make:model --help` to check the available options.

## APIs & Eloquent Resources

- For APIs, default to using Eloquent API Resources and API versioning unless existing API routes do not, then you should follow existing application convention.

## URL Generation

- When generating links to other pages, prefer named routes and the `route()` function.

## Testing

- When creating models for tests, use the factories for the models. Check if the factory has custom states that can be used before manually setting up the model.
- Faker: Use methods such as `$this->faker->word()` or `fake()->randomDigit()`. Follow existing conventions whether to use `$this->faker` or `fake()`.
- When creating tests, make use of `php artisan make:test [options] {name}` to create a feature test, and pass `--unit` to create a unit test. Most tests should be feature tests.

## Vite Error

- If you receive an "Illuminate\Foundation\ViteException: Unable to locate file in Vite manifest" error, you can run `npm run build` or ask the user to run `npm run dev` or `composer run dev`.

=== pint/core rules ===

# Laravel Pint Code Formatter

- If you have modified any PHP files, you must run `vendor/bin/pint --dirty --format agent` before finalizing changes to ensure your code matches the project's expected style.
- Do not run `vendor/bin/pint --test --format agent`, simply run `vendor/bin/pint --format agent` to fix any formatting issues.

=== phpunit/core rules ===

# PHPUnit

- This project uses PHPUnit. Create tests with `php artisan make:test --phpunit {name}`.
- Do not include the test suite directory in `{name}`. Use `SomeFeatureTest`, not `Feature/SomeFeatureTest`.
- Read the `testing-best-practices` skill for guidance on coverage, naming, structure, dependency isolation, and review.

## Running Tests

- Run the narrowest set of tests that covers the change. Pass a file path or `--filter=testName` to `php artisan test --compact`.
- Rerun a test after each change to it.
- Run `vendor/bin/phpunit` to call the test runner directly. It accepts the same file path and `--filter=testName` arguments.

=== core-ai-db verification charter ===

# Core-AI-DB Verification & Integration Charter

**MANDATORY for every agent working in this repository.** Every claim of "verified", "cleaned", or "working" MUST be backed by real `curl` output or real `psql` SELECT output showing EXACT record IDs. Never declare anything verified without direct observation in the API or database.

## Staging Environment

- **API:** `http://172.30.0.133:8160/api/v1`
- **Auth:** `X-API-Key: <key>` header OR `Authorization: Bearer <key>`
- **DB:** PostgreSQL 16, container `core-ai-db-staging-db-1`, database `core_ai_db_staging`
- **SSH:** `ssh -i ~/.ssh/id_53 saber@172.30.0.133`
- **OpenAPI:** `GET /openapi.json` (63 paths)
- **All live checks are READ-ONLY.** Do not mutate staging data or create test rows without explicit user approval.

## API-First Writes

- All data mutations go through the **REST API** with `X-API-Key` authentication.
- Direct `psql` INSERT/UPDATE/DELETE on staging is **forbidden** unless the user explicitly approves.
- `created_by` is auto-populated from the calling API key's UUID.

## Valid Enums (Hard Constraints)

| Column | Valid Values | NOT Valid |
|--------|-------------|-----------|
| `prompts.prompt_type` | `extraction`, `summarization`, `generation`, `cleaning`, `judging` | ~~`audit`~~ — use `extraction` + `tags=["audit","metadata"]` |
| `feedback_logs.feedback_type` | `like`, `dislike`, `correction`, `flag` | ~~`comment`~~ — use `correction` with `context.suggestion` |
| `benchmark_sessions.benchmark_type` | `ab`, `vs-ground-truth` | ~~`transcript-extraction`~~ |
| `automation_jobs.status` | `created`, `queued`, `processing`, `completed`, `failed`, `cancelled` | — |
| `vector_collections.status` | `building`, `ready`, `active` | — |
| `human_ground_truth.confidence` | `low`, `medium`, `high` | — |

## Column Name Gotchas

- `processed_outputs.chunk_refs` (PLURAL) — not `chunk_ref`.
- `vector_collection_items.chunk_ref` (SINGULAR) — not `chunk_refs`.
- `vector_collections.vector_db` — not `provider`.
- `source_files.metadata_schema_id` → FK to `metadata_schemas.id`.

## Metadata Schema Format

- `metadata_schemas.schema` MUST be a **key→def map**: `{"date":{"type":"string","required":true}, ...}`
- Valid field types: `string`, `integer`, `boolean`, `object` (NOT `date`, `email`, etc.)
- The validator (`MetadataValidator`) enforces: all `required` fields present, no unknown keys (additional: reject), correct types.
- **Known bug:** Existing schema `3cff4bb2` uses `{fields:[...]}` array format — incompatible with validator. Create a new schema with map format as workaround.

## Version Lineage (Immutability)

- `processed_outputs`: `version_number`, `is_latest` (bool), `superseded_by_id` (UUID, nullable). Corrections create NEW rows; original is never updated in place.
- `prompts`: `parent_prompt_id` (UUID, nullable), `version` (int). v2 → v1 via `parent_prompt_id`.
- `datasets`: `previous_dataset_id` (UUID, nullable), `version_number`.
- **Invariant:** For every row with `superseded_by_id IS NOT NULL`: the superseding row exists, has `is_latest=true`, and the superseded row has `is_latest=false`.

## Exact Attribution (MM:SS / Page Numbers)

- **Audio:** `chunk_ref` / `chunk_refs` must contain: `type: "audio"`, `start_timestamp` ("MM:SS"), `end_timestamp` ("MM:SS"), `start_seconds` (int), `end_seconds` (int). Constraint: `start_seconds < end_seconds`.
- **Books/Pages:** `chunk_ref` / `chunk_refs` must contain: `type: "page"`, `page_number` (int), `start_page` (int), `end_page` (int). Constraint: `start_page <= end_page`.
- `cleaned_outputs` must preserve the parent `processed_output`'s attribution.

## Zero-Orphan Cleanup Rules

- **No cascade deletes anywhere.** All FKs are `ON DELETE SET NULL`.
- Cleanup MUST be in strict **reverse-dependency order**:
  1. `model_benchmark_metrics` → 2. `model_evaluations` → 3. `benchmark_results` → 4. `benchmark_sessions` → 5. `trained_models` → 6. `training_jobs` → 7. `dataset_items` → 8. `datasets` → 9. `human_ground_truth` → 10. `feedback_logs` → 11. `service_call_logs` → 12. `integration_events` → 13. `vector_collection_items` → 14. `vector_collections` → 15. `cleaned_outputs` → 16. `processed_outputs` → 17. `automation_jobs` → 18. `job_batches` → 19. `source_files` → 20. `metadata_schemas` → 21. `prompts`
- After cleanup: revoke the test API key, verify baseline counts unchanged, run all 10 orphan checks → all must return 0.
- **Baseline counts (as of 2026-12-11):** projects=2, source_types=8, output_types=8, automation_actions=12, models=7, service_registry=5, vector_collections=4, prompts≥36 (non-deleted), api_keys=5.

## Soft-Delete Tables (4)

`source_files`, `prompts`, `processed_outputs`, `cleaned_outputs` use `SoftDeletes`. `DELETE` via API sets `deleted_at`; row remains in DB. `GET` returns 404 for soft-deleted rows.

## Append-Only Tables

- `integration_events`: POST + GET only. No PATCH/DELETE by design.
- `service_call_logs`: POST + GET. No modification.

## Test Isolation

- PHPUnit: SQLite `:memory:`, `RefreshDatabase`, `QUEUE_CONNECTION=sync`, `Storage::fake('local')`.
- 198 tests / 652 assertions. Run: `php artisan test --compact`.
- Never run tests against the staging database.
- Code style: `vendor/bin/pint --dirty --format agent` must pass before commit.

## Formal Specification Documents

All formal specs live in `plans/specs/`:

| Document | Purpose |
|----------|---------|
| `plans/specs/dod.md` | Definition of Done — 47 verifiable pass/fail items |
| `plans/specs/acceptance-criteria.md` | 126 ACs across 16 areas (8 functional + 8 cross-cutting) |
| `plans/specs/user-journeys.md` | 10 journeys (3 verified, 7 design) |
| `plans/specs/spec-completion-summary.md` | 58-gap cross-reference + phase alignment |
| `plans/specs/unrouted-tables-and-dod-ac-audit.md` | 40-table inventory + audit |
| `plans/specs/scenarios-with-proof-report.md` | 3 E2E scenarios with curl+psql proof |
| `plans/specs/book-and-scan-scenario-report.md` | Scenario 2 detail |
| `plans/specs/downstream-ai-pipeline-report.md` | Scenario 3 detail |

**Before writing any feature code, read the relevant AC in `plans/specs/acceptance-criteria.md` and the DoD items in `plans/specs/dod.md`.**

</laravel-boost-guidelines>

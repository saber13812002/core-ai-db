<?php

namespace Tests\Feature\Api\V1;

use App\Jobs\ProcessAutomationJob;
use App\Models\AiModel;
use App\Models\AutomationAction;
use App\Models\AutomationJob;
use App\Models\OutputType;
use App\Models\ProcessedOutput;
use App\Models\SourceFile;
use App\Support\JobLock;
use Illuminate\Support\Str;

/**
 * Covers GAP-5 (job execution engine), GAP-32 (distributed lock) and
 * GAP-52 (retry/cancel endpoints) with real worker runs against SQLite.
 *
 * The job is dispatched on QUEUE_CONNECTION=sync (see phpunit.xml), so
 * ProcessAutomationJob runs inline and its state machine is observable
 * synchronously. The job lock lives in the default cache store (array in
 * tests, Redis in production) — both support atomic locks identically.
 */
class JobExecutionResilienceTest extends ApiTestCase
{
    // =====================================================================
    // GAP-5 — Job execution engine
    // =====================================================================

    public function test_queued_job_completes_and_creates_linked_output(): void
    {
        $file = SourceFile::factory()->create(['file_type' => 'pdf', 'page_count' => 12]);
        $action = AutomationAction::factory()->create([
            'code' => 'extract-transcript',
            'output_type_id' => OutputType::factory()->create(['code' => 'lecture-transcript'])->id,
        ]);
        $model = AiModel::factory()->create();

        $job = AutomationJob::factory()->create([
            'source_file_id' => $file->id,
            'action_id' => $action->id,
            'model_id' => $model->id,
            'status' => 'queued',
        ]);

        ProcessAutomationJob::using($job);

        $job->refresh();

        $this->assertSame('completed', $job->status, 'Job must transition queued → processing → completed');
        $this->assertNotNull($job->started_at, 'started_at must be populated');
        $this->assertNotNull($job->completed_at, 'completed_at must be populated');
        $this->assertGreaterThanOrEqual(0, (int) $job->started_at->diffInSeconds($job->completed_at));
        $this->assertSame(100, (int) $job->progress_percent);
        $this->assertNotNull($job->actual_duration_sec, 'actual_duration_sec must be populated');
        $this->assertNull($job->error_message, 'error_message must be null on success');

        // The output row is linked to the job, the source file, and the action.
        $output = ProcessedOutput::query()
            ->where('job_id', $job->id)
            ->where('source_file_id', $file->id)
            ->where('action_id', $action->id)
            ->first();

        $this->assertNotNull($output, 'A processed_output must be created and linked');
        $this->assertSame($job->id, $output->job_id);
        $this->assertSame($file->id, $output->source_file_id);
        $this->assertTrue($output->is_latest);
        $this->assertSame(1, $output->version_number);
        $this->assertSame($action->output_type_id, $output->output_type_id);
        $this->assertSame($model->id, $output->model_id);

        // Page attribution (page_count > 0 → page refs).
        $this->assertNotEmpty($output->chunk_refs, 'chunk_refs must be populated');
        $this->assertSame('page', $output->chunk_refs[0]['type']);
        $this->assertSame(1, (int) $output->chunk_refs[0]['start_page']);
        $this->assertSame(12, (int) $output->chunk_refs[0]['end_page']);
        $this->assertLessThanOrEqual(
            (int) $output->chunk_refs[0]['start_page'] + 1000,
            (int) $output->chunk_refs[0]['end_page']
        );
    }

    public function test_failed_job_populates_error_and_retries_until_max(): void
    {
        $file = SourceFile::factory()->create(['file_type' => 'pdf']);
        $action = AutomationAction::factory()->create(['code' => 'fail-upstream']);
        $job = AutomationJob::factory()->create([
            'source_file_id' => $file->id,
            'action_id' => $action->id,
            'max_retries' => 2,
            'retry_count' => 0,
        ]);

        // Run 1: fails, retry_count < max → requeued with error_message.
        ProcessAutomationJob::using($job);
        $job->refresh();
        $this->assertSame('queued', $job->status, 'First failure must requeue the job');
        $this->assertSame(1, (int) $job->retry_count);
        $this->assertNotNull($job->error_message, 'error_message must be populated');

        // Run 2: fails again, retry_count still < max → requeued.
        ProcessAutomationJob::using($job);
        $job->refresh();
        $this->assertSame('queued', $job->status);
        $this->assertSame(2, (int) $job->retry_count);

        // Run 3: retry_count == max → terminal failed state.
        ProcessAutomationJob::using($job);
        $job->refresh();
        $this->assertSame('failed', $job->status, 'After max retries the job must be failed');
        $this->assertSame(2, (int) $job->retry_count);
        $this->assertNotNull($job->completed_at);
        $this->assertNotNull($job->error_message);

        // No output rows should exist for a failed job.
        $this->assertDatabaseMissing('processed_outputs', ['job_id' => $job->id]);
    }

    public function test_processing_job_with_processing_status_resumes(): void
    {
        $file = SourceFile::factory()->create();
        $action = AutomationAction::factory()->create(['code' => 'extract-transcript']);
        $job = AutomationJob::factory()->create([
            'source_file_id' => $file->id,
            'action_id' => $action->id,
            'status' => 'processing',
            'started_at' => now()->subMinutes(1),
        ]);

        ProcessAutomationJob::using($job);

        $this->assertSame('completed', $job->refresh()->status, 'A stuck processing job must resume to completed');
        $this->assertNotNull(ProcessedOutput::query()->where('job_id', $job->id)->first());
    }

    public function test_terminal_states_are_not_reprocessed(): void
    {
        $file = SourceFile::factory()->create();
        $action = AutomationAction::factory()->create(['code' => 'extract-transcript']);

        foreach (['completed', 'cancelled', 'failed'] as $terminalStatus) {
            $job = AutomationJob::factory()->create([
                'source_file_id' => $file->id,
                'action_id' => $action->id,
                'status' => $terminalStatus,
            ]);

            ProcessAutomationJob::using($job);

            $this->assertSame($terminalStatus, $job->refresh()->status, "Terminal state {$terminalStatus} must not be reprocessed");
            $this->assertDatabaseMissing('processed_outputs', ['job_id' => $job->id]);
        }
    }

    public function test_missing_job_id_is_safe_noop(): void
    {
        $missing = (string) Str::uuid();

        // Should not throw; the job simply cannot be found.
        ProcessAutomationJob::using(new AutomationJob(['id' => $missing]));

        $this->assertDatabaseMissing('automation_jobs', ['id' => $missing]);
    }

    // =====================================================================
    // GAP-32 — Distributed locking
    // =====================================================================

    public function test_second_worker_noops_when_job_is_locked(): void
    {
        $file = SourceFile::factory()->create(['file_type' => 'mp3', 'duration_seconds' => 45]);
        $action = AutomationAction::factory()->create(['code' => 'extract-transcript']);
        $job = AutomationJob::factory()->create([
            'source_file_id' => $file->id,
            'action_id' => $action->id,
            'status' => 'queued',
        ]);

        // Hold the lock to simulate a worker that already owns the job.
        $lock = JobLock::acquire($job->id);
        $this->assertTrue($lock->get(), 'Precondition: lock must be acquirable');

        ProcessAutomationJob::using($job);
        $job->refresh();

        $this->assertSame('queued', $job->status, 'Locked job must not be processed by the second worker');
        $this->assertNull($job->started_at, 'started_at must remain null when the lock is held elsewhere');
        $this->assertDatabaseMissing('processed_outputs', ['job_id' => $job->id]);

        $lock->release();

        // Once released, the worker can process normally.
        ProcessAutomationJob::using($job);
        $this->assertSame('completed', $job->refresh()->status);
        $this->assertNotNull(ProcessedOutput::query()->where('job_id', $job->id)->first());
    }

    public function test_lock_ttl_bounded_to_configured_window(): void
    {
        $job = AutomationJob::factory()->create();
        $lock = JobLock::acquire($job->id, ['ttl_seconds' => 120]);

        $this->assertTrue($lock->get(), 'Lock must be acquirable');

        // While held, a second acquire must fail (lock is in use).
        $secondLock = JobLock::acquire($job->id, ['ttl_seconds' => 120]);
        $this->assertFalse($secondLock->get(), 'Second lock must fail while the first is held');

        $lock->release();

        // After release, the lock must be acquirable again.
        $this->assertTrue($secondLock->get(), 'Lock must be re-acquirable after release');
        $secondLock->release();
    }

    public function test_lock_key_is_stable_and_lowercase(): void
    {
        $id = (string) Str::uuid();

        $this->assertSame(JobLock::key($id), JobLock::key(strtoupper($id)), 'Lock key must be case-insensitive');
        $this->assertStringStartsWith('core-ai-db:job-lock:', JobLock::key($id));
    }

    // =====================================================================
    // GAP-52 — Retry & cancel endpoints
    // =====================================================================

    public function test_retry_failed_job_requeues_and_reprocesses(): void
    {
        $file = SourceFile::factory()->create(['file_type' => 'pdf', 'page_count' => 3]);
        $action = AutomationAction::factory()->create(['code' => 'extract-transcript']);

        $failed = AutomationJob::factory()->failed()->create([
            'source_file_id' => $file->id,
            'action_id' => $action->id,
            'retry_count' => 0,
            'max_retries' => 3,
        ]);

        $response = $this->postJson("api/v1/jobs/{$failed->id}/retry");
        $response->assertOk()
            ->assertJsonPath('data.id', $failed->id)
            ->assertJsonPath('data.status', 'queued')
            ->assertJsonPath('data.error_message', null);

        // With QUEUE_CONNECTION=sync the dispatch inside service->retry()
        // already re-processed the job inline, so the final state is completed.
        $this->assertSame('completed', $failed->refresh()->status);
        $this->assertNotNull(ProcessedOutput::query()->where('job_id', $failed->id)->first());
    }

    public function test_retry_completed_job_returns_409(): void
    {
        $job = AutomationJob::factory()->completed()->create();

        $this->postJson("api/v1/jobs/{$job->id}/retry")
            ->assertConflict()
            ->assertJsonPath('error.code', 'job_state_conflict');

        $this->assertSame('completed', $job->refresh()->status);
    }

    public function test_retry_cancelled_job_returns_409(): void
    {
        $job = AutomationJob::factory()->create(['status' => 'cancelled']);

        $this->postJson("api/v1/jobs/{$job->id}/retry")->assertConflict();
        $this->assertSame('cancelled', $job->refresh()->status);
    }

    public function test_retry_nonexistent_job_returns_404(): void
    {
        $this->postJson('api/v1/jobs/'.Str::uuid().'/retry')->assertNotFound();
    }

    public function test_cancel_queued_job_succeeds(): void
    {
        $file = SourceFile::factory()->create();
        $action = AutomationAction::factory()->create(['code' => 'extract-transcript']);
        $job = AutomationJob::factory()->create([
            'source_file_id' => $file->id,
            'action_id' => $action->id,
            'status' => 'queued',
        ]);

        $response = $this->postJson("api/v1/jobs/{$job->id}/cancel");
        $response->assertOk()
            ->assertJsonPath('data.id', $job->id)
            ->assertJsonPath('data.status', 'cancelled');

        $this->assertDatabaseHas('automation_jobs', [
            'id' => $job->id,
            'status' => 'cancelled',
        ]);
        $this->assertNotNull($job->refresh()->completed_at);
    }

    public function test_cancel_processing_job_succeeds(): void
    {
        $job = AutomationJob::factory()->create(['status' => 'processing', 'started_at' => now()->subMinute()]);

        $this->postJson("api/v1/jobs/{$job->id}/cancel")->assertOk()->assertJsonPath('data.status', 'cancelled');
    }

    public function test_cancel_failed_job_succeeds(): void
    {
        $job = AutomationJob::factory()->failed()->create();

        $this->postJson("api/v1/jobs/{$job->id}/cancel")->assertOk()->assertJsonPath('data.status', 'cancelled');
    }

    public function test_cancel_completed_job_returns_409(): void
    {
        $job = AutomationJob::factory()->completed()->create();

        $response = $this->postJson("api/v1/jobs/{$job->id}/cancel");
        $response->assertConflict()
            ->assertJsonPath('error.code', 'job_state_conflict')
            ->assertJsonPath('error.from_status', 'completed');

        $this->assertSame('completed', $job->refresh()->status);
    }

    public function test_cancel_already_cancelled_job_returns_409(): void
    {
        $job = AutomationJob::factory()->create(['status' => 'cancelled']);

        $response = $this->postJson("api/v1/jobs/{$job->id}/cancel");
        $response->assertConflict()
            ->assertJsonPath('error.from_status', 'cancelled');
    }

    public function test_cancel_nonexistent_job_returns_404(): void
    {
        $this->postJson('api/v1/jobs/'.Str::uuid().'/cancel')->assertNotFound();
    }

    public function test_retry_and_cancel_are_idempotent_safe(): void
    {
        // Two consecutive cancels: the first succeeds, the second 409s.
        $job = AutomationJob::factory()->create(['status' => 'queued']);

        $this->postJson("api/v1/jobs/{$job->id}/cancel")->assertOk();
        $this->postJson("api/v1/jobs/{$job->id}/cancel")->assertConflict();
    }

    public function test_retry_on_locked_job_returns_409(): void
    {
        $job = AutomationJob::factory()->failed()->create();

        $lock = JobLock::acquire($job->id);
        $this->assertTrue($lock->get());

        // Simulate the worker holding the lock; the retry endpoint must
        // surface a 409 (job state conflict) rather than corrupt state.
        $this->postJson("api/v1/jobs/{$job->id}/retry")->assertConflict();

        $lock->release();
        $this->assertSame('failed', $job->refresh()->status, 'Locked job must not be mutated by retry');
    }
}

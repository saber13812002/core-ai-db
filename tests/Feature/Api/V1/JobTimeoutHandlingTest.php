<?php

namespace Tests\Feature\Api\V1;

use App\Jobs\ProcessAutomationJob;
use App\Models\AiModel;
use App\Models\AutomationAction;
use App\Models\AutomationJob;
use App\Models\OutputType;
use App\Models\ProcessedOutput;
use App\Models\SourceFile;

/**
 * GAP-24: jobs carrying `timeout_seconds` that exceed their bound fail
 * cleanly with a clear `error_message` and follow the retry/failed state
 * machine — they never hang and never complete.
 *
 * The timeout is triggered deterministically via
 * `request_payload.simulate_timeout` (SimProcessor) and the elapsed-time
 * guard in ProcessAutomationJob; no real sleeping is required.
 */
class JobTimeoutHandlingTest extends ApiTestCase
{
    /**
     * @return array<string, mixed>
     */
    protected function timeoutJobAttributes(?int $timeoutSeconds, int $maxRetries = 2): array
    {
        $file = SourceFile::factory()->create(['file_type' => 'pdf', 'page_count' => 5]);
        $action = AutomationAction::factory()->create([
            'code' => 'extract-transcript',
            'output_type_id' => OutputType::factory()->create(['code' => 'lecture-transcript'])->id,
        ]);
        $model = AiModel::factory()->create();

        return [
            'source_file_id' => $file->id,
            'action_id' => $action->id,
            'model_id' => $model->id,
            'status' => 'queued',
            'max_retries' => $maxRetries,
            'retry_count' => 0,
            'timeout_seconds' => $timeoutSeconds,
            'request_payload' => ['simulate_timeout' => true],
        ];
    }

    public function test_timeout_job_retries_until_max_then_fails(): void
    {
        $job = AutomationJob::factory()->create($this->timeoutJobAttributes(10, 2));

        // Run 1: timeout → retry_count < max → requeued + clear error message.
        ProcessAutomationJob::using($job);
        $job->refresh();
        $this->assertSame('queued', $job->status, 'Timed-out job must be requeued while retries remain');
        $this->assertSame(1, (int) $job->retry_count);
        $this->assertNotNull($job->error_message, 'error_message must be populated on timeout');
        $this->assertStringContainsString('timeout', strtolower((string) $job->error_message),
            'error_message must clearly reference the timeout');

        // Run 2: timeout again, still under max → requeued.
        ProcessAutomationJob::using($job);
        $job->refresh();
        $this->assertSame('queued', $job->status);
        $this->assertSame(2, (int) $job->retry_count);

        // Run 3: retry_count == max → terminal failed state.
        ProcessAutomationJob::using($job);
        $job->refresh();
        $this->assertSame('failed', $job->status, 'After exhausting retries a timed-out job must be failed');
        $this->assertNotNull($job->completed_at, 'failed job must record completed_at');
        $this->assertStringContainsString('timeout', strtolower((string) $job->error_message));

        // A failed/timeout job must never produce an output row.
        $this->assertDatabaseMissing('processed_outputs', ['job_id' => $job->id]);
    }

    public function test_timeout_job_with_zero_max_retries_fails_immediately(): void
    {
        $job = AutomationJob::factory()->create($this->timeoutJobAttributes(5, 0));

        ProcessAutomationJob::using($job);

        $job->refresh();
        $this->assertSame('failed', $job->status, 'With max_retries=0 the timed-out job must fail immediately');
        $this->assertSame(0, (int) $job->retry_count);
        $this->assertStringContainsString('timeout', strtolower((string) $job->error_message));
        $this->assertDatabaseMissing('processed_outputs', ['job_id' => $job->id]);
    }

    public function test_job_without_timeout_is_not_affected_by_simulate_flag(): void
    {
        $job = AutomationJob::factory()->create($this->timeoutJobAttributes(null, 3));

        ProcessAutomationJob::using($job);

        $this->assertSame('completed', $job->refresh()->status,
            'A job with no timeout bound must complete even if the payload requests a timeout');
        $this->assertNotNull(ProcessedOutput::query()->where('job_id', $job->id)->first());
    }

    public function test_job_with_timeout_and_no_simulate_flag_completes(): void
    {
        $job = AutomationJob::factory()->create([
            'source_file_id' => SourceFile::factory()->create(['file_type' => 'pdf', 'page_count' => 3])->id,
            'action_id' => AutomationAction::factory()->create(['code' => 'extract-transcript'])->id,
            'model_id' => AiModel::factory()->create(),
            'status' => 'queued',
            'timeout_seconds' => 60,
            // No simulate_timeout → the deterministic hook is off; work finishes
            // well within 60s, so the elapsed-time guard does not trip.
        ]);

        ProcessAutomationJob::using($job);

        $this->assertSame('completed', $job->refresh()->status,
            'A fast job within its timeout must complete');
        $this->assertNull($job->error_message);
    }

    public function test_timeout_error_visible_via_api(): void
    {
        $job = AutomationJob::factory()->create($this->timeoutJobAttributes(10, 0));

        ProcessAutomationJob::using($job);

        $this->getJson('api/v1/jobs/'.$job->id)
            ->assertOk()
            ->assertJsonPath('data.status', 'failed')
            ->assertJsonPath('data.timeout_seconds', 10)
            ->assertJsonPath('data.error_message', $job->refresh()->error_message);
    }
}

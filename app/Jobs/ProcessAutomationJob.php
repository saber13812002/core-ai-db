<?php

namespace App\Jobs;

use App\Models\AutomationJob;
use App\Services\Processing\JobProcessor;
use Illuminate\Bus\Queueable;
use Illuminate\Contracts\Queue\ShouldBeUnique;
use Illuminate\Contracts\Queue\ShouldQueue;
use Illuminate\Foundation\Bus\Dispatchable;
use Illuminate\Queue\InteractsWithQueue;
use Illuminate\Queue\SerializesModels;
use Illuminate\Support\Carbon;
use Illuminate\Support\Facades\Log;
use Throwable;

/**
 * Queue job that runs one automation job end-to-end (GAP-5): transitions
 * the job queued → processing → completed/failed, populates started_at /
 * completed_at / retry_count / error_message / actuals, and creates the
 * linked processed_output on success.
 *
 * Concurrency safety (GAP-32): the job acquires an atomic cache lock for
 * the job id and re-checks the job's status inside the lock, so a second
 * concurrent dispatch (or a retry endpoint call) observes the state change
 * and no-ops instead of double-processing.
 *
 * @implements ShouldQueue<AutomationJob>
 */
class ProcessAutomationJob implements ShouldQueue, ShouldBeUnique
{
    use Dispatchable, InteractsWithQueue, Queueable, SerializesModels;

    /**
     * Queue this job for processing on the given connection (sync in tests).
     */
    public function __construct(
        public string $jobId,
    ) {}

    public static function using(AutomationJob $job): self
    {
        return new self($job->getKey());
    }

    /**
     * Unique by job id: the queue will not enqueue a duplicate of a job
     * that is already pending/in-flight.
     */
    public function uniqueId(): string
    {
        return $this->jobId;
    }

    public function uniqueFor(): int
    {
        return 3600;
    }

    /**
     * Process the job. Exceptions here are caught by the framework; the
     * job marks itself failed (or requeued if retries remain) so the state
     * transition always happens regardless of how the exception is raised.
     */
    public function handle(JobProcessor $processor): void
    {
        $job = AutomationJob::query()->whereKey($this->jobId)->first();

        if ($job === null) {
            Log::warning("ProcessAutomationJob: job {$this->jobId} not found, skipping.");

            return;
        }

        $lock = \App\Support\JobLock::acquire($job->id);

        if (! $lock->get()) {
            // Another worker (or a concurrent retry) already owns this job.
            // Marking it would clobber their state — no-op instead.
            Log::info("ProcessAutomationJob: job {$job->id} is locked by another worker, skipping.");

            return;
        }

        try {
            // Re-read inside the lock so we act on the freshest state.
            $job->refresh();

            if ($job->status === 'processing') {
                // A previous run crashed mid-flight; resume it.
                $this->doProcess($job, $processor);

                return;
            }

            if (! in_array($job->status, ['queued', 'created'], true)) {
                // Terminal state (completed/failed/cancelled) — nothing to do.
                return;
            }

            $this->doProcess($job, $processor);
        } finally {
            $lock->release();
        }
    }

    /**
     * The actual state machine: processing → completed | failed.
     */
    protected function doProcess(AutomationJob $job, JobProcessor $processor): void
    {
        $startedAt = Carbon::now();

        $job->forceFill([
            'status' => 'processing',
            'started_at' => $startedAt,
            'error_message' => null,
        ])->save();

        try {
            $output = $processor->process($job);

            $job->forceFill([
                'status' => 'completed',
                'completed_at' => Carbon::now(),
                'progress_percent' => 100,
                'actual_duration_sec' => $startedAt->diffInSeconds(Carbon::now()),
                'token_count' => $output->token_count,
                'response_payload' => [
                    'output_id' => $output->id,
                    'output_type_id' => $output->output_type_id,
                ],
            ])->save();
        } catch (Throwable $e) {
            $this->failJob($job, $e->getMessage());
        }
    }

    /**
     * Move the job to failed (or requeue it) depending on retry_count /
     * max_retries. error_message is always populated.
     */
    protected function failJob(AutomationJob $job, string $errorMessage): void
    {
        $job->forceFill([
            'error_message' => $errorMessage,
        ]);

        if ($job->retry_count < $job->max_retries) {
            $job->retry_count += 1;
            $job->status = 'queued';
            $job->completed_at = null;
            $job->started_at = null;
        } else {
            $job->status = 'failed';
            $job->completed_at = Carbon::now();
        }

        $job->save();
    }
}

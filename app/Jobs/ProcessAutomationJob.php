<?php

namespace App\Jobs;

use App\Models\AutomationJob;
use App\Services\Processing\JobProcessor;
use App\Services\Processing\JobTimeoutException;
use App\Support\JobLock;
use Illuminate\Bus\Queueable;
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
 * and no-ops instead of double-processing. Because that lock — not a queue
 * unique-id — is the real dedup mechanism, this job intentionally does NOT
 * implement ShouldBeUnique (a unique queue lock would wrongly suppress the
 * deliberate re-dispatches that power the retry / re-run state machine).
 *
 * NOTE: `ProcessAutomationJob` carries its id in the constructor, so it is
 * always created explicitly via the `using()` factory below (which also
 * performs the dispatch). The trait's static `dispatch()`/`dispatchSync()`
 * helpers are unusable for this class because they construct `new static()`
 * with no arguments.
 *
 * @implements ShouldQueue<AutomationJob>
 */
class ProcessAutomationJob implements ShouldQueue
{
    use Dispatchable, InteractsWithQueue, Queueable, SerializesModels;

    /**
     * Queue this job for processing on the given connection (sync in tests).
     */
    public function __construct(
        public string $jobId,
    ) {}

    /**
     * Create the job AND dispatch it in one call. Returns the job id.
     *
     * Because the constructor carries state, the framework's static
     * `dispatch()` helpers cannot be used (they would `new static()` with
     * no arguments). This is the single supported way to enqueue a job.
     */
    public static function using(AutomationJob $job, ?string $queue = null): string
    {
        $instance = new static((string) $job->getKey());

        if ($queue !== null) {
            $instance->onQueue($queue);
        }

        // The Dispatchable::dispatch() helper forwards its arguments to
        // `new static(...)`, so we must pass the job id explicitly; a bare
        // ->dispatch() would construct with zero arguments and fail.
        $instance->dispatch($instance->jobId);

        return (string) $job->getKey();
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

        $lock = JobLock::acquire($job->id);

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

            $elapsed = $startedAt->diffInSeconds(Carbon::now());

            if ($job->timeout_seconds !== null && $elapsed > (int) $job->timeout_seconds) {
                throw new JobTimeoutException(
                    'Job exceeded its timeout of '.$job->timeout_seconds.' seconds (ran '.$elapsed.'s).'
                );
            }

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

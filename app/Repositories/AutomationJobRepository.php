<?php

namespace App\Repositories;

use App\Models\AutomationJob;
use App\Support\JobLock;
use Illuminate\Contracts\Pagination\LengthAwarePaginator;
use Illuminate\Database\Eloquent\Builder;
use Throwable;

class AutomationJobRepository extends BaseRepository
{
    public function __construct(AutomationJob $model)
    {
        parent::__construct($model);
    }

    /**
     * Paginated list filtered by status, origin source, automation flag,
     * source file and batch.
     */
    public function listWithFilters(
        ?string $status = null,
        ?string $source = null,
        ?bool $isAutomatic = null,
        ?string $sourceFileId = null,
        ?string $batchId = null,
        int $perPage = 15,
    ): LengthAwarePaginator {
        return $this->query()
            ->when($status !== null && $status !== '', fn (Builder $query) => $query->where('status', $status))
            ->when($source !== null && $source !== '', fn (Builder $query) => $query->where('source', $source))
            ->when($isAutomatic !== null, fn (Builder $query) => $query->where('is_automatic', $isAutomatic))
            ->when($sourceFileId !== null, fn (Builder $query) => $query->where('source_file_id', $sourceFileId))
            ->when($batchId !== null, fn (Builder $query) => $query->where('batch_id', $batchId))
            ->latest('created_at')
            ->paginate($perPage);
    }

    /**
     * Atomically transition a job from queued/failed/processing back to
     * queued so a worker can pick it up again. Returns true when the
     * transition was applied.
     *
     * @throws \App\Exceptions\JobStateConflictException when the current
     *         state does not allow a retry
     */
    public function retry(string $id): bool
    {
        return $this->transition(
            $id,
            from: ['queued', 'failed', 'processing', 'created'],
            to: 'queued',
            extra: fn (AutomationJob $job) => ['error_message' => null, 'started_at' => null, 'completed_at' => null],
            conflictMessage: fn (AutomationJob $job) => match ($job->status) {
                'completed' => 'Cannot retry a completed job. Create a new job to re-run the action.',
                'cancelled' => 'Cannot retry a cancelled job. Create a new job to re-run the action.',
                default => 'Cannot retry a job in "'.$job->status.'" state.',
            },
            action: 'retry',
        );
    }

    /**
     * Atomically transition a job to cancelled. Returns true when the
     * transition was applied.
     *
     * @throws \App\Exceptions\JobStateConflictException when the current
     *         state does not allow cancellation
     */
    public function cancel(string $id): bool
    {
        return $this->transition(
            $id,
            from: ['queued', 'created', 'processing', 'failed'],
            to: 'cancelled',
            extra: fn (AutomationJob $job) => ['completed_at' => now()],
            conflictMessage: fn (AutomationJob $job) => match ($job->status) {
                'completed' => 'Cannot cancel a completed job.',
                'cancelled' => 'Job is already cancelled.',
                default => 'Cannot cancel a job in "'.$job->status.'" state.',
            },
            action: 'cancel',
        );
    }

    /**
     * Shared state-machine: find the job, verify its current status is in
     * $from, and apply the $to status. Runs inside a DB transaction and a
     * cache lock so concurrent retry/cancel/worker dispatches cannot race.
     *
     * @param  list<string>  $from  statuses that allow the transition
     * @param  callable(AutomationJob): array<string, mixed>  $extra
     * @param  callable(AutomationJob): string  $conflictMessage
     */
    protected function transition(
        string $id,
        array $from,
        string $to,
        callable $extra,
        callable $conflictMessage,
        string $action,
    ): bool {
        $lock = JobLock::acquire($id);

        if (! $lock->get()) {
            throw new \App\Exceptions\JobStateConflictException(
                'unknown',
                $action,
                'Job is currently being processed by another worker. Try again shortly.',
            );
        }

        try {
            return $this->transaction(fn () => $this->transitionLocked($id, $from, $to, $extra, $conflictMessage, $action));
        } finally {
            $lock->release();
        }
    }

    /**
     * @param  list<string>  $from
     * @param  callable(AutomationJob): array<string, mixed>  $extra
     * @param  callable(AutomationJob): string  $conflictMessage
     */
    protected function transitionLocked(
        string $id,
        array $from,
        string $to,
        callable $extra,
        callable $conflictMessage,
        string $action,
    ): bool {
        // Re-read inside the lock so we act on the freshest row.
        /** @var AutomationJob|null $job */
        $job = $this->query()->whereKey($id)->first();

        if ($job === null) {
            AutomationJob::query()->whereKey($id)->firstOrFail();

            throw new \App\Exceptions\JobStateConflictException($job->status, $action, 'Job not found.');
        }

        if (! in_array($job->status, $from, true)) {
            throw new \App\Exceptions\JobStateConflictException(
                $job->status,
                $action,
                $conflictMessage($job),
            );
        }

        $job->forceFill(array_merge(['status' => $to], $extra($job)))->save();

        return true;
    }

    /**
     * @param  callable(): mixed  $callback
     * @template T
     * @return T
     */
    private function transaction(callable $callback)
    {
        return \Illuminate\Support\Facades\DB::transaction($callback);
    }
}

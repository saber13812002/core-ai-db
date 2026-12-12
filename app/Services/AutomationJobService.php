<?php

namespace App\Services;

use App\Jobs\ProcessAutomationJob;
use App\Models\AutomationJob;
use App\Repositories\AutomationJobRepository;
use Illuminate\Contracts\Pagination\LengthAwarePaginator;
use Throwable;

class AutomationJobService extends BaseService
{
    public function __construct(AutomationJobRepository $repository)
    {
        parent::__construct($repository);
    }

    public function listWithFilters(
        ?string $status = null,
        ?string $source = null,
        ?bool $isAutomatic = null,
        ?string $sourceFileId = null,
        ?string $batchId = null,
        int $perPage = 15,
    ): LengthAwarePaginator {
        return $this->repository->listWithFilters($status, $source, $isAutomatic, $sourceFileId, $batchId, $perPage);
    }

    /**
     * Enqueue the job for processing on the configured queue connection.
     * Returns the (refreshed) job. The transition itself is performed by
     * the worker once it acquires the job lock.
     */
    public function enqueue(AutomationJob $job): AutomationJob
    {
        if (in_array($job->status, ['completed', 'cancelled'], true)) {
            throw new \App\Exceptions\JobStateConflictException(
                $job->status,
                'enqueue',
                'Cannot enqueue a job that is already terminal.',
            );
        }

        $job->forceFill(['status' => 'queued'])->save();

        ProcessAutomationJob::using($job)->dispatch(
            onQueue: (string) config('queue.default', 'default')
        );

        return $job->refresh();
    }

    /**
     * Retry a job: reset it to queued and re-enqueue. Throws
     * JobStateConflictException when the current state forbids a retry.
     */
    public function retry(AutomationJob $job): AutomationJob
    {
        $this->repository->retry($job->getKey());

        $job = $job->refresh();
        ProcessAutomationJob::using($job)->dispatch();

        return $job;
    }

    /**
     * Cancel a job. Throws JobStateConflictException when the current
     * state forbids cancellation (e.g. already completed).
     */
    public function cancel(AutomationJob $job): AutomationJob
    {
        $this->repository->cancel($job->getKey());

        return $job->refresh();
    }
}

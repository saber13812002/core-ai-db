<?php

namespace App\Services;

use App\Exceptions\FlowHasNoStepsException;
use App\Models\AutomationFlow;
use App\Models\AutomationJob;
use App\Models\JobBatch;
use App\Models\SourceFile;
use App\Repositories\AutomationFlowRepository;
use Illuminate\Support\Facades\DB;

class AutomationFlowService extends BaseService
{
    public function __construct(
        AutomationFlowRepository $repository,
        protected AutomationJobService $jobService,
        protected JobBatchService $batchService,
    ) {
        parent::__construct($repository);
    }

    /**
     * GAP-47: run a flow against a source file.
     *
     * Creates a {@see JobBatch} plus one {@see AutomationJob} per step in the
     * flow's ordered `steps`, links each job to the flow and the source file,
     * and enqueues every job on the default queue — all inside one transaction.
     *
     * @param  array<string, mixed>  $input  source_file_id, batch_name?, metadata?
     * @return array{batch: JobBatch, jobs: AutomationJob[]}
     *
     * @throws FlowHasNoStepsException when the flow defines no steps
     */
    public function execute(AutomationFlow $flow, array $input): array
    {
        $steps = $flow->steps ?? [];

        if (count($steps) === 0) {
            throw new FlowHasNoStepsException('Flow '.$flow->name.' has no steps to execute.');
        }

        /** @var SourceFile $sourceFile validated by the request */
        $sourceFile = SourceFile::query()->findOrFail($input['source_file_id']);

        $jobs = DB::transaction(function () use ($flow, $sourceFile, $input, $steps): array {
            $batch = $this->batchService->createWithEstimate([
                'name' => $input['batch_name'] ?? sprintf('flow-%s', $flow->id),
                'status' => 'queued',
                'triggered_by' => 'flow-execute',
                'scheduled_for' => null,
            ]);

            $created = [];

            foreach ($steps as $index => $step) {
                $step = (array) $step;

                $job = AutomationJob::query()->create([
                    'batch_id' => $batch->id,
                    'source_file_id' => $sourceFile->id,
                    'action_id' => $step['action_id'] ?? $flow->action_id,
                    'flow_id' => $flow->id,
                    'model_id' => $step['model_id'] ?? null,
                    'prompt_id' => $step['prompt_id'] ?? null,
                    'status' => 'queued',
                    'priority' => $step['priority'] ?? ($index + 1),
                    'source' => 'flow',
                    'is_automatic' => true,
                    'request_payload' => [
                        'step_index' => $index,
                        'flow_id' => $flow->id,
                        'metadata' => $input['metadata'] ?? null,
                    ],
                ]);

                $this->jobService->enqueue($job);

                $created[] = $job->refresh();
            }

            return $created;
        });

        return [
            'batch' => JobBatch::query()->with('jobs')->findOrFail($jobs[0]->batch_id),
            'jobs' => $jobs,
        ];
    }
}

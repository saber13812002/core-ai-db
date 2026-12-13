<?php

namespace Tests\Feature\Api\V1;

use App\Models\AutomationAction;
use App\Models\AutomationFlow;
use App\Models\AutomationJob;
use App\Models\JobBatch;
use App\Models\SourceFile;
use Illuminate\Support\Str;

/**
 * GAP-47: `POST /api/v1/automation-flows/{automationFlow}/execute`.
 *
 * Running a flow against a source file creates one `job_batches` record and
 * one ordered `automation_jobs` row per step, links each job to the flow and
 * source file, and enqueues them. Returns 201 with the batch + jobs. 404 when
 * the flow or source file is missing, 422 on invalid input or empty steps.
 *
 * With QUEUE_CONNECTION=sync the enqueue dispatches inline, so each job is
 * processed immediately and the batch's jobs reach a terminal state.
 */
class FlowExecutionTest extends ApiTestCase
{
    /**
     * A flow whose ordered steps all fall back to its own action.
     */
    protected function flowWithSteps(int $stepCount = 2): AutomationFlow
    {
        $action = AutomationAction::factory()->create(['code' => 'extract-transcript']);

        $steps = [];
        for ($i = 0; $i < $stepCount; $i++) {
            $steps[] = ['action_id' => $action->id, 'priority' => $i + 1];
        }

        return AutomationFlow::factory()->create([
            'action_id' => $action->id,
            'steps' => $steps,
        ]);
    }

    public function test_execute_creates_batch_and_ordered_jobs(): void
    {
        $flow = $this->flowWithSteps(3);
        $file = SourceFile::factory()->create(['file_type' => 'pdf', 'page_count' => 4]);

        $response = $this->postJson("api/v1/automation-flows/{$flow->id}/execute", [
            'source_file_id' => $file->id,
            'batch_name' => 'My Flow Run',
            'metadata' => ['trigger' => 'test', 'n' => 3],
        ]);

        $response->assertCreated()
            ->assertJsonPath('data.batch.name', 'My Flow Run')
            ->assertJsonPath('data.batch.triggered_by', 'flow-execute')
            ->assertJsonCount(3, 'data.jobs');

        $batchId = $response->json('data.batch.id');
        $this->assertNotNull($batchId);

        // One batch row.
        $this->assertDatabaseHas('job_batches', [
            'id' => $batchId,
            'name' => 'My Flow Run',
            'triggered_by' => 'flow-execute',
            'status' => 'queued',
        ]);

        // Three jobs, all linked to the flow + source file + batch.
        $jobs = AutomationJob::query()
            ->where('batch_id', $batchId)
            ->orderBy('id')
            ->get();

        $this->assertCount(3, $jobs);

        foreach ($jobs as $job) {
            $this->assertSame($flow->id, $job->flow_id);
            $this->assertSame($file->id, $job->source_file_id);
            $this->assertSame('flow', $job->source);
            $this->assertTrue($job->is_automatic);
        }

        // Step ordering preserved (priority 1, 2, 3).
        $this->assertSame([1, 2, 3], $jobs->map(fn ($j) => (int) $j->priority)->all());

        // The first job's payload stamps the step index + metadata.
        $this->assertSame(0, (int) $jobs[0]->request_payload['step_index']);
        $this->assertSame('test', $jobs[0]->request_payload['metadata']['trigger']);

        // Sync queue → each enqueued job already ran inline and completed.
        $this->assertTrue($jobs->every(fn ($j) => $j->refresh()->status === 'completed'),
            'With the sync queue every flow job must process to completion');
    }

    public function test_execute_steps_may_omit_action_and_fall_back_to_flow_action(): void
    {
        $flow = $this->flowWithSteps(2); // steps carry the action; now override to null.
        $flow->steps = [
            ['priority' => 1], // no action_id → falls back to flow->action_id
            ['priority' => 2],
        ];
        $flow->save();

        $file = SourceFile::factory()->create(['file_type' => 'pdf']);

        $this->postJson("api/v1/automation-flows/{$flow->id}/execute", [
            'source_file_id' => $file->id,
        ])->assertCreated()->assertJsonCount(2, 'data.jobs');

        $batchId = AutomationJob::query()->where('flow_id', $flow->id)->first()->batch_id;
        $this->assertTrue(
            AutomationJob::query()
                ->where('batch_id', $batchId)
                ->where('action_id', $flow->action_id)
                ->count() === 2,
            'Jobs with no per-step action must inherit the flow action',
        );
    }

    public function test_execute_nonexistent_flow_returns_404(): void
    {
        $file = SourceFile::factory()->create(['file_type' => 'pdf']);

        $this->postJson('api/v1/automation-flows/'.Str::uuid().'/execute', [
            'source_file_id' => $file->id,
        ])->assertNotFound();
    }

    public function test_execute_missing_source_file_returns_404(): void
    {
        $flow = $this->flowWithSteps(1);

        $this->postJson("api/v1/automation-flows/{$flow->id}/execute", [
            'source_file_id' => (string) Str::uuid(),
        ])->assertNotFound();
    }

    public function test_execute_missing_source_file_id_returns_422(): void
    {
        $flow = $this->flowWithSteps(1);

        $this->postJson("api/v1/automation-flows/{$flow->id}/execute", [])
            ->assertUnprocessable()
            ->assertJsonValidationErrors(['source_file_id']);
    }

    public function test_execute_invalid_source_file_type_returns_422(): void
    {
        $flow = $this->flowWithSteps(1);

        $this->postJson("api/v1/automation-flows/{$flow->id}/execute", [
            'source_file_id' => 'not-a-uuid',
        ])->assertUnprocessable()->assertJsonValidationErrors(['source_file_id']);
    }

    public function test_execute_flow_without_steps_returns_422(): void
    {
        $flow = AutomationFlow::factory()->withoutSteps()->create();
        $file = SourceFile::factory()->create(['file_type' => 'pdf']);

        $response = $this->postJson("api/v1/automation-flows/{$flow->id}/execute", [
            'source_file_id' => $file->id,
        ]);

        $response->assertUnprocessable()->assertJsonPath('error.code', 'flow_has_no_steps');

        // Nothing was created.
        $this->assertSame(0, JobBatch::query()->count());
        $this->assertSame(0, AutomationJob::query()->where('flow_id', $flow->id)->count());
    }

    public function test_execute_returns_batch_with_jobs_collection(): void
    {
        $flow = $this->flowWithSteps(2);
        $file = SourceFile::factory()->create(['file_type' => 'pdf']);

        $data = $this->postJson("api/v1/automation-flows/{$flow->id}/execute", [
            'source_file_id' => $file->id,
        ])->assertCreated()->json('data');

        // The batch resource exposes its (sync-processed) jobs.
        $this->assertArrayHasKey('jobs', $data['batch']);
        $this->assertCount(2, $data['batch']['jobs']);

        // Each job in the response carries the flow id.
        foreach ($data['jobs'] as $job) {
            $this->assertSame($flow->id, $job['flow_id']);
            $this->assertSame($file->id, $job['source_file_id']);
        }
    }
}

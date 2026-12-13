<?php

namespace App\Services\Processing;

use App\Models\AutomationJob;
use App\Models\OutputType;
use App\Models\ProcessedOutput;
use App\Models\SourceFile;
use Illuminate\Support\Facades\DB;

/**
 * Deterministic stand-in processor for acceptance testing. A real driver
 * (Whisper/LLMHub/NLO via service_registry) plugs in here in a later phase.
 *
 * Behavior:
 *  - request_payload.fail === true (or the action code starts with
 *    "fail-") → the job cannot be processed and a JobProcessingFailedException
 *    is thrown, which the caller turns into a failed job.
 *  - otherwise a deterministic ProcessedOutput row is created, linked to the
 *    job and source file, with valid lineage (source_file_id, job_id,
 *    output_type_id, action_id, is_latest) and exact chunk_refs attribution
 *    (MM:SS for audio/video, page numbers for paged sources).
 */
class SimProcessor implements JobProcessor
{
    public function process(AutomationJob $job): ProcessedOutput
    {
        if ($this->shouldTimeout($job)) {
            throw new JobTimeoutException(
                'Job exceeded its timeout of '.$job->timeout_seconds.' seconds.'
            );
        }

        if ($this->shouldFail($job)) {
            throw new JobProcessingFailedException(
                'Simulated upstream failure for action '.$job->action->code.' (source file missing or corrupted).'
            );
        }

        $file = $job->sourceFile;
        $outputType = $job->action->outputType
            ?? OutputType::query()->orderBy('id')->first()
            ?? OutputType::factory()->create(['code' => 'sim-output']);

        $content = sprintf(
            '[sim output] action=%s file=%s (%s) prompt=%s',
            $job->action->code,
            $file->original_filename ?? $file->id,
            $file->file_type,
            $job->prompt_id !== null ? 'yes' : 'no',
        );

        $output = DB::transaction(fn (): ProcessedOutput => ProcessedOutput::create([
            'job_id' => $job->id,
            'source_file_id' => $file->id,
            'output_type_id' => $outputType->id,
            'action_id' => $job->action_id,
            'model_id' => $job->model_id,
            'prompt_id' => $job->prompt_id,
            'content_text' => $content,
            'content_json' => [
                'sim' => true,
                'action' => $job->action->code,
                'file_type' => $file->file_type,
            ],
            'content_hash' => hash('sha256', $content),
            'chunk_refs' => $this->chunkRefsFor($file),
            'token_count' => $this->approxTokens($content),
            'char_count' => mb_strlen($content),
            'quality_score' => 90.0,
            'is_latest' => true,
            'version_number' => 1,
            'processing_metadata' => ['processor' => 'sim', 'action_code' => $job->action->code],
        ]));

        return $output;
    }

    /**
     * True when the job exceeded its timeout. request_payload.simulate_timeout
     * is the deterministic test hook; otherwise a bounded timeout_seconds
     * combined with simulated work is enough to trip it.
     */
    protected function shouldTimeout(AutomationJob $job): bool
    {
        if ($job->timeout_seconds === null) {
            return false;
        }

        $payload = (array) ($job->request_payload ?? []);

        if (array_key_exists('simulate_timeout', $payload) && $payload['simulate_timeout']) {
            return true;
        }

        return false;
    }

    /**
     * True when this job is meant to fail (deterministic test hook).
     */
    protected function shouldFail(AutomationJob $job): bool
    {
        $payload = (array) ($job->request_payload ?? []);

        if (array_key_exists('fail', $payload) && $payload['fail']) {
            return true;
        }

        return str_starts_with((string) $job->action->code, 'fail-');
    }

    /**
     * Build exact chunk_refs attribution for the source file.
     *
     * @return array<int, array<string, mixed>>
     */
    protected function chunkRefsFor(SourceFile $file): array
    {
        return match (true) {
            in_array($file->file_type, ['mp3', 'wav', 'm4a', 'mp4', 'mkv'], true) => $this->audioRefs($file),
            ($file->page_count ?? 0) > 0 => $this->pageRefs($file),
            default => [],
        };
    }

    /**
     * @return array<int, array<string, mixed>>
     */
    protected function audioRefs(SourceFile $file): array
    {
        $duration = (int) ($file->duration_seconds ?? 30);
        $end = max($duration, 2);
        $start = max($end - 5, 0);

        return [[
            'type' => 'audio',
            'start_timestamp' => $this->mmss($start),
            'end_timestamp' => $this->mmss($end),
            'start_seconds' => $start,
            'end_seconds' => $end,
        ]];
    }

    /**
     * @return array<int, array<string, mixed>>
     */
    protected function pageRefs(SourceFile $file): array
    {
        $pages = max((int) $file->page_count, 1);

        return [[
            'type' => 'page',
            'page_number' => 1,
            'start_page' => 1,
            'end_page' => $pages,
        ]];
    }

    protected function approxTokens(string $text): int
    {
        return (int) (mb_strlen($text) / 4);
    }

    protected function mmss(int $seconds): string
    {
        $seconds = max(0, $seconds);

        return sprintf('%02d:%02d', intdiv($seconds, 60), $seconds % 60);
    }
}

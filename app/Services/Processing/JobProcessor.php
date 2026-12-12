<?php

namespace App\Services\Processing;

use App\Models\AutomationJob;

/**
 * Contract for a job processor. Implementations turn a queued
 * AutomationJob into a processed_output row (success) or a failure
 * (exception).
 *
 * Processors are resolved from config('ai-factory.processor') so a real
 * driver (Whisper/LLMHub/NLO via service_registry) can replace the
 * deterministic sim in later phases.
 */
interface JobProcessor
{
    /**
     * Process the job. On success the returned ProcessedOutput is persisted
     * and linked to the job; on failure throw JobProcessingFailedException.
     *
     * @return \App\Models\ProcessedOutput
     *
     * @throws JobProcessingFailedException when the job cannot be processed
     */
    public function process(AutomationJob $job): \App\Models\ProcessedOutput;
}

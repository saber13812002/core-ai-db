<?php

namespace App\Services\Processing;

/**
 * Thrown when a job processor cannot complete the job. The message is
 * stored verbatim in automation_jobs.error_message and the job is marked
 * failed (or requeued when retries remain).
 */
class JobProcessingFailedException extends \RuntimeException {}

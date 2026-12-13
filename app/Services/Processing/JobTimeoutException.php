<?php

namespace App\Services\Processing;

/**
 * Thrown when a job exceeds its configured timeout_seconds (GAP-24).
 * The message is stored in automation_jobs.error_message and the job
 * follows the normal retry/failed state machine.
 */
class JobTimeoutException extends \RuntimeException {}

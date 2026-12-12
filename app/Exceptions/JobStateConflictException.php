<?php

namespace App\Exceptions;

/**
 * Thrown when a job state transition is requested from a state that does
 * not allow it (e.g. cancelling a completed job). Rendered as 409 by the
 * exception handler in bootstrap/app.php.
 */
class JobStateConflictException extends \RuntimeException
{
    public function __construct(
        public readonly string $fromStatus,
        public readonly string $action,
        ?string $reason = null,
    ) {
        parent::__construct(
            $reason ?? sprintf('Cannot %s a job in "%s" state.', $action, $fromStatus)
        );
    }
}

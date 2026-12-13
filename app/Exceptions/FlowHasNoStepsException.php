<?php

namespace App\Exceptions;

use Exception;

/**
 * GAP-47: a flow was asked to execute but it has no `steps` defined, so
 * there is nothing to run. Rendered as HTTP 422.
 */
class FlowHasNoStepsException extends Exception {}

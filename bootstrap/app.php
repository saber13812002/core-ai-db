<?php

use App\Exceptions\FileDownloadException;
use App\Exceptions\FileUploadException;
use App\Exceptions\FlowHasNoStepsException;
use App\Exceptions\IntegrationEventReferenceException;
use App\Exceptions\JobStateConflictException;
use App\Exceptions\MetadataSchemaNotFoundException;
use App\Exceptions\MetadataValidationException;
use App\Http\Middleware\EnsureApiKey;
use App\Http\Middleware\HandleIdempotencyKey;
use Illuminate\Foundation\Application;
use Illuminate\Foundation\Configuration\Exceptions;
use Illuminate\Foundation\Configuration\Middleware;
use Illuminate\Http\Exceptions\ThrottleRequestsException;
use Illuminate\Http\Request;

return Application::configure(basePath: dirname(__DIR__))
    ->withRouting(
        api: __DIR__.'/../routes/api.php',
        web: __DIR__.'/../routes/web.php',
        commands: __DIR__.'/../routes/console.php',
        health: '/up',
        apiPrefix: 'api',
    )
    ->withMiddleware(function (Middleware $middleware): void {
        $middleware->api(prepend: [
            EnsureApiKey::class,
            HandleIdempotencyKey::class,
        ]);
    })
    ->withExceptions(function (Exceptions $exceptions): void {
        // GAP-35: clean 429 body for the throttle:api limiter.
        $exceptions->render(function (ThrottleRequestsException $e, Request $request) {
            if ($request->is('api/*') || $request->expectsJson()) {
                return response()->json([
                    'error' => [
                        'code' => 'rate_limited',
                        'message' => 'Too many requests. Try again after the retry window.',
                    ],
                ], 429);
            }

            return null;
        });

        $exceptions->shouldRenderJsonWhen(
            fn (Request $request) => $request->is('api/*') || $request->expectsJson(),
        );

        $exceptions->render(function (FlowHasNoStepsException $e, Request $request) {
            if ($request->is('api/*') || $request->expectsJson()) {
                return response()->json([
                    'error' => ['code' => 'flow_has_no_steps', 'message' => $e->getMessage()],
                ], 422);
            }

            return null;
        });

        $exceptions->render(function (FileUploadException $e, Request $request) {
            if ($request->is('api/*') || $request->expectsJson()) {
                return response()->json([
                    'error' => ['code' => $e->errorCode, 'message' => $e->getMessage()],
                ], $e->httpStatus);
            }

            return null;
        });

        $exceptions->render(function (FileDownloadException $e, Request $request) {
            if ($request->is('api/*') || $request->expectsJson()) {
                return response()->json([
                    'error' => ['code' => 'file_unavailable', 'message' => $e->getMessage()],
                ], $e->httpStatus);
            }

            return null;
        });

        $exceptions->render(function (MetadataSchemaNotFoundException $e, Request $request) {
            if ($request->is('api/*') || $request->expectsJson()) {
                return response()->json([
                    'error' => ['code' => 'metadata_schema_not_found', 'message' => $e->getMessage()],
                ], 422);
            }

            return null;
        });

        $exceptions->render(function (IntegrationEventReferenceException $e, Request $request) {
            if ($request->is('api/*') || $request->expectsJson()) {
                return response()->json([
                    'error' => ['code' => 'unknown_reference', 'message' => $e->getMessage()],
                ], 422);
            }

            return null;
        });

        $exceptions->render(function (JobStateConflictException $e, Request $request) {
            if ($request->is('api/*') || $request->expectsJson()) {
                return response()->json([
                    'error' => [
                        'code' => 'job_state_conflict',
                        'message' => $e->getMessage(),
                        'from_status' => $e->fromStatus,
                        'action' => $e->action,
                    ],
                ], 409);
            }

            return null;
        });

        $exceptions->render(function (MetadataValidationException $e, Request $request) {
            if ($request->is('api/*') || $request->expectsJson()) {
                return response()->json([
                    'error' => ['code' => 'metadata_invalid', 'message' => $e->getMessage()],
                    'errors' => $e->errors,
                ], 422);
            }

            return null;
        });
    })->create();

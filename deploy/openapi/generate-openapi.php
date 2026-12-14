<?php

/**
 * Generates the staging OpenAPI 3.0 document (public/openapi.json).
 *
 * Runs at image build time (see deploy/Dockerfile). It boots the framework,
 * reflects over every /api/v1 route and the Form Request validation rules
 * of the controllers, and emits a document agents can load in Swagger UI
 * (http://172.30.0.133:8161) or fetch raw at /openapi.json.
 */

declare(strict_types=1);

require dirname(__DIR__, 2).'/vendor/autoload.php';

$app = require dirname(__DIR__, 2).'/bootstrap/app.php';
$app->make(Kernel::class)->bootstrap();

use Illuminate\Contracts\Console\Kernel;
use Illuminate\Foundation\Http\FormRequest;
use Illuminate\Routing\Route;

const RESOURCE_NOTES = [
    'files' => 'Ingested source documents (PDF/DOCX/audio/video). Supports multipart upload (POST /api/v1/files/upload) and binary download (GET /api/v1/files/{file}/download). Identical content (same sha256) is deduplicated.',
    'projects' => 'Logical projects grouping sources, jobs and batches.',
    'source-types' => 'Classification of source content (lecture, corpus, ...).',
    'metadata-schemas' => 'JSON-Schema-like validators applied to a file\'s metadata (explicit, file-type scoped, or global).',
    'output-types' => 'Kinds of AI outputs (transcript, slides, quiz, summary, ...).',
    'automation-actions' => 'Registered AI pipeline actions that can run on files.',
    'prompts' => 'Versioned master prompts; unique (family_id, version); soft delete.',
    'models' => 'Registered LLMs used by the factory.',
    'automation-flows' => 'External orchestration-platform flows.',
    'services' => 'External micro-services registry (callers of this API).',
    'jobs' => 'One execution of an automation action on a file with a model + prompt version.',
    'job-batches' => 'Batched job groups; POST /api/v1/job-batches/{jobBatch}/close-out aggregates actuals and closes the batch.',
    'outputs' => 'Versioned AI outputs (cartesian: file x action x model x prompt). is_latest / superseded_by_id track the lineage; soft delete.',
    'cleaned-outputs' => 'Cleaned variants of processed outputs; soft delete.',
    'ground-truth' => 'Human-approved reference outputs per file + output type.',
    'benchmark-sessions' => 'A/B or vs-ground-truth benchmark sessions.',
    'benchmark-results' => 'Candidate vs baseline (and/or ground truth) scores.',
    'datasets' => 'Fine-tuning datasets with train/validation/test split; versioned.',
    'dataset-items' => 'Individual examples inside a dataset.',
    'training-jobs' => 'Fine-tuning runs on a dataset via an external service.',
    'trained-models' => 'Produced models; unique (name, version).',
    'model-evaluations' => 'Scored evaluations of trained models. Sub-resource metrics: /api/v1/model-evaluations/{modelEvaluation}/metrics.',
    'model-releases' => 'Release lifecycle for trained models.',
    'release-reports' => 'Report artifacts attached to releases.',
    'vector-collections' => 'RAG collections. Sub-resource items: /api/v1/vector-collections/{vectorCollection}/items.',
    'feedbacks' => 'Like/dislike/correction/flag feedback on outputs.',
    'service-call-logs' => 'Audit log of external service calls.',
    'api-keys' => 'GAP-1: API key management. POST creates a key and returns the plaintext secret exactly once; only its SHA-256 hash is stored. DELETE revokes (is_active=false). Expiry (expires_at) and scopes are supported.',
];

/** @return list<string> */
function ruleStrings(mixed $rules): array
{
    if (is_string($rules)) {
        return explode('|', $rules);
    }

    return array_values(array_filter($rules, 'is_string'));
}

function propertySchema(mixed $rules): array
{
    $rules = ruleStrings($rules);

    $schema = ['type' => 'string'];

    if (in_array('integer', $rules, true) || in_array('int', $rules, true)) {
        $schema['type'] = 'integer';
    } elseif (in_array('numeric', $rules, true)) {
        $schema['type'] = 'number';
    } elseif (in_array('boolean', $rules, true)) {
        $schema['type'] = 'boolean';
    } elseif (in_array('array', $rules, true) || in_array('json', $rules, true)) {
        $schema['type'] = 'object';
        $schema['description'] = 'Free-form object (validated against the resolved metadata schema where applicable).';
    }

    if ($schema['type'] === 'string') {
        if (in_array('uuid', $rules, true)) {
            $schema['format'] = 'uuid';
        } elseif (in_array('email', $rules, true)) {
            $schema['format'] = 'email';
        } elseif (in_array('date', $rules, true) || in_array('date_time', $rules, true)) {
            $schema['format'] = 'date-time';
        }
    }

    foreach ($rules as $rule) {
        if ($schema['type'] === 'string' && preg_match('/^max:(\d+)$/', $rule, $m)) {
            $schema['maxLength'] = (int) $m[1];
        }
        if ($schema['type'] === 'integer' && preg_match('/^min:(\d+)$/', $rule, $m)) {
            $schema['minimum'] = (int) $m[1];
        }
    }

    return $schema;
}

/**
 * Build an OpenAPI object schema from a Form Request's rules().
 * With $makeOptional (Update requests) every field is optional.
 *
 * @return array<string, mixed>
 */
function requestSchema(string $class, bool $makeOptional): array
{
    // `new` (not the container): resolving via the container fires
    // FormRequestServiceProvider::validateResolved() and validates an empty request.
    /** @var FormRequest $request */
    $request = new $class;
    $rules = $request->rules();

    $properties = [];
    $required = [];

    foreach ($rules as $field => $fieldRules) {
        $strings = ruleStrings($fieldRules);
        $prop = propertySchema($fieldRules);

        if (in_array('nullable', $strings, true)) {
            $prop['nullable'] = true;
        }

        $properties[$field] = $prop;

        $isRequired = ! $makeOptional
            && ! in_array('nullable', $strings, true)
            && (in_array('required', $strings, true)
                || in_array('present', $strings, true)
                || preg_grep('/^required(_[a-z]+)?$/', $strings) !== []);

        if ($isRequired) {
            $required[] = $field;
        }
    }

    $schema = ['type' => 'object', 'properties' => $properties];

    if ($required !== []) {
        $schema['required'] = array_values($required);
    }

    return $schema;
}

/**
 * Find the Form Request class type-hinted on a controller action.
 */
function formRequestFor(string $controller, string $method): ?string
{
    $ref = new ReflectionMethod($controller, $method);

    foreach ($ref->getParameters() as $param) {
        $type = $param->getType();

        if ($type instanceof ReflectionNamedType
            && ! $type->isBuiltin()
            && class_exists($type->getName())
            && is_subclass_of($type->getName(), FormRequest::class)) {
            return $type->getName();
        }
    }

    return null;
}

function pathParams(string $uri): array
{
    preg_match_all('/\{([a-zA-Z0-9_]+)\}/', $uri, $m);

    return array_values($m[1]);
}

$routes = app('router')->getRoutes();
$paths = [];
$tags = [];
$operations = 0;

/** @var Route $route */
foreach ($routes as $route) {
    $uri = $route->uri();

    if (! str_starts_with($uri, 'api/v1')) {
        continue;
    }

    $method = strtolower($route->methods()[0]); // HTTP verb
    $action = $route->getActionName();
    [$controller, $controllerMethod] = explode('@', $action);

    $openapiPath = '/'.$uri;
    $params = [];
    $op = [
        'operationId' => str_replace(['/', '-', '{', '}', '.'], '_', "{$method}_{$uri}_{$controllerMethod}"),
        'security' => [['apiKey' => []]],
        'responses' => [],
    ];

    foreach (pathParams($uri) as $name) {
        $params[] = [
            'name' => $name,
            'in' => 'path',
            'required' => true,
            'schema' => ['type' => 'string'],
            'description' => 'Resource identifier (numeric or UUID depending on resource — take it from a list/show response).',
        ];
    }

    $tag = null;
    $notes = null;
    if (preg_match('/^api\/v1\/([a-z-]+)/', $uri, $m) && isset(RESOURCE_NOTES[$m[1]])) {
        $tag = $m[1];
        $notes = RESOURCE_NOTES[$m[1]];
        $tags[] = ['name' => $tag, 'description' => $notes];
    }
    if ($tag !== null) {
        $op['tags'] = [$tag];
    }
    if ($notes !== null) {
        $op['summary'] = $notes;
    }

    $error401 = ['401' => [
        'description' => 'Missing/invalid API key.',
        'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/Error']]],
    ]];

    $type = match (true) {
        $uri === 'api/v1/api-keys' && $controllerMethod === 'index' => 'apiKeyIndex',
        $uri === 'api/v1/api-keys' && $controllerMethod === 'store' => 'apiKeyStore',
        $uri === 'api/v1/api-keys/{apiKey}' && $controllerMethod === 'destroy' => 'apiKeyDestroy',
        $controllerMethod === 'index' => 'index',
        $controllerMethod === 'store' => 'store',
        $controllerMethod === 'show' => 'show',
        $controllerMethod === 'update' => 'update',
        $controllerMethod === 'destroy' => 'destroy',
        $uri === 'api/v1/files/upload' && $controllerMethod === 'upload' => 'upload',
        $uri === 'api/v1/files/{file}/download' && $controllerMethod === 'download' => 'download',
        $uri === 'api/v1/job-batches/{jobBatch}/close-out' && $controllerMethod === 'closeOut' => 'closeOut',
        $uri === 'api/v1/jobs/{job}/retry' && $controllerMethod === 'retry' => 'jobRetry',
        $uri === 'api/v1/jobs/{job}/cancel' && $controllerMethod === 'cancel' => 'jobCancel',
        $uri === 'api/v1/automation-flows/{automationFlow}/execute' && $controllerMethod === 'execute' => 'flowExecute',
        default => null,
    };

    if ($type === null) {
        continue;
    }

    switch ($type) {
        // ---- plain CRUD -------------------------------------------------
        case 'index':
            $op['summary'] = $notes ?? "List {$uri}";
            $op['description'] = 'Paginated list. Use ?per_page=N to control page size.';
            $params[] = [
                'name' => 'per_page',
                'in' => 'query',
                'required' => false,
                'schema' => ['type' => 'integer', 'default' => 15],
            ];
            if ($uri === 'api/v1/files') {
                $params[] = [
                    'name' => 'metadata',
                    'in' => 'query',
                    'required' => false,
                    'schema' => ['type' => 'object'],
                    'description' => 'Filter by metadata key/value pairs, e.g. metadata[course]=math.',
                ];
            }
            if ($uri === 'api/v1/job-batches') {
                $params[] = ['name' => 'status', 'in' => 'query', 'required' => false, 'schema' => ['type' => 'string']];
            }
            if ($uri === 'api/v1/webhooks/integration-events') {
                $params[] = ['name' => 'reference_type', 'in' => 'query', 'required' => false, 'schema' => ['type' => 'string']];
                $params[] = ['name' => 'reference_id', 'in' => 'query', 'required' => false, 'schema' => ['type' => 'string']];
                $params[] = ['name' => 'event_type', 'in' => 'query', 'required' => false, 'schema' => ['type' => 'string']];
            }
            $op['parameters'] = $params;
            $op['responses'] = [
                '200' => [
                    'description' => 'Paginated collection.',
                    'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/Paginated']]],
                ],
            ] + $error401;
            break;

        case 'store':
            $formRequest = formRequestFor($controller, $controllerMethod);
            $op['summary'] = $notes ?? "Create {$uri}";
            $op['description'] = 'Creates a new record; DB defaults (ids, statuses, timestamps) are returned in the response.';
            if ($params !== []) {
                $op['parameters'] = $params;
            }
            $op['requestBody'] = [
                'required' => true,
                'content' => ['application/json' => [
                    'schema' => $formRequest !== null ? requestSchema($formRequest, false) : ['type' => 'object'],
                ]],
            ];
            $op['responses'] = [
                '201' => ['description' => 'Created.', 'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/ResourceData']]]],
                '422' => ['description' => 'Validation error.', 'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/Error']]]],
            ] + $error401;
            break;

        case 'upload':
            $formRequest = formRequestFor($controller, $controllerMethod);
            $op['summary'] = 'Multipart upload of a source file';
            $op['description'] = 'Stores the binary on the configured disk and registers a SourceFile row (processing_status = registered). Identical content (same sha256) returns the existing row with 200 and duplicate: true. Extension (415) and size (413) limits are enforced by the service.';
            $op['requestBody'] = [
                'required' => true,
                'content' => ['multipart/form-data' => [
                    'schema' => $formRequest !== null ? requestSchema($formRequest, false) : ['type' => 'object'],
                ]],
            ];
            $op['responses'] = [
                '201' => ['description' => 'Created.', 'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/ResourceData']]]],
                '200' => ['description' => 'Duplicate content (same sha256) — returns the existing row with duplicate: true.', 'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/ResourceData']]]],
                '413' => ['description' => 'File too large.', 'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/Error']]]],
                '415' => ['description' => 'Unsupported file type.', 'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/Error']]]],
                '422' => ['description' => 'Validation error.', 'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/Error']]]],
            ] + $error401;
            break;

        case 'download':
            $op['summary'] = 'Download the stored binary';
            $op['description'] = 'Streams the stored binary with its original filename and mime type.';
            $op['parameters'] = $params;
            $op['responses'] = [
                '200' => ['description' => 'Binary file (attachment).', 'content' => ['application/octet-stream' => ['schema' => ['type' => 'string', 'format' => 'binary']]]],
                '410' => ['description' => 'Row exists but the binary is gone from disk.', 'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/Error']]]],
            ] + $error401;
            break;

        case 'show':
            $op['summary'] = $notes ?? "Show {$uri}";
            if ($params !== []) {
                $op['parameters'] = $params;
            }
            if ($uri === 'api/v1/integration-events/{referenceType}/{referenceId}') {
                $params[] = [
                    'name' => 'referenceType',
                    'in' => 'path',
                    'required' => true,
                    'schema' => ['type' => 'string'],
                    'description' => 'Table name the events refer to, e.g. source_files.',
                ];
                $params[] = [
                    'name' => 'referenceId',
                    'in' => 'path',
                    'required' => true,
                    'schema' => ['type' => 'string'],
                    'description' => 'UUID of the referenced row (UUIDs we own).',
                ];
                $op['parameters'] = $params;
                $op['responses'] = [
                    '200' => [
                        'description' => 'Full event history for the referenced record, newest first.',
                        'content' => ['application/json' => ['schema' => ['type' => 'object', 'properties' => [
                            'reference_type' => ['type' => 'string'],
                            'reference_id' => ['type' => 'string'],
                            'data' => ['type' => 'array', 'items' => ['\$ref' => '#/components/schemas/ResourceData']],
                        ]]]],
                    ],
                ] + $error401;
            } else {
                $op['responses'] = [
                    '200' => ['description' => 'The resource.', 'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/ResourceData']]]],
                    '404' => ['description' => 'Not found.', 'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/Error']]]],
                ] + $error401;
            }
            break;

        case 'update':
            $formRequest = formRequestFor($controller, $controllerMethod);
            $op['summary'] = $notes ?? "Update {$uri}";
            $op['description'] = 'Partial update — send any subset of the store fields.';
            $op['parameters'] = $params;
            $op['requestBody'] = [
                'required' => false,
                'content' => ['application/json' => [
                    'schema' => $formRequest !== null ? requestSchema($formRequest, true) : ['type' => 'object'],
                ]],
            ];
            $op['responses'] = [
                '200' => ['description' => 'Updated.', 'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/ResourceData']]]],
                '404' => ['description' => 'Not found.', 'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/Error']]]],
                '422' => ['description' => 'Validation error.', 'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/Error']]]],
            ] + $error401;
            break;

        case 'destroy':
            $op['summary'] = $notes ?? "Delete {$uri}";
            $op['description'] = 'Soft delete where supported (source files, prompts, processed outputs, cleaned outputs), hard delete otherwise.';
            $op['parameters'] = $params;
            $op['responses'] = [
                '204' => ['description' => 'Deleted.'],
                '404' => ['description' => 'Not found.', 'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/Error']]]],
            ] + $error401;
            break;

        case 'closeOut':
            $op['summary'] = 'Close out a job batch';
            $op['description'] = 'Aggregates the batch jobs\' actuals onto the batch and closes it.';
            $op['parameters'] = $params;
            $op['responses'] = [
                '200' => ['description' => 'Closed batch.', 'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/ResourceData']]]],
                '404' => ['description' => 'Not found.', 'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/Error']]]],
            ] + $error401;
            break;

        case 'jobRetry':
            $op['summary'] = 'Retry a job';
            $op['description'] = 'Resets a failed/processing/queued job back to queued and re-enqueues it for the worker. '
                .'The job\'s error_message and timestamps are cleared before re-dispatch.';
            $op['parameters'] = $params;
            $op['responses'] = [
                '200' => ['description' => 'Job re-queued.', 'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/ResourceData']]]],
                '404' => ['description' => 'Job not found.', 'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/Error']]]],
                '409' => ['description' => 'Current job status does not allow a retry (e.g. completed, cancelled).', 'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/Error']]]],
            ] + $error401;
            break;

        case 'jobCancel':
            $op['summary'] = 'Cancel a job';
            $op['description'] = 'Cancels a queued/processing/failed job. A job that has already completed cannot be cancelled.';
            $op['parameters'] = $params;
            $op['responses'] = [
                '200' => ['description' => 'Job cancelled.', 'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/ResourceData']]]],
                '404' => ['description' => 'Job not found.', 'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/Error']]]],
                '409' => ['description' => 'Current job status does not allow cancellation (e.g. completed, already cancelled).', 'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/Error']]]],
            ] + $error401;
            break;

        case 'flowExecute':
            $formRequest = formRequestFor($controller, $controllerMethod);
            $op['summary'] = 'Execute an automation flow';
            $op['description'] = 'GAP-47: runs the flow\'s ordered `steps` against a source file. Creates one job_batches record plus one queued automation_job per step, links each job to the flow and source file, and enqueues them. Returns the batch and its jobs.';
            $op['parameters'] = $params;
            $op['requestBody'] = [
                'required' => true,
                'content' => ['application/json' => [
                    'schema' => $formRequest !== null ? requestSchema($formRequest, false) : [
                        'type' => 'object',
                        'properties' => [
                            'source_file_id' => ['type' => 'string', 'description' => 'UUID of the source file to run the flow against.'],
                            'batch_name' => ['type' => 'string', 'description' => 'Optional name for the created job batch.'],
                            'metadata' => ['type' => 'object', 'description' => 'Optional free-form context stamped onto every generated job.'],
                        ],
                        'required' => ['source_file_id'],
                    ],
                ]],
            ];
            $op['responses'] = [
                '201' => [
                    'description' => 'Batch created and jobs enqueued.',
                    'content' => ['application/json' => ['schema' => [
                        'type' => 'object',
                        'properties' => [
                            'data' => [
                                'type' => 'object',
                                'properties' => [
                                    'batch' => ['\$ref' => '#/components/schemas/ResourceData'],
                                    'jobs' => ['type' => 'array', 'items' => ['\$ref' => '#/components/schemas/ResourceData']],
                                ],
                            ],
                        ],
                    ]]],
                ],
                '404' => ['description' => 'Flow or source file not found.', 'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/Error']]]],
                '422' => ['description' => 'Invalid input, or the flow has no steps.', 'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/Error']]]],
            ] + $error401;
            break;

        case 'apiKeyIndex':
            $op['summary'] = 'List API keys';
            $op['description'] = 'GAP-1: lists API key metadata (never the hash or plaintext). Use ?per_page=N to control page size.';
            $params[] = ['name' => 'per_page', 'in' => 'query', 'required' => false, 'schema' => ['type' => 'integer', 'default' => 50]];
            $op['parameters'] = $params;
            $op['responses'] = [
                '200' => [
                    'description' => 'Collection of API key metadata.',
                    'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/Paginated']]],
                ],
            ] + $error401;
            break;

        case 'apiKeyStore':
            $formRequest = formRequestFor($controller, $controllerMethod);
            $op['summary'] = 'Create an API key';
            $op['description'] = 'GAP-1: creates a new key. The response `data` object is the standard key metadata PLUS a `plaintext` field containing the full secret (sk_live_...). This is the only time the plaintext is ever returned — the DB stores its SHA-256 hash.';
            $op['requestBody'] = [
                'required' => true,
                'content' => ['application/json' => [
                    'schema' => $formRequest !== null ? requestSchema($formRequest, false) : ['type' => 'object'],
                ]],
            ];
            $op['responses'] = [
                '201' => [
                    'description' => 'Key created.',
                    'content' => ['application/json' => ['schema' => ['type' => 'object', 'properties' => [
                        'data' => ['type' => 'object', 'properties' => [
                            'id' => ['type' => 'string', 'format' => 'uuid'],
                            'name' => ['type' => 'string'],
                            'scopes' => ['type' => ['array', 'null'], 'items' => ['type' => 'string']],
                            'is_active' => ['type' => 'boolean'],
                            'expires_at' => ['type' => ['string', 'null'], 'format' => 'date-time'],
                            'plaintext' => ['type' => 'string', 'description' => 'The secret (sk_live_...). Return this to the caller and persist it — it is never retrievable again.'],
                            'created_at' => ['type' => 'string', 'format' => 'date-time'],
                        ]]],
                    ]]],
                ],
                '422' => ['description' => 'Validation error (e.g. duplicate name).', 'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/Error']]]],
            ] + $error401;
            break;

        case 'apiKeyDestroy':
            $op['summary'] = 'Revoke an API key';
            $op['description'] = 'GAP-1: sets is_active=false. The key is immediately rejected by auth middleware with 401. The row is kept for audit (no hard delete).';
            $op['parameters'] = $params;
            $op['responses'] = [
                '204' => ['description' => 'Key revoked.'],
                '404' => ['description' => 'Not found.', 'content' => ['application/json' => ['schema' => ['\$ref' => '#/components/schemas/Error']]]],
            ] + $error401;
            break;

        default:
            continue 2;
    }

    $paths[$openapiPath][$method] = $op;
    $operations++;
}

$doc = [
    'openapi' => '3.0.3',
    'info' => [
        'title' => 'Core AI Factory — Staging API',
        'version' => 'v1',
        'description' => "Core AI Factory database & REST API — staging deployment.\n\n"
            ."- Base URL: http://172.30.0.133:8160\n"
            ."- Swagger UI: http://172.30.0.133:8161\n"
            ."- Health (no auth): http://172.30.0.133:8160/health\n"
            ."- Database: PostgreSQL 16 `core_ai_db_staging` (internal network; host psql via 127.0.0.1:55440)\n"
            .'- Auth: every /api/v1 endpoint requires an API key — header `X-API-Key: <key>` (or `Authorization: Bearer <key>`).',
    ],
    'servers' => [
        ['url' => 'http://172.30.0.133:8160', 'description' => 'Staging (server52 / AI-TOOLS)'],
    ],
    'tags' => (static function (array $tags): array {
        $byName = [];
        foreach ($tags as $t) {
            $byName[$t['name']] = $t;
        }

        return array_values($byName);
    })($tags),
    'paths' => $paths,
    'components' => [
        'securitySchemes' => [
            'apiKey' => [
                'type' => 'apiKey',
                'in' => 'header',
                'name' => 'X-API-Key',
                'description' => 'API key (sk_live_...). `Authorization: Bearer <key>` is also accepted.',
            ],
        ],
        'schemas' => [
            'ResourceData' => [
                'type' => 'object',
                'description' => 'Resource payload under the `data` envelope. Writable fields are documented on the store/update operations; responses additionally carry DB-generated fields (id, timestamps, statuses, defaults).',
                'additionalProperties' => true,
            ],
            'Paginated' => [
                'type' => 'object',
                'properties' => [
                    'data' => ['type' => 'array', 'items' => ['\$ref' => '#/components/schemas/ResourceData']],
                    'meta' => [
                        'type' => 'object',
                        'properties' => [
                            'current_page' => ['type' => 'integer'],
                            'last_page' => ['type' => 'integer'],
                            'per_page' => ['type' => 'integer'],
                            'total' => ['type' => 'integer'],
                            'from' => ['type' => 'integer'],
                            'to' => ['type' => 'integer'],
                        ],
                    ],
                ],
            ],
            'Error' => [
                'type' => 'object',
                'properties' => [
                    'error' => [
                        'type' => 'object',
                        'properties' => [
                            'code' => ['type' => 'string'],
                            'message' => ['type' => 'string'],
                        ],
                    ],
                ],
            ],
        ],
    ],
];

fwrite(STDERR, sprintf("openapi generated: %d operations\n", $operations));
echo json_encode($doc, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE);

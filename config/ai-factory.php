<?php

return [

    /*
    |--------------------------------------------------------------------------
    | Processing driver
    |--------------------------------------------------------------------------
    |
    | The job processor used by the queue worker. "sim" is the deterministic
    | simulator used for acceptance testing; a real driver (Whisper/LLM via
    | service_registry) plugs in here in a follow-up phase.
    |
    */

    'processor' => env('AI_FACTORY_PROCESSOR', 'sim'),

    /*
    |--------------------------------------------------------------------------
    | Idempotency
    |--------------------------------------------------------------------------
    |
    | Lifetime of an Idempotency-Key in hours. Replayed requests within this
    | window return the originally created resource.
    |
    */

    'idempotency_ttl_hours' => (int) env('AI_FACTORY_IDEMPOTENCY_TTL_HOURS', 24),

    /*
    |--------------------------------------------------------------------------
    | API rate limiting (GAP-35)
    |--------------------------------------------------------------------------
    |
    | The throttle applied to every /api/v1/* route. "attempts" is the max
    | number of requests a single caller (identified by API key id, falling
    | back to IP) may make within a one-minute window. Exceeding the limit
    | returns 429 with a Retry-After header.
    |
    */

    'rate_limit' => [
        'attempts' => (int) env('AI_FACTORY_RATE_LIMIT_ATTEMPTS', 60),
    ],

    /*
    |--------------------------------------------------------------------------
    | File uploads
    |--------------------------------------------------------------------------
    |
    | Storage disk, directory and per-extension mime whitelist for
    | POST /api/v1/files/upload.
    |
    */

    'upload' => [
        'disk' => env('AI_FACTORY_UPLOAD_DISK', 'local'),
        'directory' => 'uploads',
        'max_bytes' => (int) env('AI_FACTORY_UPLOAD_MAX_BYTES', 512 * 1024 * 1024),
        'allowed' => [
            'doc' => ['application/msword'],
            'docx' => ['application/vnd.openxmlformats-officedocument.wordprocessingml.document'],
            'pdf' => ['application/pdf'],
            'txt' => ['text/plain'],
            'xlsx' => ['application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'],
            'mp3' => ['audio/mpeg', 'audio/mpeg3'],
            'wav' => ['audio/wav', 'audio/x-wav', 'audio/wave'],
            'mp4' => ['video/mp4'],
        ],
    ],

];

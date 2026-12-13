<?php

namespace App\Http\Middleware;

use App\Models\ApiKey;
use App\Services\IdempotencyService;
use Closure;
use Illuminate\Http\Request;
use Symfony\Component\HttpFoundation\Response;

/**
 * GAP-22 / GAP-23: replay protection applied globally to every
 * `POST /api/v1/*` creation route (not only `POST /api/v1/jobs`).
 *
 * For a POST request carrying an `Idempotency-Key` header the request is
 * delegated to {@see IdempotencyService::run()}:
 *  - same key + same payload + within TTL  -> HTTP 200 replay (idempotent_replay:true)
 *  - same key + different payload + within TTL -> HTTP 409 Conflict
 *  - no key / expired key -> the request runs normally
 *
 * It runs immediately after {@see EnsureApiKey} so the resolved `api_key`
 * attribute is available. Multipart uploads (files/upload) are exempt —
 * their payload is binary and not stably fingerprintable. Webhook callbacks
 * are exempt because they are inbound, not client-initiated writes.
 */
class HandleIdempotencyKey
{
    public function __construct(protected IdempotencyService $idempotency) {}

    public function handle(Request $request, Closure $next): Response
    {
        if (! $this->applies($request)) {
            return $next($request);
        }

        $key = (string) $request->header('Idempotency-Key', '');

        /** @var ApiKey $apiKey */
        $apiKey = $request->attributes->get('api_key');

        return $this->idempotency->run(
            $key !== '' ? $key : null,
            (string) $apiKey->id,
            $request->getPathInfo(),
            (string) $request->getContent(),
            fn (): Response => $next($request),
        );
    }

    /**
     * Only intercept JSON POSTs on the API, skipping the multipart upload
     * and inbound webhook routes (whose payloads are not stably fingerprintable).
     */
    protected function applies(Request $request): bool
    {
        if (! $request->isMethod('POST')) {
            return false;
        }

        if (! str_starts_with($request->getPathInfo(), '/api/v1')) {
            return false;
        }

        // Multipart uploads: fingerprint is unstable for binary bodies.
        if ($request->isMethod('POST') && $request->is('api/v1/files/upload')) {
            return false;
        }

        // Inbound webhooks (reported by external services / the gateway).
        if ($request->is('api/v1/webhooks/*')) {
            return false;
        }

        // Requires a resolved API key (set by EnsureApiKey, which runs first).
        return $request->attributes->has('api_key');
    }
}

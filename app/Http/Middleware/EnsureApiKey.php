<?php

namespace App\Http\Middleware;

use App\Models\ApiKey;
use Closure;
use Illuminate\Http\Request;
use Symfony\Component\HttpFoundation\Response;

/**
 * Requires a valid X-API-Key (or Authorization: Bearer) header on API routes.
 * The resolved key is attached to the request as 'api_key' for downstream use
 * (created_by auto-fill, idempotency binding).
 *
 * GAP-33: rejects expired keys with 401.
 * GAP-37: enforces scopes when non-empty (403 for out-of-scope routes).
 */
class EnsureApiKey
{
    public function handle(Request $request, Closure $next): Response
    {
        $plainKey = $request->bearerToken()
            ?? $request->header('X-API-Key', null);

        if ($plainKey === null || $plainKey === '') {
            return $this->deny('unauthenticated', 'API key is required (X-API-Key header).');
        }

        $key = ApiKey::where('key_hash', ApiKey::hashKey($plainKey))->first();

        if ($key === null || ! $key->is_active) {
            return $this->deny('invalid_api_key', 'The provided API key is invalid or revoked.');
        }

        // GAP-33: reject expired keys.
        if ($key->isExpired()) {
            return $this->deny('api_key_expired', 'The provided API key has expired.');
        }

        // GAP-37: enforce scopes when the key has a non-empty scopes array.
        // null or empty scopes = unrestricted (backwards-compatible).
        if ($this->isScoped($key)) {
            $requiredScope = $this->requiredScopeFor($request);

            if ($requiredScope !== null && ! in_array($requiredScope, $key->scopes, true)) {
                return response()->json([
                    'error' => [
                        'code' => 'insufficient_scope',
                        'message' => 'The API key does not have the required scope: '.$requiredScope,
                        'required_scope' => $requiredScope,
                        'granted_scopes' => $key->scopes,
                    ],
                ], 403);
            }
        }

        $key->markUsed();

        $request->attributes->set('api_key', $key);

        return $next($request);
    }

    /**
     * True when the key has a non-null, non-empty scopes array.
     */
    protected function isScoped(ApiKey $key): bool
    {
        return is_array($key->scopes) && count($key->scopes) > 0;
    }

    /**
     * Derive the scope token required for the current route.
     *
     * The scope maps to the resource name from the URI's first path segment
     * after `api/v1/`. Special cases: `files/upload` → `files`, webhooks →
     * `webhooks`. Returns null for routes that don't map to a scope (the
     * request is allowed for scoped keys as long as the segment matches).
     */
    protected function requiredScopeFor(Request $request): ?string
    {
        $segments = explode('/', ltrim($request->path(), '/'));

        // Path is like: api/v1/jobs → segments = [api, v1, jobs]
        if (count($segments) < 3) {
            return null;
        }

        $resource = $segments[2];

        // `files/upload` → scope `files`
        if ($resource === 'files') {
            return 'files';
        }

        // `webhooks/integration-events` → scope `webhooks`
        if ($resource === 'webhooks') {
            return 'webhooks';
        }

        // `model-evaluations/{id}/metrics` → scope `model-evaluations`
        return $resource;
    }

    private function deny(string $code, string $message): Response
    {
        return response()->json([
            'error' => [
                'code' => $code,
                'message' => $message,
            ],
        ], 401);
    }
}

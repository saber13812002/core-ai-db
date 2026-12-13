<?php

namespace App\Services;

use App\Models\IdempotencyKey;
use Symfony\Component\HttpFoundation\Response;

/**
 * GAP-22 / GAP-23: replay protection for idempotent writes.
 *
 * An `Idempotency-Key` + api-key + route identifies a logical request. The
 * first request runs and stores a fingerprint of its payload + the status
 * and resource id it produced. A later request with the same key:
 *  - same payload, within TTL  -> HTTP 200 + `idempotent_replay: true` + original id (AC-A9-1)
 *  - different payload, within TTL -> HTTP 409 Conflict (AC-A9-2)
 *  - key expired (> TTL)       -> treated as a brand-new request (AC-A9-3)
 *
 * Rows are persisted in `idempotency_keys` (AC-A9-5).
 */
class IdempotencyService
{
    /**
     * Stable fingerprint of the JSON payload (key-sorted so equivalent
     * bodies with different key order still match).
     */
    public function fingerprint(string $payloadJson): string
    {
        $decoded = json_decode($payloadJson, true);

        if (is_array($decoded)) {
            $decoded = $this->sortAssociative($decoded);
            $payloadJson = json_encode($decoded, JSON_THROW_ON_ERROR);
        }

        return hash('sha256', $payloadJson);
    }

    /**
     * Recursively sort associative arrays (string keys) so two payloads that
     * differ only in key order fingerprint identically. Numeric-keyed arrays
     * (i.e. JSON objects/lists) are left in their original order.
     *
     * @param  array<int|string, mixed>  $data
     * @return array<int|string, mixed>
     */
    protected function sortAssociative(array $data): array
    {
        foreach ($data as $key => $value) {
            if (is_array($value)) {
                $data[$key] = $this->sortAssociative($value);
            }
        }

        // Only sort when the array is associative (has string keys); a plain
        // list keeps its positional order.
        if (! array_is_list($data)) {
            ksort($data, SORT_STRING | SORT_FLAG_CASE);
        }

        return $data;
    }

    /**
     * Handle a POST write that carries (or does not carry) an Idempotency-Key.
     *
     * @param  callable(): Response  $next  runs the real controller action
     * @return Response the original response, a replay, or a 409 conflict
     */
    public function run(?string $key, ?string $apiKeyId, string $routePath, string $payloadJson, callable $next): Response
    {
        // No key: just run the request untouched.
        if ($key === null || $key === '') {
            return $next();
        }

        $fingerprint = $this->fingerprint($payloadJson);

        /** @var IdempotencyKey|null $row */
        $row = IdempotencyKey::query()
            ->where('api_key_id', $apiKeyId)
            ->where('key', $key)
            ->where('route_path', $routePath)
            ->first();

        if ($row !== null && ! $row->expires_at->isPast()) {
            // Key already used within TTL.
            if ($row->request_hash !== null && $row->request_hash !== $fingerprint) {
                return $this->conflict('Idempotency-Key was already used with a different payload.');
            }

            return $this->replay($row);
        }

        // First (or expired) request: run it, persist the result, return it.
        $response = $next();

        $this->record($key, $apiKeyId, $routePath, $fingerprint, $response);

        return $response;
    }

    /**
     * Persist the outcome of the first request for this key.
     */
    protected function record(string $key, ?string $apiKeyId, string $routePath, string $fingerprint, Response $response): void
    {
        IdempotencyKey::query()->updateOrCreate(
            [
                'api_key_id' => $apiKeyId,
                'key' => $key,
                'route_path' => $routePath,
            ],
            [
                'reference_id' => $this->extractReferenceId($response),
                'request_hash' => $fingerprint,
                'response_status' => $response->getStatusCode(),
                'expires_at' => now()->addHours((int) config('ai-factory.idempotency_ttl_hours', 24)),
                'created_at' => now(),
            ],
        );
    }

    /**
     * 200 replay of the original response (AC-A9-1).
     */
    protected function replay(IdempotencyKey $row): Response
    {
        return response()->json([
            'idempotent_replay' => true,
            'data' => ['id' => $row->reference_id],
        ], 200);
    }

    /**
     * 409 conflict: same key, different payload (AC-A9-2).
     */
    protected function conflict(string $message): Response
    {
        return response()->json([
            'error' => [
                'code' => 'idempotency_payload_mismatch',
                'message' => $message,
            ],
        ], 409);
    }

    /**
     * Pull the created resource id out of the response's data envelope.
     */
    protected function extractReferenceId(Response $response): string
    {
        $content = $response->getContent();

        if ($content === '' || $content === null) {
            return '00000000-0000-0000-0000-000000000000';
        }

        $decoded = json_decode($content, true);

        return is_array($decoded) && isset($decoded['data']['id'])
            ? (string) $decoded['data']['id']
            : '00000000-0000-0000-0000-000000000000';
    }
}

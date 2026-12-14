<?php

namespace Tests\Feature\Api\V1;

use App\Models\ApiKey;
use Illuminate\Support\Str;

/**
 * GAP-35: configurable rate limiting on /api/v1/* via throttle:api.
 * The limit comes from config('ai-factory.rate_limit.attempts'); the cache
 * is the array store (phpunit.xml), so counters are per-test-process.
 */
class ApiRateLimitTest extends ApiTestCase
{
    protected function limitAttempts(): int
    {
        return (int) config('ai-factory.rate_limit.attempts');
    }

    public function test_requests_beyond_the_limit_are_throttled_with_429(): void
    {
        $limit = $this->limitAttempts();

        $response = null;
        for ($i = 0; $i <= $limit; $i++) {
            $response = $this->getJson('api/v1/projects');
            if ($response->status() === 429) {
                break;
            }
        }

        // The (limit+1)-th request must be 429 with the clean error body.
        $response->assertStatus(429)
            ->assertJsonPath('error.code', 'rate_limited');
    }

    public function test_each_api_key_has_its_own_rate_limit_budget(): void
    {
        $limit = $this->limitAttempts();

        // Exhaust the budget on the default key.
        for ($i = 0; $i <= $limit; $i++) {
            $this->getJson('api/v1/projects');
        }

        // A different, fresh key still has a full budget.
        $otherPlain = 'sk_live_test_'.Str::lower(Str::random(32));
        ApiKey::factory()->create([
            'name' => 'other-rl-key',
            'key_hash' => ApiKey::hashKey($otherPlain),
        ]);

        $this->withHeaders(['X-API-Key' => $otherPlain])
            ->getJson('api/v1/projects')
            ->assertOk();
    }

    public function test_unauthenticated_requests_do_not_consume_a_keys_budget(): void
    {
        $limit = $this->limitAttempts();
        $savedHeaders = $this->defaultHeaders;

        // An invalid key is 401'd by EnsureApiKey BEFORE throttle runs, so it
        // never increments the calling key's budget. Exhaust the unauth (IP)
        // bucket with invalid keys, then the valid key still has its full budget.
        // NOTE: withHeaders persists into defaultHeaders, so we restore after.
        $this->defaultHeaders = ['X-API-Key' => 'sk_live_garbage'];
        for ($i = 0; $i < $limit + 1; $i++) {
            $this->getJson('api/v1/projects')->assertUnauthorized();
        }
        $this->defaultHeaders = $savedHeaders;

        // The authenticated key's own budget is untouched.
        for ($i = 0; $i < $limit; $i++) {
            $this->getJson('api/v1/projects')->assertOk();
        }
    }
}

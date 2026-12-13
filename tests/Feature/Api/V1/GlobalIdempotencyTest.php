<?php

namespace Tests\Feature\Api\V1;

use App\Models\ApiKey;
use App\Models\AutomationAction;
use App\Models\AutomationJob;
use App\Models\IdempotencyKey;
use App\Models\Project;
use App\Models\SourceFile;
use Illuminate\Support\Str;

/**
 * GAP-22 / GAP-23: Idempotency-Key support applied globally to every
 * `POST /api/v1/*` creation route (not only `/jobs`).
 *
 *  - identical key + identical payload within TTL → HTTP 200 replay with
 *    `idempotent_replay: true` and the original resource id (AC-A9-1)
 *  - identical key + different payload within TTL → HTTP 409 (AC-A9-2)
 *  - key expired (> TTL) → treated as a brand-new request → 201 (AC-A9-3)
 *  - rows are actually persisted in `idempotency_keys` (AC-A9-5)
 *
 * Requests go through the real HandleIdempotencyKey middleware (registered
 * in bootstrap/app.php after EnsureApiKey) and the real store endpoint.
 */
class GlobalIdempotencyTest extends ApiTestCase
{
    /**
     * Build a minimal valid payload for POST /api/v1/jobs.
     *
     * @return array<string, mixed>
     */
    protected function jobPayload(string $marker = 'a'): array
    {
        return [
            'source_file_id' => SourceFile::factory()->create(['file_type' => 'pdf'])->id,
            'action_id' => AutomationAction::factory()->create(['code' => "sim-{$marker}"])->id,
            'status' => 'queued',
        ];
    }

    /** @return array{0: int, 1: array<string, mixed>} */
    protected function firstCreate(string $idempotencyKey, array $payload): array
    {
        $response = $this->postJson('api/v1/jobs', $payload, [
            'X-API-Key' => $this->apiKeyPlain,
            'Idempotency-Key' => $idempotencyKey,
        ]);

        $response->assertCreated();

        return [$response->getStatusCode(), $response->json()];
    }

    public function test_identical_key_and_payload_replays_200_with_original_id(): void
    {
        $key = 'idem-'.Str::lower(Str::random(16));
        $payload = $this->jobPayload('a');

        [$status1, $body1] = $this->firstCreate($key, $payload);
        $this->assertSame(201, $status1);
        $originalId = $body1['data']['id'];
        $this->assertNotNull($originalId);

        // Second call: same key, same payload → 200 replay.
        $replay = $this->postJson('api/v1/jobs', $payload, [
            'X-API-Key' => $this->apiKeyPlain,
            'Idempotency-Key' => $key,
        ]);

        $replay->assertOk()
            ->assertJsonPath('idempotent_replay', true)
            ->assertJsonPath('data.id', $originalId);

        // Exactly one job row must exist (the replay did not create a second).
        $this->assertSame(1, AutomationJob::query()->count());
        $this->assertDatabaseHas('automation_jobs', ['id' => $originalId]);
    }

    public function test_same_key_different_payload_returns_409(): void
    {
        $key = 'idem-'.Str::lower(Str::random(16));
        $payloadA = $this->jobPayload('a');

        $this->postJson('api/v1/jobs', $payloadA, [
            'X-API-Key' => $this->apiKeyPlain,
            'Idempotency-Key' => $key,
        ])->assertCreated();

        // Different payload, same key → 409 conflict.
        $payloadB = $this->jobPayload('b');
        $this->postJson('api/v1/jobs', $payloadB, [
            'X-API-Key' => $this->apiKeyPlain,
            'Idempotency-Key' => $key,
        ])->assertConflict()
            ->assertJsonPath('error.code', 'idempotency_payload_mismatch');

        // Only the first job was persisted.
        $this->assertSame(1, AutomationJob::query()->count());
    }

    public function test_expired_key_is_treated_as_new_request(): void
    {
        $key = 'idem-'.Str::lower(Str::random(16));
        $payload = $this->jobPayload('a');

        $this->postJson('api/v1/jobs', $payload, [
            'X-API-Key' => $this->apiKeyPlain,
            'Idempotency-Key' => $key,
        ])->assertCreated();

        // Age the stored key beyond the TTL so it is now expired.
        IdempotencyKey::query()
            ->where('key', $key)
            ->update(['expires_at' => now()->subMinute()]);

        // A different payload, but the key is expired → new request, 201.
        $this->postJson('api/v1/jobs', $this->jobPayload('b'), [
            'X-API-Key' => $this->apiKeyPlain,
            'Idempotency-Key' => $key,
        ])->assertCreated();

        // Two jobs now exist (the expired key did not block the new write).
        $this->assertSame(2, AutomationJob::query()->count());
    }

    public function test_idempotency_key_row_is_persisted(): void
    {
        $key = 'idem-'.Str::lower(Str::random(16));
        $payload = $this->jobPayload('a');

        $created = $this->postJson('api/v1/jobs', $payload, [
            'X-API-Key' => $this->apiKeyPlain,
            'Idempotency-Key' => $key,
        ])->assertCreated();

        $originalId = $created->json('data.id');

        $this->assertDatabaseHas('idempotency_keys', [
            'api_key_id' => $this->apiKey->id,
            'key' => $key,
            'route_path' => '/api/v1/jobs',
            'reference_id' => $originalId,
            'response_status' => 201,
        ]);

        $row = IdempotencyKey::query()->where('key', $key)->first();
        $this->assertNotNull($row);
        $this->assertNotNull($row->request_hash, 'request_hash (payload fingerprint) must be stored');
        $this->assertTrue($row->expires_at->isFuture(), 'expires_at must be in the future (within TTL)');
    }

    public function test_idempotency_applies_to_a_non_job_post_route(): void
    {
        // GAP-22: idempotency is not limited to /jobs. Exercise the
        // projects store route end-to-end.
        $key = 'idem-'.Str::lower(Str::random(16));
        $payload = [
            'name' => 'Idempotent Project '.Str::lower(Str::random(6)),
        ];

        $first = $this->postJson('api/v1/projects', $payload, [
            'X-API-Key' => $this->apiKeyPlain,
            'Idempotency-Key' => $key,
        ])->assertCreated();
        $originalId = $first->json('data.id');

        $this->postJson('api/v1/projects', $payload, [
            'X-API-Key' => $this->apiKeyPlain,
            'Idempotency-Key' => $key,
        ])->assertOk()
            ->assertJsonPath('idempotent_replay', true)
            ->assertJsonPath('data.id', $originalId);

        $this->assertSame(1, Project::query()->count());
        $this->assertDatabaseHas('idempotency_keys', [
            'key' => $key,
            'route_path' => '/api/v1/projects',
            'reference_id' => $originalId,
        ]);
    }

    public function test_post_without_idempotency_key_creates_fresh_each_time(): void
    {
        $payload = $this->jobPayload('a');

        $this->postJson('api/v1/jobs', $payload)->assertCreated();
        $this->postJson('api/v1/jobs', $payload)->assertCreated();

        // No key → no replay logic → both create rows.
        $this->assertSame(2, AutomationJob::query()->count());
        $this->assertSame(0, IdempotencyKey::query()->count());
    }

    public function test_different_api_keys_do_not_share_idempotency_scope(): void
    {
        $key = 'idem-'.Str::lower(Str::random(16));
        $otherKeyPlain = 'sk_live_test_'.Str::lower(Str::random(32));
        $otherKey = ApiKey::factory()->create([
            'name' => 'other-'.Str::lower(Str::random(8)),
            'key_hash' => ApiKey::hashKey($otherKeyPlain),
        ]);

        $payload = $this->jobPayload('a');

        $this->postJson('api/v1/jobs', $payload, [
            'X-API-Key' => $this->apiKeyPlain,
            'Idempotency-Key' => $key,
        ])->assertCreated();

        // A different API key with the same idempotency key is an
        // independent scope → it creates a fresh resource (201), not a replay.
        $this->postJson('api/v1/jobs', $payload, [
            'X-API-Key' => $otherKeyPlain,
            'Idempotency-Key' => $key,
        ])->assertCreated();

        $this->assertSame(2, AutomationJob::query()->count());
        $this->assertSame(2, IdempotencyKey::query()->count());
        $this->assertNotNull($otherKey);
    }
}

<?php

namespace Tests\Feature\Api\V1;

use App\Models\ApiKey;
use Illuminate\Support\Str;

/**
 * GAP-1: API key management REST endpoints.
 *   GET    /api/v1/api-keys
 *   POST   /api/v1/api-keys   (plaintext returned exactly once)
 *   DELETE /api/v1/api-keys/{id}  (revoke, is_active=false)
 */
class ApiKeyManagementTest extends ApiTestCase
{
    public function test_index_lists_api_key_metadata_without_secret_material(): void
    {
        ApiKey::factory()->count(2)->create();

        $response = $this->getJson('api/v1/api-keys');

        $response->assertOk()->assertJsonCount(3, 'data');

        // The list must never expose key_hash or a plaintext field.
        $this->assertArrayNotHasKey('key_hash', $response->json('data.0'));
        $this->assertArrayNotHasKey('plaintext', $response->json('data.0'));
    }

    public function test_store_creates_key_and_returns_plaintext_exactly_once(): void
    {
        $response = $this->postJson('api/v1/api-keys', [
            'name' => 'billing-key',
            'scopes' => ['jobs'],
            'expires_at' => now()->addDays(30)->toIso8601String(),
        ]);

        $response->assertCreated();

        $id = $response->json('data.id');
        $plain = $response->json('data.plaintext');

        $this->assertNotEmpty($plain);
        $this->assertStringStartsWith('sk_live_', $plain);

        // A SHA-256 hash is stored — NOT the plaintext.
        $this->assertDatabaseHas('api_keys', [
            'id' => $id,
            'name' => 'billing-key',
            'key_hash' => ApiKey::hashKey($plain),
        ]);

        // created_by is the calling key's id.
        $this->assertDatabaseHas('api_keys', ['id' => $id, 'created_by' => $this->apiKey->id]);
    }

    public function test_plaintext_is_not_retrievable_after_creation(): void
    {
        $this->postJson('api/v1/api-keys', ['name' => 'once-only'])->assertCreated();

        // Listing returns metadata only — no plaintext, no hash on ANY row.
        $list = $this->getJson('api/v1/api-keys')->assertOk()->json('data');

        $this->assertNotEmpty(
            array_filter($list, fn (array $row) => $row['name'] === 'once-only')
        );

        foreach ($list as $row) {
            $this->assertArrayNotHasKey('plaintext', $row);
            $this->assertArrayNotHasKey('key_hash', $row);
        }
    }

    public function test_store_rejects_duplicate_name_with_422(): void
    {
        ApiKey::factory()->create(['name' => 'taken-name']);

        $this->postJson('api/v1/api-keys', ['name' => 'taken-name'])
            ->assertUnprocessable()
            ->assertJsonValidationErrors(['name']);
    }

    public function test_store_requires_a_name(): void
    {
        $this->postJson('api/v1/api-keys', [])
            ->assertUnprocessable()
            ->assertJsonValidationErrors(['name']);
    }

    public function test_destroy_revokes_key_and_returns_204(): void
    {
        $target = ApiKey::factory()->create(['name' => 'to-revoke']);

        $this->deleteJson('api/v1/api-keys/'.$target->id)
            ->assertNoContent();

        $this->assertDatabaseHas('api_keys', ['id' => $target->id, 'is_active' => false]);
    }

    public function test_revoked_key_is_no_longer_accepted_for_auth(): void
    {
        $plain = 'sk_live_revoke_'.Str::lower(Str::random(32));
        $target = ApiKey::factory()->create([
            'name' => 'will-revoke',
            'key_hash' => ApiKey::hashKey($plain),
        ]);

        // Before revoke the key authenticates.
        $this->withHeaders(['X-API-Key' => $plain])
            ->getJson('api/v1/api-keys')
            ->assertOk();

        // Revoke it (the default test key makes the DELETE call).
        $this->deleteJson('api/v1/api-keys/'.$target->id)->assertNoContent();

        // After revoke the same plaintext is rejected with 401.
        $this->withHeaders(['X-API-Key' => $plain])
            ->getJson('api/v1/api-keys')
            ->assertUnauthorized()
            ->assertJsonPath('error.code', 'invalid_api_key');
    }

    public function test_destroy_unknown_key_returns_404(): void
    {
        $this->deleteJson('api/v1/api-keys/'.(string) Str::uuid())
            ->assertNotFound();
    }
}

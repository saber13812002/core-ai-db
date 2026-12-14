<?php

namespace Tests\Feature\Api\V1;

/**
 * GAP-33 (key expiration) + GAP-37 (scope enforcement).
 *
 * A key with null/empty scopes is unrestricted (backwards-compatible).
 * A key with a non-empty scopes array is restricted to the resource
 * segment(s) it was granted.
 */
class ApiKeyLifecycleAndScopeTest extends ApiTestCase
{
    /* ----------------------------- GAP-33: expiration ------------------ */

    public function test_expired_key_is_rejected_with_401(): void
    {
        $this->apiKey->update(['expires_at' => now()->subDay()]);

        $this->getJson('api/v1/files')
            ->assertUnauthorized()
            ->assertJsonPath('error.code', 'api_key_expired');
    }

    public function test_key_not_yet_expired_is_accepted(): void
    {
        $this->apiKey->update(['expires_at' => now()->addHour()]);

        $this->getJson('api/v1/files')->assertOk();
    }

    public function test_key_without_expiration_is_accepted(): void
    {
        $this->apiKey->update(['expires_at' => null]);

        $this->getJson('api/v1/files')->assertOk();
    }

    public function test_expired_takes_precedence_over_scope_check(): void
    {
        // A key that is both scoped and expired: expiration is checked first.
        $this->apiKey->update([
            'scopes' => ['projects'],
            'expires_at' => now()->subMinute(),
        ]);

        // Hitting /api/v1/files (out of scope, but also expired) → 401 expired,
        // not 403 scope.
        $this->getJson('api/v1/files')
            ->assertUnauthorized()
            ->assertJsonPath('error.code', 'api_key_expired');
    }

    /* --------------------------- GAP-37: scopes ------------------------ */

    public function test_scoped_key_allowed_when_scope_matches_resource(): void
    {
        $this->apiKey->update(['scopes' => ['files']]);

        $this->getJson('api/v1/files')->assertOk();
    }

    public function test_scoped_key_denied_403_when_scope_does_not_match(): void
    {
        $this->apiKey->update(['scopes' => ['projects']]);

        // /api/v1/files requires the "files" scope.
        $this->getJson('api/v1/files')
            ->assertForbidden()
            ->assertJsonPath('error.code', 'insufficient_scope')
            ->assertJsonPath('error.required_scope', 'files')
            ->assertJsonPath('error.granted_scopes', ['projects']);
    }

    public function test_scoped_key_with_multiple_scopes_is_allowed_for_granted_resource(): void
    {
        $this->apiKey->update(['scopes' => ['projects', 'files']]);

        $this->getJson('api/v1/files')->assertOk();
        $this->getJson('api/v1/projects')->assertOk();
    }

    public function test_unrestricted_key_without_scopes_is_backwards_compatible(): void
    {
        // Null scopes (the default factory state) = unrestricted access.
        $this->apiKey->update(['scopes' => null]);

        $this->getJson('api/v1/files')->assertOk();
        $this->getJson('api/v1/projects')->assertOk();
        $this->getJson('api/v1/jobs')->assertOk();
    }

    public function test_empty_scopes_array_is_treated_as_unrestricted(): void
    {
        $this->apiKey->update(['scopes' => []]);

        $this->getJson('api/v1/files')->assertOk();
        $this->getJson('api/v1/projects')->assertOk();
    }

    public function test_scoped_key_cannot_list_unguarded_resources_but_can_list_granted(): void
    {
        $this->apiKey->update(['scopes' => ['api-keys']]);

        // api-keys is granted.
        $this->getJson('api/v1/api-keys')->assertOk();

        // jobs is not granted.
        $this->getJson('api/v1/jobs')
            ->assertForbidden()
            ->assertJsonPath('error.code', 'insufficient_scope');
    }
}

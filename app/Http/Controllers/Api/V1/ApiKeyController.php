<?php

namespace App\Http\Controllers\Api\V1;

use App\Http\Controllers\Controller;
use App\Http\Requests\Api\V1\StoreApiKeyRequest;
use App\Http\Resources\Api\V1\ApiKeyResource;
use App\Models\ApiKey;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Http\Resources\Json\AnonymousResourceCollection;
use Illuminate\Http\Response;
use Illuminate\Support\Str;

class ApiKeyController extends Controller
{
    /**
     * List all API keys for the calling key's project scope.
     * The plaintext secret is never returned — only metadata.
     */
    public function index(Request $request): AnonymousResourceCollection
    {
        $keys = ApiKey::query()
            ->orderBy('created_at', 'desc')
            ->limit($request->integer('per_page', 50))
            ->get();

        return ApiKeyResource::collection($keys);
    }

    /**
     * Create a new API key. Returns the plaintext secret exactly once
     * in the response body; only its SHA-256 hash is persisted.
     */
    public function store(StoreApiKeyRequest $request): JsonResponse
    {
        $validated = $request->validated();

        $plain = 'sk_live_'.Str::lower(Str::random(32));

        $key = ApiKey::create([
            'name' => $validated['name'],
            'key_hash' => ApiKey::hashKey($plain),
            'scopes' => $validated['scopes'] ?? null,
            'expires_at' => $validated['expires_at'] ?? null,
            'created_by' => $request->attributes->get('api_key')?->id,
        ]);

        // The plaintext is included ONLY in this 201 response.
        $resource = (new ApiKeyResource($key))->resolve();

        return response()->json(['data' => $resource + ['plaintext' => $plain]], 201);
    }

    /**
     * Revoke (soft-delete) an API key. Sets is_active=false.
     * The key is immediately rejected by EnsureApiKey.
     */
    public function destroy(ApiKey $apiKey): Response
    {
        $apiKey->update(['is_active' => false]);

        return response(null, 204);
    }
}

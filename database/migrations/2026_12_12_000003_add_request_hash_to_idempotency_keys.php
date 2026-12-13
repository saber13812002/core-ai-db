<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

/**
 * GAP-23: persist a fingerprint of the first request's payload so a later
 * reuse of the same Idempotency-Key can be detected as a payload mismatch
 * (409 Conflict, AC-A9-2) rather than a silent replay.
 */
return new class extends Migration
{
    public function up(): void
    {
        Schema::table('idempotency_keys', function (Blueprint $table): void {
            $table->string('request_hash', 64)->nullable()->after('reference_id');
        });
    }

    public function down(): void
    {
        Schema::table('idempotency_keys', function (Blueprint $table): void {
            $table->dropColumn(['request_hash']);
        });
    }
};

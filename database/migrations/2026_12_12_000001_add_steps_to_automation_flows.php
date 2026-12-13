<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

/**
 * GAP-47: an executable pipeline is a list of ordered steps stored on the
 * flow. Each step names an action and (optionally) pins a specific model
 * and prompt version so the generated jobs are fully deterministic.
 *
 * steps: [ { "action_id": 12, "model_id": 3, "prompt_id": "uuid", "priority": 5 } ]
 */
return new class extends Migration
{
    public function up(): void
    {
        Schema::table('automation_flows', function (Blueprint $table): void {
            $table->jsonb('steps')->nullable()->default('[]');
        });
    }

    public function down(): void
    {
        Schema::table('automation_flows', function (Blueprint $table): void {
            $table->dropColumn(['steps']);
        });
    }
};

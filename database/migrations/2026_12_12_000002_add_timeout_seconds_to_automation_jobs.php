<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

/**
 * GAP-24: per-job wall-clock timeout in seconds. Nullable — a null timeout
 * means "no limit". When set, the worker fails the job cleanly (retry /
 * failed state machine) if the processor has not finished within this
 * window.
 */
return new class extends Migration
{
    public function up(): void
    {
        Schema::table('automation_jobs', function (Blueprint $table): void {
            $table->integer('timeout_seconds')->nullable()->after('max_retries');
        });
    }

    public function down(): void
    {
        Schema::table('automation_jobs', function (Blueprint $table): void {
            $table->dropColumn(['timeout_seconds']);
        });
    }
};

<?php

namespace App\Support;

use Illuminate\Support\Facades\Cache;
use Illuminate\Support\Str;

/**
 * Atomic, per-job execution lock shared by the queue worker, the retry
 * endpoint, and any future manual triggers.
 *
 * The lock lives in the default cache store: Redis in production/staging
 * and the array store in tests — both implement cache-based atomic locks,
 * so no database-level advisory locking is required and the mechanism
 * behaves identically on PostgreSQL and SQLite test runs.
 */
final class JobLock
{
    /**
     * Default time the lock is held; refreshed while a worker is running.
     */
    public const DEFAULT_TTL_SECONDS = 300;

    /**
     * @param  array{ttl_seconds?: int}  $options
     *
     * @throws \RuntimeException when the cache store cannot provide a lock
     */
    public static function acquire(string $jobId, array $options = []): \Illuminate\Contracts\Cache\Lock
    {
        $ttl = (int) ($options['ttl_seconds'] ?? self::DEFAULT_TTL_SECONDS);

        return Cache::lock(self::key($jobId), $ttl);
    }

    public static function key(string $jobId): string
    {
        return 'core-ai-db:job-lock:'.Str::lower($jobId);
    }
}

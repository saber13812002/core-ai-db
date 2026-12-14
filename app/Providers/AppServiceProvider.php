<?php

namespace App\Providers;

use App\Services\Processing\JobProcessor;
use App\Services\Processing\SimProcessor;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\RateLimiter;
use Illuminate\Support\ServiceProvider;

class AppServiceProvider extends ServiceProvider
{
    /**
     * Register any application services.
     */
    public function register(): void
    {
        // Job processor is swappable via config('ai-factory.processor'); the
        // deterministic "sim" driver is used for acceptance testing and a
        // real driver (Whisper/LLMHub/NLO) plugs in here in a later phase.
        $this->app->bind(JobProcessor::class, function ($app): JobProcessor {
            return match ($app['config']->get('ai-factory.processor', 'sim')) {
                'sim', null => new SimProcessor,
                default => new SimProcessor,
            };
        });
    }

    /**
     * Bootstrap any application services.
     */
    public function boot(): void
    {
        // GAP-35: per-caller API rate limit applied to /api/v1/*.
        // The throttle key is the authenticated API key's id (set by the
        // EnsureApiKey middleware, which runs before throttle in the group)
        // so each key gets its own budget. Invalid/expired keys never reach
        // this point (they are 401'd first), so an IP fallback covers the
        // rare unauthenticated case and the openapi/health routes.
        RateLimiter::for('api', function (Request $request) {
            // Per-caller budget. The named limiter must return limit object(s)
            // with ->key, ->maxAttempts and ->decaySeconds. The throttle key
            // is the authenticated API key id (set by EnsureApiKey, which
            // precedes throttle in the group) so each key gets its own budget.
            // Invalid/expired keys are 401'd before they reach throttle, so
            // the IP fallback only guards the rare unauthenticated path.
            $key = $request->attributes->get('api_key');
            $identifier = 'api_key:'.$key?->id ?? 'ip:'.$request->ip();

            return (object) [
                'key' => $identifier,
                'maxAttempts' => (int) config('ai-factory.rate_limit.attempts', 60),
                'decaySeconds' => 60,
                'afterCallback' => null,
                'responseCallback' => null,
            ];
        });
    }
}

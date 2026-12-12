<?php

namespace App\Providers;

use App\Services\Processing\JobProcessor;
use App\Services\Processing\SimProcessor;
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
        //
    }
}

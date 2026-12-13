<?php

namespace Database\Factories;

use App\Models\AutomationAction;
use App\Models\AutomationFlow;
use App\Models\OutputType;
use Illuminate\Database\Eloquent\Factories\Factory;

/**
 * @extends Factory<AutomationFlow>
 */
class AutomationFlowFactory extends Factory
{
    /**
     * Define the model's default state.
     *
     * @return array<string, mixed>
     */
    public function definition(): array
    {
        return [
            'name' => fake()->unique()->slug(3),
            'platform' => fake()->randomElement(['n8n', 'zapier', 'make']),
            'platform_flow_id' => fake()->optional()->uuid(),
            'description' => fake()->optional()->sentence(),
            'input_file_types' => ['pdf'],
            'output_type_id' => OutputType::factory(),
            'action_id' => AutomationAction::factory(),
            'steps' => $this->defaultSteps(),
            'config' => [],
            'is_active' => true,
        ];
    }

    public function inactive(): static
    {
        return $this->state(['is_active' => false]);
    }

    /**
     * GAP-47: a flow with an explicit set of ordered steps. When no action
     * is given the flow's own action is used for every step.
     *
     * @param  array<int, array<string, mixed>>|null  $steps
     */
    public function steps(?array $steps = null): static
    {
        return $this->state(['steps' => $steps ?? $this->defaultSteps()]);
    }

    /**
     * A flow with no steps (used to assert the 422 empty-steps path).
     */
    public function withoutSteps(): static
    {
        return $this->state(['steps' => []]);
    }

    /**
     * Two ordered steps, both falling back to the flow's action.
     *
     * @return array<int, array<string, mixed>>
     */
    protected function defaultSteps(): array
    {
        return [
            ['action_id' => null, 'priority' => 1],
            ['action_id' => null, 'priority' => 2],
        ];
    }
}

<?php

namespace App\Http\Requests\Api\V1;

use Illuminate\Foundation\Http\FormRequest;

/**
 * GAP-47: body for `POST /api/v1/automation-flows/{automationFlow}/execute`.
 *
 * A source file is required — the flow's steps each run as a job against it.
 * An optional `batch_name` names the batch; `metadata` is free-form context
 * that is stamped onto every generated job's request_payload.
 */
class ExecuteAutomationFlowRequest extends FormRequest
{
    public function authorize(): bool
    {
        return true;
    }

    /**
     * @return array<string, mixed>
     */
    public function rules(): array
    {
        return [
            'source_file_id' => ['required', 'uuid'],
            'batch_name' => ['nullable', 'string', 'max:300'],
            'metadata' => ['nullable', 'array'],
        ];
    }
}

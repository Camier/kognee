<!-- Source: https://docs.cognee.ai/api-reference/responses -->

# Create Response

**Endpoint:** `POST /api/v1/responses/`

**Base URL:** `https://api.cognee.ai` or `http://localhost:8000`

## Description

OpenAI-compatible responses endpoint with function calling support.

This endpoint provides OpenAI-compatible API responses with integrated function calling capabilities for Cognee operations.

---

## Request Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `input` | string | Yes | - | The input text to process |
| `model` | enum string | No | `cognee-v1` | The model to use for processing |
| `tools` | array of ToolFunction objects | No | - | Available tools for function calling |
| `tool_choice` | string or object | No | `auto` | Tool selection strategy |
| `user` | string | No | - | User identifier |
| `temperature` | number | No | `1` | Response randomness |
| `max_tokens` | integer | No | - | Maximum tokens in response |

### Model Options
- `cognee-v1`

---

## Request Body (JSON)

```json
{
  "input": "<string>"
}
```

Full request body example:
```json
{
  "input": "string",
  "model": "cognee-v1",
  "tools": [],
  "tool_choice": "auto",
  "user": null,
  "temperature": 1,
  "max_tokens": null
}
```

---

## Response

### 200 - Successful Response

```json
{
  "model": "<string>",
  "toolCalls": [
    {
      "function": {
        "name": "<string>",
        "arguments": "<string>"
      },
      "id": "<string>",
      "type": "function",
      "output": {
        "status": "success",
        "data": {}
      }
    }
  ],
  "id": "<string>",
  "created": 123,
  "object": "response",
  "status": "completed",
  "usage": {
    "prompt_tokens": 0,
    "completion_tokens": 0,
    "total_tokens": 0
  },
  "metadata": {}
}
```

### Response Fields

| Field | Type | Description |
|-------|------|-------------|
| `model` | string | The model used for processing |
| `toolCalls` | array | Array of tool call objects |
| `toolCalls[].function.name` | string | Name of the function called |
| `toolCalls[].function.arguments` | string | Arguments passed to the function |
| `toolCalls[].id` | string | Unique identifier for the tool call |
| `toolCalls[].type` | string | Type of tool call (e.g., "function") |
| `toolCalls[].output` | object | Output from the function execution |
| `toolCalls[].output.status` | string | Status of execution (e.g., "success") |
| `toolCalls[].output.data` | object | Data returned from the function |
| `id` | string | Unique response ID |
| `created` | integer | Unix timestamp of creation |
| `object` | string | Object type (default: "response") |
| `status` | string | Response status (default: "completed") |
| `usage.prompt_tokens` | integer | Number of tokens in prompt |
| `usage.completion_tokens` | integer | Number of tokens in completion |
| `usage.total_tokens` | integer | Total tokens used |
| `metadata` | object | Additional metadata |

---

## Error Codes

| Code | Description |
|------|-------------|
| `400 Bad Request` | Invalid request parameters |
| `422 Unprocessable Entity` | Validation error in request body |
| `500 Internal Server Error` | Error processing request |

---

## cURL Example

```bash
curl --request POST \
  --url https://api.cognee.ai/api/v1/responses/ \
  --header 'Content-Type: application/json' \
  --data '
{
  "input": "<string>"
}
'
```

---

## Notes

- Compatible with OpenAI API format
- Supports function calling with Cognee tools
- Uses default tools if none provided

---

## Related Endpoints

- **Previous:** [Code Pipeline Index](/api-reference/code-pipeline/code-pipeline-index) - Run indexation on a code repository

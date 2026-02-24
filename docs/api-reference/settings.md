<!-- Source: https://docs.cognee.ai/api-reference/settings -->

# Settings

## Get Settings

Get the current system settings.

This endpoint retrieves the current configuration settings for the system, including LLM (Large Language Model) configuration and vector database configuration. These settings determine how the system processes and stores data.

### Endpoint

`GET /api/v1/settings`

### Response Attributes

Returns the current system settings containing:

*   **llm**: LLM configuration (provider, model, API key)
*   **vector_db**: Vector database configuration (provider, URL, API key)

### Response Schema

*   **llm**: `LLMConfigOutputDTO` (object, required)
*   **vectorDb**: `VectorDBConfigOutputDTO` (object, required)

### Error Codes

| Status Code | Description |
| :--- | :--- |
| **500** | Internal Server Error: Error retrieving settings |

### Examples

**Request (cURL)**

```bash
curl --request GET \
  --url https://api.cognee.ai/api/v1/settings
```

**Response (200 OK)**

```json
{
  "llm": {
    "apiKey": "<string>",
    "model": "<string>",
    "provider": "<string>",
    "endpoint": "<string>",
    "apiVersion": "<string>",
    "models": {},
    "providers": [
      {
        "value": "<string>",
        "label": "<string>"
      }
    ]
  },
  "vectorDb": {
    "apiKey": "<string>",
    "url": "<string>",
    "provider": "<string>",
    "providers": [
      {
        "value": "<string>",
        "label": "<string>"
      }
    ]
  }
}
```

---

## Save Settings

Save or update system settings.

This endpoint allows updating the system configuration settings. You can update either the LLM configuration, vector database configuration, or both. Only provided settings will be updated; others remain unchanged.

### Request Parameters

*   **llm** (`Optional[LLMConfigInputDTO]`): LLM configuration (provider, model, API key)
*   **vector_db** (`Optional[VectorDBConfigInputDTO]`): Vector database configuration (provider, URL, API key)

### Response

No content returned on successful save.

### Error Codes

| Status Code | Description |
| :--- | :--- |
| **400** | Bad Request: Invalid settings provided |
| **500** | Internal Server Error: Error saving settings |

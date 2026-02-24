<!-- Source: https://docs.cognee.ai/api-reference/code-pipeline -->

# Code Pipeline Index

Run indexation on a code repository.

This endpoint processes a code repository to create a knowledge graph of the codebase structure, dependencies, and relationships.

## Request Parameters

| Parameter | Type | Required | Description |
|------------|------|----------|-------------|
| `repoPath` | string | Yes | Path to the code repository |
| `includeDocs` | boolean | No | Whether to include documentation files (default: false) |

## Response

No content returned. Processing results are logged.

## Error Codes

- **409 Conflict**: Error during indexation process

## Endpoint

```
POST https://api.cognee.ai/api/v1/code-pipeline/index
POST http://localhost:8000/api/v1/code-pipeline/index
```

## cURL Example

```bash
curl --request POST \
  --url https://api.cognee.ai/api/v1/code-pipeline/index \
  --header 'Authorization: Bearer <token>' \
  --header 'Content-Type: application/json' \
  --data '
{
  "repoPath": "<string>"
}
'
```

## Authorization

| Type | Location | Required |
|------|----------|----------|
| BearerAuth | Header | Yes |
| CookieAuth | Header | Yes |

Bearer authentication header of the form `Bearer <token>`, where `<token>` is your auth token.

## Request Body

Content-Type: `application/json`

```json
{
  "repoPath": "string",
  "includeDocs": false
}
```

## Error Response (422)

```json
{
  "detail": [
    {
      "loc": ["<string>"],
      "msg": "<string>",
      "type": "<string>"
    }
  ]
}
```

---

# Code Pipeline Retrieve

Retrieve context from the code knowledge graph.

This endpoint searches the indexed code repository to find relevant context based on the provided query.

## Request Parameters

| Parameter | Type | Required | Description |
|------------|------|----------|-------------|
| `query` | string | Yes | Search query for code context |
| `full_input` | string | Yes | Full input text for processing |

## Response

Returns a list of relevant code files and context as JSON.

## Error Codes

- **409 Conflict**: Error during retrieval process

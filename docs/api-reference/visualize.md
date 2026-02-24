<!-- Source: https://docs.cognee.ai/api-reference/visualize -->

# Visualize

## Overview

Generate an HTML visualization of the dataset's knowledge graph.

This endpoint creates an interactive HTML visualization of the knowledge graph for a specific dataset. The visualization displays nodes and edges representing entities and their relationships, allowing users to explore the graph structure visually.

---

## Endpoint

| Method | URL |
|--------|-----|
| GET | `https://api.cognee.ai/api/v1/visualize` |
| GET | `http://localhost:8000/api/v1/visualize` |

---

## Query Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `dataset_id` | UUID | Yes | The unique identifier of the dataset to visualize |

---

## Example Request

### cURL

```bash
curl --request GET \
  --url https://api.cognee.ai/api/v1/visualize
```

---

## Response

### Success (200)

Returns an HTML page containing the interactive graph visualization.

### Error Response (422)

```json
{
  "detail": [
    {
      "loc": [
        "<string>"
      ],
      "msg": "<string>",
      "type": "<string>"
    }
  ]
}
```

---

## Error Codes

| Code | Description |
|------|-------------|
| 404 Not Found | Dataset doesn't exist |
| 403 Forbidden | User doesn't have permission to read the dataset |
| 500 Internal Server Error | Error generating visualization |

---

## Notes

- User must have read permissions on the dataset
- Visualization is interactive and allows graph exploration

<!-- Source: https://docs.cognee.ai/api-reference/search -->

# Search API Reference

## Get Search History

**Endpoint:** `GET /api/v1/search`

Retrieves the search history for the authenticated user, returning a list of previously executed searches with their timestamps.

### Response

**200 - application/json**

Returns a list of search history items containing:

| Field | Type | Description |
|-------|------|-------------|
| id | string (uuid) | Unique identifier for the search |
| text | string | The search query text |
| user | string | User who performed the search |
| createdAt | string (date-time) | When the search was performed |

### Example Response

```json
[
  {
    "id": "3c90c3cc-0d44-4b50-8888-8dd25736052a",
    "text": "<string>",
    "user": "<string>",
    "createdAt": "2023-11-07T05:31:56Z"
  }
]
```

### Error Codes

- **500 Internal Server Error:** Error retrieving search history

### cURL

```bash
curl --request GET \
  --url https://api.cognee.ai/api/v1/search
```

---

## Search

**Endpoint:** `POST /api/v1/search`

Search for nodes in the graph database. This endpoint performs semantic search across the knowledge graph to find relevant nodes based on the provided query. It supports different search types and can be scoped to specific datasets.

### Request Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| search_type | SearchType | Yes | Type of search to perform |
| datasets | Optional[List[str]] | No | List of dataset names to search within |
| dataset_ids | Optional[List[UUID]] | No | List of dataset UUIDs to search within |
| query | string | Yes | The search query string |
| top_k | Optional[int] | No | Maximum number of results to return (default: 10) |

### Response

Returns a list of search results containing relevant nodes from the graph.

### Error Codes

- **409 Conflict:** Error during search operation
- **403 Forbidden:** User doesn't have permission to search datasets (returns empty list)

### Notes

- Datasets sent by name will only map to datasets owned by the request sender
- To search datasets not owned by the request sender, dataset UUID is needed
- If permission is denied, returns empty list instead of error

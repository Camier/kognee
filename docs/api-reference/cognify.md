<!-- Source: https://docs.cognee.ai/api-reference/cognify -->

# Cognify

**Endpoint:** `POST https://api.cognee.ai/api/v1/cognify`  
**Alternative:** `POST http://localhost:8000/api/v1/cognify`

---

## Description

Transform datasets into structured knowledge graphs through cognitive processing.

This endpoint is the core of Cognee's intelligence layer, responsible for converting raw text, documents, and data added through the add endpoint into semantic knowledge graphs. It performs deep analysis to extract entities, relationships, and insights from ingested content.

---

## Processing Pipeline

1. Document classification and permission validation
2. Text chunking and semantic segmentation
3. Entity extraction using LLM-powered analysis
4. Relationship detection and graph construction
5. Vector embeddings generation for semantic search
6. Content summarization and indexing

---

## Request Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `datasets` | `List[str]` | Optional | List of dataset names to process. Dataset names are resolved to datasets owned by the authenticated user. |
| `dataset_ids` | `List[UUID]` | Optional | List of existing dataset UUIDs to process. UUIDs allow processing of datasets not owned by the user (if permitted). |
| `run_in_background` | `bool` | Optional | Whether to execute processing asynchronously. Defaults to `false` (blocking). |

---

## Request Body (JSON)

```json
{
  "datasets": ["research_papers", "documentation"],
  "datasetIds": [],
  "runInBackground": false
}
```

---

## Response

### 200 - Successful Response

The response is of type `Response Cognify Api V1 Cognify Post` (object).

- **Blocking execution:** Complete pipeline run information with entity counts, processing duration, and success/failure status
- **Background execution:** Pipeline run metadata including `pipeline_run_id` for status monitoring via WebSocket subscription

### 422 - Validation Error

```json
{}
```

---

## Error Codes

| Code | Description |
|------|-------------|
| **400 Bad Request** | When neither `datasets` nor `dataset_ids` are provided, or when specified datasets don't exist |
| **409 Conflict** | When processing fails due to system errors, missing LLM API keys, database connection failures, or corrupted content |

---

## cURL Example

```bash
curl --request POST \
  --url https://api.cognee.ai/api/v1/cognify \
  --header 'Content-Type: application/json' \
  --data '
{
  "datasets": [
    "<string>"
  ],
  "datasetIds": [],
  "runInBackground": false
}
'
```

---

## Notes

To cognify data in datasets not owned by the user and for which the current user has write permission, the `dataset_id` must be used (when `ENABLE_BACKEND_ACCESS_CONTROL` is set to `True`).

---

## Next Steps

After successful processing, use the search endpoints to query the generated knowledge graph for insights, relationships, and semantic search.

---

## Related Endpoints

- **Add** - Add data to datasets
- **Search** - Query the knowledge graph
- **Get Search History** - Retrieve search history

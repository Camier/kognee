<!-- Source: https://docs.cognee.ai/api-reference/add -->

# Add

**Endpoint:** `POST /api/v1/add`

Add data to a dataset for processing and knowledge graph construction.

This endpoint accepts various types of data (files, URLs, GitHub repositories) and adds them to a specified dataset for processing. The data is ingested, analyzed, and integrated into the knowledge graph.

## Request URL

```
POST https://api.cognee.ai/api/v1/add
POST http://localhost:8000/api/v1/add
```

## Request Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `data` | `List[UploadFile]` | List of files to upload. Can also include: HTTP URLs (if ALLOW_HTTP_REQUESTS is enabled), GitHub repository URLs (will be cloned and processed), Regular file uploads |
| `datasetName` | `Optional[str]` | Name of the dataset to add data to |
| `datasetId` | `Optional[ of an already existing dataset |

**EitherUUID]` | UUID datasetName or datasetId must be provided.**

### Request Body (multipart/form-data)

```json
{
  "data": "file[]",
  "datasetName": "string | null",
  "datasetId": "string<uuid>"
}
```

- **data**: List of files to upload (max 10MB per file, max 10 files)
  - Maximum array length: 10
  - Maximum string length: 10485760
- **datasetName**: string | null
- **datasetId**: string<uuid> (optional, example: "")

## Response

Returns information about the add operation containing:

- Status of the operation
- Details about the processed data
- Any relevant metadata from the ingestion process

### Response Codes

| Code | Description |
|------|-------------|
| `200` | Successful Response |
| `422` | Validation Error |

### Example Response

```json
{}
```

## Error Codes

| Code | Description |
|------|-------------|
| `400` Bad Request | Neither datasetId nor datasetName provided |
| `409` Conflict | Error during add operation |
| `403` Forbidden | User doesn't have permission to add to dataset |

## Notes

- To add data to datasets not owned by the user, use `dataset_id` (when `ENABLE_BACKEND_ACCESS_CONTROL` is set to True)
- GitHub repositories are cloned and all files are processed
- HTTP URLs are fetched and their content is processed
- The `ALLOW_HTTP_REQUESTS` environment variable controls URL processing
- `datasetId` value can only be the UUID of an already existing dataset

## Example cURL Request

```bash
curl --request POST \
  --url https://api.cognee.ai/api/v1/add \
  --header 'Content-Type: multipart/form-data' \
  --form 'data=<string>' \
  --form 'datasetName=<string>' \
  --form datasetId= \
  --form data.items='@example-file'
```

---

**Related Endpoints:**
- [Cognify](./Cognify) - Transform datasets into structured knowledge graphs

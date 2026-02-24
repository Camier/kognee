<!-- Source: https://docs.cognee.ai/api-reference/delete -->

# Delete

Delete data by its ID from the specified dataset.

## Endpoint

```
DELETE https://api.cognee.ai/api/v1/delete
```

## Parameters

### Query Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `data_id` | string (UUID) | Yes | - | The UUID of the data to delete |
| `dataset_id` | string (UUID) | Yes | - | The UUID of the dataset containing the data |
| `mode` | string | No | `soft` | "soft" or "hard" - hard mode also deletes degree-one entity nodes |

## Arguments

- **data_id**: The UUID of the data to delete
- **dataset_id**: The UUID of the dataset containing the data
- **mode**: "soft" (default) or "hard" - hard mode also deletes degree-one entity nodes
- **user**: Authenticated user

## Returns

JSON response indicating success or failure

## Example Request

```bash
curl --request DELETE \
  --url https://api.cognee.ai/api/v1/delete
```

## Response Codes

### 200 - Successful Response

```json
{
  "success": true
}
```

### 422 - Validation Error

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

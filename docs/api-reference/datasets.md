<!-- Source: https://docs.cognee.ai/api-reference/datasets -->

# Cognee API Reference - Datasets

## Overview

Base URL: `https://api.cognee.ai` (also available at `http://localhost:8000`)

---

## GET Get Datasets

Retrieves all datasets accessible to the authenticated user.

**Endpoint:** `GET /api/v1/datasets`

### Description

This endpoint retrieves all datasets that the authenticated user has read permissions for. The datasets are returned with their metadata including ID, name, creation time, and owner information.

### Response

Returns a list of dataset objects containing:

| Field | Type | Description |
|-------|------|-------------|
| `id` | string (uuid) | Unique dataset identifier |
| `name` | string | Dataset name |
| `createdAt` | string (date-time) | When the dataset was created |
| `updatedAt` | string (date-time) or null | When the dataset was last updated |
| `ownerId` | string (uuid) | ID of the dataset owner |

### Example Response

```json
[
  {
    "id": "3c90c3cc-0d44-4b50-8888-8dd25736052a",
    "name": "<string>",
    "createdAt": "2023-11-07T05:31:56Z",
    "ownerId": "3c90c3cc-0d44-4b50-8888-8dd25736052a",
    "updatedAt": "2023-11-07T05:31:56Z"
  }
]
```

### cURL Example

```bash
curl --request GET \
  --url https://api.cognee.ai/api/v1/datasets
```

### Error Codes

| Code | Description |
|------|-------------|
| 418 I'm a teapot | Error retrieving datasets |

### Response Schema

```json
{
  "type": "array",
  "items": {
    "type": "object",
    "properties": {
      "id": {
        "type": "string",
        "format": "uuid",
        "required": true
      },
      "name": {
        "type": "string",
        "required": true
      },
      "createdAt": {
        "type": "string",
        "format": "date-time",
        "required": true
      },
      "ownerId": {
        "type": "string",
        "format": "uuid",
        "required": true
      },
      "updatedAt": {
        "type": "string",
        "format": "date-time",
        "nullable": true
      }
    }
  }
}
```

---

## Related Dataset Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/datasets` | Create New Dataset |
| DEL | `/api/v1/datasets/{id}` | Delete Dataset |
| DEL | `/api/v1/datasets/{id}/data` | Delete Data |
| GET | `/api/v1/datasets/{id}/graph` | Get Dataset Graph |
| GET | `/api/v1/datasets/{id}/data` | Get Dataset Data |
| GET | `/api/v1/datasets/{id}/status` | Get Dataset Status |
| GET | `/api/v1/datasets/{id}/raw` | Get Raw Data |

---

## Create New Dataset (POST)

Create a new dataset or return existing dataset with the same name.

### Description

This endpoint creates a new dataset with the specified name. If a dataset with the same name already exists for the user, it returns the existing dataset instead of creating a duplicate. The user is automatically granted all permissions (read, write, share, delete) on the created dataset.

### Request Parameters

| Parameter | Type | Description |
|------------|------|-------------|
| `dataset_data` | DatasetCreationPayload | Dataset creation parameters |
| `name` | string | The name for the new dataset |

### Response

Returns the created or existing dataset object containing:

| Field | Type | Description |
|-------|------|-------------|
| `id` | string (uuid) | Unique dataset identifier |
| `name` | string | Dataset name |
| `created_at` | string (date-time) | When the dataset was created |
| `updated_at` | string (date-time) | When the dataset was last updated |
| `owner_id` | string (uuid) | ID of the dataset owner |

### Error Codes

| Code | Description |
|------|-------------|
| 418 I'm a teapot | Error creating dataset |

---

*Documentation powered by Cognee*

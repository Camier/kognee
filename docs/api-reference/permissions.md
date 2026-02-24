<!-- Source: https://docs.cognee.ai/api-reference/permissions -->

# Cognee API Reference - Permissions

## Overview

The Permissions API provides endpoints for managing access control, including granting dataset permissions, creating roles, and managing user-role and user-tenant assignments.

## Endpoints

---

### Give Datasets Permission To Principal

Grant permission on datasets to a principal (user or role).

This endpoint allows granting specific permissions on one or more datasets to a principal (which can be a user or role). The authenticated user must have appropriate permissions to grant access to the specified datasets.

**HTTP Method:** `POST`

**URL:** `https://api.cognee.ai/api/v1/permissions/datasets/{principal_id}`

**Try it:** Click to test the endpoint

#### Path Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `principal_id` | UUID | Yes | The UUID of the principal (user or role) to grant permission to |

#### Request Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `permission_name` | string | Yes | The name of the permission to grant (e.g., "read", "write", "delete") |
| `dataset_ids` | List[UUID] | Yes | List of dataset UUIDs to grant permission on |

#### Response

Returns a success message indicating permission was assigned.

#### Error Codes

| Code | Description |
|------|-------------|
| `400 Bad Request` | Invalid request parameters |
| `403 Forbidden` | User doesn't have permission to grant access |
| `500 Internal Server Error` | Error granting permission |

#### Example Request

```bash
curl --request POST \
  --url https://api.cognee.ai/api/v1/permissions/datasets/{principal_id} \
  --header 'Content-Type: application/json' \
  --data '
[
  "3c90c3cc-0d44-4b50-8888-8dd25736052a"
]
'
```

#### Example Error Response (422)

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

### Create Role

Create a new role. This endpoint creates a new role with the specified name. Roles are used to group permissions and can be assigned to users to manage access control more efficiently. The authenticated user becomes the owner of the created role.

**HTTP Method:** `POST`

#### Request Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `role_name` | string | Yes | The name of the role to create |

#### Response

Returns a success message indicating the role was created.

#### Error Codes

| Code | Description |
|------|-------------|
| `400 Bad Request` | Invalid role name or role already exists |
| `500 Internal Server Error` | Error creating the role |

---

### Add User To Role

Add a user to a role.

**HTTP Method:** `POST`

---

### Add User To Tenant

Add a user to a tenant.

**HTTP Method:** `POST`

---

### Create Tenant

Create a new tenant.

**HTTP Method:** `POST`

---

## Related Endpoints

### Authentication

- `POST /api/v1/auth/cookie/login` - Auth:Cookie.Login
- `POST /api/v1/auth/cookie/logout` - Auth:Cookie.Logout
- `POST /api/v1/register` - Register:Register
- `POST /api/v1/reset/forgot-password` - Reset:Forgot Password
- `POST /api/v1/reset/reset-password` - Reset:Reset Password
- `POST /api/v1/verify/request-token` - Verify:Request-Token
- `POST /api/v1/verify/verify` - Verify:Verify

### Datasets

- `GET /api/v1/datasets` - Get Datasets
- `POST /api/v1/datasets` - Create New Dataset
- `DELETE /api/v1/datasets/{dataset_id}` - Delete Dataset
- `DELETE /api/v1/datasets/{dataset_id}/data` - Delete Data
- `GET /api/v1/datasets/{dataset_id}/graph` - Get Dataset Graph
- `GET /api/v1/datasets/{dataset_id}/data` - Get Dataset Data
- `GET /api/v1/datasets/{dataset_id}/status` - Get Dataset Status
- `GET /api/v1/datasets/{dataset_id}/raw` - Get Raw Data

---

**Base URL:** `https://api.cognee.ai` (also available at `http://localhost:8000` for local development)

**Documentation:** [Cognee Documentation](https://docs.cognee.ai)

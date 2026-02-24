<!-- Source: https://docs.cognee.ai/api-reference/users -->

# Users:Current User

## Endpoint

| Method | Path |
|--------|------|
| GET | `/api/v1/users/me` |

## Base URL

```
https://api.cognee.ai
```
or
```
http://localhost:8000
```

## Try It

```bash
curl --request GET \
  --url https://api.cognee.ai/api/v1/users/me
```

## Response

### 200 - Successful Response

```json
{
  "id": "3c90c3cc-0d44-4b50-8888-8dd25736052a",
  "email": "jsmith@example.com",
  "is_active": true,
  "is_superuser": false,
  "is_verified": false,
  "tenant_id": "3c90c3cc-0d44-4b50-8888-8dd25736052a"
}
```

## Response Schema

| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| `id` | string (uuid) | Yes | - | Unique user identifier |
| `email` | string (email) | Yes | - | User's email address |
| `is_active` | boolean | No | true | Whether the user account is active |
| `is_superuser` | boolean | No | false | Whether the user has superuser privileges |
| `is_verified` | boolean | No | false | Whether the user's email is verified |
| `tenant_id` | string (uuid) \| null | No | - | Associated tenant identifier |

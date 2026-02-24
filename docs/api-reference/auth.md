<!-- Source: https://docs.cognee.ai/api-reference/auth -->

# Cognee API Reference - Auth

## Auth:Cookie.Login

**Endpoint:** `POST /api/v1/auth/login`

**Base URL:** `https://api.cognee.ai` or `http://localhost:8000`

### Try It

Make a request to test this endpoint.

### cURL Example

```bash
curl --request POST \
  --url https://api.cognee.ai/api/v1/auth/login \
  --header 'Authorization: Bearer <token>' \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data 'username=<string>' \
  --data 'password=<string>'
```

### Authorization

| Type | Name | In | Required |
|------|------|----|----------|
| BearerAuth | Authorization | header | Yes |
| CookieAuth | | cookie | Yes |

**Authorization (header):** Bearer authentication header of the form `Bearer <token>`, where `<token>` is your auth token.

### Request Body

`Content-Type: application/x-www-form-urlencoded`

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| username | string | Yes | - |
| password | string | Yes | - |
| grant_type | string \| null | No | - |
| scope | string | No | Default: `""` |
| client_id | string \| null | No | - |
| client_secret | string | No | - |

### Response

**Status:** `200 OK`

**Content-Type:** `application/json`

```json
Successful Response
```

---

## Related Endpoints

### Auth:Cookie.Logout
- **Method:** POST
- **Endpoint:** `/api/v1/auth/logout`

### Register:Register
- **Method:** POST
- **Endpoint:** `/api/v1/auth/register`

### Reset:Forgot Password
- **Method:** POST
- **Endpoint:** `/api/v1/auth/reset/forgot-password`

### Reset:Reset Password
- **Method:** POST
- **Endpoint:** `/api/v1/auth/reset/reset-password`

### Verify:Request-Token
- **Method:** POST
- **Endpoint:** `/api/v1/auth/verify/request-token`

### Verify:Verify
- **Method:** POST
- **Endpoint:** `/api/v1/auth/verify/verify`

---

## Other API Sections

- **GET** - Root, Health Check, Detailed Health Check
- **ADD** - POST Add
- **COGNIFY** - POST Cognify
- **SEARCH** - GET Search History, POST Search
- **PERMISSIONS** - Give Datasets Permission, Create Role, Add User To Role, Add User To Tenant, Create Tenant
- **DATASETS** - Get Datasets, Create New Dataset, Delete Dataset, Delete Data, Get Dataset Graph, Get Dataset Data, Get Dataset Status, Get Raw Data
- **SETTINGS** - Get Settings, Save Settings
- **VISUALIZE** - GET Visualize
- **DELETE** - DEL Delete
- **RESPONSES** - Create Response
- **CODE-PIPELINE** - Code Pipeline Index, Code Pipeline Retrieve
- **USERS** - Current User, Patch Current User, User, Delete User, Patch User

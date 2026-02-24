<!-- Source: https://docs.cognee.ai/api-reference/root -->

# Cognee API Reference

## Base URL

```
https://api.cognee.ai
http://localhost:8000
```

---

## Root

### GET /

Root endpoint that returns a welcome message.

**cURL**

```bash
curl --request GET \
  --url https://api.cognee.ai/ \
  --header 'Authorization: Bearer <token>'
```

#### Authorizations

| Type | Name | Location | Type |
|------|------|----------|------|
| BearerAuth | Bearer Auth | header | Bearer authentication header of the form `Bearer <token>`, where `<token>` is your auth token. |
| CookieAuth | Cookie Auth | header | (described in documentation) |

#### Parameters

| Name | Location | Type | Required | Description |
|------|----------|------|----------|-------------|
| Authorization | header | string | Yes | Bearer authentication header of the form `Bearer <token>`, where `<token>` is your auth token. |

#### Response

**200 - application/json**

Successful Response

```json
{
  // Welcome message content
}
```

---

## Other Endpoints (Reference)

Based on the navigation, the following API endpoints are available:

### Health Check

- **GET** - Health check endpoint for liveness/readiness probes.

### Auth

- **POST** /auth/cookie/login - Auth:Cookie.Login
- **POST** /auth/cookie/logout - Auth:Cookie.Logout
- **POST** /register - Register:Register
- **POST** /reset/forgot - Reset:Forgot Password
- **POST** /reset/reset - Reset:Reset Password
- **POST** /verify/request-token - Verify:Request-Token
- **POST** /verify/verify - Verify:Verify

### Data Operations

- **POST** /add - Add
- **POST** /cognify - Cognify

### Search

- **GET** /search/history - Get Search History
- **POST** /search - Search

### Permissions

- **POST** /permissions/give-dataset - Give Datasets Permission To Principal
- **POST** /permissions/role - Create Role
- **POST** /permissions/add-user-role - Add User To Role
- **POST** /permissions/add-user-tenant - Add User To Tenant
- **POST** /permissions/tenant - Create Tenant

### Datasets

- **GET** /datasets - Get Datasets
- **POST** /datasets - Create New Dataset
- **DELETE** /datasets/{id} - Delete Dataset
- **DELETE** /datasets/{id}/data - Delete Data
- **GET** /datasets/{id}/graph - Get Dataset Graph
- **GET** /datasets/{id}/data - Get Dataset Data
- **GET** /datasets/{id}/status - Get Dataset Status
- **GET** /datasets/{id}/raw - Get Raw Data

### Settings

- **GET** /settings - Get Settings
- **POST** /settings - Save Settings

### Visualize

- **GET** /visualize - Visualize

### Delete

- **DELETE** /delete - Delete

### Responses

- **POST** /responses - Create Response

### Code Pipeline

- **POST** /code-pipeline/index - Code Pipeline Index
- **POST** /code-pipeline/retrieve - Code Pipeline Retrieve

### Users

- **GET** /users/me - Users:Current User
- **PATCH** /users/me - Users:Patch Current User
- **GET** /users/{id} - Users:User
- **DELETE** /users/{id} - Users:Delete User
- **PATCH** /users/{id} - Users:Patch User

---

*Note: This documentation was extracted from the Cognee API Reference. For complete documentation on each endpoint including parameters, request bodies, and detailed responses, please visit https://docs.cognee.ai/api-reference.*

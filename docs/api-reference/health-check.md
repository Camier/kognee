<!-- Source: https://docs.cognee.ai/api-reference/health-check -->

# Health Check API Endpoint

## Overview

Health check endpoint for liveness/readiness probes.

## Endpoint

| Method | URL |
|--------|-----|
| **GET** | `https://api.cognee.ai/health` |
| **GET** | `http://localhost:8000/health` |

## Try It

**Health Check**

## cURL Request

```bash
curl --request GET \
  --url https://api.cognee.ai/health \
  --header 'Authorization: Bearer <token>'
```

## Authorization

| Type | Location | Required |
|------|----------|----------|
| BearerAuth | Header | Yes |
| CookieAuth | Header/Cookie | Yes |

### Bearer Authentication

- **Type:** `string`
- **Location:** Header
- **Required:** Yes
- **Description:** Bearer authentication header of the form `Bearer <token>`, where `<token>` is your auth token.

## Response

### Success Response

- **Status Code:** `200`
- **Content-Type:** `application/json`

#### Successful Response

```json
{
  // Response content not specified in documentation
}
```

---

**Related Documentation:**
- Previous: [Detailed Health Check](/api-reference/detailed-health-check) - Comprehensive health status with component details.

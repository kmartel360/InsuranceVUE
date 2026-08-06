# Auth API

Base path: `/auth`

## POST /auth/login

- Request body: `{ "email": string, "password": string }`
- Response: `{ "access_token": string, "user": {...}, "message": string }`

Example request:

```json
{
  "email": "user@example.com",
  "password": "TestPassword123!"
}
```

Example response (200):

```json
{
  "access_token": "<JWT>",
  "message": "Login successful",
  "user": {
    "active": true,
    "email": "user@example.com",
    "id": 5,
    "is_admin": false,
    "roles": [],
    "username": "user"
  }
}
```

## POST /auth/register

- Request body: `{ "email": string, "username"?: string, "password": string }`
- Response: `{ "access_token": string, "user": {...}, "message": string }`

Example response (201):

```json
{
  "access_token": "<JWT>",
  "message": "Registration successful",
  "user": {
    "active": true,
    "email": "user@example.com",
    "id": 5,
    "is_admin": false,
    "roles": [],
    "username": "user"
  }
}
```

## GET /auth/verify

- Requires `Authorization: Bearer <token>`
- Returns user data if token valid

Example response (200):

```json
{
  "user": {
    "active": true,
    "email": "user@example.com",
    "id": 5,
    "is_admin": false,
    "roles": [],
    "username": "user"
  }
}
```

Example error (401, invalid/expired token):

```json
{
  "error": "Invalid or expired token"
}
```

Notes: Exact user payload shape is defined in [app/auth.py](../../app/auth.py).

## Common failure modes

- Missing `Authorization` header for `/auth/verify` → **401**.
- Treating `access_token` as a nested field (it is top-level).

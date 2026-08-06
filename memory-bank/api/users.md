# Users API

Base path: `/api/users`

## Auth

All routes in this module require JWT-loaded user.

Required headers:

- `Authorization: Bearer <token>`
- `X-Operator: <string>`

Example error (401):

```json
{ "error": "Authentication required", "message": "Please provide a valid authentication token" }
```

## GET /api/users/me

Returns the current logged-in user plus PersonalInfo fields (flattened into the response).

Example response (200):

```json
{
  "active": true,
  "address": null,
  "business_name": null,
  "city": "Toronto",
  "confirmed_at": null,
  "country": "Canada",
  "created_at": "2026-01-06",
  "email": "kmartel@gmail.com",
  "full_name": "Docs User",
  "has_spouse": false,
  "id": 1,
  "is_admin": false,
  "num_dependent_children": 0,
  "personal_info_id": 2,
  "phone": "416-555-0100",
  "postal_code": null,
  "province": "ON",
  "roles": ["admin"],
  "timezone": null,
  "username": null
}
```

## PUT /api/users/me

Updates the current user and creates/updates PersonalInfo.

Example error (400):

```json
{
  "error": "No data provided"
}
```

Example request:

```json
{
  "full_name": "Docs User",
  "phone": "416-555-0100",
  "city": "Toronto",
  "province": "ON",
  "country": "Canada"
}
```

Example response (200): same shape as `GET /api/users/me`.

## POST /api/users/me/change-password

Request body:

- `current_password`
- `new_password`
- `confirm_password`

Example error (400, incorrect current password):

```json
{
  "error": "Current password is incorrect"
}
```

## GET /api/users

Returns an array of users serialized via `UserSchema` (note this is a different shape than `/api/users/me`).

Example response (200):

```json
[
  {
    "active": true,
    "confirmed_at": null,
    "created_at": "2026-01-06",
    "email": "kmartel@gmail.com",
    "id": 1,
    "is_admin": false,
    "username": null
  }
]
```

## Admin-ish routes

- GET `/api/users/{id}`
- POST `/api/users`
- PUT `/api/users/{id}`
- DELETE `/api/users/{id}`

Note: These are not currently guarded by role checks in [app/api/user.py](../../app/api/user.py).

Source: [app/api/user.py](../../app/api/user.py).

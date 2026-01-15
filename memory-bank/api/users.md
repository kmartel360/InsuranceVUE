# Users API

Base paths:
- `/api/users/*`
- `/api/users/me`

## Auth
Some routes require `g.current_user_id` (JWT).

## GET /api/users/me
Returns the current logged-in user plus personal-info fields (flattened into the response).

## PUT /api/users/me
Updates the current user and creates/updates `PersonalInfo`.

## POST /api/users/me/change-password
Request body:
- `current_password`
- `new_password`
- `confirm_password`

## Admin-ish routes
- GET `/api/users` (list)
- GET `/api/users/{id}`
- POST `/api/users`
- PUT `/api/users/{id}`
- DELETE `/api/users/{id}`

Note: These are not currently guarded by role checks in [app/api/user.py](../../app/api/user.py).

Source: [app/api/user.py](../../app/api/user.py).

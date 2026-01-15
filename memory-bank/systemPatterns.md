# System Patterns

## API base paths
- REST API: `/api/*`
- Auth: `/auth/*`

## Authentication (frontend expectation)
- Frontend sends `Authorization: Bearer <token>` if `auth_token` exists in localStorage.
- Backend auth middleware loads user from JWT on each request (see `app/__init__.py` and `app/auth.py`).

## Audit operator header
- Frontend sends `X-Operator: <string>` (see `frontend-new/src/services/api.js`).
- Backend uses `app/utils/audit.py:get_operator()` to resolve operator from `X-Operator`, `X-User`, or `g.current_user.email`.

## Optimistic locking
- Backend provides helpers in `app/utils/optimistic_locking.py`.
- On version mismatch, backend should return **409** with payload:
  - `error: 'Version conflict'`
  - `message`
  - `current_version`
  - `provided_version`
- Frontend maps 409 into a `VERSION_CONFLICT` error in Axios interceptor.

## API docs (APIFairy)
- Swagger UI path: `/apidocs`
- OpenAPI JSON: `/apispec.json`

## Error shape conventions
Not fully standardized yet. Prefer:
- `{'error': '<human label>', 'message': '<details>'}` for client-facing errors.
- Include structured fields for conflict/validation when relevant.

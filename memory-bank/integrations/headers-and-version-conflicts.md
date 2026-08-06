# Gotcha: Headers & Version Conflicts (409)

## Symptom

- Requests intermittently fail with **401** (unauthorized) or backend audit logs show operator as `web`.
- Updates fail with **409** “Version conflict”.

## Root cause

- Some endpoints require authentication (JWT) and use middleware-populated `g.current_user_id`.
- Audit logging expects an operator identity; if the frontend doesn’t send it, the backend falls back to other sources.
- Optimistic locking rejects updates when the client submits an outdated `version`.

## Fix

### Required/expected headers

- `Authorization: Bearer <token>`
  - Used by the frontend Axios interceptor when `auth_token` exists.
  - Required by endpoints that call `require_auth()` (common pattern in `app/api/*`).

- `X-Operator: <string>`
  - Sent by the frontend (`frontend-new/src/services/api.js`).
  - Used by backend audit logger (`app/utils/audit.py:get_operator`).

### Version conflicts

Backend helper returns **409** with:

```json
{
  "error": "Version conflict",
  "message": "Version mismatch: current=<n>, provided=<n>",
  "current_version": 3,
  "provided_version": 2
}
```

Frontend maps this to a `VERSION_CONFLICT` error in Axios.

## Prevention

- Document per-endpoint auth requirements (this Memory Bank).
- Ensure all write operations send `X-Operator` consistently.
- When updating versioned entities, always include the latest `version` from a fresh fetch.

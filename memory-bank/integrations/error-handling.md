# Integration Spec: Error Handling

This describes how errors cross the backend → frontend boundary.

Sources of truth:

- Frontend Axios interceptors: `frontend-new/src/services/api.js`
- Backend utilities: `app/utils/optimistic_locking.py`, `app/utils/filters.py`, route handlers in `app/api/*`

## Baseline behavior

- Most endpoints return JSON errors with some variation, commonly:
  - `{ "error": "..." }`
  - `{ "error": "...", "message": "..." }`

Guidance:

- Client code should not assume a single canonical error shape.
- Prefer extracting:
  - `error.response?.status`
  - `error.response?.data?.error`
  - `error.response?.data?.message`

## Optimistic locking (409)

- Some update endpoints support optimistic locking by accepting a `version` in request JSON.
- On mismatch, backend returns HTTP **409** with payload:

```json
{
  "error": "Version conflict",
  "message": "...",
  "current_version": 3,
  "provided_version": 2
}
```

Frontend behavior:

- Axios maps HTTP 409 to a rejected object:
  - `type: 'VERSION_CONFLICT'`
  - merges backend payload fields into the error object

See also: `memory-bank/integrations/headers-and-version-conflicts.md`

## Auth failures

- Many routes return `401` with `{ "error": "Authentication required" }` when JWT is missing/invalid.

## Pagination variability

Some endpoints change top-level shape when `page`/`limit` are present.

See: `memory-bank/integrations/response-shape-pagination-vs-list.md`

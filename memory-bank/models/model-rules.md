# Model Rules (Serialization & Contracts)

This page captures **cross-cutting rules** for payload shapes and serialization.

Sources of truth:

- Backend schemas: `app/api/schemas.py`
- Backend model serializers: `models.py` (`to_dict()` helpers)
- Frontend API client: `frontend-new/src/services/api.js`

## Naming & casing

- JSON field names are **snake_case** (e.g. `customer_code`, `created_at`).
- IDs are typically numeric integers (except `client.customer_code`, which is a **6-digit string**).

## Dates & datetimes

- Dates are serialized as ISO-8601 strings, typically `YYYY-MM-DD`.
  - Examples in code: `created_at.isoformat()` and `updated_at.isoformat()`.
- Some resources may include timestamps (date-times). Treat them as ISO-8601 (e.g. `YYYY-MM-DDTHH:MM:SS...`).

## Money / numeric precision

- Database money values are stored as `Numeric(12, 2)` in several models.
- In many endpoints, the API deliberately converts these to JSON numbers (floats) before returning (e.g. `BudgetMonth.to_dict()` uses `float(self.amount)`).
- Client-side guidance:
  - Treat money as **decimal with cents**.
  - If you must do arithmetic, prefer decimal libraries over float.

## Optional vs required

- Backend schema fields marked `required=True` must be present in create requests (examples: `Budget.category`, `Budget.year`).
- Many fields are optional and may be either:
  - missing in requests (partial updates)
  - `null` in responses if not set in DB

## Envelopes vs arrays (response shape variability)

Some endpoints return different _top-level_ JSON shapes depending on pagination parameters.

See: `memory-bank/integrations/response-shape-pagination-vs-list.md`

Guidance:

- Prefer consistent client behavior: either always paginate (`page`/`limit`) or never paginate.
- If supporting both, implement a tolerant decoder:
  - array → use as list
  - object → prefer `data` if present (and fall back to endpoint-specific keys)

## Versioning / optimistic locking

- The backend has optimistic locking helpers in `app/utils/optimistic_locking.py`.
- `Client` and `Policy` store `_version` in DB and now expose it as `version`.
- Conventions:
  - Read `version` from GET/list responses.
  - On update, include `version` in the request JSON body (where supported).
  - On mismatch, backend returns HTTP **409** with:

```json
{
  "error": "Version conflict",
  "message": "…",
  "current_version": 3,
  "provided_version": 2
}
```

Frontend behavior:

- Axios maps HTTP 409 into a rejected error with `type: 'VERSION_CONFLICT'` (see `frontend-new/src/services/api.js`).

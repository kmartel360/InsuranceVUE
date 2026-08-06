# Policies API

Base path: `/api/policies`

Frontend usage is defined in [frontend-new/src/services/api.js](../../frontend-new/src/services/api.js) (`policyApi`).

Implementation notes: [app/api/policy.py](../../app/api/policy.py)

## Auth

- Requires JWT-loaded user.
- Required request headers (frontend always sends these): see [memory-bank/integrations/headers-and-version-conflicts.md](../integrations/headers-and-version-conflicts.md)

Example error (401):

```json
{
  "error": "Authentication required",
  "message": "Please provide a valid authentication token"
}
```

## GET /api/policies

Supports query params:

- Pagination (optional): `page`, `limit`
- Filtering: `filter[...]` style (for example `filter[client_customer_code_eq]=923308`)

Response shape gotcha:

- **Without** `page`/`limit`: returns a **raw array** of policies.
- **With** `page`/`limit`: returns an **object** wrapper `{ pagination, data }`.

See [memory-bank/integrations/response-shape-pagination-vs-list.md](../integrations/response-shape-pagination-vs-list.md).

Example response (200, no pagination; raw array):

```json
[
  {
    "actual_commission": null,
    "client_customer_code": "923308",
    "commission_rate": null,
    "created_at": "2026-01-14",
    "expiry_date": "2027-01-01",
    "id": 391,
    "insurance_company_id": null,
    "is_active": true,
    "is_renewal": false,
    "latest_premium": null,
    "line_of_business_id": null,
    "policy_number": "DOCS-1768422153",
    "premium": "1000.00",
    "start_date": "2026-01-01",
    "statement_month": null,
    "updated_at": "2026-01-14",
    "version": 1
  }
]
```

Example response (200, paginated wrapper):

```json
{
  "data": [
    {
      "actual_commission": "1403.61",
      "client_customer_code": "547678",
      "commission_rate": null,
      "created_at": "2025-12-21",
      "expiry_date": "2026-08-01",
      "id": 281,
      "insurance_company_id": 17,
      "is_active": true,
      "is_renewal": false,
      "latest_premium": "10797.00",
      "line_of_business_id": null,
      "policy_number": "00409789CL01",
      "premium": null,
      "start_date": "2025-08-01",
      "statement_month": null,
      "updated_at": "2026-01-08",
      "version": 0
    }
  ],
  "pagination": {
    "limit": 1,
    "page": 1,
    "pages": 390,
    "total": 390
  }
}
```

## GET /api/policies/{id}

Example response (200):

```json
{
  "actual_commission": null,
  "client_customer_code": "923308",
  "commission_rate": null,
  "created_at": "2026-01-14",
  "expiry_date": "2027-01-01",
  "id": 391,
  "insurance_company_id": null,
  "is_active": true,
  "is_renewal": false,
  "latest_premium": null,
  "line_of_business_id": null,
  "policy_number": "DOCS-1768422153",
  "premium": "1000.00",
  "start_date": "2026-01-01",
  "statement_month": null,
  "updated_at": "2026-01-14",
  "version": 1
}
```

## POST /api/policies

Creates a policy.

Note on numeric fields:

- Some money fields (e.g. `premium`, `latest_premium`, `actual_commission`) may serialize as **strings** (example: `"1000.00"`).

Example request:

```json
{
  "client_customer_code": "923308",
  "policy_number": "DOCS-1768422153",
  "start_date": "2026-01-01",
  "expiry_date": "2027-01-01",
  "is_active": true,
  "premium": 1000.0
}
```

Example response (201):

```json
{
  "actual_commission": null,
  "client_customer_code": "923308",
  "commission_rate": null,
  "created_at": "2026-01-14",
  "expiry_date": "2027-01-01",
  "id": 391,
  "insurance_company_id": null,
  "is_active": true,
  "is_renewal": false,
  "latest_premium": null,
  "line_of_business_id": null,
  "policy_number": "DOCS-1768422153",
  "premium": "1000.00",
  "start_date": "2026-01-01",
  "statement_month": null,
  "updated_at": "2026-01-14",
  "version": 1
}
```

## PUT /api/policies/{id}

Updates a policy.

Response shape gotcha:

- This endpoint returns a **reduced** response object (not the full policy schema).

Example request:

```json
{
  "latest_premium": 1100.0
}
```

Example response (200):

```json
{
  "id": 391,
  "is_active": true,
  "latest_premium": 1100.0,
  "message": "Policy updated successfully",
  "policy_number": "DOCS-1768422153"
}
```

## DELETE /api/policies/{id}

Returns `204 No Content` on success.

## POST /api/policies/{id}/actions

## Policy events

- DELETE `/api/policy-events/{eventId}`
- PUT `/api/policy-events/{eventId}`

Payload schemas are based on Marshmallow models in [app/api/schemas.py](../../app/api/schemas.py).

## Common failure modes

- Decoder expects an object but receives an array (or vice versa) depending on whether `page`/`limit` was sent.
- Assuming `PUT /api/policies/{id}` returns the full policy; it returns a reduced object with `message`.

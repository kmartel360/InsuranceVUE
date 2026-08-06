# Clients API

Base path: `/api/clients`

Frontend usage is defined in [frontend-new/src/services/api.js](../../frontend-new/src/services/api.js) (`clientApi`).

Implementation notes: [app/api/client.py](../../app/api/client.py)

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

## GET /api/clients

Supports query params:

- Pagination (optional): `page`, `limit`
- Filtering: `filter[...]` style (see [app/utils/filters.py](../../app/utils/filters.py))
- Sorting: `sort`, `order`
- Includes: `include=policies,todos,events`

Response shape gotcha:

- **Without** `page`/`limit`: returns an **object** wrapper `{ data: [...], total: number }`.
- **With** `page`/`limit`: returns an **object** wrapper with `pagination`, plus top-level `page`, `per_page`, `total`, and `data`.

This differs from some other endpoints that return a raw array when not paginated. See [memory-bank/integrations/response-shape-pagination-vs-list.md](../integrations/response-shape-pagination-vs-list.md).

Example response (200, no pagination):

```json
{
  "data": [
    {
      "active": true,
      "address": null,
      "address1": null,
      "address2": null,
      "city": null,
      "company_name": null,
      "contact": null,
      "created_at": "2026-01-14",
      "customer_code": "923308",
      "customer_type": "personal",
      "email": "docs-client-923308@example.com",
      "first_name": "Docs",
      "first_name_2": null,
      "last_name": "Example",
      "last_name_2": null,
      "name": "Docs Client",
      "phone": null,
      "postal_code": null,
      "province": null,
      "updated_at": "2026-01-14",
      "version": 1
    }
  ],
  "total": 231
}
```

Example response (200, paginated):

```json
{
  "data": [
    {
      "active": true,
      "address": null,
      "address1": null,
      "address2": null,
      "city": null,
      "company_name": "1000654571 Ontario Inc",
      "contact": null,
      "created_at": "2026-01-02",
      "customer_code": "368298",
      "customer_type": "commercial",
      "email": null,
      "first_name": null,
      "first_name_2": null,
      "last_name": null,
      "last_name_2": null,
      "name": "1000654571 Ontario Inc",
      "phone": null,
      "postal_code": null,
      "province": null,
      "updated_at": "2026-01-08",
      "version": 0
    }
  ],
  "page": 1,
  "pagination": {
    "limit": 1,
    "page": 1,
    "pages": 231,
    "total": 231
  },
  "per_page": 1,
  "total": 231
}
```

## GET /api/clients/{customerCode}

Example response (200):

```json
{
  "active": true,
  "address": null,
  "address1": null,
  "address2": null,
  "city": null,
  "company_name": null,
  "contact": null,
  "created_at": "2026-01-14",
  "customer_code": "923308",
  "customer_type": "personal",
  "email": "docs-client-923308@example.com",
  "first_name": "Docs",
  "first_name_2": null,
  "last_name": "Example",
  "last_name_2": null,
  "name": "Docs Client",
  "phone": "555-0100",
  "postal_code": null,
  "province": null,
  "updated_at": "2026-01-14",
  "version": 2
}
```

## POST /api/clients

Creates a client.

Example request:

```json
{
  "customer_code": "923308",
  "name": "Docs Client",
  "first_name": "Docs",
  "last_name": "Example",
  "customer_type": "personal",
  "active": true,
  "email": "docs-client-923308@example.com"
}
```

Example response (201):

```json
{
  "active": true,
  "address": null,
  "address1": null,
  "address2": null,
  "city": null,
  "company_name": null,
  "contact": null,
  "created_at": "2026-01-14",
  "customer_code": "923308",
  "customer_type": "personal",
  "email": "docs-client-923308@example.com",
  "first_name": "Docs",
  "first_name_2": null,
  "last_name": "Example",
  "last_name_2": null,
  "name": "Docs Client",
  "phone": null,
  "postal_code": null,
  "province": null,
  "updated_at": "2026-01-14",
  "version": 1
}
```

## PUT /api/clients/{customerCode}

Supports optimistic locking using `version` in the request body.

Example request (success):

```json
{
  "version": 1,
  "phone": "555-0100"
}
```

Example response (200):

```json
{
  "active": true,
  "address": null,
  "address1": null,
  "address2": null,
  "city": null,
  "company_name": null,
  "contact": null,
  "created_at": "2026-01-14",
  "customer_code": "923308",
  "customer_type": "personal",
  "email": "docs-client-923308@example.com",
  "first_name": "Docs",
  "first_name_2": null,
  "last_name": "Example",
  "last_name_2": null,
  "name": "Docs Client",
  "phone": "555-0100",
  "postal_code": null,
  "province": null,
  "updated_at": "2026-01-14",
  "version": 2
}
```

Example error (409, stale version):

```json
{
  "current_version": 3,
  "error": "Version conflict",
  "message": "Client was modified by another user",
  "provided_version": 2
}
```

## DELETE /api/clients/{customerCode}

Returns `204 No Content` on success.

## GET /api/clients/{customerCode}/todos

Convenience endpoint to fetch all todos for a client.

## POST /api/clients/{targetCode}/merge/{sourceCode}

Merges `{sourceCode}` into `{targetCode}`.

Supports `dry_run=true` as query param or request body field.

## POST /api/clients/{customerCode}/policies

Convenience endpoint that delegates to policy-event creation (NBS).

Payload schemas are based on Marshmallow models in [app/api/schemas.py](../../app/api/schemas.py).

## Common failure modes

- Assuming `/api/clients` returns a raw array; it returns `{ "data": [...], "total": n }` when not paginated.
- Sending updates without `version` can silently lose concurrent edits; send `version` and handle 409 conflicts.

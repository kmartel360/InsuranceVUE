# Budgets API

Base path: `/api/budgets`

## Auth

- Requires JWT-loaded user (`g.current_user_id`) via backend middleware.
- If unauthenticated: returns **401** `{ "error": "Authentication required" }`

Example error (401):

```json
{
  "error": "Authentication required",
  "message": "Please provide a valid authentication token"
}
```

## GET /api/budgets

Query params:

- `include_monthly=true|false` (default `false`)
- `year` or advanced filters: `filter[year_eq]=2024`, etc.
- Pagination is **optional**.
  - If `page` or `limit` is present: response is an **object** with pagination fields and `data`.
  - Otherwise: response is a **raw array** of budgets.

This dual shape is a common integration pitfall.

Example response (200, raw array; no pagination):

```json
[
  {
    "category": "Docs Example",
    "created_at": "2026-01-14",
    "description": "Created for Memory Bank examples",
    "id": 9,
    "is_deductible": true,
    "tax_category_id": null,
    "tax_category_label": null,
    "tax_category_value": null,
    "updated_at": "2026-01-14",
    "user_id": 5,
    "year": 2027
  }
]
```

Example response (200, paginated wrapper):

```json
{
  "data": [],
  "pagination": {
    "limit": 2,
    "page": 1,
    "pages": 0,
    "total": 0
  }
}
```

## GET /api/budgets/{id}

- Query param: `include_monthly=true|false` (default `true`)

## POST /api/budgets

Creates a budget and 12 monthly rows.
Request body fields:

- `category` (required)
- `year` (required)
- `tax_category_id` (optional)
- `is_deductible` (optional)
- `description` (optional)
- `initial_amount` (optional) applied to all 12 months

Example request:

```json
{
  "category": "Docs Example",
  "year": 2027,
  "description": "Created for Memory Bank examples",
  "is_deductible": true,
  "initial_amount": 123.45
}
```

Example response (201):

```json
{
  "category": "Docs Example",
  "created_at": "2026-01-14",
  "description": "Created for Memory Bank examples",
  "id": 9,
  "is_deductible": true,
  "monthly": [
    {
      "amount": 123.45,
      "budget_id": 9,
      "created_at": "2026-01-14",
      "id": 97,
      "month": 1,
      "notes": "",
      "updated_at": "2026-01-14"
    },
    {
      "amount": 123.45,
      "budget_id": 9,
      "created_at": "2026-01-14",
      "id": 98,
      "month": 2,
      "notes": "",
      "updated_at": "2026-01-14"
    },
    {
      "amount": 123.45,
      "budget_id": 9,
      "created_at": "2026-01-14",
      "id": 99,
      "month": 3,
      "notes": "",
      "updated_at": "2026-01-14"
    },
    {
      "amount": 123.45,
      "budget_id": 9,
      "created_at": "2026-01-14",
      "id": 100,
      "month": 4,
      "notes": "",
      "updated_at": "2026-01-14"
    },
    {
      "amount": 123.45,
      "budget_id": 9,
      "created_at": "2026-01-14",
      "id": 101,
      "month": 5,
      "notes": "",
      "updated_at": "2026-01-14"
    },
    {
      "amount": 123.45,
      "budget_id": 9,
      "created_at": "2026-01-14",
      "id": 102,
      "month": 6,
      "notes": "",
      "updated_at": "2026-01-14"
    },
    {
      "amount": 123.45,
      "budget_id": 9,
      "created_at": "2026-01-14",
      "id": 103,
      "month": 7,
      "notes": "",
      "updated_at": "2026-01-14"
    },
    {
      "amount": 123.45,
      "budget_id": 9,
      "created_at": "2026-01-14",
      "id": 104,
      "month": 8,
      "notes": "",
      "updated_at": "2026-01-14"
    },
    {
      "amount": 123.45,
      "budget_id": 9,
      "created_at": "2026-01-14",
      "id": 105,
      "month": 9,
      "notes": "",
      "updated_at": "2026-01-14"
    },
    {
      "amount": 123.45,
      "budget_id": 9,
      "created_at": "2026-01-14",
      "id": 106,
      "month": 10,
      "notes": "",
      "updated_at": "2026-01-14"
    },
    {
      "amount": 123.45,
      "budget_id": 9,
      "created_at": "2026-01-14",
      "id": 107,
      "month": 11,
      "notes": "",
      "updated_at": "2026-01-14"
    },
    {
      "amount": 123.45,
      "budget_id": 9,
      "created_at": "2026-01-14",
      "id": 108,
      "month": 12,
      "notes": "",
      "updated_at": "2026-01-14"
    }
  ],
  "tax_category_id": null,
  "tax_category_label": null,
  "tax_category_value": null,
  "updated_at": "2026-01-14",
  "user_id": 5,
  "year": 2027
}
```

## PUT /api/budgets/{id}

Updates budget metadata only (not monthly amounts).

## PUT /api/budgets/{id}/monthly/{month}

- `month` must be 1..12
- Query param: `rollover=true|false` (default `false`)
- Request body: `{ "amount": number, "notes"?: string }`

## DELETE /api/budgets/{id}

Deletes budget and monthly records.

Returns `204 No Content` on success.

## POST /api/budgets/copy-year

Request body: `{ "from_year": 2024, "to_year": 2025 }`

- Returns **409** if `to_year` already has budgets.

Example error (409):

```json
{
  "error": "Budget items already exist for year 2028",
  "existing_count": 1
}
```

## GET /api/budgets/projection/{year}

Returns a wrapper object:

- `is_projection: boolean`
- `budgets: []`
  If budgets exist for that year, returns actual budgets. Otherwise, projects from `year-1`.

Notes: Implementation is in [app/api/budget.py](../../app/api/budget.py).

## Common failure modes

- Decoder expects an object but receives an array (or vice versa) depending on whether `page`/`limit` was sent.
- Assuming `POST /api/budgets` returns only the budget row; it includes a `monthly` array by default.

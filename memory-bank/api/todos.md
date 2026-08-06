# Todos API

Base path: `/api/todos`

Frontend usage is defined in [frontend-new/src/services/api.js](../../frontend-new/src/services/api.js) (`todoApi`).

Implementation notes: [app/api/todo.py](../../app/api/todo.py)

## Auth

- Requires JWT-loaded user.

Example error (401):

```json
{
  "error": "Authentication required",
  "message": "Please provide a valid authentication token"
}
```

## GET /api/todos

Supports query params:

- Pagination (optional): `page`, `limit`
- Filtering: `filter[...]`
- Sorting: `sort`, `order`
- Includes: `include=client`

Response shape gotcha:

- **Without** `page`/`limit`: returns a **raw array** of todos.
- **With** `page`/`limit`: returns an **object** wrapper `{ pagination, data }`.

Example response (200, no pagination; raw array):

```json
[
  {
    "category": "follow_up",
    "client_customer_code": "500364",
    "completed": false,
    "completed_at": null,
    "completed_by": null,
    "created_at": "2026-01-14",
    "description": "Created for Memory Bank examples",
    "follow_up_date": "2026-02-01",
    "id": 2,
    "note": "Docs Todo",
    "priority": "high",
    "updated_at": "2026-01-14"
  }
]
```

Example response (200, paginated wrapper):

```json
{
  "data": [
    {
      "category": "renewal",
      "client_customer_code": "436718",
      "completed": false,
      "completed_at": null,
      "completed_by": null,
      "created_at": "2026-01-10",
      "description": "Renewal Review",
      "follow_up_date": "2026-01-14",
      "id": 1,
      "note": "Renewal Review",
      "priority": "normal",
      "updated_at": "2026-01-10"
    }
  ],
  "pagination": {
    "limit": 1,
    "page": 1,
    "pages": 2,
    "total": 2
  }
}
```

## GET /api/todos/{id}

Example response (200):

```json
{
  "category": "follow_up",
  "client_customer_code": "500364",
  "completed": false,
  "completed_at": null,
  "completed_by": null,
  "created_at": "2026-01-14",
  "description": "Created for Memory Bank examples",
  "follow_up_date": "2026-02-01",
  "id": 2,
  "note": "Docs Todo",
  "priority": "high",
  "updated_at": "2026-01-14"
}
```

## POST /api/todos

Creates a todo.

Request body fields:

- `note` (required)
- `description` (optional)
- `follow_up_date` (optional, `YYYY-MM-DD`)
- `completed` (optional)
- `completed_at` (optional)
- `priority` (optional)
- `category` (optional)
- `client_customer_code` (optional)
- `completed_by` (optional)

Example request:

```json
{
  "note": "Docs Todo",
  "description": "Created for Memory Bank examples",
  "priority": "high",
  "category": "follow_up",
  "completed": false,
  "client_customer_code": "500364",
  "follow_up_date": "2026-02-01"
}
```

Example response (201):

```json
{
  "category": "follow_up",
  "client_customer_code": "500364",
  "completed": false,
  "completed_at": null,
  "completed_by": null,
  "created_at": "2026-01-14",
  "description": "Created for Memory Bank examples",
  "follow_up_date": "2026-02-01",
  "id": 2,
  "note": "Docs Todo",
  "priority": "high",
  "updated_at": "2026-01-14"
}
```

## PUT /api/todos/{id}

Important: this endpoint accepts JSON directly (not using schema deserialization with load_instance).

Request body fields (all optional except `note`):

- `note` (required) - string
- `description` - string or null
- `follow_up_date` - string (YYYY-MM-DD format) or null
- `completed` - boolean
- `completed_at` - string (YYYY-MM-DD format) or null
- `priority` - string: "low", "medium", "high", or "urgent"
- `category` - string: "general", "new_business", "renewals", "claims", "policy_change", or "follow_up"
- `client_customer_code` - string (6 digits) or null
- `completed_by` - string or null

**Do NOT send:** `id`, `created_at`, `updated_at`, `reminder_sent`, `user_id`, `client_id`

Example error (400, missing required `note`):

```json
{
  "messages": {
    "json": {
      "note": ["Missing data for required field."]
    }
  }
}
```

## DELETE /api/todos/{id}

Returns `204 No Content` on success.

## Common failure modes

- Assuming `/api/todos` returns an object wrapper; it returns an array unless you set `page` or `limit`.
- Sending partial payloads to `PUT /api/todos/{id}`; schema validation requires `note`.

Payload schemas are based on Marshmallow models in [app/api/schemas.py](../../app/api/schemas.py).

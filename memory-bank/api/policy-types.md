# Policy Types API

Base path: `/api/policy-types`

## Auth
This endpoint is currently treated as **public** by the global auth allowlist (see [app/auth.py](../../app/auth.py)).

The frontend still typically sends:
- `Authorization: Bearer <token>`
- `X-Operator: <string>`

## GET /api/policy-types
Returns an array.

Example response (200):
```json
[
  {
    "commission_rate": "0.1250",
    "id": 1,
    "name": "12.5% Commercial",
    "raw_lobs": null
  },
  {
    "commission_rate": "0.1500",
    "id": 2,
    "name": "15% Commercial",
    "raw_lobs": null
  }
]
```

## POST /api/policy-types
Required fields:
- `name`
- `commission_rate`

Example error (400, missing required fields):
```json
{
  "messages": {
    "json": {
      "commission_rate": [
        "Missing data for required field."
      ],
      "name": [
        "Missing data for required field."
      ]
    }
  }
}
```

Example request:
```json
{
  "name": "Docs Policy Type bad043",
  "commission_rate": 0.125,
  "raw_lobs": "DOCS"
}
```

Example response (201):
```json
{
  "commission_rate": "0.1250",
  "id": 8,
  "name": "Docs Policy Type bad043",
  "raw_lobs": "DOCS"
}
```

## GET /api/policy-types/{id}
Example response (200):
```json
{
  "commission_rate": "0.1250",
  "id": 8,
  "name": "Docs Policy Type bad043",
  "raw_lobs": "DOCS"
}
```

## PUT /api/policy-types/{id}
Gotcha: `PUT` is schema-validated and expects a **full body**.

Example error (400, partial body):
```json
{
  "messages": {
    "json": {
      "commission_rate": [
        "Missing data for required field."
      ],
      "name": [
        "Missing data for required field."
      ]
    }
  }
}
```

Example request (full body):
```json
{
  "name": "Docs Policy Type bad043",
  "commission_rate": "0.1250",
  "raw_lobs": "DOCS,EXTRA"
}
```

Example response (200):
```json
{
  "commission_rate": "0.1250",
  "id": 8,
  "name": "Docs Policy Type bad043",
  "raw_lobs": "DOCS,EXTRA"
}
```

## DELETE /api/policy-types/{id}
Returns `204 No Content` on success.

Source: [app/api/policy_type.py](../../app/api/policy_type.py).

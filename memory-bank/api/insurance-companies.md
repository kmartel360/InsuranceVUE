# Insurance Companies API

Base path: `/api/insurance-companies`

## Auth

Despite the implementation not checking auth explicitly, the global JWT middleware enforces auth on all `/api/*` routes.

Example error (401):

```json
{
  "error": "Authentication required",
  "message": "Please provide a valid authentication token"
}
```

## GET /api/insurance-companies

Returns array of companies.

Example response (200):

```json
[
  {
    "address1": null,
    "address2": null,
    "city": null,
    "created_at": "2026-01-06",
    "emails": [],
    "id": 1,
    "name": "Aviva",
    "phone": null,
    "postal_code": null,
    "province": null
  }
]
```

## GET /api/insurance-companies/{id}

Example response (200):

```json
{
  "address1": null,
  "address2": null,
  "city": "Toronto",
  "created_at": "2026-01-14",
  "emails": ["claims@example.com"],
  "id": 25,
  "name": "Docs Insurance Co 6d7352",
  "phone": "416-555-0100",
  "postal_code": null,
  "province": "ON"
}
```

## POST /api/insurance-companies

Requires: `name`

Example request:

```json
{
  "name": "Docs Insurance Co",
  "city": "Toronto",
  "province": "ON",
  "emails": ["claims@example.com"]
}
```

Example response (201):

```json
{
  "address1": null,
  "address2": null,
  "city": "Toronto",
  "created_at": "2026-01-14",
  "emails": ["claims@example.com"],
  "id": 25,
  "name": "Docs Insurance Co 6d7352",
  "phone": null,
  "postal_code": null,
  "province": "ON"
}
```

Example error (400, empty body):

```json
{
  "error": "No data provided"
}
```

## PUT /api/insurance-companies/{id}

Example request:

```json
{
  "phone": "416-555-0100"
}
```

Example response (200):

```json
{
  "address1": null,
  "address2": null,
  "city": "Toronto",
  "created_at": "2026-01-14",
  "emails": ["claims@example.com"],
  "id": 25,
  "name": "Docs Insurance Co 6d7352",
  "phone": "416-555-0100",
  "postal_code": null,
  "province": "ON"
}
```

## DELETE /api/insurance-companies/{id}

Returns a JSON message (200), not 204:

```json
{
  "message": "Insurance company deleted successfully"
}
```

Source: [app/api/insurance_company.py](../../app/api/insurance_company.py).

## Common failure modes

- Expecting this resource to be public because it lacks explicit auth checks; global middleware still requires JWT.

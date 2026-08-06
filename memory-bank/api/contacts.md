# Contacts API

Base path: `/api/contacts`

## Auth

Requires JWT-loaded user.

Example error (401):

```json
{
  "error": "Authentication required",
  "message": "Please provide a valid authentication token"
}
```

## GET /api/contacts

Pagination params:

- `page` (default 1)
- `per_page` (default 50, max 100)

Response shape:

- Always returns an **object** wrapper: `{ data: Contact[], pagination: {...} }`.

Example response (200):

```json
{
  "data": [
    {
      "address1": "278 Pinebush Rd Unit 101",
      "address2": "",
      "city": "Cambridge",
      "created_at": "2026-01-09",
      "id": 11,
      "name": "Aecon and Trailroad BESS Inc.",
      "postal_code": "N1T1Z6",
      "province": "ON"
    }
  ],
  "pagination": {
    "page": 1,
    "pages": 7,
    "per_page": 2,
    "total": 13
  }
}
```

## GET /api/contacts/{id}

Example response (200):

```json
{
  "address1": "123 Example St",
  "address2": null,
  "city": "Toronto",
  "created_at": "2026-01-14",
  "id": 14,
  "name": "Docs Contact",
  "postal_code": "M5V 2T6",
  "province": "ON"
}
```

## POST /api/contacts

Example request:

```json
{
  "name": "Docs Contact",
  "address1": "123 Example St",
  "city": "Toronto",
  "province": "ON",
  "postal_code": "M5V 2T6"
}
```

Example response (201):

```json
{
  "address1": "123 Example St",
  "address2": null,
  "city": "Toronto",
  "created_at": "2026-01-14",
  "id": 14,
  "name": "Docs Contact",
  "postal_code": "M5V 2T6",
  "province": "ON"
}
```

## PUT /api/contacts/{id}

Example request:

```json
{
  "city": "Ottawa"
}
```

Example response (200):

```json
{
  "address1": "123 Example St",
  "address2": null,
  "city": "Ottawa",
  "created_at": "2026-01-14",
  "id": 14,
  "name": "Docs Contact",
  "postal_code": "M5V 2T6",
  "province": "ON"
}
```

## DELETE /api/contacts/{id}

Returns `204 No Content` on success.

Source: [app/api/contact.py](../../app/api/contact.py).

## Common failure modes

- Assuming this endpoint returns a raw array; it always returns `{ data, pagination }`.

# Tax & Tax Categories API

## GET /api/tax-categories

## Auth

Requires JWT-loaded user (`g.current_user_id`).

Returns a list of active tax categories.

Response shape:

```json
[
  { "title": "Meals", "value": 1 },
  { "title": "Office", "value": 2 }
]
```

Example error (401):

```json
{
  "error": "Authentication required",
  "message": "Please provide a valid authentication token"
}
```

Notes:

- `value` is an integer `TaxCategory.id`.
- `title` is the display label.

Source: [app/api/tax.py](../../app/api/tax.py).

## Common failure modes

- Treating `value` as the internal `tax_category.value` string; it is the integer `TaxCategory.id`.

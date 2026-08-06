# Renewals API

Base path: `/api/renewals`

## GET /api/renewals?month=YYYY-MM

Required query param:

- `month` in `YYYY-MM`

Response:

```json
{
  "terms": [/* expiring policies without renewal */],
  "month": "2026-01",
  "count": 12
}
```

Notes:

- This blueprint is implemented as `renewals_bp` in [app/api/renewals.py](../../app/api/renewals.py) and is registered directly in [app/**init**.py](../../app/__init__.py).

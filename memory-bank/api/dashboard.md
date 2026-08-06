# Dashboard API

## GET /api/dashboard/stats

Query params:

- `month=YYYY-MM` (optional; defaults to current month)

Returns:

- `newbusinesspremium`
- `newbusinesscommission`
- `renewalpremium`
- `renewalcommission`
- `totalpremium`
- `totalcommission`

Source: [app/api/dashboard.py](../../app/api/dashboard.py).

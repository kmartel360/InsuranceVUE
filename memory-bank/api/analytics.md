# Analytics API

Base path: `/api/analytics/*`

## GET /api/analytics/book-of-business

Query params:

- `year` (default current year)
- `active_only=true|false` (default true)
- `include_unassigned=true|false` (default true)

Returns grouped summaries by insurance company.

## GET /api/analytics/earnings

Query params:

- `fiscal_year` (default computed: Dec→next year)
- `group_by=month|quarter|year` (default month)

Notes:

- Uses statement month vs payment month fiscal-year logic.

Source: [app/api/analytics.py](../../app/api/analytics.py).

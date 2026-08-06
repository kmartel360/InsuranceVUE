# Data Integrity API

Base path: `/api/data-integrity/*`

## GET /api/data-integrity/policies

Query params:

- `page` (default 1)
- `limit` (default 50, max 500)
- `missing` comma-separated: `line_of_business`, `insurance_company` (default: both)

Returns policies missing critical fields, including client context.

## PATCH /api/data-integrity/policies/{policy_id}

Request body:

- `line_of_business_id` (optional, nullable)
- `insurance_company_id` (optional, nullable)

Validates referenced LOB/company if non-null.

Source: [app/api/data_integrity.py](../../app/api/data_integrity.py).

# Commercial Coverages API

Base paths:

- `/api/commercial-coverages`
- `/api/policies/{policy_id}/commercial-coverage`

## GET /api/commercial-coverages

Optional filters:

- `policy_id`
  Optional pagination:
- `page`, `limit` (if present, returns pagination wrapper with `data`)

## GET /api/commercial-coverages/{id}

## GET /api/policies/{policy_id}/commercial-coverage

Returns `{}` if no coverage exists.

## POST|PUT /api/policies/{policy_id}/commercial-coverage

Upserts commercial coverage record.

Notable payload fields:

- `liability_data`
- `property_data`
- `additional_coverages`
- `custom_coverages` (server normalizes `checked` to boolean)
- `description_of_operations`
- `insurance_company_id` or `insurance_company` (name fallback)

## DELETE /api/policies/{policy_id}/commercial-coverage

Returns `204 No Content` on success.

Source: [app/api/commercial_coverage.py](../../app/api/commercial_coverage.py).

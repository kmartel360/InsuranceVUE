# Referrals API

Base path: `/api/referrals`

## GET /api/referrals

- Pagination params:
  - `page` (default 1)
  - `per_page` (default 25)
- Filters:
  - `filter[status_eq]`
  - `filter[referrer_customer_code_eq]`

Returns:

```json
{ "data": [/* referrals */], "total": 0, "page": 1, "per_page": 25 }
```

## GET /api/referrals/{referral_id}

Returns a single referral.

## POST /api/referrals

Required:

- `prospect_name`

Optional:

- `referrer_customer_code` (must reference an existing client)
- `status` one of: `new`, `contacted`, `scheduled`, `quoted`, `converted`, `lost`

## PUT /api/referrals/{referral_id}

Partial update.

## DELETE /api/referrals/{referral_id}

Source: [app/api/referral.py](../../app/api/referral.py).

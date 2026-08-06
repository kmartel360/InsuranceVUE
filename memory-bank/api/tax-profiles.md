# Tax Profiles API

Base path: `/api/tax-profiles`

## Auth

Requires JWT-loaded user (`g.current_user_id`).

## GET /api/tax-profiles?year=YYYY

- `year` is required
- If profile does not exist, returns an **empty profile structure** with defaults.

## POST /api/tax-profiles

Creates or updates the current user’s tax profile for the given `year`.

## DELETE /api/tax-profiles/{profile_id}

Deletes the current user’s tax profile by id.

Source: [app/api/tax_profile.py](../../app/api/tax_profile.py).

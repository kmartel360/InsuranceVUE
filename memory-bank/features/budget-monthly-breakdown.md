# Feature: Budget Monthly Breakdown

This feature is implemented by the budgets API in `app/api/budget.py` and the `Budget` / `BudgetMonth` models in `models.py`.

## Data model

- `Budget`
  - keyed by `id`
  - belongs to a user (`user_id`)
  - has `category`, `year`, optional `tax_category_id`
- `BudgetMonth`
  - keyed by `id`
  - belongs to a budget (`budget_id`)
  - `month` is `1..12`
  - `amount` is a currency-like number (2 decimal places)

## API behaviors

### Listing budgets

`GET /api/budgets`

- Requires auth (JWT; uses `g.current_user_id`).
- `include_monthly=true` includes a `monthly: [...]` array in each budget.
- Top-level shape depends on pagination:
  - with `page` or `limit`: returns pagination wrapper object with `data`
  - without pagination: returns a raw array

### Creating a budget

`POST /api/budgets`

- Required fields: `category`, `year`
- Optional: `tax_category_id`, `is_deductible`, `description`
- `initial_amount` (optional): applied to **all 12 months** when creating the budget

### Editing a single month

`PUT /api/budgets/<id>/monthly/<month>`

- Validates `month` is 1..12.
- Body:
  - `amount` (defaults to 0 if missing)
  - `notes` (optional)
- Query param: `rollover=true`
  - if true: sets the `amount` for months `<month>..12`
  - notes are only updated for the target month

## UI rules (recommended)

These are client-side rules that align with backend behavior.

- **Always request monthly breakdown** for edit screens:
  - `GET /api/budgets/<id>?include_monthly=true`
- **Avoid response-shape surprises** by always using pagination or never using it.
- When doing “set & roll forward” actions, use `rollover=true` instead of issuing 8 separate calls.

## Known pitfalls

- Response shape variability when pagination query params are present.
- Money precision: treat amounts as decimals with cents; avoid float drift if doing totals.

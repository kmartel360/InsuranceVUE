# Home Office Expenses API

Base path: `/api/home-office-expenses`

## Auth

Requires JWT-loaded user (`g.current_user_id`).

## GET /api/home-office-expenses

Query params:

- `year` (optional)

Returns a raw array of `HomeOfficeExpense` records.

## GET /api/home-office-expenses/{id}

## GET /api/home-office-expenses/by-year/{year}

Convenience endpoint: one expense per user per year.

## POST /api/home-office-expenses

Required:

- `year`

Returns **409** if an expense already exists for that year.

Notes:

- `business_percent` is auto-calculated server-side from `office_square_feet / total_square_feet`.

## PUT /api/home-office-expenses/{id}

## DELETE /api/home-office-expenses/{id}

Source: [app/api/home_office_expense.py](../../app/api/home_office_expense.py).

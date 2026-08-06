# Vehicle Expenses API

Base path: `/api/vehicle-expenses`

## Auth

Requires JWT-loaded user (`g.current_user_id`).

## GET /api/vehicle-expenses

Query params:

- `year` (optional)

Returns a raw array of `VehicleExpense` records.

## GET /api/vehicle-expenses/{id}

## POST /api/vehicle-expenses

Required:

- `year`
- `vehicle_description`

Notes:

- `business_percent` is auto-calculated server-side from `business_km` and `personal_km`.

## PUT /api/vehicle-expenses/{id}

Partial update of the listed numeric and descriptive fields.

## DELETE /api/vehicle-expenses/{id}

## POST /api/vehicle-expenses/{id}/calculate-cca

Request body:

- `half_year_rule` (boolean, optional)

Returns calculated CCA/UCC fields and the updated vehicle.

Source: [app/api/vehicle_expense.py](../../app/api/vehicle_expense.py).

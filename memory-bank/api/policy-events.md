# Policy Events API

Base path: `/api/policy-events`

## Auth

Requires JWT-loaded user.

Example error (401):

```json
{ "error": "Authentication required", "message": "Please provide a valid authentication token" }
```

## POST /api/policy-events

Creates a new PolicyEvent.

This route has two major modes:

- **NBS**: creates a new Policy + event (composite response)
- **Non-NBS**: creates an event against an existing Policy (composite response)

### Common validation error

Example error (400, empty body):

```json
{
  "error": "No data provided"
}
```

### NBS (new policy)

Example request:

```json
{
  "transaction_type": "NBS",
  "client_customer_code": "500364",
  "policy_number": "DOCS-872ca2",
  "insurance_company_id": 1,
  "line_of_business_id": 1,
  "start_date": "2026-01-01",
  "expiry_date": "2027-01-01",
  "premium": 1200.0,
  "statement_month": "2026-01-18"
}
```

Example response (201):

```json
{
  "event": {
    "actual_commission": 97.5,
    "commission_rate": 0.125,
    "expiry_date": "2027-01-01",
    "id": 552,
    "premium": 1200.0,
    "start_date": "2026-01-01",
    "transaction_type": "NBS"
  },
  "message": "Policy and NBS event created successfully",
  "policy": {
    "actual_commission": 97.5,
    "client_customer_code": "500364",
    "expiry_date": "2027-01-01",
    "id": 392,
    "insurance_company_id": 1,
    "is_active": true,
    "latest_premium": 1200.0,
    "line_of_business_id": 1,
    "policy_number": "DOCS-872ca2",
    "premium": 1200.0,
    "start_date": "2026-01-01"
  }
}
```

### Non-NBS (existing policy)

Example request:

```json
{
  "transaction_type": "PCH",
  "policy_id": 392,
  "start_date": "2026-06-01",
  "expiry_date": "2027-01-01",
  "premium": 1500.0,
  "commission_rate": 0.125,
  "statement_month": "2026-06-18"
}
```

Example response (201):

```json
{
  "event": {
    "actual_commission": 121.88,
    "commission_rate": 0.125,
    "expiry_date": "2027-01-01",
    "id": 553,
    "premium": 1500.0,
    "start_date": "2026-06-01",
    "transaction_type": "PCH"
  },
  "message": "PCH event created successfully",
  "policy": {
    "actual_commission": 219.38,
    "id": 392,
    "is_active": true,
    "latest_premium": 2700.0,
    "premium": 1200.0
  }
}
```

## PUT /api/policy-events/{id}

Updates a policy event and rebuilds the policy state.

Gotcha: `statement_month` is stored/returned as `YYYY-MM` (string).

Example request:

```json
{
  "premium": 1400.0
}
```

Example response (200):

```json
{
  "event": {
    "actual_commission": 113.75,
    "commission_rate": 0.125,
    "expiry_date": "2027-01-01",
    "id": 553,
    "premium": 1400.0,
    "start_date": "2026-06-01",
    "statement_month": "2026-06",
    "transaction_date": "2026-06-01",
    "transaction_type": "PCH"
  },
  "message": "Event updated successfully"
}
```

## DELETE /api/policy-events/{id}

Deletion has business rules, especially for NBS/RWL.

Example error (400, attempting to delete NBS with other events present):

```json
{
  "error": "Cannot delete NBS event",
  "message": "This NBS event has 1 other policy event(s) associated with it. Please delete those events first before deleting this NBS event."
}
```

Example response (200, non-NBS deleted; policy remains):

```json
{
  "message": "Event deleted successfully",
  "policy": {
    "actual_commission": 97.5,
    "id": 392,
    "is_active": true,
    "latest_premium": 1200.0,
    "policy_number": "DOCS-872ca2",
    "premium": 1200.0
  },
  "policy_deleted": false
}
```

Example response (200, NBS deleted; policy deleted too):

```json
{
  "deleted_policy_id": 392,
  "deleted_policy_number": "DOCS-872ca2",
  "message": "NBS event and associated policy deleted successfully",
  "policy_deleted": true
}
```

Source: [app/api/policy_event.py](../../app/api/policy_event.py).

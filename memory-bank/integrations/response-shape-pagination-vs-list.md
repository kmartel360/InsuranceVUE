# Gotcha: Pagination Wrapper vs Raw List

## Symptom

- Client JSON parsing fails with errors like:
  - “Expected BEGIN_OBJECT but was BEGIN_ARRAY at path $”
  - or the opposite: expecting an array but receiving an object with `data`.

## Root cause

Some endpoints return **different top-level JSON shapes** depending on whether pagination parameters are present.

## Concrete cases in this repo

### Budgets: `/api/budgets`

- If `page` or `limit` is present, response is a wrapper object:
  - includes pagination metadata and a `data` array.
- Otherwise, response is a **raw array** of budget objects.

Also note: `/api/budgets/projection/{year}` always returns a wrapper object with `budgets`.

### Commercial coverages: `/api/commercial-coverages`

- If `page` or `limit` is present, response is a wrapper object with `data`.
- Otherwise, response is an object `{ data: [...], total: <n> }`.

## Fix

- In clients, decide up front whether you always use pagination.
  - If yes: always send `page`/`limit` and parse wrapper objects.
  - If no: do not send `page`/`limit` and parse the raw/non-wrapper shape.
- If you must support both, implement a tolerant decoder:
  - Detect top-level type (array vs object)
  - If object: read from `data` (or endpoint-specific container field)

## Prevention

- Document response shapes for each endpoint (Memory Bank contract pages).
- Prefer stable response shapes (always wrapper or always list) when evolving the API.

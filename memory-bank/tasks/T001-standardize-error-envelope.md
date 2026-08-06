# TASK: Standardize API error envelope

## Status

- Owner:
- State: planned

## Problem

Error responses are “not fully standardized yet” and vary by endpoint/handler. This increases frontend parsing complexity and makes integration brittle.

## Goal

Adopt a consistent top-level error envelope across the API so the frontend can reliably extract:

- human-readable summary (`error`)
- details (`message`)
- optional structured fields (`fields`, `code`, `current_version`, etc.)

## Non-goals

- Rewriting every endpoint in one pass.
- Changing successful response envelopes.

## Approach

- Define a canonical error shape in docs.
- Add a small helper (or Flask error handler) to produce that shape.
- Update the few “highest churn” endpoints first.
- Update frontend error extraction to prefer the canonical fields.

## Touchpoints

- Backend: error handlers / utilities
- Frontend: [frontend-new/src/services/api.js](../../frontend-new/src/services/api.js)
- Docs: [memory-bank/integrations/error-handling.md](../integrations/error-handling.md), [memory-bank/systemPatterns.md](../systemPatterns.md)

## Acceptance checks

- 401/403/404/409/422 errors all include at least `{ "error": string, "message": string }`.
- Version conflicts still include `current_version` and `provided_version`.

# API Overview

## Base URL

- API routes are under `/api` (see [app/api/**init**.py](../../app/api/__init__.py)).
- Auth routes are under `/auth` (see [app/auth.py](../../app/auth.py)).

## Docs

- Swagger UI: `/apidocs`
- OpenAPI JSON: `/apispec.json`

## Headers

- `Authorization: Bearer <token>` (optional depending on route)
- `X-Operator: <operator>` (recommended; used for audit logging)

See: [memory-bank/integrations/headers-and-version-conflicts.md](../integrations/headers-and-version-conflicts.md)

## Conflicts

- Version conflicts should return HTTP **409**.

## DELETE Operations

- Most DELETE endpoints return **204 No Content** on success (no response body).
- This is standard RESTful behavior indicating successful deletion.
- **Exception:** Policy Events DELETE returns **200 OK with JSON** due to complex business logic (see [policy-events.md](policy-events.md)).
- Client implementations must handle `null` response bodies for 204 status codes.

## Pagination & filters

The frontend uses query strings and a `filter[...]` convention (see [frontend-new/src/services/api.js](../../frontend-new/src/services/api.js)). Specific filter keys are per-endpoint.

Common pitfall: some endpoints return a pagination wrapper vs a raw list depending on query params.
See: [memory-bank/integrations/response-shape-pagination-vs-list.md](../integrations/response-shape-pagination-vs-list.md)

## Model rules

See: [memory-bank/models/model-rules.md](../models/model-rules.md)

## Integration specs

- [memory-bank/integrations/environment-and-base-url.md](../integrations/environment-and-base-url.md)
- [memory-bank/integrations/error-handling.md](../integrations/error-handling.md)

## Feature docs

- [memory-bank/features/budget-monthly-breakdown.md](../features/budget-monthly-breakdown.md)

## Maintenance

- [memory-bank/maintenance/pr-checklist.md](../maintenance/pr-checklist.md)
- [memory-bank/maintenance/update-ritual.md](../maintenance/update-ritual.md)

## Contract pages

- [auth.md](auth.md)
- [clients.md](clients.md)
- [policies.md](policies.md)
- [todos.md](todos.md)
- [budgets.md](budgets.md)
- [tax.md](tax.md)
- [renewals.md](renewals.md)
- [referrals.md](referrals.md)
- [email-templates.md](email-templates.md)
- [dashboard.md](dashboard.md)
- [analytics.md](analytics.md)
- [commercial-coverages.md](commercial-coverages.md)
- [contacts.md](contacts.md)
- [insurance-companies.md](insurance-companies.md)
- [users.md](users.md)
- [tax-profiles.md](tax-profiles.md)
- [data-integrity.md](data-integrity.md)
- [vehicle-expenses.md](vehicle-expenses.md)
- [home-office-expenses.md](home-office-expenses.md)
- [templates.md](templates.md) ✨ **NEW**

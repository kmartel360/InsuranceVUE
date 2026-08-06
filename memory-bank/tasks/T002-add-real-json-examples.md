# TASK: Add real JSON examples to API contract pages

## Status

- Owner:
- State: in-progress

## Problem

Contract pages exist, but many endpoints don’t yet include canonical request/response examples and explicit “failure modes”. That’s the fastest way for contracts to drift.

## Goal

For the highest-risk resources, include:

- at least one request example
- at least one success response example
- 1–2 error examples (actual shapes)
- a short “Common failure modes” section

## Scope suggestion (start here)

- Budgets, Tax Categories, Auth
- Clients/Policies (versioning + merge + policy actions)

Progress:

- ✅ [memory-bank/api/auth.md](../api/auth.md)
- ✅ [memory-bank/api/budgets.md](../api/budgets.md)
- ✅ [memory-bank/api/tax.md](../api/tax.md)
- ✅ [memory-bank/api/clients.md](../api/clients.md)
- ✅ [memory-bank/api/policies.md](../api/policies.md)
- ✅ [memory-bank/api/contacts.md](../api/contacts.md)
- ✅ [memory-bank/api/insurance-companies.md](../api/insurance-companies.md)
- ✅ [memory-bank/api/todos.md](../api/todos.md)
- ✅ [memory-bank/api/users.md](../api/users.md)
- ✅ [memory-bank/api/policy-types.md](../api/policy-types.md)
- ✅ [memory-bank/api/policy-events.md](../api/policy-events.md)
- ⏳ Remaining contract pages (as needed)

## Touchpoints

- Docs: [memory-bank/api](../api/)
- Backend source: [app/api](../../app/api/)

## Acceptance checks

- Each selected contract page has runnable-looking JSON snippets.
- Pages explicitly call out list-vs-envelope variability where applicable.

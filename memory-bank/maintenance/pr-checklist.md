# PR Checklist (Keep Contracts in Sync)

Use this checklist for any change that affects behavior across boundaries (backend ↔ frontend).

## When to update Memory Bank

Update docs in the same PR when you change:

- any route under `app/api/*` or `app/auth.py`
- any schema in `app/api/schemas.py`
- any response shape (envelope vs array vs object)
- auth/headers requirements
- optimistic locking/version behavior
- pagination/filter conventions

## Checklist

- Swagger UI still loads at `/apidocs` and `GET /apispec.json` works.
- Updated/added the corresponding contract page under `memory-bank/api/`.
- If the change introduces a cross-cutting pattern, updated `memory-bank/systemPatterns.md`.
- If the change caused or fixed an integration bug, add a short entry under `memory-bank/integrations/`.
- If the change touches serialized models, update `memory-bank/models/model-rules.md` (or add a model page).
- If response shape changed, update `memory-bank/integrations/response-shape-pagination-vs-list.md`.

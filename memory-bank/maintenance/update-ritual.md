# Update Ritual (How we maintain the Memory Bank)

## Trigger

Run this ritual whenever you:

- add/rename/remove API routes
- change any JSON field names or types
- add/modify pagination/filtering behavior
- add/modify auth requirements
- add/modify optimistic locking/version checks

## Steps (10 minutes)

1. Identify the “source-of-truth” code change (route handler, schema, serializer).
2. Update the matching contract page in `memory-bank/api/`.
3. If the change is cross-cutting, update `memory-bank/systemPatterns.md`.
4. If the change is an integration gotcha, add a 1-page writeup in `memory-bank/integrations/`.
5. Update `memory-bank/progress.md` if it advances a phase milestone.

## Definition of done

- A teammate can answer “what does the API return” and “how do I call it” by reading the Memory Bank, without opening code.

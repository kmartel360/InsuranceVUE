# Models & Serialization

This folder is for documenting payload shapes and tricky serialization rules.

Core conventions:

- [model-rules.md](model-rules.md)

Sources of truth:

- Backend schemas: [app/api/schemas.py](../../app/api/schemas.py)
- Frontend usage: [frontend-new/src/services/api.js](../../frontend-new/src/services/api.js)

If a model changes, document:

- breaking fields
- optional vs required
- server-generated fields (`dump_only=True`)
- versioning semantics if applicable

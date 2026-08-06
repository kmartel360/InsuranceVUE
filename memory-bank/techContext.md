# Tech Context

## Backend

- Flask app factory: `app/create_app()` in `app/__init__.py`
- SQLAlchemy via `app/extensions.py` (`db`)
- Marshmallow via `app/extensions.py` (`ma`), schemas in `app/api/schemas.py`
- API blueprints:
  - `/api/*` from `app/api/__init__.py`
  - `/auth/*` from `app/auth.py`
- API docs: APIFairy (`apifairy.init_app(app)`)

## Frontend

- Vue 3 + Vuetify 3 (Materio) in `frontend-new/`
- Axios client in `frontend-new/src/services/api.js`

## Operational

- Local dev backend: `python run.py` (port 5000)
- Swagger UI: `/apidocs` (configured via APIFairy)
- OpenAPI JSON: `/apispec.json`

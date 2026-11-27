# Backend Modernization Plan: FastAPI, Pydantic v2 & Typed Python

## Goal & Architectural Direction

Transition the backend from organically grown, untyped Flask + Marshmallow code to a modular, statically typed **FastAPI + Pydantic v2 + SQLAlchemy 2.0 (`Mapped`) + OpenAPI → TypeScript** architecture—**incrementally, inside a single Python codebase and Docker container**, with zero big-bang rewrites and zero breaking changes to `frontend-primevue`.

### Core Principles
1. **Wire compatibility first:** Preserve the existing HTTP error contract (`{"error": ..., "details": {field: [msgs], "_schema": [msgs]}}`), status codes (400/409/422), ISO date serialization, and numeric `Decimal` JSON shapes across Flask and FastAPI.
2. **Don't port retiring legacy code:** Per `docs/modules/legacy_policy_retirement_plan.md`, focus FastAPI + Pydantic migration on **new features, active rewrite domains, and shared core infrastructure**; delete retiring legacy Flask routes when sunset instead of rewriting them twice.
3. **One cohesive Python stack:** Keep `docxtpl`, `python-docx`, `reportlab`, `pdfplumber`, `SQLAlchemy`, `Alembic`, and `github-copilot-sdk` native in one process and one Postgres connection lifecycle.
4. **Ratchet quality upward:** Enforce `ruff` + `pyright` on all new and modernized modules via `pyproject.toml`, expanding `include` as each domain is migrated.

---

## Phase 1: Architectural Foundations & Typing Guardrails
- **1.1 Tooling & Dependency Hygiene:** Remove unused `flasgger`, pin `pydantic`, add `requirements-dev.txt` (`ruff`, `pyright`) and `pyproject.toml`.
- **1.2 App-Owned Validation Boundary (`app/validation/`):**
  - `app/validation/errors.py`: `DomainValidationError` + `pydantic_errors_to_dict()` (exact Marshmallow dict error shape) + global Flask error handler.
  - `app/validation/pydantic_base.py`: `StrictModel`, `LenientModel`, `PositiveStrictInt`, `MoneyDecimal`, `validate_payload()`, `dump_json()`.
  - Decouple domain services from raising `marshmallow.ValidationError`.
- **1.3 Decouple Flask Imports from `app/services/`:** Clean up Flask coupling in service modules and adopt explicit `session: Session` parameters on new/updated services.
- **1.4 Split `models.py` into `app/models/` Domain Package:** Break 87 models across focused domain modules with `models.py` as a 100% backwards-compatible re-export barrel; verify zero drift with `python -m tests.check_migrations`.
- **1.5 Pydantic v2 Pilot Slice:** Port `optimistic_locking.required_version` and focused rewrite schema modules to Pydantic v2 and verify full test suite parity.

## Phase 2: Mount Flask Inside FastAPI (Single-Container Strangler)
- Add `fastapi`, `uvicorn[standard]`, and `httpx`.
- Create `app/asgi.py` mounting Flask at `/` via `WSGIMiddleware`, with shared `RequestValidationError` / `DomainValidationError` / `VersionMismatchError` / `StaleDataError` handlers.
- Create `app/fastapi_deps.py` (`get_db`, `get_current_user` reusing HS256 JWT + `TokenBlacklist` + double-submit CSRF).
- Switch container CMD to `gunicorn -k uvicorn.workers.UvicornWorker app.asgi:app` and port the first rewrite router to FastAPI.

## Phase 3: Incremental Domain Migration
1. Active rewrite modules (`coverage_builder_rewrite`, `policy_rewrite_*`, `rewrite_lines/*`, `document_fields.py`, `rewrite_documents/service.py`).
2. Shared core domains (`organizations`, `commissions`, `accounts`, `account_members`, `prospects`, `activities`, `dashboard`, `auth`).
3. Integrations & personal finance (`social_content`, `copilot`, `google_*`, `documents`, `budget`, `tax`).
4. Retire legacy policy routes (delete instead of port), retire `APIFairy`, replace `Flask-Admin`, and remove Flask + Marshmallow dependencies.

## Phase 4: OpenAPI → TypeScript Contract Generation
- Export `/openapi.json` via `scripts/export_openapi.py` and generate `frontend-primevue/src/api/generated/schema.d.ts` with `openapi-typescript`.
- Replace hand-synced frontend API types incrementally and fail CI on OpenAPI/TS drift.

---

## Completion Status & Cleanup Registry

> **Backend Modernization Roadmap 100% Complete (2026-11-26):**
> - **Pure FastAPI Runtime:** 100% of `/api/*` routes, root health (`GET /`), and `GET /.well-known/security.txt` run natively on FastAPI (`app/asgi.py`). `app/api/`, `app/views.py`, `app/auth.py`, `app/admin_views.py`, and `app/utils/{pagination,filters}.py` have been deleted.
> - **Native SQLAlchemy 2.0 & Native Alembic:** `Flask-SQLAlchemy` and `Flask-Migrate` have been replaced by `app/db.py` (`Database` with `ContextVar`-scoped `scoped_session` and `DeclarativeBase`) and native `alembic.command` in `migrations/env.py`, `scripts/run_migrations.py`, and `scripts/init_postgres_db.py`.
> - **Pydantic v2 Validation:** 100% of request/response and internal domain schemas use Pydantic v2; `DomainValidationError` subclasses `Exception` directly.
> - **Zero Legacy Web/Schema Dependencies:** `Flask`, `Werkzeug`, `a2wsgi`, `Flask-SQLAlchemy`, `Flask-Migrate`, `Flask-CORS`, `Flask-Admin`, `Flask-Session`, `Flask-HTTPAuth`, `Flask-Limiter`, `marshmallow`, `flask-marshmallow`, `marshmallow-sqlalchemy`, and `APIFairy` have all been removed from `requirements.txt`, `.venv`, and runtime imports. File uploads and filename sanitization use native `app/utils/uploads.py`.
> - **OpenAPI → TypeScript:** `scripts/export_openapi.py` exports `frontend-primevue/openapi.json` → `frontend-primevue/src/api/generated/schema.d.ts`, wired across all frontend API services.

| Optional Compatibility Shim | Replaced By | Notes |
| :--- | :--- | :--- |
| `models.py` (root re-export barrel) | `app/models/*` domain package | Preserves `import models` across services, scripts, and Alembic migrations; safe to keep indefinitely or retire opportunistically. |

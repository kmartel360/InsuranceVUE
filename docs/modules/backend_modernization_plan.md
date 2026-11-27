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

## Deprecated / Pending Cleanup Registry

All superseded code left in place as a compatibility bridge during migration is tagged in source with `DEPRECATED(modernization)` so `grep -rn "DEPRECATED(modernization)" app/ models.py` produces the exact cleanup backlog.

> **Phase 1 Cleanup Complete:** Deleted 45 superseded/unregistered Flask modules from `app/api/` (OAuth, IAM, Catalog, Settings, Organizations, Commissions/Adjustments, CRM, Accounts, Members, Policy Rewrite, Coverage Builder Rewrite, Email Templates, Social Content, Google Calendar/Contacts, Documents, Personal Finance/Tax, `places.py`, `commapp_signoffs.py`, `contact.py`, `policy_rewrite_document_schemas.py`), pruned 82 unused Marshmallow schema classes from `app/api/schemas.py` (`-1,454` lines), and deleted 7 unreferenced deprecated frontend files (`ClientMembersCard.vue`, `RewriteAccountPolicies.vue`, `RewriteAccountPolicies.test.ts`, `useAccountDetailLayout.ts`, `SignoffLibraryPage.vue`, `CommAppSignoffPicker.vue`, `commappSignoffsApi.ts`).

| Legacy File / Symbol | Replaced By | Why Kept Temporarily | Removal Trigger |
| :--- | :--- | :--- | :--- |
| `app/auth.py` (`auth_bp` routes + token/cookie shims) | `app/routers/auth.py`, `app/services/auth/auth_service.py` | `load_user_from_token` gates unmigrated Flask routes; `tests/auth_support.py` imports helpers | Remove whole file when Flask is retired |
| `app/api/commission_structures.py`, `app/api/commission_calculations.py`, `app/api/statements.py` | Policy rewrite commission ledgers + `app/routers/organizations.py` split agreements | Legacy policy/statement workflows locked behind `commissions.manage` / `statements.manage` IAM guards | Delete together with legacy policy retirement |
| `app/api/dashboard.py` (`/dashboard/stats`, `/cross-sell-opportunities`, `/vip-clients`) | `app/routers/crm.py` (`/dashboard/card-stats`) + Policy Rewrite analytics | Legacy policy dashboard endpoints retained until legacy policy retirement | Delete together with legacy policy retirement |
| `app/api/template.py`, `app/api/document_templates.py`, `app/api/commercial_app/` | `app/routers/policy_rewrite_documents.py`, `app/routers/coverage_builder_rewrite.py` | Legacy template & commercial-app blueprints still mounted in `app/__init__.py` | Delete in Phase 2 legacy blueprint retirement |
| `app/api/policy.py`, `app/api/policy_event.py`, `app/api/auto_coverage.py`, `app/api/auto_policy/`, `app/api/home_policy/`, `app/api/commercial_coverage_v2/`, `app/api/renewals.py`, `app/api/migration.py`, `app/api/analytics.py`, `app/api/data_integrity.py` | Policy Rewrite Engine & Coverage Builder Rewrite (`app/routers/*`) | Retiring legacy policy modules held during production soak | Delete in Phase 2 legacy policy retirement |
| `app/api/schemas.py` (75 remaining Marshmallow schemas) | Pydantic v2 schemas in `app/schemas/*` | Referenced by remaining legacy Flask blueprints, `account_crm_service.py` / `member_service.py` / `merge_service.py` | Delete remaining schemas as legacy Flask & Marshmallow are retired |
| `app/api/utils.py` (RBAC re-exports: `user_is_admin`, `account_in_scope`, etc.) | `app/services/auth/rbac.py` | Imported by unmigrated Flask API modules | Remove once Flask API modules are retired |
| `models.py` (root re-export barrel) | `app/models/*` domain package | Preserves `import models` across legacy modules, scripts, and Alembic migrations | Keep until all imports use `app.models.*` (optional) |
| `app/validation/errors.py` (`DomainValidationError` inheriting `marshmallow.ValidationError`) | Standalone `Exception` subclass | Lets legacy Flask `except ValidationError` blocks catch domain errors seamlessly | Switch base class to `Exception` when Marshmallow is removed |
| `app/config.py` (`get_config` / `get_instance_path` Flask `current_app` fallback) | Direct typed settings / env config | Supports `app.config[...]` overrides in Flask tests | Remove Flask fallback once Flask is retired |
| `app/fastapi_deps.py` (`get_db` entering `flask_app.app_context()`) | Native SQLAlchemy `sessionmaker` engine | Lets FastAPI routes share Flask-SQLAlchemy's pool and legacy `db.session` services | Replace with pure SQLAlchemy `SessionLocal` once `Flask-SQLAlchemy` is removed |
| `APIFairy`, `flask-marshmallow`, `marshmallow`, `marshmallow-sqlalchemy`, `Flask-Admin`, `Flask-Session` | FastAPI + Pydantic v2 + SQLAlchemy 2.0 | Powers remaining legacy Flask routes & `/admin` | Remove in Phase 3 Tier 4 cleanup |

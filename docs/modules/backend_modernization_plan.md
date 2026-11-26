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

| Legacy File / Symbol | Replaced By | Why Kept Temporarily | Removal Trigger |
| :--- | :--- | :--- | :--- |
| `app/auth.py` (`auth_bp` routes + token/cookie shims) | `app/routers/auth.py`, `app/services/auth/auth_service.py` | `load_user_from_token` gates unmigrated Flask routes; `tests/auth_support.py` imports helpers | Remove whole file when Flask is retired |
| `app/api/google_auth.py`, `app/api/copilot_integration.py` | `app/routers/oauth.py` | Unregistered from Flask; kept briefly during OAuth migration soak | Delete files after OAuth soak verification |
| `app/api/user.py`, `app/api/user_management.py`, `app/api/users_extended.py` | `app/routers/iam.py`, `app/services/auth/iam_service.py` | Unregistered from `app/api/__init__.py`; kept briefly during IAM migration soak | Delete files after IAM soak verification |
| `app/api/insurance_company.py`, `app/api/line_of_business.py`, `app/api/short_rate.py` | `app/routers/catalog.py`, `app/services/catalog/*` | Unregistered from `app/api/__init__.py`; kept briefly during catalog migration soak | Delete files after catalog soak verification |
| `app/api/system_settings.py` | `app/routers/system_settings.py`, `app/services/system_settings_service.py` | Unregistered from `app/api/__init__.py`; kept briefly during settings migration soak | Delete file after settings soak verification |
| `app/api/organizations.py` | `app/routers/organizations.py`, `app/services/organizations/` | Unregistered from `app/api/__init__.py`; kept briefly during organizations migration soak | Delete file after organizations soak verification |
| `app/api/commission_agreements.py`, `app/api/earnings_adjustments.py` | `app/routers/commissions.py`, `app/services/commissions/agreement_service.py`, `app/services/commissions/earnings_adjustment_service.py` | Unregistered from Flask (`app/api/commissions.py` & `app/api/__init__.py`); kept briefly during commissions soak | Delete files after commissions soak verification |
| `app/api/commission_structures.py`, `app/api/commission_calculations.py`, `app/api/statements.py` | Policy rewrite commission ledgers + `app/routers/organizations.py` split agreements | Legacy policy/statement workflows locked behind `commissions.manage` / `statements.manage` IAM guards | Delete together with legacy policy retirement |
| `app/api/search.py`, `app/api/additional_interests.py`, `app/api/referral.py`, `app/api/dashboard.py` (`/dashboard/card-stats`) | `app/routers/crm.py`, `app/services/crm/*` | Unregistered from Flask (legacy `/dashboard/stats`, `/cross-sell-opportunities`, `/vip-clients` retained until legacy retirement) | Delete files after CRM soak / legacy retirement |
| `app/api/activities.py` | `app/routers/activities.py`, `app/services/crm/activity_service.py` | Unregistered from `app/api/__init__.py`; kept briefly during activities soak | Delete file after activities soak verification |
| `app/api/prospects.py` | `app/routers/prospects.py`, `app/services/crm/prospect_service.py` | Unregistered from `app/api/__init__.py`; kept briefly during prospects soak | Delete file after prospects soak verification |
| `app/api/account.py`, `app/api/test_account_reset.py` | `app/routers/accounts.py`, `app/services/crm/account_crm_service.py`, `app/services/crm/test_account_reset_crm_service.py` | Unregistered from `app/api/__init__.py` (legacy `POST /api/accounts/<code >/policies` shim relocated to `app/api/policy_event.py`); kept briefly during accounts soak | Delete files after accounts soak verification |
| `app/api/account_members.py` | `app/routers/members.py`, `app/services/crm/member_crm_service.py` | Unregistered from `app/api/__init__.py`; kept briefly during members soak | Delete file after members soak verification |
| `app/api/policy_rewrite_work_queue.py`, `app/api/policy_rewrite_template.py`, `app/api/policy_rewrite_documents.py`, `app/api/policy_rewrite_document_schemas.py` | `app/routers/policy_rewrite_work_queue.py`, `app/routers/policy_rewrite_template.py`, `app/routers/policy_rewrite_documents.py`, `app/schemas/policy_rewrite_work_queue.py`, `app/schemas/policy_rewrite_documents.py` | Unregistered from `app/api/__init__.py`; kept briefly during Track B Slice B1 soak | Delete files after Slice B1 soak verification |
| `app/api/policy_rewrite.py`, `app/api/policy_rewrite_home.py` | `app/routers/policy_rewrite.py`, `app/services/policy/rewrite_quote_api_service.py`, `app/schemas/policy_rewrite.py` | Route decorators removed & unregistered from `app/api/__init__.py`; kept briefly during Track B soak | Delete files after Track B soak verification |
| `app/api/policy_rewrite_changes.py`, `app/api/policy_rewrite_cancellations.py`, `app/api/policy_rewrite_corrections.py`, `app/api/policy_rewrite_renewals.py` | `app/routers/policy_rewrite_changes.py`, `app/routers/policy_rewrite_cancellations.py`, `app/routers/policy_rewrite_corrections.py`, `app/routers/policy_rewrite_renewals.py`, `app/schemas/policy_rewrite_lifecycle.py` | Unregistered from `app/api/__init__.py`; kept briefly during Track B Slice B3 soak | Delete files after Slice B3 soak verification |
| `app/api/coverage_builder_rewrite.py` | `app/routers/coverage_builder_rewrite.py`, `app/schemas/coverage_builder_rewrite.py` | Unregistered from `app/api/__init__.py`; semantic schema modules (`coverage_builder_rewrite*_schemas.py`) still shared with `app/services/coverage_builder_rewrite*.py` | Delete `app/api/coverage_builder_rewrite.py` after Track B Slice B4 soak verification |
| `app/api/places.py`, `app/api/commapp_signoffs.py` | Retired (unused / unrouted legacy commercial app) | Unregistered from `app/api/__init__.py`; zero active frontend routes | Delete files in Phase 4 / legacy commercial-app cleanup |
| `app/api/email_template.py`, `app/api/social_content.py` | `app/routers/email_templates.py`, `app/routers/social_content.py`, `app/schemas/email_templates.py`, `app/schemas/social_content.py` | Unregistered from `app/api/__init__.py`; kept briefly during Track C Slice C1 soak | Delete files after Slice C1 soak verification |
| `app/api/google_calendar.py`, `app/api/google_contacts.py` | `app/routers/google_calendar.py`, `app/routers/google_contacts.py`, `app/schemas/google_calendar.py`, `app/schemas/google_contacts.py` | Unregistered from `app/api/__init__.py`; kept briefly during Track C Slice C2 soak | Delete files after Slice C2 soak verification |
| `app/api/document.py` | `app/routers/documents.py`, `app/schemas/documents.py` | Unregistered from `app/api/__init__.py`; kept briefly during Track C Slice C3 soak | Delete file after Slice C3 soak verification |
| `app/api/budget.py`, `app/api/debt.py`, `app/api/tax.py`, `app/api/tax_profile.py`, `app/api/vehicle_expense.py`, `app/api/home_office_expense.py` | `app/routers/finance.py`, `app/schemas/finance.py` | Unregistered from `app/api/__init__.py`; kept briefly during Track D soak | Delete files after Track D soak verification |
| `app/api/schemas.py` (`LoginSchema`, `ForgotPasswordSchema`, `ResetPasswordSchema`, `ChangePasswordSchema`, `CreateUserSchema`, `AdminResetPasswordSchema`, `CopilotCampaignBriefSchema`, `InsuranceCompanySchema`, `LineOfBusinessSchema`, `ShortRate*`, `Brokerage*`, `Branch*`, `UserCommissionAgreementSchema`, `CommissionCompanyAgreementSchema`, `CommissionAgreement*`, `EndAgreementSchema`, `ConflictCheckSchema`, `ClientActivitySchema`, `ProspectEmailLogSchema`, `ProspectXDatesQuerySchema`, `TestAccount*`, `AccountMergeSchema`, `MemberMergeSchema`, `MemberRelationshipTypeSchema`) | `app/schemas/auth.py`, `app/schemas/iam.py`, `app/schemas/oauth.py`, `app/schemas/catalog.py`, `app/schemas/organizations.py`, `app/schemas/commissions.py`, `app/schemas/activities.py`, `app/schemas/prospects.py`, `app/schemas/accounts.py`, `app/schemas/members.py` | Referenced only inside unregistered legacy Flask modules | Remove together with legacy Flask blueprints |
| `app/api/utils.py` (RBAC re-exports: `user_is_admin`, `account_in_scope`, etc.) | `app/services/auth/rbac.py` | Imported by unmigrated Flask API modules | Remove once Flask API modules are migrated/retired |
| `models.py` (root re-export barrel) | `app/models/*` domain package | Preserves `import models` across legacy modules, scripts, and Alembic migrations | Keep until all imports use `app.models.*` (optional) |
| `app/validation/errors.py` (`DomainValidationError` inheriting `marshmallow.ValidationError`) | Standalone `Exception` subclass | Lets 197 legacy Flask `except ValidationError` blocks catch domain errors seamlessly | Switch base class to `Exception` when Marshmallow is removed |
| `app/config.py` (`get_config` / `get_instance_path` Flask `current_app` fallback) | Direct typed settings / env config | Supports `app.config[...]` overrides in Flask tests | Remove Flask fallback once Flask is retired |
| `app/fastapi_deps.py` (`get_db` entering `flask_app.app_context()`) | Native SQLAlchemy `sessionmaker` engine | Lets FastAPI routes share Flask-SQLAlchemy's pool and legacy `db.session` services | Replace with pure SQLAlchemy `SessionLocal` once `Flask-SQLAlchemy` is removed |
| `APIFairy`, `flask-marshmallow`, `marshmallow`, `marshmallow-sqlalchemy`, `Flask-Admin`, `Flask-Session` | FastAPI + Pydantic v2 + SQLAlchemy 2.0 | Powers unmigrated legacy Flask routes & `/admin` | Remove in Phase 3 Tier 4 cleanup |
| Deprecated Classic Account Detail components (`ClientMembersCard.vue`, `RewriteAccountPolicies.vue`, `useAccountDetailLayout.ts`) | `AccountDetailRedesigned.vue`, `AccountMembersRail.vue`, `RewriteAccountPoliciesCards.vue` | Unreferenced in `AccountDetailPage.vue` after Classic/New switcher removal | Delete unused legacy component files once final cleanup pass runs |

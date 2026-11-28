# Copilot Instructions — Insurance Client Management

## Pre-Change Checklist (MANDATORY for every backend change)

Before writing any backend code that touches data models, queries, or migrations:

1. **Read the relevant model** in `app/models/` (re-exported via root `models.py`) — check the exact column names, types, nullability, defaults, and FK constraints. Never assume a column name; always verify it in the file.
2. **Read the relevant schema** in `app/schemas/` (Pydantic v2 for FastAPI routers) or `app/api/schemas.py` (legacy Flask/Marshmallow) — check what fields are exposed, which are `dump_only` or `load_only`, and whether `partial=True` is needed.
3. **Check FK delete rules** (`ondelete='SET NULL'` vs `CASCADE`) before writing delete logic — always null FK references in the correct order before deleting the referenced row.
4. **Check existing migrations** in `migrations/versions/` before writing SQL in a new migration — confirm the column/table already exists and its actual name in the DB (may differ from the ORM attribute name).

## Architecture Overview

Full-stack insurance broker management system:

- **Backend**: Flask 3 app factory (`app/create_app()`) + SQLAlchemy + PostgreSQL. All models live in **`models.py`** (root), not `app/`. Run with `python run.py` (port 5000).
- **Frontend (active)**: Vue 3 + **PrimeVue 4** (Aura preset) + Tailwind CSS v4 + TypeScript in `frontend-primevue/`. Dev server via `pnpm dev`. **This is the primary frontend — all new work goes here.**
- **Frontend (legacy)**: Vue 3 + Vuetify 3 (Materio theme) in `frontend-new/` — kept for reference only, do not add new features here.
- **Deployment**: Docker Compose — `backend`, `frontend`, and `db` (Postgres 15) services. Build/push via `build-and-push.ps1`.

## Routing & Blueprint Layout

```
/auth/*          → app/auth.py
/api/*           → app/api/__init__.py  (main api_bp)
  /api/commissions/*  → app/api/commissions.py  (sub-blueprint)
  /api/organizations/* /api/statements/* /api/migration/*  → similar sub-blueprints
```

Sub-blueprints that aren't in `app/api/__init__.py` imports are registered via `api_bp.register_blueprint(...)` at the bottom of that file. When adding a new sub-blueprint, register it there.

## Backend Patterns

**Response shape**: Successful responses return `{'success': True, 'data': ...}`. Errors return `{'success': False, 'error': '<label>', 'message': '<details>'}`. Use `app/api/utils.py:register_error_handlers(bp)` on every new blueprint.

**Validation**: Use Marshmallow schemas (defined in `app/api/schemas.py`) — never write manual `if not field:` checks. Pattern:

```python
try:
    data = MySchema().load(request.get_json())
except ValidationError as err:
    return jsonify({'error': 'Validation failed', 'details': err.messages}), 422
```

**Services**: Business logic lives in `app/services/`. API endpoints are thin — delegate to service classes (e.g., `CompanyAgreementService`, `CommissionCalculator`). Service errors raised as custom exceptions (e.g., `CompanyAgreementError`) are caught in the route and returned as 400/409.

**Deactivation vs. deletion**: Models use `end_date` (not an `is_active` column) to mark records inactive. `CommissionCompanyAgreement` is the canonical example. Hard-deletes must clear FK references on `Policy.commission_agreement_id` and `PolicyEvent.commission_agreement_id` first.

**Optimistic locking**: On version mismatch return HTTP 409 with `{'error': 'Version conflict', 'current_version': ..., 'provided_version': ...}`. Frontend maps 409 → `VERSION_CONFLICT` in the Axios interceptor (`frontend-new/src/services/api.js`).

**Audit**: Every mutating request should record the operator. Resolve via `app/utils/audit.py:get_operator()` which reads from `X-Operator` header, `X-User`, or `g.current_user.email`.

## Frontend Patterns (PrimeVue — `frontend-primevue/`)

**This is the active frontend.** All new pages and components must use PrimeVue 4 + Tailwind CSS v4. Never introduce Vuetify (`VCard`, `VBtn`, etc.) or new `mdi-*` icons in this frontend.

**API client**: All HTTP calls go through `frontend-primevue/src/services/api.ts` (shared Axios instance). It auto-attaches `Authorization: Bearer <token>` and `X-Operator` on every request. Domain-specific service modules wrap it. Always import `api` from `@/services/api` — never create a second Axios instance.

**Service modules** (one file per domain — always use these, never call `api.get/post` directly from a component):

| File | Domain |
|---|---|
| `accountsApi.ts` | Account CRUD + all shared types (Account, Policy, PolicyEvent, PolicyInsured, AccountMember, and all member types) |
| `membersApi.ts` | Member search, audit, merge, link/unlink |
| `policiesApi.ts` | Policy + event CRUD, issue, actions, insureds |
| `commissionsApi.ts` | Structures, agreements, calculations |
| `documentsApi.ts` | Client document upload/download/merge/scan/import |
| `documentCategoriesApi.ts` | Document category CRUD |
| `budgetApi.ts` | Business receipts, tax summary (these are budget-domain, not client docs) |
| `clientsApi.ts` | **Backward-compat shim only** — re-exports everything from accountsApi + membersApi + policiesApi. Do not add new code here. |

**Why types live in `accountsApi.ts`**: `Account` has `policies?: Policy[]`, `PolicyInsured` has `member?: AccountMember` — all three domains share types. Moving them to `policiesApi.ts` would create circular imports. All types are re-exported from `policiesApi.ts` and `membersApi.ts` for convenience.

**Icons**: Use `pi pi-*` (PrimeIcons) for sidebar nav and PrimeVue component icon props. Use `lucide:*` for inline icons inside page content via `<i class="pi pi-*">` or `<span class="...">`. Never use `mdi-*`.

```vue
<i class="pi pi-pencil" />
<!-- correct (PrimeIcons) -->
<Button icon="pi pi-plus" />
<!-- correct in PrimeVue Button -->
<VIcon icon="mdi-delete" />
<!-- WRONG — no Vuetify here -->
```

**PrimeVue components** — canonical usage:

```vue
<!-- Dialog -->
<Dialog v-model:visible="show" header="Title" :style="{ width: '600px' }" modal>

<!-- Form inputs -->
<InputText v-model="val" class="w-full" />
<Textarea v-model="val" rows="3" class="w-full" />
<Select v-model="val" :options="opts" optionLabel="label" optionValue="value" class="w-full" />
<AutoComplete v-model="val" :suggestions="list" @complete="search" class="w-full" />
<DatePicker v-model="val" dateFormat="yy-mm-dd" class="w-full" />

<!-- Tag severity ONLY: success | info | warn | danger | secondary | contrast -->
<Tag severity="success" value="Active" />

<!-- DataTable -->
<DataTable :value="rows" size="small" paginator :rows="25">
  <Column field="x" header="X"> <template #body="{ data }">...</template> </Column>
</DataTable>

<!-- Buttons -->
<Button label="Save" icon="pi pi-check" />
<Button label="Cancel" severity="secondary" />
<Button icon="pi pi-pencil" text rounded size="small" />
```

**Types**: All shared types live in the domain service file they belong to (e.g., `accountsApi.ts` exports `Account`, `Policy`, `PolicyEvent`). The `types/` folder is empty — do not create a separate types file; export types from the relevant service.

**Stores**: Pinia stores in `frontend-primevue/src/stores/`. Auth state via `useAuthStore()`.

**Toast / Confirm**: Use PrimeVue `useToast()` and `useConfirm()` — already wired up globally in `AppLayout.vue`. Import from `primevue/usetoast` and `primevue/useconfirmdialog`.

**Icons**: **Always use `pi pi-*`** (PrimeIcons) for all icons in the PrimeVue frontend.
Common mappings: `pi-pencil` (edit), `pi-trash` (delete), `pi-plus` (add), `pi-times` (close), `pi-check` (confirm), `pi-eye` (view), `pi-list-check` (activities).

## Legacy Frontend Patterns (`frontend-new/` — reference only)

**API client**: `frontend-new/src/services/api.js`. Domain services like `activitiesApi.ts`, `statementsApi.ts`, etc.

**Icons**: `lucide:*` — do not use in new primevue work.

**Stores**: Pinia stores in `frontend-new/src/stores/`. Auth state (`authStore.user?.is_admin`) gates admin-only UI.

**Views**: Page components live in `frontend-new/src/views/pages/`. Insurance company detail is the pattern file: `views/pages/insurance-companies/_id.vue`.

## Key Data Model Relationships

```
Account → Policy → PolicyEvent
Policy.commission_agreement_id → CommissionCompanyAgreement
PolicyEvent.commission_agreement_id → CommissionCompanyAgreement
CommissionCompanyAgreement → InsuranceCompany + LineOfBusiness + CommissionStructure
Brokerage → Branch → User (writing agent)
CommissionCalculation → PolicyEvent + CommissionStructure
AccountMemberLink → Account + AccountMember (many-to-many with role/relationship)
```

All models are in `models.py` (root). `db` is imported from `app/extensions.py`.

> **Rename note**: The `Client` model was renamed to `Account` (DB table `account`). `Client = Account` alias exists at the bottom of `models.py` for any legacy code. The customer identifier column is still named `client_customer_code` in the DB (migration deferred). All routes use `/accounts/...`.

## Developer Workflows

**Backend dev**:

```bash
source .venv/bin/activate   # Linux/Mac
# or on Windows: .\.venv\Scripts\Activate.ps1
python run.py
# Migrations
export FLASK_APP=run.py
python -m flask db migrate -m "description"
python -m flask db upgrade
# Syntax check a file
python -m py_compile app/api/account.py
```

**Frontend dev**:

```bash
cd frontend-primevue
pnpm install
pnpm dev
# Type check only (no emit)
pnpm run type-check
```

**Docker (production)**:

```powershell
.\build-and-push.ps1        # build images and push to DockerHub
# on server:
docker compose pull && docker compose up -d
```

## Commissions Module

The commissions system calculates how premium income is split between brokerage, branch, and writing agent. It is split across three sub-blueprints registered in `app/api/commissions.py`:

| File | Routes | Purpose |
|---|---|---|
| `app/api/commission_structures.py` | `/commissions/structures/*` | 3-way split definitions (brokerage% + branch% + user% = 100) |
| `app/api/commission_agreements.py` | `/commissions/agreements/*` | Per-insurer, per-LOB rate agreements with `effective_date` / `end_date` |
| `app/api/commission_calculations.py` | `/commissions/calculate`, `/commissions/recalculate`, `/commissions/calculations/*` | Per-event calculation engine + audit records |

**Services** (in `app/services/commissions/`):
- `commission_calculator.py` — `CommissionCalculator` — main engine; `calculate_for_policy_event()`, `recalculate_for_date_range()`, `preview_calculation()`
- `company_agreement_service.py` — `CompanyAgreementService` — agreement CRUD + conflict detection

**Required agreement tiers** (all three must exist or calculation raises `CommissionCalculationError`):
1. `CommissionCompanyAgreement` — insurer rate (matched by company + LOB + transaction type + date + priority)
2. `BrokerageBranchAgreement` — brokerage → branch split
3. `UserCommissionAgreement` — user's % within the branch

**Frontend service**: `commissionsApi.ts` — wraps all structures, agreements, and calculations endpoints.

**Migration routes**: `app/api/migration.py` — bulk reassignment of writing users and agreements.

## Policy Services

Policy business logic lives in `app/services/policy/` (a sub-package):

| File | Class | Purpose |
|---|---|---|
| `policy_lifecycle_service.py` | `PolicyLifecycleService` | Status transitions: issue, cancel, reinstate, renew, reactivate |
| `policy_event_service.py` | `PolicyEventService` | Event creation and validation |
| `policy_event_handler.py` | `PolicyEventHandler` | Post-event side-effects (commission recalc, ledger entries) |
| `ledger_service.py` | — | Commission ledger write operations |

Import directly from the subpackage:
```python
from app.services.policy.policy_lifecycle_service import PolicyLifecycleService
from app.services.policy.policy_event_service import PolicyEventService
```

## Module Documentation

Detailed per-module reference (data model, all routes, frontend files, key workflows) lives in `docs/modules/`:
- [docs/modules/accounts.md](../docs/modules/accounts.md)
- [docs/modules/members.md](../docs/modules/members.md)
- [docs/modules/policies.md](../docs/modules/policies.md)
- [docs/modules/commissions.md](../docs/modules/commissions.md)
- [docs/modules/templates.md](../docs/modules/templates.md)
- [docs/modules/organizations.md](../docs/modules/organizations.md)
- [docs/modules/commercial_application.md](../docs/modules/commercial_application.md)
- [docs/modules/social_content.md](../docs/modules/social_content.md)

When working on a module, **read the doc first** — it contains the exact route list, model field names, and known gaps.

## Commercial Application Wizard

8-step wizard for commercial insurance applications with Word document export. Key files:

- **Frontend**: `frontend-new/src/views/pages/` — `ApplicationWizard.vue` orchestrates `steps/Step1Business.vue` through `Step8Review.vue`
- **Backend**: `app/api/commercial_application.py` + `app/services/document_generator.py` (242+ field mappings to `.docx` template placeholders)
- **Model**: `CommercialApplication` in `models.py` — stores all wizard data as `form_data` JSON + `status` (draft/submitted)
- All generated documents are saved as `Document` records under category "Commercial Application" (ID 25) and accessible via the Document Management System

## Document & Template System

Two distinct but related systems:

**Client Document Storage** (`app/api/document.py`):

- Files stored under `docs/clientdocuments/{customer_code}/{general|policy_id}/{uuid}.ext`
- `Document` model holds metadata; `DocumentCategory` provides 19 seeded categories with `category_type` filter (`client_document`, `tax_document`, `general`)
- Certificates auto-generate and store into this same hierarchy

**Template-Based Generation** (`app/api/template.py` + `app/api/template_management.py`):

- Admins upload `.docx` templates with Jinja2 placeholders; `app/services/template_engine.py` resolves DB field mappings at generation time
- Field mapping config stored in `DocumentTemplate` model; generation audit in `DocumentGenerationLog`
- Frontend wizard: `TemplateUploadDialog.vue` → `FieldMappingDialog.vue` → `GenerateDocumentDialog.vue`

**System Settings** (`app/api/system_settings.py`): 30+ runtime settings (paths, category names, pagination) stored in `SystemSettings` model with in-memory caching — use `SettingsService` instead of hardcoding paths or config values.

## Statements

`app/api/statements.py` (`/api/statements/*`) manages insurer commission statements:

- **Models**: `InsurerStatement` → `StatementItem` (individual line items per policy event)
- **Service**: `app/services/statement_service.py` handles reconciliation between statement items and `CommissionCalculation` ledger entries
- **Frontend service**: `frontend-primevue/src/services/` — not yet implemented; statements UI is planned

## frontend-primevue Typography Standard (MANDATORY — apply to every page)

Stack: Vue 3 + PrimeVue 4 + Tailwind CSS v4. Base font: Inter, 15px root. All new pages in `frontend-primevue/src/pages/` MUST follow these rules exactly.

### Page titles

| Element          | Classes                                      |
| ---------------- | -------------------------------------------- |
| List page `h2`   | `text-xl font-semibold text-surface-900 m-0` |
| Detail page `h2` | `text-2xl font-bold text-surface-900 m-0`    |
| Page subtitle    | `text-sm text-surface-500 m-0 mt-0.5`        |

### Cards

| Element                   | Classes                                                           |
| ------------------------- | ----------------------------------------------------------------- |
| Card `#title` slot span   | `text-sm font-semibold text-surface-500 uppercase tracking-wider` |
| Card title auxiliary note | `text-xs text-surface-400 font-normal ml-2`                       |

### KPI / stat cards

| Element      | Classes                                            |
| ------------ | -------------------------------------------------- |
| KPI label    | `text-xs uppercase tracking-wide text-surface-400` |
| KPI value    | `text-2xl font-bold` + semantic color              |
| KPI sub-note | `text-xs text-surface-400`                         |

Semantic KPI colors: `text-primary` (commission/total), `text-emerald-600` (new business), `text-blue-600` (renewals), `text-surface-700` (neutral counts).

### Table cells (`DataTable size="small"`)

| Role                                          | Classes                                  |
| --------------------------------------------- | ---------------------------------------- |
| Primary identifier (policy #, name, filename) | `text-sm font-semibold text-surface-900` |
| Standard body data (dates, LOB, insurer)      | `text-sm text-surface-700`               |
| Secondary / descriptor (type, category)       | `text-sm text-surface-500`               |
| Currency — neutral (premium)                  | `text-sm font-semibold text-surface-900` |
| Currency — commission / total                 | `text-sm font-semibold text-primary`     |
| Currency — new business                       | `text-sm font-semibold text-emerald-700` |
| Currency — renewals                           | `text-sm font-semibold text-blue-700`    |
| Count / integer                               | `text-sm text-surface-700`               |
| Percentage                                    | `text-sm text-surface-500`               |
| Empty / null placeholder                      | `text-surface-300` (—)                   |

### Sub-tables (expanded rows / drawers)

Apply `class="text-xs"` on the DataTable. Cell content uses color classes only (no explicit size):

- Primary: `font-semibold text-surface-900`
- Body: `text-surface-700`
- Muted: `text-surface-500`

### Other elements

- Form field labels: `text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1`
- Toggle / checkbox labels: `text-sm text-surface-700`
- Helper / muted text: `text-sm text-surface-500`
- Links in tables: `text-primary hover:underline`

### Hard rules — NEVER violate

- **NEVER** use `font-mono` for policy numbers or codes in main tables — use `font-semibold text-surface-900`
- **NEVER** leave a `<Column>` without a `#body` template when the cell needs styling
- **NEVER** use `font-medium` for currency — always `font-semibold`
- **NEVER** use `text-surface-600` for body text — use `text-surface-700`
- **NEVER** mix `text-xs` and `text-sm` sizing within the same main-table row

## Pre-Push CI Sync Checklist (Always Enforce)

- **After any edit to `app/routers/**` or `app/schemas/**`:** Run `pnpm --dir frontend-primevue run api:types` and `pnpm --dir frontend-primevue run api:types:check` so `frontend-primevue/openapi.json` and `frontend-primevue/src/api/generated/schema.d.ts` stay in sync (`tests/test_asgi_strangler.py` fails CI on any drift).
- **After any edit to `app/models/**` or `migrations/versions/**`:** Run `.venv/bin/python -m tests.check_migrations` against the local test DB and verify `ORM/schema drift operations: 0`.
- **After backend edits:** Run `.venv/bin/ruff check --select E9,F63,F7,F82 app/ tests/ scripts/run_migrations.py` plus affected pytest suites (and `tests/test_asgi_strangler.py` / `tests/test_auth.py` when touching routes, schemas, or auth).
- **After frontend or OpenAPI edits:** Run `pnpm --dir frontend-primevue run type-check` and affected Vitest suites before finishing.


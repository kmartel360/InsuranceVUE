# Copilot Instructions — Insurance Client Management

## Architecture Overview

Full-stack insurance broker management system:
- **Backend**: Flask 3 app factory (`app/create_app()`) + SQLAlchemy + PostgreSQL. All models live in **`models.py`** (root), not `app/`. Run with `python run.py` (port 5000).
- **Frontend**: Vue 3 + Vuetify 3 (Materio theme) + TypeScript in `frontend-new/`. Dev server via `pnpm dev`.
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

## Frontend Patterns

**API client**: All HTTP calls go through the shared Axios instance in `frontend-new/src/services/api.js` (JS) or `api.ts` (TS). It auto-attaches `Authorization: Bearer <token>` and `X-Operator` on every request. Domain-specific service modules wrap it: `commissionsApi.ts`, `statementsApi.ts`, etc.

**Icons**: **Always use Lucide icons** (`lucide:*`). Never use `mdi-*` for new code. Older components may still have `ri-*` (Remix) icons — migrate to Lucide when touching those components.
```vue
<VIcon icon="lucide:trash-2" />   <!-- correct -->
<VIcon icon="mdi-delete" />        <!-- wrong -->
```
Common mappings: `lucide:pencil` (edit), `lucide:trash-2` (delete), `lucide:plus` (add), `lucide:x` (close), `lucide:check` (confirm), `lucide:eye` (view).

**Stores**: Pinia stores in `frontend-new/src/stores/`. Auth state (`authStore.user?.is_admin`) gates admin-only UI.

**Views**: Page components live in `frontend-new/src/views/pages/`. Insurance company detail is the pattern file: `views/pages/insurance-companies/_id.vue`.

## Key Data Model Relationships

```
Client → Policy → PolicyEvent
Policy.commission_agreement_id → CommissionCompanyAgreement
PolicyEvent.commission_agreement_id → CommissionCompanyAgreement
CommissionCompanyAgreement → InsuranceCompany + LineOfBusiness + CommissionStructure
Brokerage → Branch → User (writing agent)
CommissionCalculation → PolicyEvent + CommissionStructure
```

All models are in `models.py` (root). `db` is imported from `app/extensions.py`.

## Developer Workflows

**Backend dev**:
```powershell
.\.venv\Scripts\Activate.ps1
python run.py
# Migrations
$env:FLASK_APP = 'run.py'
python -m flask db migrate -m "description"
python -m flask db upgrade
# Syntax check a file
.\.venv\Scripts\python.exe -m py_compile app/api/commissions.py
```

**Frontend dev**:
```powershell
cd frontend-new
pnpm install
pnpm dev
```

**Docker (production)**:
```powershell
.\build-and-push.ps1        # build images and push to DockerHub
# on server:
docker compose pull && docker compose up -d
```

## Commissions System (most complex domain)

`app/api/commissions.py` (~1100 lines) owns structures, calculations, and company agreements. Sub-domains:
- **CommissionStructure**: percentage split (brokerage / branch / user must total 100%)
- **CommissionCompanyAgreement**: per-insurer, per-LOB rate agreements with `effective_date` / `end_date`
- **CommissionCalculation**: per-PolicyEvent ledger entries
- **Migration routes**: `app/api/migration.py` — bulk reassignment of writing users and agreements

`app/services/commission_calculator.py` and `app/services/company_agreement_service.py` hold all calculation/agreement logic. API routes in `commissions.py` delegate to these services.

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
- **Frontend service**: `frontend-new/src/services/statementsApi.ts`

## frontend-primevue Typography Standard (MANDATORY — apply to every page)

Stack: Vue 3 + PrimeVue 4 + Tailwind CSS v4. Base font: Inter, 15px root. All new pages in `frontend-primevue/src/pages/` MUST follow these rules exactly.

### Page titles
| Element | Classes |
|---|---|
| List page `h2` | `text-xl font-semibold text-surface-900 m-0` |
| Detail page `h2` | `text-2xl font-bold text-surface-900 m-0` |
| Page subtitle | `text-sm text-surface-500 m-0 mt-0.5` |

### Cards
| Element | Classes |
|---|---|
| Card `#title` slot span | `text-sm font-semibold text-surface-500 uppercase tracking-wider` |
| Card title auxiliary note | `text-xs text-surface-400 font-normal ml-2` |

### KPI / stat cards
| Element | Classes |
|---|---|
| KPI label | `text-xs uppercase tracking-wide text-surface-400` |
| KPI value | `text-2xl font-bold` + semantic color |
| KPI sub-note | `text-xs text-surface-400` |

Semantic KPI colors: `text-primary` (commission/total), `text-emerald-600` (new business), `text-blue-600` (renewals), `text-surface-700` (neutral counts).

### Table cells (`DataTable size="small"`)
| Role | Classes |
|---|---|
| Primary identifier (policy #, name, filename) | `text-sm font-semibold text-surface-900` |
| Standard body data (dates, LOB, insurer) | `text-sm text-surface-700` |
| Secondary / descriptor (type, category) | `text-sm text-surface-500` |
| Currency — neutral (premium) | `text-sm font-semibold text-surface-900` |
| Currency — commission / total | `text-sm font-semibold text-primary` |
| Currency — new business | `text-sm font-semibold text-emerald-700` |
| Currency — renewals | `text-sm font-semibold text-blue-700` |
| Count / integer | `text-sm text-surface-700` |
| Percentage | `text-sm text-surface-500` |
| Empty / null placeholder | `text-surface-300` (—) |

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

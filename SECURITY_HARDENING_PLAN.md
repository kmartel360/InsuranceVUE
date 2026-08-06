# Security Hardening Plan

Last audited: 2026-08-06

---

## Already Done ✅

These are fully implemented — do not re-do.

| Area | Status |
|---|---|
| JWT tokens — httpOnly cookies, short-lived, rotation, blacklist | ✅ |
| CSRF — double-submit pattern, enforced on all mutating API requests | ✅ |
| CORS — explicit origin whitelist, no wildcard, separate dev/prod configs | ✅ |
| SQL injection — 100% SQLAlchemy ORM, no raw string queries | ✅ |
| Path traversal — `.relative_to(safe_base)` guard on all file serving | ✅ |
| Admin routes — consistent `require_admin()` on all admin endpoints | ✅ |
| Security headers — HSTS, CSP, X-Frame-Options, Permissions-Policy, Referrer-Policy | ✅ |
| Secret key — required in production, hard-fail if missing or default | ✅ |
| File type whitelist — extension allowlist on uploads | ✅ |
| API docs — Swagger/OpenAPI endpoint gated behind admin auth | ✅ |
| Places proxy — auth guard added (commit 7d896afc) | ✅ |
| Password endpoints — rate-limited (commit 7d896afc) | ✅ |
| UserSchema — explicit `exclude = ('password',)` (commit 7d896afc) | ✅ |
| MAX_CONTENT_LENGTH — 10 MB cap on request body | ✅ |
| Password hashing — Werkzeug bcrypt, constant-time comparison | ✅ |
| Cookie security — `Secure`, `HttpOnly`, `SameSite=Strict` in production | ✅ |

---

## Open Items

### HIGH — Do Soon

#### 1. Marshmallow Validation (86+ routes)
**Risk:** Inconsistent validation creates gaps where malformed data can reach the DB.
**See:** Marshmallow Validation Plan section below — full phased breakdown.

#### 2. Pagination Enforcement on List Endpoints
**Risk:** A compromised account can dump the entire client/policy database in one request.
**Fix:** Cap `per_page` at a sane maximum (e.g. 500) server-side on all paginated list routes.
**Files:** `app/api/client.py`, `app/api/commissions.py`, `app/api/statements.py`

### MEDIUM — Hardening

#### 3. Replace `print()` with Structured Logging — `document_generator.py`
**Risk:** Dozens of `print(f"DEBUG: ...")` calls in production. Pollutes logs, can leak document structure and template field values to stdout.
**Fix:** Replace all with `logger = logging.getLogger(__name__)` / `logger.debug(...)`.
**File:** `app/services/document_generator.py`

#### 4. Audit Logging Consistency
**Risk:** `create_audit_log()` exists but is inconsistently applied. No full trail of who changed what on Policies, Clients, CommissionCalculations, or file downloads.
**Fix:** Apply `create_audit_log()` to all write operations on core models. Consider a `before_request` + `after_request` pair that auto-logs actor + endpoint + method for all non-GET API calls.

#### 5. OAuth State Token Failure Logging
**Risk:** Failed OAuth state validations are silently swallowed — no visibility into probing attempts.
**Fix:** Add `logger.warning(f'OAuth state token validation failed: {e}')` in the except block.
**File:** `app/api/google_calendar.py`

### LOW — Polish

#### 6. `security.txt`
Add `/.well-known/security.txt` with a responsible disclosure contact email.
Standard for public-facing web apps; tools like Shodan check for it.

#### 7. CSP `unsafe-inline` / `unsafe-eval`
Required by Vue 3 runtime compiler. Acceptable for now.
**Future:** Migrate to build-time compilation to enable a stricter CSP without `unsafe-inline`.

---

## Marshmallow Validation Plan

### Background

The project already has 50+ schemas defined in `app/api/schemas.py`. The problem is adoption — ~86 POST/PUT/PATCH routes bypass them and use manual `if not data.get(...)` checks instead.

**Wrong pattern (current):**
```python
data = request.get_json() or {}
if not data.get('insurance_company_id'):
    return jsonify({'error': 'insurance_company_id is required'}), 400
if not data.get('statement_month'):
    return jsonify({'error': 'statement_month is required'}), 400
```

**Correct pattern (target):**
```python
try:
    data = InsurerStatementSchema().load(request.get_json())
except ValidationError as err:
    return jsonify({'error': 'Validation failed', 'details': err.messages}), 422
```

---

### Phase 1 — Core Business Logic (High Risk, ~20 routes)

These touch money and commissions — highest correctness value.

#### Commission System (13 routes) — 3 new schemas needed
| File | Route | Schema Needed | Status |
|---|---|---|---|
| `app/api/commissions.py` | POST /structures | `CommissionStructureInputSchema` | ❌ Create |
| `app/api/commissions.py` | PUT /structures/<id> | `CommissionStructureInputSchema` (partial) | ❌ Create |
| `app/api/commissions.py` | POST /structures/preview | `CommissionStructureInputSchema` | ❌ Create |
| `app/api/commissions.py` | POST /agreements | `CommissionAgreementInputSchema` | ❌ Create |
| `app/api/commissions.py` | PUT /agreements/<id> | `CommissionAgreementInputSchema` (partial) | ❌ Create |
| `app/api/commissions.py` | PUT /agreements/<id>/end | `EndAgreementSchema` | ❌ Create |
| `app/api/commissions.py` | POST /agreements/conflicts | `CommissionAgreementInputSchema` | reuse |
| `app/api/commissions.py` | POST /calculate | `CalculationRequestSchema` | ❌ Create |
| `app/api/commissions.py` | POST /recalculate | `CalculationRequestSchema` | reuse |

**New schemas to add to `schemas.py`:**
- `CommissionStructureInputSchema` — code, name, brokerage_pct, branch_pct, user_pct (must sum to 100)
- `CommissionAgreementInputSchema` — insurance_company_id, lob_id, structure_id, effective_date, rate
- `CalculationRequestSchema` — policy_event_id, optional override fields

#### Statements (7 routes) — 2 new schemas needed
| File | Route | Schema Needed | Status |
|---|---|---|---|
| `app/api/statements.py` | POST / | `InsurerStatementInputSchema` | ❌ Create |
| `app/api/statements.py` | POST /<id>/items | `StatementItemInputSchema` | ❌ Create |
| `app/api/statements.py` | PATCH /<id>/items/<item_id> | `StatementItemInputSchema` (partial) | reuse |
| `app/api/statements.py` | POST /<id>/items/<item_id>/match | `MatchRequestSchema` | ❌ Create |
| `app/api/statements.py` | POST /<id>/reconcile | `ReconcileRequestSchema` | ❌ Create |

---

### Phase 2 — User & Auth Routes (~18 routes)

Lower risk but high visibility — these are login, password change, user management.

#### Authentication (5 routes) — schemas.py already has `UserSchema`; need input schemas
| File | Route | Schema Needed | Status |
|---|---|---|---|
| `app/auth.py` | POST /login | `LoginSchema` | ❌ Create |
| `app/auth.py` | POST /forgot-password | `ForgotPasswordSchema` | ❌ Create |
| `app/auth.py` | POST /reset-password | `ResetPasswordSchema` | ❌ Create |

**New schemas:**
- `LoginSchema` — email (validate.Email), password (required)
- `ForgotPasswordSchema` — email (validate.Email)
- `ResetPasswordSchema` — token (required), new_password (min 12, strength rules)

#### User Management (6 routes)
| File | Route | Schema Needed | Status |
|---|---|---|---|
| `app/api/user_management.py` | POST / | `UserCreateSchema` | ❌ Create |
| `app/api/user_management.py` | PUT /<id> | `UserSchema` (partial) | exists |
| `app/api/user_management.py` | POST /<id>/reset-password | `AdminResetPasswordSchema` | ❌ Create |
| `app/api/user.py` | PUT /users/<id> | `UserSchema` (partial) | exists |
| `app/api/user.py` | POST /users/me/change-password | `ChangePasswordSchema` | ❌ Create |

#### Organizations (5 routes)
| File | Route | Schema Needed | Status |
|---|---|---|---|
| `app/api/organizations.py` | POST /branches | `BranchSchema` | ❌ Create |
| `app/api/organizations.py` | PUT /branches/<id> | `BranchSchema` (partial) | reuse |
| `app/api/organizations.py` | POST /branches/.../agreements/* | `BranchAgreementSchema` | ❌ Create |

---

### Phase 3 — Document & Template Routes (~30 routes)

Lower risk (no financial data), but document uploads and template generation touch the filesystem.

#### Documents (5 routes)
| File | Route | Schema Needed | Status |
|---|---|---|---|
| `app/api/document.py` | POST /document-categories | `DocumentCategorySchema` | exists |
| `app/api/document.py` | PUT /document-categories/<id> | `DocumentCategorySchema` (partial) | exists |
| `app/api/document.py` | POST /documents/<id>/reassign | `DocumentReassignSchema` | ❌ Create |
| `app/api/document.py` | POST /documents/merge | `DocumentMergeSchema` | ❌ Create |

#### Commercial Applications (4 routes) — schema already exists, just not used
| File | Route | Schema | Status |
|---|---|---|---|
| `app/api/commercial_application.py` | POST / | `CommercialApplicationSchema` | exists, unused |
| `app/api/commercial_application.py` | PUT /<id> | `CommercialApplicationSchema` (partial) | exists, unused |

#### System Settings (2 routes)
| File | Route | Schema | Status |
|---|---|---|---|
| `app/api/system_settings.py` | PUT /system-settings/<id> | `SystemSettingsSchema` | exists, unused |

#### Template Management (17 routes)
| File | Route | Schema Needed |
|---|---|---|
| `app/api/template.py` | POST /document-templates/upload | `DocumentTemplateSchema` (exists, unused) |
| `app/api/template.py` | PUT /document-templates/<id> | same |
| `app/api/template.py` | POST /.../field-mappings | `FieldMappingSchema` — ❌ Create |
| `app/api/template_management.py` | POST /section-library (×3) | `SectionSchema` — ❌ Create |
| `app/api/template_management.py` | POST /components (×3) | `ComponentSchema` — ❌ Create |
| `app/api/template_management.py` | POST /coverages (×3) | `CoverageSchema` — ❌ Create |

---

### Phase 4 — Migration Routes (~7 routes)

Admin-only operations, already gated behind admin auth. Lower urgency.

| File | Route | Schema Needed |
|---|---|---|
| `app/api/migration.py` | POST /assign-user | `MigrationAssignSchema` |
| `app/api/migration.py` | PATCH /policy/<id>/lob | `PolicyLobSchema` |
| `app/api/migration.py` | POST /assign-agreements | `MigrationAssignSchema` |
| `app/api/migration.py` | POST /recalculate-commissions | `RecalcRequestSchema` |

---

### New Schemas Summary (schemas to add to `app/api/schemas.py`)

| Schema | Phase |
|---|---|
| `CommissionStructureInputSchema` | 1 |
| `CommissionAgreementInputSchema` | 1 |
| `CalculationRequestSchema` | 1 |
| `InsurerStatementInputSchema` | 1 |
| `StatementItemInputSchema` | 1 |
| `MatchRequestSchema` | 1 |
| `ReconcileRequestSchema` | 1 |
| `LoginSchema` | 2 |
| `ForgotPasswordSchema` | 2 |
| `ResetPasswordSchema` | 2 |
| `ChangePasswordSchema` | 2 |
| `UserCreateSchema` | 2 |
| `AdminResetPasswordSchema` | 2 |
| `BranchSchema` | 2 |
| `BranchAgreementSchema` | 2 |
| `DocumentReassignSchema` | 3 |
| `DocumentMergeSchema` | 3 |
| `FieldMappingSchema` | 3 |
| `SectionSchema` | 3 |
| `ComponentSchema` | 3 |
| `CoverageSchema` | 3 |

---

### Cross-Field Validation to Add

Some schemas need `@validates_schema` decorators for business rules:

- `CommissionStructureInputSchema` — `brokerage_pct + branch_pct + user_pct == 100`
- `CommissionAgreementInputSchema` — `effective_date < end_date` (if end_date provided)
- `ResetPasswordSchema` — password strength (uppercase, lowercase, number, min 12 chars)
- `InsurerStatementInputSchema` — `statement_month` is 1–12, `statement_year` is reasonable range

---

### Effort Estimate

| Phase | Routes | New Schemas | Estimated Effort |
|---|---|---|---|
| Phase 1 — Commissions + Statements | ~20 | 7 | Medium |
| Phase 2 — Users + Auth + Orgs | ~18 | 9 | Medium |
| Phase 3 — Docs + Templates + Commercial | ~30 | 6 | Large |
| Phase 4 — Migration | ~7 | 4 | Small |
| **Total** | **~75** | **26** | — |

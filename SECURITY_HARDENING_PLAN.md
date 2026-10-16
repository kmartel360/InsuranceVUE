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
**Status (re-audited 2026-10-16):** This plan was stale — Phases 1 and 2 (Commissions, Statements,
Auth, User Management, Organizations — ~38 routes) were already fully migrated to Marshmallow
schemas in a prior pass, not reflected here. Re-audited the whole `app/api/` tree for routes still
doing manual `if not data.get(...)` / `request.get_json() or {}` validation instead of a schema.
Fixed this session:
- `app/api/auto_policy/changes.py` — `commit_change`, `update_change`, `record_transaction` → new
  `ChangeLogCommitSchema` / `ChangeLogTransactionSchema` (shared, see below)
- `app/api/commercial_coverage_v2/changes.py` — `commit_change` → `ChangeLogCommitSchema`
- `app/api/home_policy/changes.py` — `commit_change` → `ChangeLogCommitSchema`
- `app/api/auto_policy/policies.py` — `create_policy` → new `AutoPolicyCreateSchema`
- `app/api/auto_policy/drivers.py` — `add_driver` → new `AutoDriverCreateSchema`
- `app/api/auto_policy/vehicles.py` — `add_vehicle` → new `AutoVehicleCreateSchema`
- `app/api/system_settings.py` — `update_system_setting` → new `SystemSettingValueSchema`

**Remaining (lower priority — multipart/form-data uploads, not JSON bodies):**
**Status: DONE (2026-10-16).** Fixed the remaining multipart/form-data and JSON gaps:
- `app/api/document.py` — `upload_client_document` → new `ClientDocumentUploadSchema`
  (validates `request.form.to_dict()`)
- `app/api/document_templates.py` — `upload_template` → new `CommAppDocumentTemplateUploadSchema`
- `app/api/template.py` — `upload_document_template` → new `DocumentTemplateUploadSchema`;
  `suggest_field_mappings` (JSON body, not form-data — was mislabeled as multipart in the original
  audit) → new `SuggestFieldMappingsSchema`
- `app/api/commapp_signoffs.py` — `create_signoff` → new `CommAppSignOffCreateSchema`

All of `app/api/` is now on Marshmallow schema validation for every mutating route.


#### 2. Pagination Enforcement on List Endpoints
**Status: DONE (2026-10-16).** Audited every `per_page`/`limit` usage across `app/api/` — all list
endpoints already capped `per_page` server-side (100–500 ceiling) except two, now fixed:
- `app/api/auto_policy/policies.py` — `list_policies` had no cap at all → capped at 500
- `app/api/system_settings.py` — `get_system_settings` had no cap at all → capped at 500
  (admin-only route, lower exposure, but same pattern)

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

### INFRASTRUCTURE / ENHANCEMENTS — raised 2026-10-15

#### 8. Postgres version — dev/prod mismatch, upgrade candidate
**Finding:** `docker-compose.yml` pins `postgres:15-alpine` for production, but the local dev
Postgres (native install, `localhost:5432`) is already **16.15**. Checked all 11 migration files
for version-pinned syntax (`postgresql.JSONB/ARRAY/ENUM`, `GENERATED ALWAYS`, custom `server_default`
expressions) — nothing found that would block an upgrade; only portable `now()`/`CURRENT_TIMESTAMP`
defaults and standard column types are used.
**Risk:** Low (not a vulnerability) but dev/prod parity gap can mask version-specific bugs, and
Postgres 15 is the oldest still-supported major version (EOL Nov 2027) — 16 or 17 gets newer
query planner improvements and security patches with no code changes required here.
**Recommendation:** Bump `docker-compose.yml`'s `db` image to `postgres:16-alpine` (matches current
dev) or `postgres:17-alpine`, dump/restore (or `pg_upgrade`) the existing volume, verify
`python -m flask db upgrade` runs clean against the new version before cutting over production.
**Status:** Recommendation only — not applied. Confirm with user before touching the production
image tag or volume (hard to reverse without a tested backup/restore rehearsal first).

#### 9. OAuth / "Sign in with Google" as an auth option
**Context:** The app already has `google-auth-oauthlib` + `google-api-python-client` wired up for
per-user Google Calendar/Contacts sync (`app/api/google_calendar.py`, `app/api/google_contacts.py`),
so the OAuth plumbing (token exchange, refresh, per-user token storage on `User`) already exists in
the codebase — adding a login-with-Google option is an extension of an existing pattern, not new
infrastructure.
**Risk/benefit:** Current login is email + Argon2 password + JWT (solid). Adding Google OAuth as an
*additional* login method removes password-reuse/phishing risk for users who opt in, without forcing
a migration off the existing password flow (self-registration is already disabled — admin-provisioned
accounts could still link a Google identity after the fact).
**Recommendation:** Scope as a Phase 1 (Auth) follow-up: add a `google_sub` / `google_email` column on
`User` (or a small `UserIdentity` table if other providers get added later), a new
`/api/auth/google/callback` route reusing the existing OAuth helper code, and a frontend "Sign in with
Google" button next to the existing login form. Keep password login as-is — this is additive, not a
replacement.
**Status:** Not started — needs your sign-off on scope (login-only vs. also replacing the Calendar-only
OAuth scopes) before any code is written.

#### 10. Postgres 16/17/18 features worth adopting
**Context:** Builds on #8's version-upgrade recommendation — once off Postgres 15, these are concrete,
low-risk wins specific to patterns already in this codebase (not speculative "nice to have" features).

**JSONB over JSON (PG16+, but applies today).** `models.py` has 60+ `db.Column(db.JSON, ...)` columns
(e.g. `Account.phones`/`emails`/`addresses`, `AccountMember.phones`/`emails`, `CommissionStructure.tiers`,
`DocumentTemplate.field_mappings`, every `*_event.change_summary`/`before_state`/`after_state` audit
snapshot). Flask-SQLAlchemy's `db.JSON` maps to Postgres's plain `json` type, which stores an exact text
copy and re-parses on every read — `jsonb` stores a decomposed binary form that's faster to query and
supports `@>`/`?`/GIN-indexed containment lookups. Swapping the column type (`ALTER COLUMN ... TYPE
jsonb USING col::jsonb`) is a safe, reversible migration with no application code changes required
(psycopg2/SQLAlchemy serialize Python dicts/lists identically either way).
**Recommendation:** New migration converting the `db.JSON` columns to `postgresql.JSONB`, prioritizing
the ones actually queried/filtered on (if any use `cast`/`->>`/`contains()` today) over pure
write-once audit-trail columns.

**`MERGE` with `RETURNING` (PG17).** Several services do manual "query, check exists, then
insert-or-update" (e.g. `document_generator.py`'s `_get_or_create_document_category()`,
`statement_service.py`'s reconciliation lookup, `policy_event_handler.py`'s newer-term/renewal lookups).
PG17's `MERGE ... RETURNING` lets a single statement do the lookup + conditional insert/update + give
back the resulting row, replacing two round-trips with one and removing the race window between the
`SELECT` and the subsequent `INSERT`/`UPDATE` under concurrent requests. SQLAlchemy 2.0 doesn't have a
`Merge` construct yet, so this would need raw `sa.text()` for the specific hot paths it's applied to —
not a wholesale rewrite.

**Virtual generated columns (PG18, default storage mode).** Computed/derived fields that are currently
calculated in Python on every read (e.g. anything deriving a display value from `phones`/`emails` JSON,
or a policy's current status derived from its latest `PolicyEvent`) could become `GENERATED ALWAYS AS
(...) VIRTUAL` columns — computed on read at the Postgres level with zero storage cost, keeping the
derivation logic colocated with the schema instead of scattered across service methods. Worth a second
pass once PG18 is the deployed version; not urgent.

**`uuidv7()` (PG18).** If any new tables are added that currently use integer PKs with `created_at`
columns, `uuidv7()` generates time-ordered UUIDs — index-friendly (unlike random `uuid_generate_v4()`)
while still being globally unique, useful if client-generated/offline-created IDs are ever needed
(e.g. the Capacitor/Android app in `frontend-primevue/android/` doing offline writes before sync).
**Status:** Research only — not applied. JSONB conversion is the most actionable/lowest-risk item here;
do that first as its own migration once #8's version bump lands, independent of the others.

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

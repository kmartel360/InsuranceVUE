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

#### 3. Replace `print()` with Structured Logging
**Status: DONE (2026-10-16).** `app/services/document_generator.py` (now a shim for
`app/services/documents/document_generator.py`) had no actual `print()` calls left — that part of
the plan was stale. Re-audited all of `app/` for real runtime `print(` calls (excluding
`Blueprint(`/docstring `>>> print(...)` examples) and found the actual offenders in `app/auth.py`'s
global JWT auth middleware (lines ~718, ~729) — replaced both with `logger.debug(...)` (a `logger`
was already defined in that module).
**File:** `app/auth.py`

#### 4. Audit Logging Consistency
**Status: DONE (2026-10-16).** Manually instrumenting every write route (17 existing
`create_audit_log()` calls across 5 files vs. dozens of mutating routes) was too large/risky for
this pass, so implemented the plan's own suggested fallback: a global `after_request` hook
(`log_api_mutation`, in `app/__init__.py`) that writes a baseline `AuditLog` row
(`entity_type='api_request'`, `entity_id=<path>`, `operation=<http method>`,
`note='status=<code>'`) for every non-GET `/api/*` request, regardless of whether the route itself
calls `create_audit_log()`. Wrapped in try/except with rollback so a logging failure never breaks
the actual response. This guarantees a who/what/when/result trail for every mutation; routes with
existing entity-specific `create_audit_log()` calls still get those too (richer detail, not
replaced).
**File:** `app/__init__.py`

#### 5. OAuth State Token Failure Logging
**Status: DONE (2026-10-16).** Added `logger.warning(f'OAuth state token validation failed: {e}')`
in `_verify_state_token`'s except block.
**File:** `app/api/google_calendar.py`

### LOW — Polish

#### 6. `security.txt`
**Status: DONE — already existed, fixed a spec gap (2026-10-16).** `/.well-known/security.txt` was
already implemented (`app/views.py`'s `security_txt()` route) — plan was stale. RFC 9116 requires an
`Expires` field, which was missing; added it. Also removed the `Policy:` line, which pointed back at
the security.txt file itself rather than an actual separate policy document.

#### 7. CSP `unsafe-inline` / `unsafe-eval`
**Status: DONE (2026-10-16).** The plan's framing was inaccurate — "required by Vue 3's runtime
compiler" doesn't apply here: Vite precompiles all `.vue` templates to render functions at build
time (no runtime compiler in the bundle). Re-investigated both CSP enforcement points in this repo:

- **The actual Vue/PrimeVue SPA** is served by **nginx** (`frontend-primevue/nginx.conf`), which had
  **no CSP header at all** — a bigger gap than the plan described. Root causes of the unsafe
  directives, once a CSP was added:
  - `script-src 'unsafe-eval'` — only needed because of one `new Function(...)` call in
    `ComponentEditorPage.vue` (an admin-only "paste JS, convert to JSON" utility). Replaced with the
    `json5` library (pure parser, no eval) — removed `unsafe-eval` entirely.
  - `script-src 'unsafe-inline'` — only needed because of an inline bootstrap `<script>` block +
    inline `onerror` attribute in `index.html`. Moved both into an external
    `public/config-bootstrap.js` — removed `unsafe-inline` from script-src entirely.
  - `style-src 'unsafe-inline'` — **kept**. PrimeVue v4's theming engine injects `<style>` tags at
    runtime with no CSP nonce support; no safe way to remove this without a PrimeVue-level change.
  - Added the now-tightened CSP header to `nginx.conf` (previously missing): `script-src 'self'`
    (no unsafe-*), `style-src 'self' 'unsafe-inline' https://fonts.googleapis.com`, plus
    `font-src`/`img-src`/`connect-src`/`frame-ancestors`/`object-src`/`base-uri`. Verified syntax with
    `nginx -t` in a throwaway container.
- **Flask's own CSP** (`app/__init__.py`, `add_security_headers`) only applies to Flask-rendered
  pages (Flask-Admin, Swagger/apidocs) — unrelated to the SPA. Removed `'unsafe-eval'` (nothing
  Flask serves needs it); kept `'unsafe-inline'` on script-src since Flask-Admin/Swagger UI may still
  use inline widget-init scripts — not verified safe to remove without testing those admin tools
  directly.

### INFRASTRUCTURE / ENHANCEMENTS — raised 2026-10-15

#### 8. Postgres version — dev/prod mismatch, upgrade candidate
**Finding:** `docker-compose.yml` pins `postgres:15-alpine` for production, but the local dev
Postgres (native install, `localhost:5432`) is already **16.15**. (Correction: an earlier pass through
this item claimed "11 migration files" were checked — the repo actually has **137** migration files;
none use version-pinned Postgres syntax that would block an upgrade, only portable `now()`/
`CURRENT_TIMESTAMP` defaults and standard column types.)
**Risk:** Low (not a vulnerability) but dev/prod parity gap can mask version-specific bugs, and
Postgres 15 is the oldest still-supported major version (EOL Nov 2027) — 18 gets newer query planner
improvements and security patches with no application code changes required.
**Validation performed (2026-10-16):** Took a full `pg_dump` of the real dev database (76 tables) from
the native Postgres 16.15 instance and restored it into a disposable `postgres:18-alpine` Docker
container. Result: zero errors, 76/76 tables present, identical `alembic_version` (`484a5d03c9cd`)
before and after restore — confirming the dump/restore path is clean and no pending migrations would
need to run post-cutover. (Separately noted, not a PG18 issue: running `flask db upgrade` from a
*truly empty* database fails on the very first migration — `add_category_type_field` — because it
`ALTER`s a table that predates the Alembic history, i.e. this repo's migration chain assumes a
baseline schema already exists; this is a pre-existing bootstrap quirk unrelated to the Postgres
version and is why `init_postgres_db.py` has a `db.create_all()` fallback. Out of scope here since
production upgrades via dump/restore, not fresh migration.)
**Also found & fixed while implementing this item:** `docker-compose.yml`'s `db` service bind-mounted
`./init_db.sql:/docker-entrypoint-initdb.d/init_db.sql`, but `init_db.sql` does not exist anywhere in
the repo. This is harmless today only because the existing `postgres_data` volume is already
initialized (Postgres skips `/docker-entrypoint-initdb.d` entirely once the data directory is
non-empty) — but it would have broken first-time initialization of the new PG18 volume (Docker
silently bind-mounts a directory in place of the missing file, and Postgres's entrypoint would then
try to `psql -f` that directory and fail). Removed the mount; schema is already fully managed by
`run_migrations.py` in `docker-entrypoint.sh` at backend container startup, so this mount was
vestigial.
**Recommendation:** ~~Bump `docker-compose.yml`'s `db` image to `postgres:16-alpine` or
`postgres:17-alpine`~~ → done, targeting Postgres 18 directly per your direction.
**Status:** DONE (tooling + config). `docker-compose.yml` now pins `postgres:18-alpine` with a new
`postgres_data_pg18` volume (old `postgres_data` left in place as a rollback point); added
`scripts/postgres18_upgrade.sh` (automates dump → stop → start-new-volume → restore → bring-up, with
a sanity check on the dump and an explicit confirmation prompt); documented the procedure and
rollback steps in `DOCKER_DEPLOYMENT.md`. **The script has NOT been run against production** — per
your own stated caution, the actual production cutover (stopping the live stack, dumping the real
prod data, restoring into the new volume) requires you to run it yourself (or explicitly tell me to)
when you're ready, since it's a production outage window even though it's low-risk/reversible.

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

#### 11. Dependency audit — backend/frontend package upgrades
**Finding:** Ran `pip list --outdated` and `pnpm outdated` across both `requirements.txt` and
`frontend-primevue/package.json`.
**Status:** DONE (safe set applied; majors individually trialed — most applied, remainder flagged/rejected with reasons below).

Backend — bumped 17 direct deps to latest patch/minor: `alembic` 1.18.4→1.20.0, `APScheduler`
3.11.0→3.11.3, `Flask-Admin` 2.2.0→2.2.1, `Flask-CORS` 6.0.2→6.0.5, `google-api-python-client`
2.169.0→2.201.0, `google-auth-oauthlib` 1.2.1→1.5.0, `lxml` 6.1.1→6.1.3, `marshmallow` 4.3.0→4.3.1,
`psycopg2-binary` 2.9.12→2.9.13, `PyJWT` 2.13.0→2.15.1, `pypdf` 6.15.0→6.21.0, `pytest` 9.0.3→9.1.1,
`python-dotenv` 1.2.2→1.2.4, `rapidfuzz` 3.13.0→3.14.6, `Werkzeug` 3.1.8→3.1.9, `gunicorn`
26.0.0→26.2.0, and `reportlab` 4.5.1→**5.0.1** (major — but verified zero risk: not imported anywhere
in `app/` and has no `Required-by` entries, i.e. nothing in the dependency tree actually needs it).
Verified via full `pytest` run (14 passed) + `create_app()` import after each change.

Frontend (`frontend-primevue/`) — bumped within existing `^` semver ranges via `pnpm update`: `vue`
3.5.41→3.5.44, `vue-router` 5.2.0→5.4.0, `axios` 1.19.0→1.20.0, `tailwind-merge` 3.6.0→3.7.0,
Capacitor packages (patch), `@vueform/builder`, `vue3-apexcharts`, plus dev-only `@vitejs/plugin-vue`,
`@vitest/ui`, `@vue/test-utils`, `@types/node`, `vue-tsc`. Caught a real regression during this pass:
`vite-plus` 0.2.8→0.2.9 (dev tooling, pre-1.0) broke `vue-tsc` type-checking on `vite.config.ts`
("Excessive stack depth" comparing config types) — reverted that one package back to 0.2.8, confirmed
clean `type-check` + `vitest` afterward.

**Backend major bump initially rejected, then completed as a deliberate follow-up:** `SQLAlchemy`
2.0.50 → 2.1.4 was first trialed against the existing bare `postgresql://` connection strings and
reverted — 2.1 resolves that bare scheme to the `psycopg` (v3) dialect instead of `psycopg2`, and
`psycopg` wasn't installed, so every DB connection failed immediately (`ModuleNotFoundError: No
module named 'psycopg'`, all 14 tests errored at the `create_app()` fixture).

As a follow-up, migrated the driver deliberately instead of staying on 2.0.x: installed
`psycopg[binary]==3.3.6` (replacing `psycopg2-binary` entirely — confirmed zero direct
`import psycopg2` usage anywhere in the codebase, it was only ever reached via the SQLAlchemy
dialect), changed every `DATABASE_URL` to the explicit `postgresql+psycopg://` scheme (`.env`,
`.env.example`, `docker-compose.yml` — `migrations/env.py` needed no change since it derives the URL
from the live Flask-SQLAlchemy engine), and re-pinned `SQLAlchemy==2.1.4`. Verified in stages: (1)
psycopg3 driver alone against SQLAlchemy 2.0.50 — 14/14 passed; (2) SQLAlchemy 2.1.4 + psycopg3
together — 14/14 passed; (3) `flask db current` against the real dev DB — resolves to head
(`484a5d03c9cd`) with no errors; (4) `pip check` — no broken requirements. **Not yet updated:** the
live production `.env` (deployed on the server, outside this repo) still has the bare `postgresql://`
scheme — must be changed to `postgresql+psycopg://` before deploying an image built from this bump,
or the production container will fail to connect on startup.

**Frontend majors — reviewed individually, tested with `pnpm run type-check` + `test` + `build` +
`lint:check` + `format:check` after each, applied where clean:**

Applied: `pinia` 3.0.4→4.1.0, `@vueuse/core`/`@vueuse/math` 14.4.0→15.0.0, `apexcharts` 5.16.0→8.3.1
(confirmed via grep that none of the chart types/features apexcharts 8 moved out of the default
bundle — `sunburst`, `violin`, `unit`/`waffle`/`beeswarm`, `drilldown`, `waterfall`, `dumbbell`,
`streamgraph` — are used anywhere in this codebase; only `bar`/`line`/`donut` are used), `@types/node`
24.19.2→26.6.5, and dev tooling `vite-plus`/`@voidzero-dev/vite-plus-core` 0.2.8→1.3.0 (pulls in real
`vitest`/`@vitest/ui` 5.0.5, `jsdom` 30.1.3 — the workspace catalog pin in `pnpm-workspace.yaml` was
updated to match, per the existing convention of pinning `vitest` to the exact version `vite-plus`
bundles). This vite-plus bump also jumped its bundled `oxfmt` 0.61.0→0.73.0, whose new formatting
rules flagged 80 files; ran `pnpm run format` to bring the whole `src/` tree in line (~7,600
insertions/2,200 deletions, formatting-only, re-verified clean `type-check`/`test`/`build` afterward).

Rejected after trial:
- `typescript` 6.0.3→7.0.2 — **hard blocker**: `vue-tsc@3.3.13` throws
  `ERR_PACKAGE_PATH_NOT_EXPORTED` trying to resolve `typescript/lib/tsc`, which TypeScript 7's new
  package `exports` map no longer exposes. Needs a `vue-tsc` major release supporting TS7 before this
  can be revisited.
- `@fullcalendar/*` 6.1.21→7.x — **not a routine bump**: in stable FullCalendar v7,
  `@fullcalendar/daygrid`, `@fullcalendar/list`, and `@fullcalendar/interaction` were discontinued as
  separate packages (only reached `7.0.0-beta.6` before being merged into `@fullcalendar/core` and
  reverting to 6.1.x as their final stable releases) — only `@fullcalendar/core`, `@fullcalendar/vue3`,
  and `@fullcalendar/icalendar` actually ship a stable v7. Bumping would require rewriting the plugin
  imports in `frontend-primevue/src/pages/activities/ActivitiesPage.vue` and adding
  `temporal-polyfill@^1.0.1` as a new dependency — needs its own scoped migration, not attempted here.

Explicitly not attempted (deviates from this repo's mandated standard, needs separate approval):
`primevue` 4.5.5→5.0.2, `primeicons` 7→8, `@primeuix/themes` 2→3 — `.github/copilot-instructions.md`
mandates PrimeVue 4 + Tailwind v4 as the standard for `frontend-primevue/`.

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

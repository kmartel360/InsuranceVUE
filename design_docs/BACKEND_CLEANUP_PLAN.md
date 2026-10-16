# Backend Cleanup Plan

Scope: `app/api/`, `app/services/`, `app/__init__.py`, `app/api/__init__.py`

**Decisions recorded:**

- Response shape normalisation (finding J) → deferred to Cleanup Phase 2 (after everything below is done)
- `ClientContact` vs `AccountMember`: `AccountMember` (new system) prevails. `ClientContact` is legacy and must be removed.
- Commission Marshmallow schemas: included in Phase 4 (same pass as the split — no leftover debt)

---

## Phase 1 — Auth helper consolidation

**Risk:** Low | **Effort:** ~1h | **Status:** ✅ Done (verified 2026-10-16 against actual code — `get_current_user_id()`/`require_auth()` exist in `app/api/utils.py` and all 5 files import from there).  
Original problem: `app.auth.get_current_user` already existed centrally but was unused by these files, which each had their own local copy.

**Files affected:**

- `app/api/utils.py` ← add shared helpers here
- `app/api/budget.py` ← remove local copies, import from utils
- `app/api/contact.py` ← same
- `app/api/home_office_expense.py` ← same
- `app/api/tax_profile.py` ← same
- `app/api/vehicle_expense.py` ← same

**Tasks:**

- [x] Add `get_current_user_id()` to `app/api/utils.py` (delegate to `app.auth.get_current_user`)
- [x] Add `require_auth()` to `app/api/utils.py`
- [x] Remove local copies from each of the 5 files and import from `app/api/utils`
- [x] `py_compile` all 6 changed files

---

## Phase 2 — JSON error handlers on api_bp

**Risk:** Low | **Effort:** 15 min | **Status:** ✅ Done (verified 2026-10-16 — `app/api/__init__.py` imports `register_error_handlers` and calls it on `api_bp`).  
Original problem: `register_error_handlers` was called on every sub-blueprint (`commissions_bp`, `organizations_bp`, etc.) but never on `api_bp` itself, so unhandled exceptions on the 40+ core routes (client, policy, analytics, etc.) returned Flask's default HTML 500 page instead of JSON.

**Files affected:**

- `app/api/__init__.py`

**Tasks:**

- [x] Import `register_error_handlers` from `app/api/utils` in `app/api/__init__.py`
- [x] Call `register_error_handlers(api_bp)` immediately after `api_bp = Blueprint(...)`
- [x] `py_compile` `app/api/__init__.py`

---

## Phase 3 — `user_management.py` cleanup

**Risk:** Low | **Effort:** ~2h | **Status:** ✅ Done (verified 2026-10-16 — now imports `get_current_user` from `app.auth`, `require_admin` from `app.api.utils`, and serialises via `UserSchema`; no local copies remain).  
Original problem: this file had grown independently and was never unified with the rest of the API:

- Defined its own `get_current_user()` and `require_admin()` — not using `app.auth`
- `user_to_dict()` manually built a ~30-key dict, bypassing `UserSchema` — would silently drift as the model grows
- Blueprint registered directly on `app` (not nested under `api_bp`) with hardcoded `url_prefix='/api/users'`

**Files affected:**

- `app/api/utils.py` ← add `require_admin()` shared helper
- `app/api/user_management.py` ← refactor
- `app/__init__.py` ← registration change
- `app/api/__init__.py` ← registration change

**Tasks:**

- [x] Add `require_admin()` to `app/api/utils.py`
- [x] Remove local `get_current_user()`, `require_admin()`, `user_to_dict()` from `user_management.py`
- [x] Replace all `user_to_dict(user)` calls with `UserSchema().dump(user)`
- [x] Import `require_admin` from `app/api/utils`; import `get_current_user` from `app.auth`
- [x] Change `url_prefix` in `user_management.py` blueprint from `'/api/users'` → `'/users'`
- [x] Move registration from `app/__init__.py` into `app/api/__init__.py` (register on `api_bp`)
- [x] `py_compile` all changed files

---

## Phase 4 — `commissions.py` split + Marshmallow schemas

**Risk:** Medium | **Effort:** ~3–4h | **Status:** ☐ Not started

**Problem:** `commissions.py` is ~1,100 lines containing three unrelated concerns. Validation is done with manual `if not data.get('field')` checks instead of Marshmallow schemas — inconsistent with every other route in the codebase.

**Target structure:**

```
app/api/
  commissions.py              ← thin aggregator (imports + registers the 3 sub-modules)
  commission_structures.py    ← ~300 lines  (structures CRUD + preview)
  commission_agreements.py    ← ~400 lines  (agreements CRUD + conflict check + end)
  commission_calculations.py  ← ~250 lines  (calculate, recalculate, reports)
```

**Files affected:**

- `app/api/commissions.py` ← becomes thin aggregator
- `app/api/commission_structures.py` ← new file
- `app/api/commission_agreements.py` ← new file
- `app/api/commission_calculations.py` ← new file
- `app/api/schemas.py` ← add `CommissionStructureSchema`, `CommissionAgreementInputSchema`

**Tasks:**

- [ ] Add `CommissionStructureSchema` to `schemas.py` (replaces manual field checks in structure create/update)
- [ ] Add `CommissionAgreementInputSchema` to `schemas.py` (replaces manual checks in agreement create/update)
- [ ] Extract structures CRUD → `commission_structures.py`; use new schemas for validation
- [ ] Extract agreements CRUD → `commission_agreements.py`; use new schemas for validation
- [ ] Extract calculations → `commission_calculations.py`
- [ ] Rewrite `commissions.py` as thin aggregator that imports + registers the 3 new modules on `commissions_bp`
- [ ] `py_compile` all 5 affected files
- [ ] Smoke-test: create/update/delete a structure and agreement via API

---

## Phase 5 — Rename `template.py` → `document_template.py`

**Risk:** Low | **Effort:** 15 min | **Status:** 🟡 Partially done — the blueprint variable was renamed and `app/__init__.py` was updated, but the file itself is still `app/api/template.py` (never renamed to `document_template.py`). `template.py` (client document template system) and `template_management.py` (Phase 2 commercial document wizard) still have names that give no hint which is which at the filesystem level, even though the blueprint identifier is now clear.

**Files affected:**

- `app/api/template.py` → rename to `app/api/document_template.py`
- `app/__init__.py` ← update import

**Tasks:**

- [ ] Rename file: `template.py` → `document_template.py` (verified 2026-10-16: NOT done, file still named `template.py`)
- [x] Rename blueprint var: `template_bp` → `document_template_bp` (verified 2026-10-16: done — `document_template_bp = Blueprint('document_template', ...)` in `app/api/template.py`)
- [x] Update `app/__init__.py`: change import and `register_blueprint` call (verified 2026-10-16: done)
- [ ] `py_compile` `app/api/document_template.py` + `app/__init__.py` (N/A until file is actually renamed)

---

## Phase 6 — Rename `Contact` → `AdditionalInterest` + remove `ClientContact`

**Risk:** Medium (requires migration + frontend URL update) | **Effort:** ~2h | **Status:** ☐ Not started systems coexist with confusing names:

1. **`Contact` model** (served by `contact.py`, `/api/contacts`) — this is **NOT dead code**. It stores
   third-party certificate/binder interests: mortgagees, car loan lienholders, commercial
   certificate holders, etc. — outside parties that get named on ACORD certs and binders.
   The name `Contact` is misleading (twice thought to be dead code). Rename to `AdditionalInterest`.

2. **`ClientContact` model** (CRUD in `client.py`, `/clients/<code>/contacts`) — per-client contact.
   Superseded by `AccountMember` (the new system). **Remove.**

**Rename: `Contact` → `AdditionalInterest`**

| Before                              | After                             |
| ----------------------------------- | --------------------------------- |
| `models.Contact`                    | `models.AdditionalInterest`       |
| table `contact`                     | table `additional_interest`       |
| `app/api/contact.py`                | `app/api/additional_interests.py` |
| `ContactSchema` in schemas.py       | `AdditionalInterestSchema`        |
| `/api/contacts` routes              | `/api/additional-interests`       |
| blueprint var `contact_schema` etc. | `additional_interest_schema` etc. |

**Remove: `ClientContact`**

| Item                                                                     | Action                                    |
| ------------------------------------------------------------------------ | ----------------------------------------- |
| `ClientContact` class in `models.py`                                     | Remove                                    |
| `ClientContactSchema` in `schemas.py`                                    | Remove                                    |
| 4 routes in `client.py` (`/clients/<code>/contacts` GET/POST/PUT/DELETE) | Remove                                    |
| Any frontend calls to `/clients/<code>/contacts`                         | Migrate to `/api/members` (AccountMember) |
| `client_contact` table                                                   | Drop via migration                        |

**Files affected:**

- `models.py` — rename `Contact`, remove `ClientContact`
- `app/api/contact.py` → `app/api/additional_interests.py`
- `app/api/schemas.py` — rename `ContactSchema`, remove `ClientContactSchema`
- `app/api/client.py` — remove 4 ClientContact CRUD routes + schema imports
- `app/__init__.py` — update blueprint import
- `frontend-primevue/src/` — update `/api/contacts` → `/api/additional-interests`; migrate `/clients/<code>/contacts` to AccountMember API
- New migration: rename table + drop `client_contact`

**Tasks:**

- [ ] Grep frontend (`frontend-primevue/src/`) for `/api/contacts` — list all callers
- [ ] Grep frontend for `/clients/.*/contacts` — list all callers
- [ ] Rename `Contact` → `AdditionalInterest` in `models.py`
- [ ] Rename `contact.py` → `additional_interests.py`; update all internal references
- [ ] Rename `ContactSchema` → `AdditionalInterestSchema` in `schemas.py`
- [ ] Update blueprint routes from `/contacts` → `/additional-interests`
- [ ] Update `app/__init__.py` import
- [ ] Update frontend callers to use new URL
- [ ] Remove `ClientContact` class from `models.py`
- [ ] Remove `ClientContactSchema` from `schemas.py`
- [ ] Remove 4 `ClientContact` routes from `client.py`
- [ ] Migrate any frontend `/clients/<code>/contacts` callers to `AccountMember` API
- [ ] Write migration: `flask db migrate -m "rename_contact_to_additional_interest_drop_client_contact"`
- [ ] `py_compile` all changed Python files

---

## Phase 7 — Fix circular import in `policy_lifecycle_service.py`

**Risk:** Low | **Effort:** 15 min | **Status:** ✅ Done (verified 2026-10-16 — `from app.api.schemas import PolicySchema` is now a top-level import in `app/services/policy/policy_lifecycle_service.py`, not inside `_renew()`).  
Original problem: the import was placed inside the `_renew()` method body to avoid a circular import. This was functional but non-idiomatic — schema changes wouldn't be picked up at import time and the intent wasn't obvious.

**Files affected:**

- `app/services/policy/policy_lifecycle_service.py`

**Tasks:**

- [x] Move `from app.api.schemas import PolicySchema` to the top of the file
- [x] If circular import recurs, add `from __future__ import annotations` and use `TYPE_CHECKING` guard (not needed — moved cleanly)
- [x] `py_compile` `policy_lifecycle_service.py`

---

## Phase 8 — Fix blueprint registration (renewals, user_management)

**Risk:** Medium | **Effort:** ~1h | **Status:** ✅ Done (verified 2026-10-16 — `renewals_bp` now has `url_prefix='/renewals'` and is registered via `api_bp.register_blueprint(renewals_bp)`; `user_management_bp` likewise registered on `api_bp`, not on `app` directly).  
Original problem: `renewals_bp` had `url_prefix='/api/renewals'` (hardcoded `/api`) and was registered directly on `app` instead of nested under `api_bp`. `user_management.py` had the same issue (handled together with Phase 3).

**Files affected:**

- `app/api/renewals.py`
- `app/__init__.py`
- `app/api/__init__.py`

**Tasks:**

- [x] Change `renewals_bp` `url_prefix` from `'/api/renewals'` → `'/renewals'`
- [x] Remove `renewals_bp` registration from `app/__init__.py`
- [x] Register `renewals_bp` under `api_bp` in `app/api/__init__.py`
- [x] Remove `renewals` from the bulk `from . import ...` line in `app/api/__init__.py`
- [x] Verify no frontend URL strings need updating (grep `frontend-primevue/src` for `/api/renewals`)
- [x] `py_compile` all changed files

---

## Cleanup Phase 2 — Response shape normalisation

**Risk:** High (touches every route + every frontend API call) | **Status:** ☐ Deferred

**Problem:** No uniform JSON response envelope. Two shapes coexist:

- Sub-blueprints (commissions, organizations): `{'success': True, 'data': ...}`
- Core routes (policy, client): plain serialised object

**Scope:** Every route in `app/api/` + every `api.get/post/put/delete` call in `frontend-primevue/src/services/`

This is deliberately deferred until all phases above are complete to keep the diff manageable.

---

## Checklist summary

**Reconciled against actual code 2026-10-16** (see Phase 0 of `CODE_AUDIT_PLAN.md` / finding #2 in `CODE_AUDIT_FINDINGS.md`) — this table previously showed all phases as not-started, contradicting the per-phase prose above. Verified directly against the codebase; table below is now accurate.

| Phase | Description                           | Risk   | Status             |
| ----- | ------------------------------------- | ------ | ------------------- |
| 1     | Auth helper consolidation             | Low    | ☑ Done              |
| 2     | JSON error handlers on api_bp         | Low    | ☑ Done              |
| 3     | user_management.py cleanup            | Low    | ☑ Done              |
| 4     | commissions.py split + schemas        | Medium | ☐ Not started       |
| 5     | Rename template.py                    | Low    | 🟡 Partially done   |
| 6     | Remove ClientContact / Contact legacy | Medium | ☐ Not started       |
| 7     | Fix circular import                   | Low    | ☑ Done              |
| 8     | Blueprint registration normalisation  | Medium | ☑ Done              |
| 2b    | Response shape normalisation          | High   | ☐ Deferred          |

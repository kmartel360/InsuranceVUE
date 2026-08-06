# Backend Cleanup Plan

Scope: `app/api/`, `app/services/`, `app/__init__.py`, `app/api/__init__.py`

**Decisions recorded:**

- Response shape normalisation (finding J) → deferred to Cleanup Phase 2 (after everything below is done)
- `ClientContact` vs `AccountMember`: `AccountMember` (new system) prevails. `ClientContact` is legacy and must be removed.
- Commission Marshmallow schemas: included in Phase 4 (same pass as the split — no leftover debt)

---

## Phase 1 — Auth helper consolidation

**Risk:** Low | **Effort:** ~1h | **Status:** ✅ Done verbatim in 5 files.  
`app.auth.get_current_user` already exists centrally and is unused by these files.

**Files affected:**

- `app/api/utils.py` ← add shared helpers here
- `app/api/budget.py` ← remove local copies, import from utils
- `app/api/contact.py` ← same
- `app/api/home_office_expense.py` ← same
- `app/api/tax_profile.py` ← same
- `app/api/vehicle_expense.py` ← same

**Tasks:**

- [ ] Add `get_current_user_id()` to `app/api/utils.py` (delegate to `app.auth.get_current_user`)
- [ ] Add `require_auth()` to `app/api/utils.py`
- [ ] Remove local copies from each of the 5 files and import from `app/api/utils`
- [ ] `py_compile` all 6 changed files

---

## Phase 2 — JSON error handlers on api_bp

**Risk:** Low | **Effort:** 15 min | **Status:** ✅ Done is called on every sub-blueprint (`commissions_bp`, `organizations_bp`, etc.) but **never** on `api_bp` itself. Unhandled exceptions on the 40+ core routes (client, policy, analytics, etc.) return Flask's default HTML 500 page instead of JSON.

**Files affected:**

- `app/api/__init__.py`

**Tasks:**

- [ ] Import `register_error_handlers` from `app/api/utils` in `app/api/__init__.py`
- [ ] Call `register_error_handlers(api_bp)` immediately after `api_bp = Blueprint(...)`
- [ ] `py_compile` `app/api/__init__.py`

---

## Phase 3 — `user_management.py` cleanup

**Risk:** Low | **Effort:** ~2h | **Status:** ✅ Done independently and never unified with the rest of the API:

- Defines its own `get_current_user()` and `require_admin()` — not using `app.auth`
- `user_to_dict()` manually builds a ~30-key dict, bypassing `UserSchema` — will silently drift as the model grows
- Blueprint registered directly on `app` (not nested under `api_bp`) with hardcoded `url_prefix='/api/users'`

**Files affected:**

- `app/api/utils.py` ← add `require_admin()` shared helper
- `app/api/user_management.py` ← refactor
- `app/__init__.py` ← registration change
- `app/api/__init__.py` ← registration change

**Tasks:**

- [ ] Add `require_admin()` to `app/api/utils.py`
- [ ] Remove local `get_current_user()`, `require_admin()`, `user_to_dict()` from `user_management.py`
- [ ] Replace all `user_to_dict(user)` calls with `UserSchema().dump(user)`
- [ ] Import `require_admin` from `app/api/utils`; import `get_current_user` from `app.auth`
- [ ] Change `url_prefix` in `user_management.py` blueprint from `'/api/users'` → `'/users'`
- [ ] Move registration from `app/__init__.py` into `app/api/__init__.py` (register on `api_bp`)
- [ ] `py_compile` all changed files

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

**Risk:** Low | **Effort:** 15 min | **Status:** ✅ Done (client document template system) and `template_management.py` (Phase 2 commercial document wizard) have names that give no hint which is which.

**Files affected:**

- `app/api/template.py` → rename to `app/api/document_template.py`
- `app/__init__.py` ← update import

**Tasks:**

- [ ] Rename file: `template.py` → `document_template.py`
- [ ] Rename blueprint var: `template_bp` → `document_template_bp`
- [ ] Update `app/__init__.py`: change import and `register_blueprint` call
- [ ] `py_compile` `app/api/document_template.py` + `app/__init__.py`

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

**Risk:** Low | **Effort:** 15 min | **Status:** ✅ Done is placed inside the `_renew()` method body to avoid a circular import. This is functional but non-idiomatic — schema changes won't be picked up at import time and the intent isn't obvious.

**Files affected:**

- `app/services/policy_lifecycle_service.py`

**Tasks:**

- [ ] Move `from app.api.schemas import PolicySchema` to the top of the file
- [ ] If circular import recurs, add `from __future__ import annotations` and use `TYPE_CHECKING` guard
- [ ] `py_compile` `policy_lifecycle_service.py`

---

## Phase 8 — Fix blueprint registration (renewals, user_management)

**Risk:** Medium | **Effort:** ~1h | **Status:** ✅ Done  
`renewals_bp` has `url_prefix='/api/renewals'` (hardcodes `/api`) and is registered directly on `app` instead of nested under `api_bp`. It is also imported redundantly in the bulk `from . import ..., renewals, ...` line in `app/api/__init__.py`.  
`user_management.py` has the same issue (handled in Phase 3 — this phase just validates the result is consistent).

**Files affected:**

- `app/api/renewals.py`
- `app/__init__.py`
- `app/api/__init__.py`

**Tasks:**

- [ ] Change `renewals_bp` `url_prefix` from `'/api/renewals'` → `'/renewals'`
- [ ] Remove `renewals_bp` registration from `app/__init__.py`
- [ ] Register `renewals_bp` under `api_bp` in `app/api/__init__.py`
- [ ] Remove `renewals` from the bulk `from . import ...` line in `app/api/__init__.py`
- [ ] Verify no frontend URL strings need updating (grep `frontend-primevue/src` for `/api/renewals`)
- [ ] `py_compile` all changed files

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

| Phase | Description                           | Risk   | Status     |
| ----- | ------------------------------------- | ------ | ---------- |
| 1     | Auth helper consolidation             | Low    | ☐          |
| 2     | JSON error handlers on api_bp         | Low    | ☐          |
| 3     | user_management.py cleanup            | Low    | ☐          |
| 4     | commissions.py split + schemas        | Medium | ☐          |
| 5     | Rename template.py                    | Low    | ☐          |
| 6     | Remove ClientContact / Contact legacy | Medium | ☐          |
| 7     | Fix circular import                   | Low    | ☐          |
| 8     | Blueprint registration normalisation  | Medium | ☐          |
| 2b    | Response shape normalisation          | High   | ☐ Deferred |

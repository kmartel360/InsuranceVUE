# Auth & Identity Module Audit

Started: 2026-10-16 · Phase 1 of `../CODE_AUDIT_PLAN.md`. Scope was expanded at
the user's explicit request beyond the plan's original "read-mostly audit"
framing: *"let's involve users roles etc. to hopefully build out a better
system... flesh out the roles access etc."* Decisions below were captured via
an explicit sign-off round before implementation (see "RBAC design
decisions").

**Scope reviewed:** `app/auth.py` (full file — login, logout, refresh, JWT
issuance/verification, global `load_user_from_token` middleware,
`get_current_user()`), `app/api/user_management.py`, `app/api/user.py`,
`app/api/users_extended.py`, `app/api/utils.py` (`require_auth`,
`require_admin`, `require_user_level`, `require_branch_access`), `models.py`
(`User`, `Role`, `roles_users`), `app/services/users/validation_helpers.py`,
`frontend-primevue/src/stores/auth.ts`, and every call site of
`require_admin()` / `is_admin` / `.roles` across `app/`.

---

## Google integration reconnection

Calendar and Contacts credentials use the stored access-token expiry when deciding
whether to refresh; legacy credentials without an expiry are refreshed before use.
An expired/revoked refresh token returns HTTP 403 with `error: REAUTH_REQUIRED`,
not an application-session 401 or an unhandled 500. Calendar also handles revocation
during an API request. Transient Google failures remain errors rather than clearing
the connection or asking the user to authorize again.

The PrimeVue API interceptor presents a single **Reconnect your Google account**
dialog for Google `REAUTH_REQUIRED` / `INSUFFICIENT_SCOPE` responses. Users can
reconnect via the existing Calendar/Contacts OAuth flow, open
`/account-settings?tab=integrations`, or dismiss the prompt. Their InsureManager
session is preserved. Calendar stops automatic sync attempts after a reauthorization
failure; Contacts does not duplicate the prompt with a warning toast.

## Phase 1 checklist (from CODE_AUDIT_PLAN.md)

- [x] **Confirm every mutating route that should require auth actually checks it.**
  `app/auth.py`'s `load_user_from_token()` is a global `before_request` hook
  registered for the whole app — it requires a valid, non-blacklisted JWT on
  every `/api/*` request except the explicit `PUBLIC_ENDPOINTS` allow-list
  (login, refresh, forgot/reset-password, Google login-url, health, static).
  So *authentication* is sound app-wide by construction; no per-route opt-in
  needed or missing. One *authorization* gap was found and fixed — see Finding #1.
- [x] **Confirm admin-only routes consistently use one `require_admin()` helper.**
  They do — `require_admin()` (`app/api/utils.py`) is the single implementation
  and is called consistently from `account_members.py`, `organizations.py`,
  `system_settings.py`, `user_management.py`, `users_extended.py`,
  `document_templates.py`, `commercial_coverage_v2/audit.py`. The
  `BACKEND_CLEANUP_PLAN.md` note about `user_management.py` having its own
  copy is **stale** — it already imports the shared helper
  (`from app.api.utils import require_admin`). The *check itself* was
  duplicated ad-hoc in ~8 places as an inline expression
  (`user.is_admin or any(r.name == 'admin' for r in user.roles)`) instead of
  calling a shared function — consolidated into `user_is_admin()`, see below.
- [x] **Review JWT refresh/blacklist logic for edge cases.** Reviewed
  `login`/`logout`/`refresh` in `app/auth.py`: logout blacklists the access
  token's `jti` (`TokenBlacklist`) and revokes the refresh token; the
  blacklist is checked in `verify_bearer_token()`/`_verify_token_with_reason()`
  on every request; `refresh` rotates the token pair in production and detects
  **refresh-token reuse** (a revoked token presented again) by revoking *all*
  of that user's active refresh tokens as a precaution — a reasonable
  theft-mitigation. Dev mode intentionally skips rotation so hot-reloads don't
  burn through sessions. No bugs found here; implementation is solid.
- [x] **Review `get_operator()` usage consistency.** `get_operator()`
  (`app/utils/core/audit.py`) is called internally by `create_audit_log()`,
  so every route that logs via `create_audit_log()` automatically records the
  operator — callers don't need to call it directly. Only 2 routes call it
  directly for non-audit-log purposes (`analytics.py`, `marketing.py`), which
  is fine. Trivial unrelated finding: `prospects.py` imports `get_operator`
  but never calls it (dead import) — not fixed in this pass, cosmetic only.

---

## Fixed during this audit

| # | Fix | Files |
|---|---|---|
| 1 | `POST /accounts/<old_code>/change-code` (rewrites the `Account` primary key across 7 tables) had **no authorization check at all** beyond the global "any authenticated user" gate — any logged-in non-admin user could change any account's customer code. | `app/api/account.py` — added `require_admin()` guard. |
| 2 | The `is_admin or any(r.name=='admin' for r in user.roles)` check was copy-pasted inline in ~8 call sites across the codebase instead of calling a shared function. | `app/api/utils.py` — added `user_is_admin(user)`; existing call sites in `app/api/utils.py` (`require_admin`) updated to use it. (Pre-existing inline copies elsewhere — `app/__init__.py`, `admin_views.py`, `document.py`, `policy.py`, `user_management.py`, `user.py` — left as-is; same logic, just not consolidated. Follow-up cleanup, not a behavior bug.) |
| 3 | `require_user_level(allowed_levels)` and `require_branch_access(f)` (`app/api/utils.py`) were **literal no-op stubs** (`# TODO: Implement actual ... check`) that called through to the wrapped function unconditionally — i.e. they looked like real authorization but enforced nothing, and were never imported/applied anywhere. | `app/api/utils.py` — implemented both for real (see RBAC design below). Not yet applied to any route outside Accounts (none existed to begin with — this just makes the primitives usable going forward). |

---

## RBAC design decisions (user sign-off, 2026-10-16)

The data model already had partial RBAC scaffolding that was never enforced:
`User.is_admin`, a `Role`/`roles_users` many-to-many table (in practice only
ever contains the bootstrap `'admin'` role — no Role CRUD exists beyond
`GET /roles`), `User.user_level` (`agent | branch_manager | corporate | admin`,
validated on save but never read by any authorization check), and
`User.can_view_all_clients` / `accessible_branch_ids` (settable via
`users_extended.py` but never enforced — this is exactly what Accounts
Finding #3 flagged and deferred here).

Decisions made explicitly before implementation:

1. **Permission model shape: fixed set, not dynamic/admin-creatable roles.**
   `user_level` stays a hardcoded 4-value hierarchy (`agent`,
   `branch_manager`, `corporate`, `admin`) with hardcoded logic — no
   Role-CRUD UI or granular permission-toggle system was built.
2. **Data scoping semantics: hierarchical by branch/brokerage, with
   `accessible_branch_ids` as an additive override.** *"a user from a branch
   will be able to see all branch stuff as default. elevated privilege from
   there"* — translated to: `agent`/`branch_manager`/unset `user_level` see
   their own `branch_id` (plus any explicitly granted
   `accessible_branch_ids`); `corporate` sees every branch in their own
   `brokerage_id`; `admin` / `can_view_all_clients=True` is unrestricted. A
   user with neither `branch_id` nor `accessible_branch_ids` sees **nothing**
   (fail closed, not fail open — see "Operational note" below).
3. **Rollout scope for this pass: Accounts only, then extended to
   Policies/PolicyEvents/Activities/Google Contacts (2026-10-17) per explicit
   follow-up request** (*"policies, activities are attached to accounts so
   that's easy same with Google contacts"*). Closes Accounts Finding #3 and
   most of Finding #2. Commissions, Analytics, and `commercial_coverage_v2`
   remain unscoped — see the updated Finding #2 below.
4. **`Role` repurposed as a second axis for feature-level permissions**,
   orthogonal to `user_level`'s data-visibility hierarchy — e.g. a future
   `'commission_admin'` role for a one-off feature grant that doesn't fit the
   branch/corporate hierarchy. Nothing beyond the existing `'admin'` role was
   built this pass (no concrete second role was needed yet); `user_has_role()`
   was added as the primitive for when one is.

### Implementation

New shared helpers in `app/api/utils.py` (see inline docstrings):

- `user_is_admin(user)` / `user_has_role(user, role_name)` — the two
  permission-axis primitives.
- `get_account_branch_scope(user)` — `{user.branch_id} ∪ accessible_branch_ids`.
- `apply_account_visibility(query, user)` — filters an `Account` query per
  the hierarchy above. Used in list/search contexts.
- `account_in_scope(user, account)` — single-record equivalent, used before
  allowing get/update/delete/merge on one `Account`. Out-of-scope records
  **404** (not 403) to avoid leaking existence to unauthorized users.
- `require_user_level(allowed_levels)` / `require_branch_access(f)` —
  real implementations of the two previously-no-op decorators, available for
  future routes (not yet applied anywhere, since none of today's routes need
  a hard user_level gate beyond the Accounts visibility filtering above).

Applied to every Account-row read/write path found in the first pass:
`app/api/account.py` (list, search, get, update, delete, merge,
`create_client_policy`, `change_customer_code` admin-gate),
`app/api/search.py` (global search's client results),
`app/api/dashboard.py` (card-stats counts, cross-sell-opportunities,
vip-clients), `app/api/prospects.py` (`_get_client()` helper used by all 8
prospect routes, and `list_prospects()`).

**Second pass (2026-10-17) — Policies, PolicyEvents, Activities, Google
Contacts.** Two new generic helpers were added since Policy/PolicyEvent carry
their *own* `branch_id` column (set from the writing agent's branch at
creation — see `_resolve_policy_user_context()` in `app/api/policy.py`),
independent of the owning Account's `branch_id`:

- `apply_policy_visibility(query, user)` / `policy_in_scope(user, policy)` —
  scope by `Policy.branch_id` directly; corporate-level check joins through
  `Branch.brokerage_id` (Policy has no `brokerage_id` column of its own).
- `apply_policy_event_visibility(query, user)` / `policy_event_in_scope(user, event)` —
  same pattern, using `PolicyEvent.branch_id`.
- `apply_activity_visibility(query, user)` / `activity_in_scope(user, activity)` —
  `ClientActivity` has no branch ownership of its own, so this joins to the
  owning `Account` (`client_customer_code`) and delegates to
  `apply_account_visibility`/`account_in_scope`.

Applied to: `app/api/policy.py` (list, get, create — validates the target
account is in scope, update, issue, revert-to-quote, delete,
get/update-insureds, perform-action, plus the quote-import preview/import
routes), `app/api/policy_event.py` (list, get, create — validates the NBS
target account or the existing policy is in scope, update, delete),
`app/api/activities.py` (list, get, create — validates target account,
update, delete, bulk-close, bulk-open, statistics, iCal export),
`app/api/google_contacts.py` (`_fuzzy_match_clients` only scores accounts in
scope; `approve_match`, `get_contacts_for_client`, `sync_update`, and
`create_and_link` all verify `account_in_scope` on the account they're
about to read/link). `admin_hard_delete_policy` was already admin-gated and
needed no change (admins bypass scoping by design).

**Still out of scope** (same unrestricted behavior as before — tracked as
Finding #2 below): `app/api/analytics.py` (book-of-business is already
implicitly scoped to `writing_user_id == current_user`, so the leak surface
there is small) and `app/api/commercial_coverage_v2/*` (its one
Account-touching route, `audit.py`, is already admin-only).

### Operational note — fail-closed means new users need branch assignment

Under this design, **any non-admin user with no `branch_id` set sees zero
accounts** until an admin assigns one (or sets `can_view_all_clients=True`).
This is deliberate (OWASP: deny-by-default beats silently granting broad
access to misconfigured accounts) but is a real behavior change — the current
dev database has 2 of 3 users with no `branch_id`/`user_level` set (the 3rd
is the bootstrap admin). **Action required before relying on this in
production:** assign `branch_id` + `user_level` to every active non-admin
user via `PUT /api/users/<id>` or the User admin UI.

### Tests

`tests/test_rbac_account_scoping.py` — branch-only visibility,
corporate/brokerage-wide visibility, fail-closed for unassigned users,
admin unrestricted, and `accessible_branch_ids` as an additive grant. Also
updated `tests/conftest.py`'s baseline `test_user` fixture to
`can_view_all_clients=True` (the generic auth fixture used by ~20
non-RBAC-specific tests represents "a user who can see everything," matching
pre-existing test behavior; RBAC-specific tests build their own scoped users
via `make_user(...)`). Added `make_brokerage`/`make_branch` factories.

`tests/test_rbac_policy_activity_scoping.py` (new, 2026-10-17) — Policy
list/get scoped by its own `branch_id`, corporate sees the whole brokerage's
policies, fail-closed for an unassigned user, and ClientActivity scoped via
its owning Account's branch.

Full suite: `pytest tests/ -q` → **34 passed**.

---

## Open findings (need sign-off before fixing)

| # | Severity | Location | Issue |
|---|---|---|---|
| 1 | ✅ **Fixed** (see above) | `app/api/account.py` `change_customer_code()` | Missing admin guard on a destructive, cross-table primary-key rewrite. |
| 2 | ✅ **Fixed** (2026-10-17, was: Medium) | `app/api/policy.py`, `policy_event.py`, `activities.py`, `google_contacts.py` | Policy/PolicyEvent now scoped by their own `branch_id`; Activities scoped via their owning Account; Google Contacts' fuzzy-matching and approve/link routes now check `account_in_scope`. `app/api/analytics.py` and `app/api/commercial_coverage_v2/*` remain unscoped (low residual risk — see Implementation above) — pick up if Commissions is ever scoped. |
| 3 | **Low — info, no action needed this pass** | `Role` table / Role CRUD | Only a `GET /roles` (list) endpoint exists; no create/update/delete. In practice the table only ever contains the bootstrap `'admin'` row. This is fine under the "fixed set of user_levels, Role reserved for future one-off feature grants" decision above — flagged here only so a future "we need a `commission_admin` role" request knows it needs a Role-CRUD UI/endpoint first. |
| 4 | **Low — cosmetic** | `app/api/prospects.py` | Imports `get_operator` from `app.utils.audit` but never calls it. Dead import, not fixed this pass. |

---

## Status

| Item | Status |
|---|---|
| Phase 1 checklist (auth consistency, JWT review, get_operator review) | ✅ Done |
| Finding #1 (change-code missing admin guard) | ✅ Fixed |
| RBAC design + Accounts-scope enforcement | ✅ Done (user-approved design) |
| Finding #2 (Policies/Activities/Google-contacts scoping) | ✅ Fixed (2026-10-17) — Analytics/commercial_coverage_v2 still unscoped (low risk, noted above) |
| Finding #3 (Role CRUD) | ℹ️ Info only — no action needed |
| Finding #4 (dead import in prospects.py) | 🟡 Open — trivial, unfixed |
| Full test suite | ✅ 34/34 passing |

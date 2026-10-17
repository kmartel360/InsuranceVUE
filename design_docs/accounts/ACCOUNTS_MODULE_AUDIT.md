# Accounts Module Audit

Started: 2026-10-16 · Second instance of the per-module audit file convention
(see `../CODE_AUDIT_PLAN.md` Standing Process, step 5). Covers the Accounts
half of Phase 2 ("Accounts & Members") — the Members half is already done in
`../members/MEMBERS_MODULE_AUDIT.md`. Framed as a rewrite-level architectural
review (per explicit user request), not just a findings log — see "If this
were rewritten today" at the bottom.

**Scope reviewed:** `models.py` (`Account`, `AccountMember`,
`AccountMemberLink`, `MemberRelationshipType`), `app/api/account.py` (full
file — `get_clients`, `search_clients`, `get_client`, `toggle_test_auto`,
`generate_customer_code` route, `create_client`, `update_client`,
`delete_client`, `create_client_policy`, `merge_clients`,
`change_customer_code`, `get_client_financials`), `app/api/schemas.py`
(`AccountSchema`), `app/__init__.py` (global auth/CSRF middleware — to confirm
route-level auth posture), `docs/modules/accounts.md`, and a representative
sample of the frontend (`accountsApi.ts`, `AccountsPage.vue`,
`AccountDetailPage.vue`).

---

## Fixed during this audit

Low-risk, mechanical, behavior-preserving fixes applied immediately per
Standing Process step 6.

| # | Fix | Files |
|---|---|---|
| F1 | `docs/modules/accounts.md` documented a non-existent `end_date` column ("NULL = active; set to mark inactive"). `Account` has no such column — the real field is `active` (Boolean). Corrected the data-model table row. | `docs/modules/accounts.md` |
| F2 | `docs/modules/accounts.md` showed `"SMI-001"` as an example customer code, and listed `first_name`/`last_name`/`company_name` as `Account` columns. The model enforces (via both a `CheckConstraint` and a `@validates('customer_code')` hook) exactly 6 numeric digits — no letters, no dashes — and `Account` has only a single `name` column (`first_name`/`last_name`/`company_name` exist on `AccountMember`, not `Account`). Corrected both. | `docs/modules/accounts.md` |
| F3 | `docs/modules/accounts.md` described `DELETE /accounts/<code>` as "Soft-delete (sets `end_date`)" and `merge_clients()` as moving "policies, members, and documents" to the survivor. Neither matches actual behavior (see Findings #1, #2) — rewrote both doc lines to describe what the code actually does today, with pointers to this audit's findings for the intended fix. | `docs/modules/accounts.md` |

**Not fixed (requires a behavior decision, not a doc correction):** the
underlying hard-delete and merge member-loss *behavior* itself — only the
documentation was corrected to describe reality; see Findings #1 and #2.

---

## Open findings (need sign-off before fixing)

| # | Severity | Location | Issue |
|---|---|---|---|
| 1 | ✅ **Fixed** (was Critical — data loss + broken for most accounts) | `app/api/account.py` `delete_client()` | Used to perform a literal `db.session.delete(client)` — a hard delete, contradicting the documented soft-delete intent and failing with a 500 for any account with policies (`Policy.client_customer_code` has no `ondelete` rule). **Fixed:** `delete_client()` now sets `active=False` and bumps `version` instead of deleting the row; `GET /accounts` and `GET /accounts/search` now default to `active=True` (override with `filter[active]=false` / `include_inactive=true` respectively). Regression tests: `tests/test_accounts.py::test_delete_account_soft_deletes`, `::test_delete_account_with_policy_succeeds`. |
| 2 | ✅ **Fixed** (was High — silent data loss on a destructive, user-triggered action) | `app/api/account.py` `merge_clients()` | Used to re-point `Policy`/`PolicyEvent`/`PolicyTransaction`/`ClientActivity` but never `AccountMemberLink`, so merging silently cascade-deleted the source account's contacts/insureds. **Fixed:** `merge_clients()` now re-points `AccountMemberLink` rows to the target (dropping only the rare case where the target already has an active link to the same member, to avoid violating `ux_account_member_links_active`), re-points the legacy `AccountMember.customer_code` column defensively, and the dry-run preview now reports `member_links_count`/`member_links_moved_count`/`member_links_duplicate_count`. Regression tests: `tests/test_accounts.py::test_merge_accounts_moves_member_links`, `::test_merge_accounts_dry_run_reports_member_links`. |
| 3 | ✅ **Fixed** (was: deferred to Phase 1, 2026-10-16) | Every route in `app/api/account.py` | No route checked `branch_id`/`writing_user_id` against the current user. This was a concrete, confirmed instance of `../CODE_AUDIT_FINDINGS.md` finding #10 (`app/api/utils.py:325,339` — `TODO: Implement actual branch access check`). **Fixed** via Phase 1's RBAC build-out (`../auth/AUTH_MODULE_AUDIT.md`): `apply_account_visibility()`/`account_in_scope()` now gate list/search/get/update/delete/merge/`create_client_policy` by branch/brokerage hierarchy (admin and `can_view_all_clients` unrestricted). Regression tests: `tests/test_rbac_account_scoping.py`. |
| 4 | ✅ **Fixed** (was Medium — dev-only concern embedded in the production model + API) | `models.py` `Account.is_test_auto_account`; `app/api/account.py` `toggle_test_auto()` | Confirmed fully orphaned (write-only toggle, never read by any auto-coverage/auto-policy logic; frontend `toggleTestAutoAccount()` had zero call sites). **Fixed:** removed entirely — column dropped (migration `20261016_004`), `AccountSchema` field removed, `toggle_test_auto()` route deleted, `_account_fields_to_include()` updated, `field_resolver.py`/`template_field_catalog.md` references removed, frontend type + method removed from `accountsApi.ts`. |
| 5 | ✅ **Fixed** (was Medium — data-integrity drift risk; user chose full consolidation, 2026-10-16) | `models.py` `Account` columns `phone`/`email`/`address` vs. `phones`/`emails`/`address1..postal_code`; `app/api/schemas.py` `AccountSchema` | Three overlapping representations of the same contact info coexisted with no enforced sync: legacy singular `phone`/`email`/`address`, and the "preferred" JSON arrays `phones`/`emails` plus the expanded `address1`/`address2`/`city`/`province`/`postal_code`. **Fixed:** `phone`/`email`/`address` columns dropped from `Account` entirely (migration `20261016_006`, with a data backfill step — 4 rows had `phone`/`email` not yet mirrored into the JSON arrays; `address` was already 100% in sync with `address1`). `AccountSchema` no longer declares `phone`/`email`/`address`; `primary_phone`/`primary_email` (computed from `phones[0]`/`emails[0]`) are the sole dump-only accessors, and `address1` is the sole street-address field. Every backend reader updated: `account.py` (field-include list, search route, filter allow-list, update-audit change list), `dashboard.py`, `prospects.py` (payload key `address` now sources from `address1`), `search.py`, `email_renderer.py`, `field_resolver.py` (added a backward-compat alias so existing saved document-template field mappings referencing `phone`/`email`/`address` transparently resolve to `primary_phone`/`primary_email`/`address1`), `account_members.py`'s `_sync_client_address()`, and `admin_views.py`'s Flask-Admin `ClientAdminView`. Frontend `Account` TS interface and the handful of components reading the legacy fields (`PolicyInformationPanel.vue`, `AccountDetailPage.vue`, `accountsApi.ts`) updated too. Verified: `py_compile` on all touched backend files, full `pytest tests/ -q` (25 passed), `pnpm run type-check` (clean). |
| 6 | ✅ **Fixed** (was Low/Medium — undercounting risk; user confirmed it was a real bug, 2026-10-16) | `app/api/account.py` `get_client_financials()` yearly-aggregation loop | Only `RWL` and `NBS` transaction types were bucketed into `renewal_commission`/`new_biz_commission`; every other `transaction_type` (endorsements, reinstatements, cancellations, etc.) only contributed to the yearly `total_commission`/`total_premium`, never to either named sub-bucket — confirmed via `CommissionCalculator` as a real undercounting bug (non-NBS/RWL events can legitimately carry non-zero `actual_commission`), not an intentional restriction. **Fixed:** non-NBS/RWL events are now attributed to whichever bucket matches the policy's own origin term (`Policy.term_type`, falling back to `is_renewal`), mirroring the same origin-type-resolution fallback `CommissionCalculator` already uses. Regression test: `tests/test_accounts.py::test_financials_attributes_non_nbs_rwl_commission_to_origin_term`. |
| 7 | ✅ **Fixed** (was Low — duplicated logic, two implementations of the same operation) | `models.py:631` `Account.generate_customer_code()` vs. `app/api/account.py:423` `GET /accounts/generate-code` | Two independent implementations of "generate a unique 6-digit code" existed. **Fixed:** the route now calls `models.Account.generate_customer_code()` instead of re-implementing the loop. Regression test: `tests/test_accounts.py::test_generate_customer_code_unique_and_six_digits`. |
| 8 | ✅ **Fixed** (was Low — maintenance smell, not a bug) | `app/api/account.py` `get_clients()` and `get_client()` | Both built a near-identical `fields_to_include` list for `AccountSchema(only=...)`. **Fixed:** extracted a shared `_account_fields_to_include(include_policies, include_quotes)` helper, used by both routes. |
| 9 | **Info (already tracked, cross-referenced here)** | `models.py` `Account.account_members` relationship, `AccountMember.customer_code` | Same deprecated legacy 1:1 relationship already logged in `../members/MEMBERS_MODULE_AUDIT.md` finding #5 — flagged again here only because `change_customer_code()` (in this module) still re-points it defensively "so it doesn't dangle," which is correct behavior given the column still exists, but is one more place that becomes deletable once that column is finally dropped. No separate action needed beyond the Members audit's existing recommendation. |

---

## Current limitations (by design, not bugs — documented for awareness)

- **`customer_code` (a mutable 6-digit business identifier) is the literal primary key** of `Account`, not a surrogate integer id with `customer_code` as a separate unique column. This is why `change_customer_code()` has to exist at all as a ~100-line "create a new row, flush, manually re-point FKs across 7 tables one row at a time, then raw-SQL-delete the old row because the ORM can't safely `SET NULL` into non-nullable columns" operation, documented in-code with an explicit comment explaining why a simple ORM delete would fail. A surrogate PK would turn this into a single-column `UPDATE`.
- **Prospect/CRM-pipeline fields live directly on `Account`** (`is_prospect`, `lifecycle_status`, `source`, `prospect_stage`, `converted_from_prospect_id`, `do_not_solicit`, `follow_up_date`, `estimated_annual_premium`) rather than a separate table, by original design choice. Workable, but means every converted customer row permanently carries 8 mostly-`NULL` pipeline columns.
- **Dual change-tracking styles for similar "move everything off this customer_code" operations**: `merge_clients()` uses bulk SQL `UPDATE` statements; `change_customer_code()` uses individual per-row Python loops (`for policy in policies: policy.client_customer_code = ...`). Both work, but a reader has to learn two different idioms for what is conceptually the same kind of operation.
- **Two different document-directory rename implementations**: `update_client()` does an inline `old_dir.rename(new_dir)` + manual substring-patch of every `Document.file_path` when a client's name changes; `change_customer_code()` instead calls `DocumentService.rename_client_directory()`. Not currently broken, but it's the same underlying concern (keep on-disk paths consistent with a client identifier) solved twice, in two different files, with two different levels of care.

---

## Old / dead code identified

- `Account.account_members` relationship + `AccountMember.customer_code` legacy FK (deprecated, already tracked in the Members audit — see Finding #9 above).
- `Account.generate_customer_code()` static method is effectively shadowed by the route's own inline generator (Finding #7) — one of the two should be deleted once consolidated.

## Where we can make the system better

1. ~~**Fix `delete_client()`** (Finding #1)~~ — ✅ done.
2. ~~**Fix the `merge_clients()` member-link gap** (Finding #2)~~ — ✅ done.
3. ~~**Admin-gate `toggle_test_auto()`** (Finding #4, partial)~~ — ✅ superseded by full removal below.
4. ~~**Consolidate code-generation and dedupe `fields_to_include`** (Findings #7, #8)~~ — ✅ done.
5. ~~**Remove `is_test_auto_account` entirely** (Finding #4)~~ — ✅ done (confirmed fully orphaned via a dedicated dead-code deep dive of the auto-coverage/auto-policy modules; see `../auto_policy/AUTO_POLICY_DEAD_CODE_FINDINGS.md`).
6. ~~**Add branch/ownership scoping to Account routes** (Finding #3)~~ — ✅ done. Implemented as part of `../auth/AUTH_MODULE_AUDIT.md` (Phase 1 RBAC design): `apply_account_visibility()`/`account_in_scope()` now scope list/search/get/update/delete/merge by branch/brokerage hierarchy, with admin and `can_view_all_clients` as unrestricted overrides. See `tests/test_rbac_account_scoping.py`.
7. ~~Consolidate contact-info storage to JSON-array-only and drop the legacy scalar duplicates (Finding #5)~~ — ✅ done (user approved full consolidation; migration `20261016_006` + full backend/frontend reader sweep).

---

## If this were rewritten today

- **Surrogate PK on `Account`** (`id` integer, `customer_code` as a separate unique/indexed business key) — eliminates the entire `change_customer_code()` FK-rewiring dance and the two-implementations-of-delete-and-recreate complexity that comes with mutable-value primary keys.
- **One source of truth per contact-data type** — JSON arrays only (`phones`/`emails`/`addresses`), no parallel legacy scalar columns.
- **Prospect lifecycle split into its own table/state**, created only at the point an `Account` is instantiated from a won prospect, instead of 8 nullable columns pre-emptively living on every row.
- **Real soft-delete as the only delete path** — `active=False` (already exists as a column, just needs to actually be used), with list/search defaulting to `active=True` and hard-delete reserved for an explicit, guarded, admin-only "permanently erase" action that checks for zero dependent records first.
- **Query-level default ownership/branch scoping**, applied once in a shared base query helper rather than hoped-for per-route — closes Finding #3 at the architecture level instead of route-by-route.
- **`merge_clients()` and `change_customer_code()` unified onto one re-pointing helper** (bulk-SQL, single implementation, covering all FK tables including `AccountMemberLink`) so the two "move everything off this customer_code" operations can't drift out of sync with each other again.
- **Remove `is_test_auto_account`** from the core schema entirely; gate the auto-policy test fixtures some other way.

---

## Status

| Item | Status |
|---|---|
| Backend route-by-route read (`account.py`, full file) | ✅ Done |
| Models read (`Account`, `AccountMember`, `AccountMemberLink`, `MemberRelationshipType`) | ✅ Done |
| Schema read (`AccountSchema`) | ✅ Done |
| Global auth posture confirmed (`app/__init__.py`) | ✅ Done |
| Stale docs fixed (`docs/modules/accounts.md`) | ✅ Done (F1, F2) |
| Findings #1, #2 | ✅ Fixed (soft-delete + merge member-link re-pointing), tests added, full suite passing (23 passed) |
| Findings #4, #7, #8 | ✅ Fixed (admin-gate toggle endpoint, consolidated code-gen, deduped fields_to_include), tests added, full suite passing (25 passed) |
| Finding #3 | ✅ Fixed (branch/brokerage RBAC scoping implemented in Phase 1, see `../auth/AUTH_MODULE_AUDIT.md`), full suite passing (30 passed) |
| Finding #5 | ✅ Fixed (full contact-info consolidation — `phone`/`email`/`address` columns dropped, migration `20261016_006`, full backend/frontend reader sweep), full suite passing (25 passed), frontend type-check clean |
| Finding #6 | ✅ Fixed (commission KPI attribution to policy origin term), regression test added, full suite passing (25 passed) |
| Finding #9 | ℹ️ Info only, no action needed — cross-referenced to Members audit |
| Full frontend file-by-file pass (`ClientFormDialog.vue`, `MergeClientDialog.vue`, `ClientEditDrawer.vue`, `ClientMembersCard.vue`, `clientFormPayload.ts`) | 🔲 Not done — spot-checked only; defer to a follow-up pass if deeper frontend/backend field-consistency issues are suspected |
| Typography-standard compliance spot-check on Accounts pages | 🔲 Not done — defer to Phase 9 (frontend-wide pass already covers this) |

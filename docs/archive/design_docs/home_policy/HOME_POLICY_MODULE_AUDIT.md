# Home Policy Module Audit

Started: 2026-10-19 · Phase 5b of `../CODE_AUDIT_PLAN.md` ("Line-of-business modules — Home Policy").

**Scope reviewed:** `models.py` (`HomePolicy`, `HomePolicyDetail`,
`HomePolicyChangeLog`), `app/api/home_policy/*.py` (all 3 route files —
`home_policies.py`, `changes.py`, `documents.py` — read in full),
`app/services/home_policy/*.py` (both service files, `state_service.py` and
`change_doc_service.py`, read in full), `app/api/schemas.py` (Home Policy
schemas), `app/api/utils.py` (`apply_home_policy_visibility` /
`home_policy_in_scope`), `frontend-primevue/src/services/homeApi.ts` (now
`homePolicyApi.ts`), `frontend-primevue/src/modules/home-policy/pages/*.vue`,
and the shared `frontend-primevue/src/components/policies/PolicyInformationPanel.vue`
used by both this module's and Auto Policy's detail pages.

**Headline result: unlike Auto Policy, this module was built *after* the Auto
Policy audit and already incorporates all of its lessons from day one** —
branch-scoped RBAC, optimistic locking, enum-validated status, and
field-locking/status-mirroring to prevent drift with the linked `PolicyTerm`
are all present without needing a retrofit. This audit's "Fixed during this
audit" section is therefore small and mostly made up of a cross-cutting
frontend bug and minor cleanup, not the Finding #1/#2-class gaps Auto Policy
had.

---

## Fixed during this audit

| # | Finding | Fix |
|---|---|---|
| F1 | **Shared `PolicyInformationPanel.vue` was always-editable, including when embedded directly in the read-only detail pages** | This is a cross-cutting bug affecting both `AutoPolicyDetailPage.vue` and `HomePolicyDetailPage.vue` (not Home-Policy-specific, but found and fixed during this pass). `PolicyInformationPanel.vue` is a single component used both inside the dedicated edit flows (`AutoPolicyAssetsPage.vue`, `AutoPolicyChangePage.vue`, `HomePolicyChangePage.vue`, `HomePolicyCoverageEditPage.vue` — all correctly editable) **and** directly inside both "view-only" detail pages, with no mode distinction — live inputs and its own Save button rendered unconditionally. Added a `readonly` prop (default `false`, so the 4 edit-flow usages are unaffected); when `true`, every input/select/date-picker/checkbox is disabled, the add/remove-named-insured buttons are hidden, and the Save button is hidden entirely. `AutoPolicyDetailPage.vue` and `HomePolicyDetailPage.vue` now pass `readonly` on their usage, making both detail pages correctly informational-only outside their dedicated edit modes (edit coverage / edit assets / make a change). Verified no other inline-editable inputs exist on either detail page outside explicit, user-triggered action modals (Issue Policy, Revert to Quote) — those are intentional and unaffected. |
| F2 | Dead code: orphaned `frontend-primevue/src/services/autoApi.ts` | Leftover duplicate from the Auto Policy audit's `autoApi.ts` → `autoPolicyApi.ts` rename (Finding #6 there) — the old file was never deleted after the rename, and had zero remaining imports anywhere in the codebase. Removed via `git rm`. |
| F3 | Frontend service file naming (`homeApi.ts`) | Same cosmetic naming gap Auto Policy had before its own audit fix (Finding #6 there) — renamed to `frontend-primevue/src/services/homePolicyApi.ts` via `git mv` to match the `policiesApi.ts`/`autoPolicyApi.ts`/`commissionsApi.ts` convention. All 7 import sites updated. The exported object itself (`homeApi`) was left unrenamed, consistent with the same scoping decision made for `autoApi` during the Auto Policy audit. |
| F4 | Zero test coverage for the module | No `tests/test_home_policy.py` existed (Auto Policy's own Finding #7, fixed there via `test_auto_policy.py`, was never ported over for Home). Added `tests/test_home_policy.py` (9 tests, mirroring `test_auto_policy.py`'s shape) covering branch-scoped list/get, admin bypass, unassigned-user fail-closed, `branch_id` stamping at creation, version-conflict 409, successful versioned update, schema rejection of an invalid `policy_status`, the field-lock-once-bound 400, and status mirroring onto the linked `HomePolicy` via `rebuild_policy_state()`. Added a matching `make_home_policy()` factory to `tests/factories.py`. |

Regression coverage: `tests/test_home_policy.py` (9 new tests) exercises the
same RBAC/locking/drift-prevention surface `test_auto_policy.py` does for the
Auto Policy module. Full suite: 59/59 passing (50 pre-existing + 9 new).

---

## Findings

| # | Severity | Location | Issue |
|---|---|---|---|
| 1 | **Info (smell, not a bug)** | `app/api/home_policy/changes.py` `patch_change_financials()` | Uses manual `if "x" in data: setattr(...)` field-by-field assignment instead of a Marshmallow schema with `partial=True` — the one spot in this otherwise schema-validated module that deviates from the pattern. Low risk (financials-only sub-route, not the main create/update path, and both are already behind `home_policy_in_scope()`), but worth tightening for consistency the next time this file is touched. Not fixed in this pass — deferred per the standing process (schema-validation gaps are Low/cosmetic, not correctness bugs, since there's no evidence of bad data getting through today). |
| 2 | **Info — verified non-issue** | `app/api/home_policy/documents.py` `download_change_letter_starter()` | Has no auth/scope check at all. Confirmed non-exploitable: the route returns a generic, non-policy-specific starter `.docx` template for brokerage admins to customize (same content for every caller, no policy data embedded) — there is nothing policy-specific to leak. Noted here rather than fixed, matching how the Auto Policy audit handled equivalent non-issues found during its own documents.py review. |
| 3 | **Info** | `HomePolicyChangeLog` / `HomePolicyStateService` | Simpler provenance model than Auto Policy's — `HomePolicyDetail` is a single flat row per policy (no vehicle/driver child collections), so there's no "created/removed/superseded in change log" FK triad to maintain; undo is a straight apply-before-state. This is correct and intentional (per the service's own docstring), called out here only because it's a meaningful structural difference from the Auto Policy module worth knowing before touching either one. |

No High/Medium findings — the gaps Auto Policy's audit had to retrofit
(RBAC scoping, optimistic locking, enum validation, field-lock-after-bind,
status mirroring) were all present in Home Policy from initial implementation.

---

## Current limitations (by design, not bugs — documented for awareness)

- **"Only the most recent change log can be edited or undone"** is enforced
  the same way as Auto Policy — at the application layer
  (`HomePolicyStateService.is_latest_change_log()`), not by a DB constraint.
  Same tradeoff/risk profile as documented in the Auto Policy audit.
- **`HomePolicyDetail` has no per-field provenance tracking** (unlike Auto's
  vehicles/drivers/coverages) — a change log's `before_state`/`after_state`
  snapshots are the only history; there's no way to ask "which change log
  last touched `dwelling_limit`" without diffing through every log for a
  policy. Reasonable given the single-row model (nothing to supersede), but
  worth knowing if per-field audit trails are ever needed.
- **`download_change_letter_starter()` has no scope check** (Finding #2) —
  acceptable today because the content is non-policy-specific, but if this
  route is ever changed to embed real policy data, a scope check would need
  to be added at that time.

## Old / dead code identified

- `frontend-primevue/src/services/autoApi.ts` — orphaned duplicate of
  `autoPolicyApi.ts` with zero remaining imports. **Removed** (Fixed F2
  above). Not technically a Home Policy module file, but found while
  resolving this module's own frontend service naming (Finding F3) and
  cleaned up in the same pass since it was a one-line `git rm`.

---

## If rewriting this module from scratch (brief — most of Auto Policy's reflection applies equally)

The module's design choices mostly mirror Auto Policy's (lightweight
pre-bind "quote" shell → `bind_quote()` → real `PolicyTerm`), so the same
"what I'd change" list in `auto_policy/AUTO_POLICY_MODULE_AUDIT.md` applies
here too (RBAC scoping pushed into a blueprint-level wrapper rather than
per-route; a shared `VersionedMixin`-driven lock/mirror helper instead of two
independently hand-written `_sync_*_status()` methods). Not re-litigating
that list here — the one Home-Policy-specific observation worth adding:

1. **Two parallel `_sync_auto_policy_status()` / `_sync_home_policy_status()`
   methods in `PolicyEventHandler`, differing only in which model/status
   vocabulary they target.** A rewrite would generalize this into one
   generic "mirror `PolicyTerm.policy_status` onto whichever LOB-module
   record is linked" method driven by a small per-LOB config table (model
   class + status-map + FK column name), so a future LOB module (Commercial
   Coverage v2 already has its own distinct flow, but any future one) gets
   this mirroring for free instead of needing a third copy-pasted method.

---

## Status

| Item | Status |
|---|---|
| Models read (`HomePolicy`, `HomePolicyDetail`, `HomePolicyChangeLog`) | ✅ Done |
| Full route-by-route read (`home_policies.py`, `changes.py`, `documents.py`) | ✅ Done |
| Service-layer read (`state_service.py`, `change_doc_service.py`) | ✅ Done |
| Schema read (`app/api/schemas.py` Home Policy section) | ✅ Done |
| RBAC scoping check | ✅ Done — already correctly implemented, no gap found |
| Optimistic locking check | ✅ Done — already correctly implemented, no gap found |
| `HomePolicy`/`PolicyTerm` drift check (field lock + status mirror) | ✅ Done — already correctly implemented, no gap found |
| Frontend type/field consistency spot-check (`homePolicyApi.ts` vs. backend serializers) | ✅ Done — consistent, no drift found |
| Frontend read-only enforcement on detail page | ✅ Done — **gap found (F1, shared with Auto Policy), fixed** |
| Dead code / naming cleanup | ✅ Done — **F2 (`autoApi.ts` removal) + F3 (`homeApi.ts` → `homePolicyApi.ts`) fixed** |
| Test coverage | ✅ Done — **gap found (F4), fixed**, `tests/test_home_policy.py` added (9 tests), full suite 59/59 passing |
| 5c. Commercial Coverage v2 | ⬜ Not started |
| 5d. Commercial Application wizard | ⬜ Not started |

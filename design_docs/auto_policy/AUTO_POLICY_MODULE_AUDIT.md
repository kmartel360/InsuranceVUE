# Auto Policy Module Audit

Started: 2026-10-18 · Phase 5a of `../CODE_AUDIT_PLAN.md` ("Line-of-business modules — Auto Policy").

**Scope reviewed:** `models.py` (`AutoPolicy`, `AutoVehicle`, `AutoVehicleCoverage`,
`AutoDriver`, `AutoChangeLog`), `app/api/auto_policy/*.py` (all 5 route files,
read in full), `app/services/auto_policy/*.py` (all 4 service files, read in
full except the docx-formatting half of `change_doc_service.py`),
`app/api/schemas.py` (auto-policy schemas), `frontend-primevue/src/services/autoApi.ts`,
`frontend-primevue/src/modules/auto-policy/router.ts`.

This is a **review-only pass** — nothing below has been fixed yet. Findings
#1 and #2 are High severity (security/data-integrity adjacent) and need
explicit sign-off before any code changes, per the standing process.

---

## Fixed during this audit

| # | Finding | Fix |
|---|---|---|
| F1 | No RBAC/branch scoping anywhere in the module | Added `AutoPolicy.branch_id` (FK → `branches.id`, `ondelete='SET NULL'`, nullable, indexed) + `branch_rel` relationship (migration `f4a5b6c7d8e9_add_branch_id_version_to_auto_policy.py`, with a best-effort backfill from the linked `PolicyTerm.branch_id` for already-bound rows). Added `apply_auto_policy_visibility()` / `auto_policy_in_scope()` to `app/api/utils.py`, built on the same `_apply_branch_visibility`/`_branch_in_scope` generics the Policy module uses. Wired `@scoped_to(models.AutoPolicy, auto_policy_in_scope, ...)` (or an equivalent manual check for the two-key `changes/<log_id>` routes) onto every route in `policies.py`, `vehicles.py`, `drivers.py`, `changes.py`, `documents.py`. `create_policy()` and `bind_quote()` now stamp `branch_id` from the writing user (`_resolve_branch_id()`, mirroring `app/api/policy.py:_resolve_policy_user_context`); `legacy_migration_service.convert_legacy_policy()` now inherits `branch_id` from the linked `PolicyTerm`. Also added `member_in_scope()` to scope the two global member-lookup endpoints in `drivers.py` (`latest-driver`/`driver-drift`) via the member's linked accounts, since they had the same unscoped-lookup gap. |
| F2 | No optimistic locking + manual unvalidated `update_policy()` | Mixed `VersionedMixin` into `AutoPolicy` (adds `_version`/`version`, same migration as F1). Added `AutoPolicyUpdateSchema` to `app/api/schemas.py` (all fields optional, `version` field, `policy_status` now `validate.OneOf(['quote','active','cancelled','expired'])` — also tightened on `AutoPolicyCreateSchema`). Rewrote `update_policy()` to validate via the schema, run `check_version()`/409 when `version` is provided, then `increment_version()` on save — mirroring `app/api/policy.py:update_policy()` exactly. `_serialize_policy()` now dumps `branch_id`/`version` so the frontend can round-trip them; `autoApi.ts`'s `AutoPolicy`/`AutoPolicyPayload` types gained matching optional fields (no UI conflict-resolution flow added — out of scope for this pass). |
| F3 | `AutoPolicy`/`PolicyTerm` field duplication — drift risk once bound | Picked the "lock + mirror" half of the rewrite idea (#2 above) rather than a full read-through refactor. (1) **Lock**: `update_policy()` now rejects (`400 Field locked`) edits to `policy_number`, `insurance_company_id`, `start_date`, `expiry_date`, `premium`, `policy_status`, `client_customer_code`, `linked_policy_id` once `policy_status != 'quote'` — once bound, the linked `PolicyTerm`'s own lifecycle actions (issue/cancel/reinstate/renew/policy_change) are the only way to change these, so the two records can no longer silently diverge via this route. Non-financial fields (`insured_name`, `insurer_name`, `broker_name`, `broker_branch`, `notes`) remain freely editable. (2) **Mirror**: `PolicyEventHandler.create_event()` and `rebuild_policy_state()` (in `app/services/policy/policy_event_handler.py`) now call a new `_sync_auto_policy_status()` after every status change, mapping `PolicyTerm.policy_status` → `AutoPolicy.policy_status`'s narrower `quote/active/cancelled/expired` vocabulary (`active→active`, `cancelled/non_renewed/lapsed→cancelled`) whenever `policy.auto_policy_id` is set — so cancelling/reinstating/lapsing/non-renewing the main Policy now correctly flips the Auto Policy module's own status instead of leaving it stuck on whatever it was at bind time. (`issue()`/`revert_to_quote()` in `policy_lifecycle_service.py` already did this inline for the active/quote transition before this fix — left as-is, now redundant-but-harmless alongside the new generic hook.) Premium itself is intentionally **not** auto-synced (e.g. a `PCH` delta doesn't retroactively rewrite `AutoPolicy.premium`) — the lock above is what prevents drift there, by removing the only route that could write a stale value. |

| F4 | `app/services/auto_policy/state_service.py` `commit_change()` silently swallowed doc-gen failures | The structural change still commits on a change-letter generation failure (correct UX), but now also sets a transient `change_log.document_generation_error` attribute (not a persisted column) alongside the existing `log.warning(...)`. `_serialize_log()` in `app/api/auto_policy/changes.py` now includes `document_generation_error` in its response. `AutoPolicyChangePage.vue` surfaces it as a warning toast ("Changes saved, but the change letter failed to generate") instead of the failure being invisible to the broker. |
| F5 | `app/services/auto_policy/applied_quote_parser.py` silent mis-parse risk | Added a format guard at the end of `parse_applied_quote()`: if nothing recognizable was extracted at all (no insured name, no vehicles, no drivers), it now raises a `ValueError` with a clear message instead of silently returning a near-empty result that looks like a valid quote. `POST /auto-policy/parse-quote` catches that `ValueError` and returns a clean `400 {"success": false, "error": ...}` instead of an unhandled 500 (the blueprint has no `register_error_handlers()` call, so this would otherwise have produced an HTML error page). No regression test added — synthesizing a realistic throwaway PDF fixture for pdfplumber would require a new test dependency not otherwise used in this suite; the fix was verified by inspection and a clean type-check/test run. |
| F6 | Frontend service file naming (`autoApi.ts`) | Renamed to `frontend-primevue/src/services/autoPolicyApi.ts` via `git mv`, matching the `policiesApi.ts`/`commissionsApi.ts` convention. All 16 import sites + 1 code comment updated. The exported object itself is still named `autoApi` (not renamed) — deliberate scoping decision to keep the diff to the file-naming complaint only; a rename of the exported symbol across ~51 usage sites was judged out of scope for an Info-severity cosmetic finding. |
| F7 | No test coverage for `state_service.py`'s diff/apply/undo logic | Added `tests/test_auto_policy_state_service.py` (4 tests): committing a change that adds a vehicle tracks `created_in_change_log_id` and produces the expected diff/change-type; undoing a change-log that created a vehicle deletes both the vehicle and the log; committing a change that removes a pre-existing vehicle stamps `removed_date`/`removed_in_change_log_id`, and undoing it restores the vehicle; and `is_latest_change_log()` correctly flips to `False` once a newer change log exists for the same policy. |

Regression coverage: `tests/test_auto_policy.py` (9 tests) + new
`tests/test_auto_policy_state_service.py` (4 tests) cover branch-scoped
list/get, admin bypass, unassigned-user fail-closed, branch_id stamping at
creation, version-conflict 409, successful versioned update, schema rejection
of an invalid `policy_status`, the field-lock-once-bound 400, status mirroring
onto the linked `AutoPolicy` via `rebuild_policy_state()`, and the
state-service vehicle add/remove/undo/supersede logic. Full suite: 50/50
passing.

---

## Findings

| # | Severity | Location | Issue |
|---|---|---|---|
| 1 | **High — confirmed, not theoretical** | Every route in `app/api/auto_policy/policies.py`, `vehicles.py`, `drivers.py`, `changes.py` | **No RBAC/branch scoping anywhere in this module.** `get_current_user()` is imported and used exactly once in the whole module (`bind_quote()`, to derive a default `branch_id` for the new `PolicyTerm`) — it is never used for access control. `list_policies()` runs `models.AutoPolicy.query` with no branch/account filter at all; `get_policy()`, `update_policy()`, `add_vehicle()`, `add_driver()`, `start_change()`, `commit_change()`, `list_changes()` etc. all load by raw `id` with zero ownership check. Contrast with `app/api/policy.py`, where every route calls `policy_in_scope()`/`apply_policy_visibility()` (built during Phase 1 RBAC work). Practical impact: any authenticated user from any branch can list, view, and edit **every** auto policy in the system, including vehicles/drivers/coverages and change history, regardless of which branch/account they belong to. This is the single most significant gap found in this module. |
| 2 | **High** | `app/api/auto_policy/policies.py` `update_policy()` | No optimistic locking (`AutoPolicy` has no `version` column at all) **and** no schema validation — the route loops over a hardcoded field-name tuple and does `setattr(p, f, data[f])` directly from the raw JSON body. Two brokers editing the same policy in two tabs will silently clobber each other with no conflict detection (every other versioned model in the app — `Account`, `PolicyTerm` — uses the `version`/`check_version()`/409 pattern per `copilot-instructions.md`). Additionally `policy_status` can be set to *any* string via this route (no `validate.OneOf(...)`), even though the model comment documents only `active \| cancelled \| expired` and the code elsewhere also writes `quote` — there's no enum enforcement anywhere. |
| 3 | **Medium** | `models.AutoPolicy` vs. linked `models.PolicyTerm` (`linked_policy_id`) | **Two independent sources of truth for the same policy once bound.** `AutoPolicy` duplicates `policy_number`, `insurance_company_id`, `start_date`, `expiry_date`, `premium`, and `client_customer_code` — fields that also live on the linked `PolicyTerm` after `bind_quote()`. Nothing keeps them in sync after the initial bind: `update_policy()` happily lets you change `AutoPolicy.premium` without touching `PolicyTerm.premium`/`latest_premium` (the field commission calculation actually reads), so the Auto Policy UI can show a premium that silently diverges from what's actually billed/commissioned. Similarly `AutoPolicy.policy_status` and `PolicyTerm.policy_status`/`renewal_status` are two independent state machines for conceptually one policy, synchronized only at `bind_quote()` time. |
| 4 | **Low** | `app/services/auto_policy/state_service.py` `commit_change()` | Change-letter generation failure is caught and only logged (`log.warning(...)`) — the structural change itself still commits. Reasonable UX tradeoff (don't block a policy change on a docx bug), but a failed letter can go unnoticed by the broker unless someone checks `app.log`. Worth surfacing in the API response (e.g. `{"document_generated": false}`) so the frontend can show a toast, rather than only a server-side log line. |
| 5 | **Low** | `app/services/auto_policy/applied_quote_parser.py` | Regex/text-position based PDF parsing of a third-party carrier portal's export format, with no version/format check. Not a bug today, but any layout change on Applied Rating Services' side will silently mis-parse (wrong field mapped) rather than fail loudly. Low priority since it's a one-shot import-assist feature (user reviews extracted data before saving), not an automated pipeline. |
| 6 | **Info (smell, not a bug)** | Frontend service file naming | `frontend-primevue/src/services/autoApi.ts` breaks the documented one-file-per-domain naming convention (should be `autoPolicyApi.ts` to match `policiesApi.ts`, `commissionsApi.ts`, etc.). Cosmetic only. |
| 7 | **Info** | Test coverage | No `tests/test_auto_policy.py` exists. This is the most structurally complex module reviewed so far (hand-rolled diff/undo/versioning logic in `state_service.py`), and currently has zero automated regression coverage — the highest-value testing gap found in the backend to date. |

---

## Current limitations (by design, not bugs — documented for awareness)

- **"Only the most recent change log can be edited or undone"** is enforced at
  the application layer (`is_latest_change_log()`, checked independently in
  both `update_change()` and `delete_change()`) rather than by any DB
  constraint. Reasonable product rule (editing a non-latest change would
  corrupt whatever a newer change did on top of it), but it's a rule a new
  route could easily forget to check.
- **Three different provenance triads** track history across the versioning
  system: vehicles/drivers use `created_in_change_log_id` /
  `removed_in_change_log_id`; coverages use `created_in_change_log_id` /
  `superseded_in_change_log_id` (not "removed", since a coverage changing
  value is modeled as supersede-and-insert, not remove-and-re-add). This is
  internally consistent once you know the convention, but it's a convention
  that lives only in code comments — a new contributor adding a 4th
  provenance-tracked entity could easily pick the wrong pair.
- **`apply_state()` behaves differently depending on whether `change_log_id`
  is passed** — with a change log, coverage edits supersede-and-insert
  (preserving history); without one (the untracked `PUT /assets` endpoint,
  used for first-time data entry), the same code path updates/deletes in
  place. This dual-mode behavior is intentional and commented, but it means
  the single `apply_state()` function has two meaningfully different
  behaviors gated on one optional argument — worth a close read before
  touching it.
- **`AutoDriver.member_id` is `nullable=False`** and enforced in
  `apply_state()` with a hand-written `ValueError` (not a schema validation)
  when a new driver has no `member_id` — every driver must resolve to an
  `AccountMember` via the member-finder flow before being savable. This is a
  deliberate identity-unification design (per
  `design_docs/members/MEMBER_DRIVER_UNIFICATION_PLAN.md`) and looks correctly
  enforced at both the DB (`RESTRICT` on delete) and application layer.

## Old / dead code identified

- None found. `legacy_migration_service.py`'s docstring explicitly documents
  that the actual legacy JSON-blob table it originally migrated *from* has
  already been fully retired — what remains is a genuinely still-used
  idempotent "ensure an AutoPolicy stub exists" helper, not dead code.

---

## If rewriting this module from scratch (not committed to — reflection only)

**Pros of the current design, worth keeping:**
- The `AutoChangeLog` before/after-snapshot + computed diff + provenance-FK
  approach gives full, human-readable audit history and single-level undo
  for free, without needing a separate audit-log table or event-sourcing
  framework. For a module whose core value proposition *is* "show the broker
  exactly what changed and let them generate a change letter," this is a
  genuinely good fit — simpler to query than a generic event log, and the
  diff output is directly renderable in both the UI and the docx letter.
- Keeping `AutoPolicy` as a lightweight pre-bind "quote" shell that only
  gains a real `PolicyTerm` once bound (`bind_quote()`) is a reasonable way
  to let brokers build out a full auto policy (vehicles, drivers, coverages)
  before it's a real, commission-bearing policy — avoids polluting the core
  `Policy`/`PolicyTerm` tables with speculative quotes.

**What I'd change:**

1. **RBAC scoping bolted onto routes, and in this module's case, not bolted
   on at all.** Same root cause as finding #1 in the main Policy Lifecycle
   audit — scoping is a manual guard that has to be independently
   remembered on every single route. Here, it simply never got added when
   the module was first built; nothing *structurally* prevented that. A
   rewrite would push ownership scoping into a query-wrapper or decorator
   applied at the blueprint level (e.g. `@scoped_query(AutoPolicy)` style)
   so a new route physically cannot forget it, rather than relying on every
   author remembering the pattern from a different module.
2. **`AutoPolicy` duplicating fields that live on `PolicyTerm` post-bind**
   (finding #3). A rewrite would make `AutoPolicy` a pure "auto-specific
   extension" row with *no* premium/dates/status of its own once
   `linked_policy_id` is set — always reading/writing through the linked
   `PolicyTerm` for anything financial, and only keeping genuinely
   auto-specific fields (vehicles/drivers/coverages) on the auto side. Right
   now the module has to remember which copy is "the real one" depending on
   bind state.
3. **The diff/snapshot system requires 3 synchronized edits per new field**
   (add it to `_serialize_vehicle_snapshot`/`_serialize_driver_snapshot`,
   add it to `VEHICLE_FIELD_LABELS`/`DRIVER_FIELD_LABELS` for the diff to
   notice it, and add it to the `apply_state()` field-copy tuple) — forget
   one and the field silently stops being tracked in history or diffed, with
   no error raised anywhere. A rewrite would derive all three from one
   declarative field-spec table (field name → label → type) instead of
   three independently-maintained lists, the same "declarative over
   hand-copied" idea already applied well in the commission-agreement
   schemas elsewhere in this app.
4. **No optimistic locking on a money-adjacent entity** (finding #2) — same
   fix pattern already proven out in the main Policy module (`version` column
   + `check_version()`/409), just never ported over here. A shared mixin (per
   the main Policy audit's own "if rewriting" idea #3) would make this
   automatic for any new versioned model instead of a per-module decision.
5. **Manual field-tuple validation in `update_policy()`** instead of a
   Marshmallow schema with `partial=True` (consistent with every other
   update route in the app). Purely a port — `AutoPolicyCreateSchema`
   already exists and could become `AutoPolicyUpdateSchema(partial=True)`
   with an added `validate.OneOf([...])` on `policy_status`.

---

## Status

| Item | Status |
|---|---|
| Models read (`AutoPolicy`, `AutoVehicle`, `AutoVehicleCoverage`, `AutoDriver`, `AutoChangeLog`) | ✅ Done |
| Full route-by-route read (`policies.py`, `vehicles.py`, `drivers.py`, `changes.py`, `documents.py`) | ✅ Done |
| Service-layer read (`state_service.py`, `legacy_migration_service.py`, `change_doc_service.py` header, `applied_quote_parser.py` header) | ✅ Done |
| Schema read (`app/api/schemas.py` auto-policy section) | ✅ Done |
| RBAC scoping check | ✅ Done — **gap found, finding #1 — fixed, see "Fixed during this audit" above** |
| Optimistic locking check | ✅ Done — **gap found, finding #2 — fixed, see "Fixed during this audit" above** |
| Frontend type/field consistency spot-check (`autoApi.ts` vs. backend serializers) | ✅ Done — consistent, no drift found |
| `AutoPolicy`/`PolicyTerm` drift check | ✅ Done — **gap found, finding #3 — fixed, see "Fixed during this audit" above** |
| Fixes applied | ✅ F1 (RBAC scoping) + F2 (optimistic locking) + F3 (field lock + status mirror) + F4 (surfaced doc-gen failures) + F5 (parser format guard) + F6 (file rename) + F7 (state-service test coverage) all implemented, migrated, and tested (50/50 passing) |
| 5b. Home Policy | ⬜ Not started |
| 5c. Commercial Coverage v2 | ⬜ Not started |
| 5d. Commercial Application wizard | ⬜ Not started |

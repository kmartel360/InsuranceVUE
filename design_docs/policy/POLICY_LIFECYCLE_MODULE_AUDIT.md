# Policy Lifecycle Module Audit

Started: 2026-10-17 · Phase 3 of `../CODE_AUDIT_PLAN.md` ("Policy Lifecycle (core)").

**Scope reviewed:** `models.py` (`Policy`, `PolicyEvent`, `PolicyInsured`),
`app/api/policy.py` (full file), `app/api/policy_event.py` (full file),
`app/services/policy/policy_lifecycle_service.py`,
`app/services/policy/policy_event_service.py`,
`app/services/policy/policy_event_handler.py`,
`app/services/policy/ledger_service.py`, `app/api/utils.py` (policy/event
scoping helpers), `docs/modules/policies.md`,
`app/api/auto_policy/policies.py` (`bind_quote`, named-insureds write path),
`frontend-primevue/src/services/policiesApi.ts`,
`frontend-primevue/src/components/policies/PolicyInformationPanel.vue`.

This is a **review-only pass** — nothing below has been fixed yet except the
one pure-doc correction noted in "Fixed during this audit". Everything else
is Medium/High risk (money/data-integrity adjacent) and needs explicit
sign-off before any code changes, per the standing process.

---

## Fixed during this audit

| # | Fix | Files |
|---|---|---|
| F1 | Stale `policy_status` enum in the data-model table — doc said `quote \| active \| cancelled \| expired \| reinstated`; actual values ever written by code are `pending` (quote), `active`, `cancelled`, `lapsed`, `non_renewed`, `renewed` (old term superseded by a later renewal), `expired` (nightly job). `reinstated` is never written — reinstate (`REI`) sets status back to `active`. | `docs/modules/policies.md` |
| F2 | **Finding #1 fixed**: added `unknown = EXCLUDE` to `PolicySchema.Meta`; `update_policy()` now calls `check_version()`/`increment_version()` (mirrors `account.py` exactly) and returns 409 `{'error': 'Version conflict', 'current_version', 'provided_version'}` on mismatch. Verified empirically that `PolicySchema().validate({'version': 5}, partial=True)` no longer raises `Unknown field`. Test added: `test_update_policy_stale_version_returns_conflict` (replaces the old known-gap test). | `app/api/schemas.py`, `app/api/policy.py`, `tests/test_policy.py` |
| F3 | **Finding #2 fixed**: `perform_action()` now rejects any action on a `policy_status == 'renewed'` (superseded) term, and requires `is_active == True` for every action except `reinstate` (which requires `is_active == False`). Tests added: `test_perform_action_blocks_double_cancel`, `test_perform_action_blocks_reinstate_on_superseded_renewed_term`. | `app/services/policy/policy_lifecycle_service.py`, `tests/test_policy.py` |
| F4 | **Finding #3 fixed**: `bind_quote()`'s named-insureds write is now full-replace (delete-then-add) when `named_insured_ids` is present in the payload, matching the canonical `PUT /policies/<id>/insureds` semantics. Also fixed a confirmed-real bug found along the way: `from app.models import UserCommissionAgreement` (no `app/models.py` exists — this would raise `ModuleNotFoundError` the first time that branch ran) → now uses the already-imported `models.UserCommissionAgreement`. No dedicated regression test added (would require a full commission-agreement chain fixture — out of scope for this pass); verified by code read only. | `app/api/auto_policy/policies.py` |

---

## Findings (1-3 fixed 2026-10-17 as F2-F4 above; full detail kept here as the record of what was found and why)

| # | Severity | Location | Issue |
|---|---|---|---|
| 1 | **Critical — confirmed currently broken, not just theoretical** | `app/api/policy.py` `update_policy()` (`PUT /policies/<id>`), `app/api/schemas.py` `PolicySchema.Meta` | **`PUT /policies/<id>` fails with a 400 error on every call that includes `version` — which is every call `PolicyInformationPanel.vue` makes.** Root cause, empirically verified (`PolicySchema().validate({'version': 5, ...}, partial=True)` → `{'version': ['Unknown field.']}`): `PolicySchema.Meta` has no `unknown = EXCLUDE` (unlike `AccountSchema.Meta`, which does), so Marshmallow's default `unknown=RAISE` applies. Since `version` is declared `dump_only=True`, it's excluded from the schema's *load* fields — so when the frontend includes it in the PUT body, Marshmallow treats it as an undeclared/unknown key and rejects the whole request with `{'version': ['Unknown field.']}` before any business logic runs (`update_policy()` calls `policy_schema.validate(data, partial=True)` first and returns the errors dict as a 400 if non-empty). <br>Compounding this: even if the unknown-field rejection weren't there, `update_policy()` **still never calls** `check_version`/`increment_version`/`VersionMismatchError` (imported at the top of `policy.py` but zero other occurrences in the file) — so there is no actual optimistic-locking enforcement to catch concurrent edits, and `_version` never advances on this route. `AccountDetailPage.vue`'s client update and `CommercialCoverageV2Page.vue` both follow the identical frontend pattern (`version` in payload, `VERSION_CONFLICT` handling) and their backend routes (`app/api/account.py`, `app/api/commercial_coverage_v2/coverage.py`) both correctly implement the check — `policy.py` is the one route that has the frontend contract but not the backend half. <br>**Fix (mirrors the already-proven `account.py` pattern exactly, no design ambiguity):** (a) add `unknown = EXCLUDE` to `PolicySchema.Meta` so `version` (and any other dump_only/extra key) is silently dropped instead of raising; (b) in `update_policy()`, if `'version' in data`, call `check_version(existing_policy, data['version'])` and return `409 {'error': 'Version conflict', 'current_version', 'provided_version'}` on `VersionMismatchError`, same as `account.py` lines ~449-459; (c) call `increment_version(existing_policy)` right before commit, same as `account.py` line 485. |
| 2 | **High** | `app/services/policy/policy_lifecycle_service.py` `perform_action()` | **State-machine preconditions are incomplete — only two guards exist in the whole method:** (a) `policy.issued_at is not None` (must not be a quote), and (b) `action == 'reinstate' and policy.is_active` → blocked. Everything else is unguarded: <br>• **Double-apply of terminal actions**: `cancel`, `non_renew`, `lapse`, `renewal`, and `policy_change` have no check that the policy is currently `is_active` before proceeding. You can `cancel` an already-cancelled (or already-lapsed/non_renewed/renewed/expired) policy a second time, creating a second `XLC` event and a second set of (likely negative) ledger/commission entries — double-counting risk on a money-adjacent entity. Symmetric with finding (b) below, reinstate is the *only* action with any "current state" guard; all the others should have the mirror-image check (`is_active == True` required). <br>• **Reinstating a superseded term**: the reinstate guard only checks `is_active` — it does **not** exclude `policy_status == 'renewed'`. A `'renewed'` row is an *old term* that has already been superseded by a newer renewal term sharing the same `policy_number` (see `_renew()`, which sets the old term's `is_active=False, policy_status='renewed'` and creates a brand-new `Policy` row for the new term). Nothing stops calling `reinstate` on that old, superseded term — which would set `is_active=True, policy_status='active'` on it while the newer term is *also* still active, giving two simultaneously-active `Policy` rows sharing one `policy_number`. That corrupts anything that assumes at most one active term per `policy_number` (commission calc, billing ledger, `hard_delete()`'s "find the one `'renewed'` prior term" lookup, `rebuild_policy_state()`'s "is there a newer term" lookup, and the Policies tab UI itself). <br>Recommend: before dispatching on `action`, assert `policy.policy_status != 'renewed'` for every action (an old superseded term should never accept *any* lifecycle action again — it's history), and require `policy.is_active == True` for every action except `reinstate`, which requires `is_active == False`. |
| 3 | **Low/Medium (inconsistent path, not yet proven harmful)** | `app/api/auto_policy/policies.py` `bind_quote()`, lines ~235-240 | The named-insureds write here is **add-only**: `if not models.PolicyInsured.query.filter_by(policy_id=..., member_id=mid).first(): db.session.add(...)` — it never removes a `PolicyInsured` row that's no longer in `named_insured_ids`. This differs from the canonical full-replace semantics of `PUT /policies/<id>/insureds` (delete-then-recreate). Low risk today because `bind_quote()` can only run once per `AutoPolicy` (guarded by `if auto_p.policy_status != "quote": return 400`, and `policy_status` flips to `"active"` at the end) — so there's normally only one write. But if a bind request is retried after a partial failure (e.g. client resubmits with a *different* `named_insured_ids` list because the user corrected a selection, and the first attempt had already flushed some `PolicyInsured` rows before failing later in the request), stale rows from the first attempt would survive silently. Recommend making this a full-replace (`delete-then-add`) to match the canonical route, for consistency and defensiveness — or confirming the frontend genuinely never retries this call with a changed insureds list, in which case this is fine as-is and just worth a one-line comment explaining why add-only is safe here. |
| 4 | **Info (verified non-issue)** | `app/api/policy_event.py` `update_policy_event()` | Checked against the audit-plan's explicit worry about duplicated side effects on event edits: ledger entries are explicitly deleted (`BillingLedger.query.filter_by(policy_event_id=event.id).delete(...)`) before `ledger_service.write_transaction_entries()` re-writes them, and `CommissionCalculator.calculate_for_transaction()` clears existing `CommissionAllocation` rows for the transaction (`CommissionAllocation.query.filter_by(transaction_id=transaction.id).delete()`) before recalculating. Editing the same event any number of times does not duplicate ledger or commission-allocation rows. No action needed. |
| 5 | **Info (verified non-issue)** | RBAC scoping on all policy/event routes | Every `GET`/`PUT`/`DELETE`/`POST .../actions` route on a specific policy or event calls `policy_in_scope()` / `policy_event_in_scope()` (via `app/api/utils.py`, built during the Phase 1 RBAC work) before acting, and list routes apply the matching `apply_policy_visibility()` / `apply_policy_event_visibility()` filter. Scoping is consistent across this module — no gaps found. |

---

## Current limitations (by design, not bugs — documented for awareness)

- **Renewal chains are modeled as separate `Policy` rows sharing a `policy_number`**, not a single row with a history table. Every piece of logic that needs "the current term" has to independently re-derive it (`is_active == True`, or "no newer `start_date` row exists", or `policy_status != 'renewed'`) — there are at least four separate call sites doing this lookup slightly differently (`_renew()`, `rebuild_policy_state()`, `hard_delete()`, `delete_policy()`/`delete_event()`'s RWL branch). This is the root cause that makes finding #2 possible — there's no single chokepoint that enforces "only one term per `policy_number` may ever be active."
- **`PolicyLifecycleService` methods flush but intentionally don't commit** (documented in the module's own docstring) — the route owns the commit. This is a deliberate, consistent convention across the whole service and is fine, just worth knowing before adding a new method that assumes otherwise.
- **`hard_delete()` is genuinely hard** (bypasses ORM cascades with raw deletes/updates in a specific FK order) and is admin-gated — reviewed and looks correct for its stated purpose, but it's inherently risky by nature (full data purge) and any change to it deserves its own careful review, not a drive-by edit.

## Old / dead code identified

- None found yet in this module specifically — the main waste identified (finding #1's imports) is actually a *missing* implementation, not dead code (the import is live syntax, just unused at the call site).

## Where we can make the system better

1. ~~Implement the missing optimistic-locking check on `PUT /policies/<id>` (finding #1)~~ — **done, F2**.
2. ~~Tighten `perform_action()`'s preconditions (finding #2)~~ — **done, F3**, using the state-machine table below.
3. ~~Decide on finding #3 (bind_quote insureds)~~ — **done, F4**.
4. See the "If rewriting from scratch" section below for longer-term structural ideas not in scope for this pass (not committed to, just recorded for future reference).

### State-machine table (implemented 2026-10-17)

| Action | Required current `policy_status` / `is_active` | Resulting `policy_status` |
|---|---|---|
| `renewal` | `is_active == True`, `policy_status != 'renewed'` | (new term) `active`; old term → `renewed` |
| `policy_change` | `is_active == True`, `policy_status != 'renewed'` | unchanged (`active`) |
| `cancel` | `is_active == True`, `policy_status != 'renewed'` | `cancelled` |
| `non_renew` | `is_active == True`, `policy_status != 'renewed'` | `non_renewed` |
| `lapse` | `is_active == True`, `policy_status != 'renewed'` | `lapsed` |
| `reinstate` | `is_active == False`, `policy_status != 'renewed'` | `active` |

(`'renewed'` is excluded from every row — an old, superseded term should never accept a new action again.)

---

## If rewriting this module from scratch (not committed to — reflection only)

Not in scope for this pass, recorded for future reference:

1. **A renewal chain is a sequence of separate `Policy` rows sharing one `policy_number`, with no hard DB constraint tying them together.** Every "find the current term" question is re-derived ad hoc in at least 4 places (`_renew()`, `rebuild_policy_state()`, `hard_delete()`, `delete_event()`'s RWL branch) — this is the direct root cause of finding #2. A rewrite would add a real `supersedes_policy_id` self-FK plus a partial unique index (`WHERE is_active = true`) on `policy_number`, turning "two active terms" from a possible application bug into an impossible database state.
2. **`PolicyEvent` and `PolicyTransaction` are two hand-synced copies of the same row** (same id, manually copied field-by-field in `update_policy_event()` and `create_event()`). Any new field added to one and forgotten on the other silently breaks commission/ledger calc. A rewrite would merge them into one table, or make one a generated view of the other.
3. **Optimistic locking is bolted on per-route** (manual `check_version`/`increment_version` calls + a separate `unknown = EXCLUDE` schema flag that's easy to forget — this exact omission is what caused finding #1). A rewrite would make both automatic: a schema mixin that sets `unknown = EXCLUDE` + declares `version` for every versioned model, paired with a route decorator that reads/writes `_version` without each route reimplementing it.
4. **"Apply a transaction to a policy" has 3 entry points with slightly different side-effect rules** (`perform_action()`, `PolicyEventService.create_event()`, `PolicyEventService.create_new_business()`) — e.g. which one writes ledger entries and under what premium/issued_at condition differs subtly between them. A rewrite would have one function that all three call into, with one explicit decision table instead of three independently-evolved conditionals.
5. **RBAC scoping is a manual guard repeated at the top of every route** (`policy_in_scope()` / `policy_event_in_scope()` + `abort(404)`) rather than something structurally unskippable — every phase of this audit has had to specifically verify no route forgot it. A rewrite would push this into a decorator or a scoped query wrapper so a new route can't accidentally omit it.
6. **Re-verified 2026-10-18**: Confirmed via a live HTTP test (`tests/test_policy.py::test_perform_action_commission_error_returns_400_not_500`) that `CommissionCalculationError` is already correctly wrapped into `PolicyLifecycleError` (→ 400) in every call path through `perform_policy_action()` — not an actual bug. No code change needed.

---

## Status

| Item | Status |
|---|---|
| Models read (`Policy`, `PolicyEvent`, `PolicyInsured`) | ✅ Done |
| Full route-by-route read (`policy.py`, `policy_event.py`) | ✅ Done |
| Service-layer read (`policy_lifecycle_service.py`, `policy_event_service.py`, `policy_event_handler.py`, `ledger_service.py`) | ✅ Done |
| State-transition trace (issue → renew → cancel → reinstate → non_renew) | ✅ Done — see findings #2 |
| Optimistic-locking coverage check | ✅ Done — see finding #1 (gap found, now fixed — F2) |
| `PolicyInsured` full-replace semantics — only one write path? | ✅ Done — see finding #3 (gap found, now fixed — F4) |
| Event-handler side-effect idempotency (commission recalc, ledger) | ✅ Done — see finding #4 (verified safe) |
| RBAC/ownership scoping | ✅ Done — see finding #5 (verified safe) |
| Stale doc fixed (`docs/modules/policies.md`) | ✅ Done (F1) |
| Findings #1-3 | ✅ Fixed (F2-F4), 36/36 backend tests passing |

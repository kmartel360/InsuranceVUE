# Auto Policy Versioning & Undo — Implementation Plan

Goal: bring a `created_in`/`superseded_in`/`removed_in` provenance pattern (inspired by
`insuranceagency`'s `Policy_Version` design) to the Auto module's vehicles/coverages/drivers, and
finish the "undo last change" feature that already partially exists in
`app/api/auto_policy/changes.py`.

Scope: Auto module only (`AutoPolicy`/`AutoVehicle`/`AutoVehicleCoverage`/`AutoDriver`/
`AutoChangeLog`). Home/Commercial are an optional future phase (Stage 6).

## Stage 1 — Quick win: most-recent-only guard on undo ✅ COMPLETE

File: `app/api/auto_policy/changes.py`, `delete_change()`.

Reject deleting a change log unless it's the most recent one for that policy — today it will
happily restore `before_state` over a log buried in history, silently clobbering whatever later
changes did.

## Stage 2 — Migration: add provenance columns ✅ COMPLETE

Migration: `migrations/versions/auto_change_provenance_001.py` (applied). Models updated in
`models.py`: `AutoVehicle`/`AutoDriver` got `created_in_change_log_id`/`removed_in_change_log_id`;
`AutoVehicleCoverage` got `created_in_change_log_id`/`superseded_in_change_log_id` and its old
`UniqueConstraint('auto_vehicle_id', 'coverage_code')` was replaced with the partial unique index
`uq_auto_vehicle_coverage_current` (`WHERE superseded_in_change_log_id IS NULL`). Verified against
the live DB schema — columns, indexes, and partial unique index all present as designed.

## Stage 3 — Rework the write path ✅ COMPLETE

File: `app/services/auto_policy/state_service.py`.

- `commit_change()` now creates + flushes the `AutoChangeLog` row *before* calling `apply_state()`,
  passing `change_log_id` through; `change_types`/`after_state`/`change_summary` are filled in after.
- `apply_state()` takes `change_log_id: int = None` (default keeps the two other call sites —
  `policies.py`'s `update_assets` and the old before_state-restore paths — working unchanged).
  Vehicles/drivers: stamp `created_in_change_log_id`/`removed_in_change_log_id`. Coverages:
  supersede-and-insert via a new `_coverage_changed()` comparison — a resubmission with no real
  change is a no-op (no duplicate history row); a real change supersedes the old row and inserts a
  new one; a removed code is superseded with no replacement.
- `_serialize_vehicle_snapshot` now filters `v.coverages` to `superseded_in_change_log_id IS NULL`.
- Verified with a scratch functional test (rolled back, no data persisted): provenance stamped
  correctly, old coverage superseded + new row created on a real change, snapshot shows only
  current, and a no-op resubmit does not spawn a duplicate row.

### Follow-up regression found + fixed (2026-10-01)

Missed at the time: every *other* place reading `vehicle.coverages` directly also needed the
`superseded_in_change_log_id IS NULL` filter, or superseded history rows leak back in as if they
were still current (duplicate/stale entries). Found via a user report that the Auto Policy Detail
page's coverage sub-table looked "out of order" — the real cause was superseded rows mixed back in,
not just missing sort order. Fixed:
- `app/api/auto_policy/vehicles.py`'s `_serialize_vehicle()` — the `GET /auto-policy/<id>` detail
  endpoint `AutoPolicyDetailPage.vue` actually reads from (the main bug).
- `app/api/auto_policy/vehicles.py`'s `replace_coverages()` — currently unused by the frontend, but
  filtered anyway for correctness if ever called directly.
- `app/utils/documents/field_resolver.py`'s `_vehicle_row_to_legacy_dict()` — document/certificate
  generation; without this fix, generated documents could print a stale superseded limit/deductible.
- Also added frontend-side sorting (`AutoPolicyDetailPage.vue`'s `sortedActiveCoverages()`, by the
  canonical `COVERAGE_META` order from `autoApi.ts`) since even the filtered, correct set still has
  no inherent category order once coverage rows can be recreated with newer ids after an edit.

### Coverage label/order consolidation (2026-10-01)

Design decision (user asked: DB-backed configurable "coverage matrix" vs. plain ordered list vs.
hardcoded?): coverage codes are a fixed, regulator-defined set (Ontario OPCF/SABS categories), not
something a brokerage customizes or reorders at runtime, and adding a genuinely new code already
requires real code changes elsewhere (extractor regex, document generator) regardless of how the
label/order list is stored — so a dynamic DB-backed matrix would be complexity with no payoff. Kept
as a plain ordered list (array position = sort order, no separate `sort_order` column), but
consolidated from **four** independently-hand-maintained copies down to one per runtime:
- Frontend: `autoApi.ts`'s `COVERAGE_META` is the sole source. `AutoPolicyDetailPage.vue`'s
  duplicate local `COVERAGE_LABELS` now derives from it (`Object.fromEntries(COVERAGE_META.map(...))`)
  instead of hand-copying labels.
- Backend: `change_doc_service.py`'s `COVERAGE_LABELS` (the complete 16-entry one) is the sole
  source; `state_service.py` now imports it instead of keeping its own stale copy that was missing
  6 of the newer OPCF/endorsement codes (meaning change-summary diffs for those codes were showing
  raw codes like `opcf_44` instead of a readable label until now).
- Verified: `pnpm run type-check` clean, backend `py_compile` clean, and a live import check
  confirms no circular-import issue and the full 16-label set loads correctly.

## Stage 4 — Rewrite undo to use provenance instead of snapshot-replay ✅ COMPLETE

Added `AutoPolicyStateService.is_latest_change_log()` and `.undo_change_log()`
(`app/services/auto_policy/state_service.py`) — the latter deletes everything the log
created *first*, then restores (clears) whatever it superseded/removed, then deletes the log row
itself. Order matters: restoring a superseded row to "current" before deleting its replacement
briefly violates the Stage 2 partial unique index (caught by a functional test, fixed).

Both former before_state-replay call sites now use these:
- `app/api/auto_policy/changes.py`'s `delete_change()` — keeps its "not bound" + most-recent guards.
- `app/services/policy/policy_event_handler.py`'s `_revert_auto_change_if_linked()` — now also
  guards on most-recent (raises `ValueError`, surfaced as the route's existing generic 500 handler),
  where previously it had no guard at all.

Verified with a scratch functional test (rolled back): two chained commits, undo the latest
(removes the newly-added vehicle, restores the superseded coverage limit on the other), then undo
the next latest (removes everything back to empty) — no constraint violations, no residue.

## Stage 5 — Frontend polish ✅ COMPLETE (core item; "view as of" left as future optional)

File: `frontend-primevue/src/modules/auto-policy/pages/AutoPolicyDetailPage.vue`.

- New `latestChangeLogId` computed (max `id` across all `changeLogs`, bound or not) and
  `canDiscard(log)` helper, mirroring the backend's `is_latest_change_log` check.
- The Pending Drafts "Discard" button is now `:disabled="!canDiscard(data)"` with a tooltip
  explaining why ("Undo newer changes on this policy first") when disabled.
- `discardDraft()` also guards itself (toast + early return) for defense-in-depth, not just the
  button's disabled state.
- Verified clean via `pnpm run type-check`.

Not done (left optional, no current need): an "as of this change" lookback toggle using Stage 3's
point-in-time capability — nothing in the plan required it, no `as_of_change_log_id` read endpoint
was actually built since it was flagged as a bonus, not a requirement.

## Stage 6 (optional, future) — Extend pattern to Home ⬜ NOT STARTED

Repeat the same shape for `HomePolicyDetail` if point-in-time lookback becomes valuable there too.
Not started until Stages 1-5 are proven out on Auto.

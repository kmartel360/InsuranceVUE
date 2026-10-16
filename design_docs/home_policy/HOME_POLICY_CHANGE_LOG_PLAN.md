# Home Policy Change Log — Implementation Plan

Goal: bring `HomePolicyDetail` changes up to the same standard as the Auto module
(`../auto_policy/AUTO_POLICY_VERSIONING_PLAN.md`) — every structural change tracked with a before/after
diff, and the ability to undo the most recent one.

## Why this isn't a direct port

`HomePolicyDetail` is architecturally simpler than Auto: **one flat row per policy**
(scalar columns + one `endorsements` JSON array), not a collection of child rows
(`AutoVehicle`/`AutoDriver`/`AutoVehicleCoverage`). There is nothing to "supersede" — a
policy only ever has one current `HomePolicyDetail` row. That means:
- **No provenance columns / partial-unique-index dance needed** (Stages 1-2 of the Auto
  plan don't apply) — there's no multi-row collision to avoid.
- **Undo is simpler**: restoring `before_state` is always just overwriting the single row's
  scalar fields back — no ordering gotcha like Auto's coverage supersede/restore had.
- The real gap: today `HomePolicyChangePage.vue`'s "Make a Change" flow calls the exact
  same untracked `PUT /home-policy/<id>` that the initial coverage editor uses — **no
  before/after diff is ever captured, and there is no undo**. That's what this plan fixes.

## Current state (confirmed before writing this plan)

- `_serialize_detail()` in `app/api/home_policy/home_policies.py` already returns every
  `HomePolicyDetail` field — **no serializer field-drop bug exists here** (unlike the one
  found and fixed in Auto's `_serialize_vehicle`/`_serialize_driver`). Nothing to fix there.
- "Import from PDF" already exists on `HomePolicyCoverageEditPage.vue` (done earlier this
  session). Nothing to do there.
- "Generate Document" button is still missing from `HomePolicyDetailPage.vue` — quick win,
  tracked as Stage H0 below.
- `HomePolicyChangePage.vue`'s `_doSave()` → `homeApi.save()` → `PUT /home-policy/<id>` is
  the same untracked upsert used everywhere; `commitWithBind()` separately calls
  `policiesApi.action(..., action: "policy_change")` to create the premium/commission
  transaction (`PolicyEvent`), but the *structural* diff (what fields actually changed) is
  never captured or logged.

## Stage H0 — Quick win: Generate Document button on Home detail page ✅ COMPLETE

Same as the Auto one: wire `GenerateDocumentDialog.vue` onto `HomePolicyDetailPage.vue`,
scoped via the policy's `client_customer_code`.

## Stage H1 — New model + migration: `HomePolicyChangeLog` ✅ COMPLETE

New table, modeled on `AutoChangeLog` but keyed directly on `policy_id` (no `HomePolicy`
wrapper object exists the way `AutoPolicy` does for Auto):

```python
class HomePolicyChangeLog(db.Model):
    __tablename__ = 'home_policy_change_log'
    id                     = db.Column(db.Integer, primary_key=True)
    policy_id              = db.Column(db.Integer, db.ForeignKey('policy.id', ondelete='CASCADE'), nullable=False, index=True)
    effective_date         = db.Column(db.Date, nullable=False)
    before_state           = db.Column(db.JSON)  # full HomePolicyDetail snapshot before
    after_state            = db.Column(db.JSON)  # full HomePolicyDetail snapshot after
    change_summary         = db.Column(db.JSON)  # [{"field": "...", "before": "...", "after": "..."}]
    notes                  = db.Column(db.Text)
    requested_by           = db.Column(db.String(255))
    premium_change         = db.Column(db.Numeric(10, 2), nullable=True)
    premium_type           = db.Column(db.String(20), nullable=True)
    premium_notes          = db.Column(db.Text, nullable=True)
    change_document_id     = db.Column(db.Integer, db.ForeignKey('documents.id', ondelete='SET NULL'), nullable=True)
    linked_policy_event_id = db.Column(db.Integer, db.ForeignKey('policy_event.id', ondelete='SET NULL'), nullable=True)
    created_at             = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
```
No provenance columns on `HomePolicyDetail` itself — undo just means re-applying
`before_state` onto the single row, no partial unique index needed.

## Stage H2 — `HomePolicyStateService` ✅ COMPLETE

> Edge case found + fixed during verification: undoing the very first change ever made
> (where `before_state` represents "no `HomePolicyDetail` row existed") must **delete**
> the row on undo, not null out `policy_type` (a NOT NULL column). Detected via
> `before_state.get("policy_type") is None`.

New file `app/services/home_policy/state_service.py`, mirroring `AutoPolicyStateService`
but simplified for the single-row model:
- `snapshot(policy_id)` — current `HomePolicyDetail` as a dict (reuses `_serialize_detail`'s
  field list, minus `id`/`policy_id`/timestamps).
- `diff(before, after)` — per-field before/after list for changed scalars, plus
  added/removed/changed entries for the `endorsements` array (matched by `code`).
- `apply_state(policy_id, after_state)` — upsert the row's fields (extract the existing
  logic out of `upsert_home_policy()` so both the tracked and untracked paths share it).
- `commit_change(policy_id, after_state, effective_date, notes, requested_by)` — create +
  flush the change log row (capturing `before_state` first), `apply_state()`, diff, fill in
  `after_state`/`change_summary`, commit.
- `is_latest_change_log(log_id)` / `undo_change_log(log_id)` — undo = `apply_state()` back
  to `before_state` + delete the log row. Guard: only the latest log for a policy may be
  undone (same rule as Auto, same reasoning — an older undo would clobber a newer change).

## Stage H3 — API routes ✅ COMPLETE

New file `app/api/home_policy/changes.py`, registered alongside the existing
`home_policy_bp` routes:
- `GET /<policy_id>/changes` — list change logs (newest first).
- `POST /<policy_id>/changes/commit` — body `{after_state, effective_date, notes?, requested_by?}`.
- `DELETE /<policy_id>/changes/<log_id>` — undo (bound + most-recent-only guards, mirroring
  `auto_policy/changes.py`'s `delete_change()`).
- `PATCH /<policy_id>/changes/<log_id>/financials` — set `premium_change`/`premium_type`/
  `premium_notes`/`linked_policy_event_id` (mirrors Auto's equivalent).

`upsert_home_policy()` (the existing untracked `PUT`) stays as-is for
`HomePolicyCoverageEditPage.vue`'s initial-setup use case — same split as Auto's
`/assets` (untracked) vs `/changes/commit` (tracked).

## Stage H4 — Frontend: track changes from the "Make a Change" page ✅ COMPLETE

`HomePolicyChangePage.vue`: replace `_doSave()`'s direct `homeApi.save()` call with
`homeApi.commitChange(policyId, { after_state: form.value, effective_date, notes })`, then
link the resulting change log to the bound `PolicyEvent` the same way Auto does
(`patchChangeFinancials` with `linked_policy_event_id`).

`homeApi.ts`: add `HomePolicyChangeLog` type + `commitChange`/`listChanges`/`deleteChange`/
`patchChangeFinancials` functions (mirrors `autoApi.ts`'s equivalents).

## Stage H5 — Frontend: change history + undo on the detail page ✅ COMPLETE

`HomePolicyDetailPage.vue`: add a "Change History" card listing `HomePolicyChangeLog` rows
(effective date, summary, premium), with an "Undo" button enabled only on the single most
recent log — mirrors Auto Stage 5's `canDiscard()` guard exactly.

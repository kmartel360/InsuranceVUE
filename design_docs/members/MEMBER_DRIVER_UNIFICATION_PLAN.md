# Member ↔ Auto Driver Unification Plan

Started: 2026-10-17 · Follow-up to `MEMBERS_MODULE_AUDIT.md`. Not started —
this is a design proposal awaiting sign-off before any schema work begins.

## Why this exists

`AutoDriver` was apparently meant to eventually resolve to a canonical
`AccountMember` (see evidence below), so a person's identity data is entered
once and reused across every policy they're a driver on. That link was never
finished. Today `AutoDriver` is a fully independent, denormalized "person"
record per auto policy, only *optionally* tagged with a `linked_member_id`
that's used once, at creation time, to pre-fill a form — never kept in sync
afterward.

### Evidence this was the original intent

- `AccountMember.is_driver_only` and `AutoDriver.linked_member_id` were added
  in two consecutive migrations on the same day
  (`f4082b627d73` → `6b52365f7a44`, 2026-07-29).
- `is_driver_only`'s docstring: *"True for members that exist purely to back
  an AutoDriver link (e.g. an employee/occasional driver picked up from a
  quote PDF import)... promote via the Edit Member dialog to surface as a
  real contact."*
- `AutoDriver.linked_member_id`'s comment: `# nullable stub for future
  integration`.
- `6b52365f7a44`'s backfill comment: *"Members that were is_driver_only=True
  are intentionally NOT linked — they had no business being in the Contacts
  list already."*
- The one surviving cross-policy feature,
  `GET /members/<id>/latest-driver` (`app/api/auto_policy/drivers.py`),
  looks up a member's most recent `AutoDriver` row across **all** policies to
  pre-fill license/claims/conviction history on a **new** driver record — a
  one-time copy, not a live link.
- Confirmed via repo-wide grep: nothing sets `is_driver_only=True` anymore.
  It's dead weight — always `False` in practice, hardcoded `False` by
  `_serialize_member()` regardless.

### Problem this causes today

- The same person's name/DOB/license info can exist in up to N+1 places (one
  `AccountMember` + one independent copy per `AutoDriver` row across N
  policies) with no mechanism keeping them consistent.
- Editing a driver's name or DOB on Policy A silently does **not** update the
  same person's `AutoDriver` row on Policy B, even when both are tagged with
  the same `linked_member_id`.
- There's no "all driver records for this member" view — only the one
  most-recent lookup used for pre-fill.

### Why a "read-through from member" fix doesn't work (ruled out 2026-10-17)

The first draft of this plan proposed making name/DOB/licence fields live
on `AccountMember` only, with `AutoDriver` reading through to them. That's
wrong, because it collides with the Auto Policy versioning model
(`design_docs/auto_policy/AUTO_POLICY_VERSIONING_PLAN.md`):

- `AutoPolicyStateService.diff()` (`app/services/auto_policy/state_service.py`)
  treats every one of `DRIVER_FIELD_LABELS` (name, DOB, licence
  number/class/province, role, etc.) as change-log-worthy, human-reviewed
  data — `commit_change()` requires an explicit `effective_date` and stamps
  `created_in_change_log_id`/`removed_in_change_log_id` on every row it
  touches, which `undo_change_log()` later depends on to reverse safely.
- A cross-policy cascade from editing the member would have to either (a)
  fabricate a change-log entry on every *other* policy with no real
  `effective_date`/human decision behind it, or (b) silently write the row
  with no log entry at all — invisible to undo, unexplained in that policy's
  history. Both break the audit trail the versioning system exists to
  provide.
- There's also no way to automate the choice of *how* to apply it per policy
  — one linked policy might be bound/in-force (needs a dated endorsement),
  another might still be a draft (a direct correction is fine). That's
  inherently a per-policy human decision, not something a cascade can infer.

**Conclusion: `AutoDriver` keeps its own full, independently-versioned copy
of every field in `DRIVER_FIELD_LABELS`, unchanged from today.** The fix is
drift *detection*, not drift *elimination* — see below.

### Hard-delete safety gap (found 2026-10-17, pre-existing — not caused by this plan)

`delete_member_global()` (`app/api/account_members.py:790`) has **no server-side
guard today**. It cascades `AccountMemberLink` and `PolicyInsured` rows
(required FKs, `ondelete='CASCADE'`) with nothing but a cosmetic frontend
confirm dialog (`MemberDetailPage.vue`) standing in the way — that dialog
shows counts but does not block, and can be bypassed entirely via a direct
API call. It also says nothing about driver links at all.

**New rule (agreed 2026-10-17, tightened same day): a member can never be
hard-deleted if they have *any* link to an account, policy, or driver record
— ever, including historical/ended/removed ones.** `AutoChangeLog`'s
`before_state`/`after_state` are self-contained JSON snapshots
(`_serialize_driver_snapshot()`, `app/services/auto_policy/state_service.py`)
so the readable change history survives independent of the live row — but
the live row still carries the `created_in_change_log_id`/
`removed_in_change_log_id` provenance stamps that `undo_change_log()` and any
direct driver-record lookup rely on. Deleting it breaks that, even for a
driver already removed from the policy. So there's no safe "driver-only"
carve-out: the only members eligible for hard delete are ones with **zero**
rows in `AccountMemberLink`, `PolicyInsured`, **and** `AutoDriver` — i.e.
genuinely untouched/junk/test records, never a real driver anywhere, ever.

This needs two changes beyond the driver-unification work itself:
- `delete_member_global()`: add a real check — return 409 with the specific
  account links / policy roles / driver records found if any exist, before
  touching the DB. Only proceed to `db.session.delete(member)` if all three
  are empty.
- `MemberDetailPage.vue`'s `confirmDeleteMember()`: if blocked, show why
  (list the links/roles/driver records) with no delete path at all. Since
  hard-delete is now only reachable for members with zero real history, the
  existing single-click confirm is fine as-is — no stronger confirmation
  tier needed.

This resolves Open Question 2 below: since the application-layer guard
now ensures `delete_member_global()` never reaches a member with any
`AutoDriver` row, `RESTRICT` on `AutoDriver.member_id` is correct — it acts
as a defense-in-depth DB-level check (loud failure if the guard ever has a
bug) rather than something relied on as the primary mechanism.

---

## Proposed end state

1. **`AutoDriver.member_id` becomes a required FK** (`account_members.id`,
   `ondelete='RESTRICT'` — resolved, see "Hard-delete safety gap" above). No
   more nullable `linked_member_id` stub. Used purely for **identity resolution**
   (search, pre-fill-on-create, merge-safety, "same person" grouping) — never
   as a live data source for any other policy's row.
2. **`AutoDriver` keeps its own stored identity fields, unchanged.** Name,
   DOB, licence number/class/province, role, etc. stay exactly as they are
   today — independently editable and versioned per policy via the existing
   `commit_change()`/`AutoChangeLog` flow. No read-through, no shared live
   value.
3. **Drift detection + guided "apply elsewhere" action (new).** When a
   driver row linked to `member_id = X` is edited (or the member's profile is
   edited directly), compare it against every other *active* `AutoDriver` row
   sharing that `member_id`. If any differ on a `DRIVER_FIELD_LABELS` field,
   surface it — e.g. a banner on the Member detail page ("this person's info
   differs on policies #123, #456 — review") and/or a toast right after
   saving a driver edit. Selecting "apply to policy #456" opens that policy's
   normal driver-edit form **pre-filled** with the new values — the user
   still explicitly reviews/saves it through that policy's own
   `commit_change()` path (its own `effective_date`, its own log entry, fully
   undoable). This eliminates re-typing without eliminating the audit trail.
4. **"Add Driver" always resolves to a real `AccountMember`.** Reuse the
   existing `MemberFinderDialog.vue` component (already used elsewhere in the
   Members module) to either pick an existing member or create one inline —
   never a bare name typed into a silo. Picking an existing member still only
   *pre-fills* the new driver row (same one-time-copy behavior as today's
   `/members/<id>/latest-driver`), it does not read through.
   - **Pre-fill source fix (new).** Today `/members/<id>/latest-driver`
     (`app/api/auto_policy/drivers.py:61`) orders candidates by
     `added_date desc, id desc` — i.e. whichever `AutoDriver` row was
     *created* most recently, regardless of which one was actually edited
     last. Change the ordering to `updated_at desc` (a better freshness
     signal), but since `updated_at` is bumped by non-identity edits too
     (convictions/claims/lapses), don't fully trust it: also compare the
     auto-picked candidate against every other active row on
     `DRIVER_FIELD_LABELS` only. If they all agree, pre-fill silently as
     today. If they disagree, show the candidates (policy #, added/updated
     date, differing fields) and let the user pick instead of guessing.
5. **Drop `AccountMember.is_driver_only`** (the stored column). If a "this
   member exists only as a driver, not a real contact" concept is still
   useful for UI filtering, keep it as the already-correct **computed**
   property currently living in the `/members/audit` endpoint
   (`bool(m.policy_drivers) and not any active account link`) — never a
   plain writable column again.

---

## Migration phases (draft — needs sign-off before scheduling)

### Phase 1 — Backfill `member_id` for existing drivers (data-only, no schema change yet)
- For every `AutoDriver` row with `linked_member_id` already set: no-op,
  already resolved.
- For every `AutoDriver` row *without* a `linked_member_id`: attempt a
  conservative match against `AccountMember` by
  `(first_name, last_name, date_of_birth)` scoped to members ever linked to
  the same account as the policy. Flag (don't auto-merge) ambiguous or
  no-match cases into a review report — do **not** auto-create new members
  in this phase.
- Output: a report of auto-matched / probable-matched / ambiguous / unmatched
  counts for human review before touching the schema.
- **Dry-run script built and run 2026-10-17**:
  `test scripts/auto_driver_member_match_dryrun.py` (read-only, no writes).
  Uses a 3-tier match confidence instead of a flat match/no-match: (1)
  **auto-matched** — unique name match AND both DOB values present and equal;
  (2) **probable** — unique name match but DOB is blank on one/both sides (no
  actual conflict, just missing data — common since `AccountMember.dob` is
  optional); (3) **ambiguous** — multiple name-matching candidates, or a real
  DOB conflict. Against the current dev DB (small dataset, 6 unresolved
  rows): 0 auto-matched, 5 probable, 0 ambiguous, 1 unmatched, 0 unresolvable
  accounts. The one unmatched row is a person who's a driver on one account's
  policy but not yet a linked Contact on that specific account (expected
  case, not a bug). Needs to be re-run against production data before
  scheduling Phase 2 — this confirms the tooling and 3-tier approach work,
  not the real-world volume.

### Phase 2 — Schema migration
- Add `AutoDriver.member_id` (nullable at first, to allow staged rollout).
- Backfill `member_id` from `linked_member_id` for already-matched rows.
- For unmatched rows from Phase 1's report: either create new `AccountMember`
  records (bulk, reviewed) or require manual resolution via an admin UI
  before the column can become `NOT NULL`.
- Once 100% backfilled: add `NOT NULL` constraint, drop `linked_member_id`.

### Phase 3 — Application code changes
- `app/api/auto_policy/drivers.py`: `add_driver` requires `member_id`,
  resolved via `MemberFinderDialog` (pick existing or create inline) instead
  of free-typed name/DOB. `update_driver` is unaffected otherwise — it keeps
  writing its own `first_name`/`last_name`/etc. exactly as today.
- New drift-check endpoint, e.g. `GET /members/<id>/driver-drift`: returns
  other active `AutoDriver` rows sharing this `member_id` whose
  `DRIVER_FIELD_LABELS` values differ from the one just edited. Called after
  a driver save and from the Member detail page.
- Frontend: a dismissible banner/toast listing the differing policies with a
  per-policy "Apply here" action that opens that policy's existing driver
  edit form pre-filled with the new values (reuses the existing driver-edit
  UI and its existing `commit_change()` save path — no new write path).
- Update `/members/<id>/latest-driver` to order by `updated_at desc`
  instead of `added_date desc`, and to also return whether any other active
  row for this member disagrees on `DRIVER_FIELD_LABELS` (plus those
  candidates' summaries) so the frontend can show a chooser instead of
  silently returning one row when there's a real conflict.
- Drop `AccountMember.is_driver_only` column + schema field; replace reads
  with the computed property.

### Phase 4 — Verification
- Regression test: editing a driver's DOB does **not** touch any other
  policy's `AutoDriver` row — only flags it via the drift-check endpoint.
- Regression test: the drift-check endpoint correctly ignores
  differences on fields outside `DRIVER_FIELD_LABELS` (e.g. `claims`,
  `convictions`, which are expected to differ per policy and are not drift).
- Regression test: merging two duplicate members correctly re-points
  `AutoDriver.member_id` (same pattern already used for `linked_member_id` in
  `merge_member()` — no unique constraint conflict expected, confirmed safe
  during the Members module audit).
- Regression test: `delete_member_global()` returns 409 for a member with
  any account link, policy role, or `AutoDriver` row — active or historical
  — and only succeeds for a member with zero rows across all three.

---

## Open questions (need answers before Phase 1 starts)

1. **~~Should license fields live on the member or be snapshotted
   per-policy?~~ Resolved 2026-10-17** — snapshotted per-policy, unchanged
   from today. The versioning/change-log model (see above) requires it; no
   further discussion needed.
2. **~~`ondelete` behavior for `AutoDriver.member_id`~~ Resolved 2026-10-17**
   — `RESTRICT`, paired with an application-layer guard in
   `delete_member_global()` that blocks hard-delete entirely if the member
   has any `AccountMemberLink`, `PolicyInsured`, or `AutoDriver` row (active
   or historical). `RESTRICT` is defense-in-depth only — it should never
   actually fire against real data once the guard is in place. See "Hard-
   delete safety gap" above.
3. **~~Ambiguous-match handling in Phase 1~~ Dry-run script built and run
   2026-10-17** — `test scripts/auto_driver_member_match_dryrun.py`
   (read-only). Against the current dev DB (small sample, 6 unresolved
   rows): 0 auto-matched, 5 probable (unique name match, DOB just blank —
   not a real conflict), 0 ambiguous, 1 unmatched (expected case — driver on
   one account's policy, not yet a linked Contact on that account). Confirms
   the 3-tier matching approach works; **still needs to be re-run against
   production data** to know the real volume before scheduling Phase 2 — the
   tooling is ready, just point it at prod.
4. **~~Frontend scope~~ Resolved 2026-10-17** — driver forms live in
   `frontend-primevue/src/modules/auto-policy/components/DriverCard.vue`
   (the actual field-level edit form, incl. the "Link existing driver"
   button wired to `MemberFinderDialog`), used from
   `AutoPolicyAssetsPage.vue`, `AutoPolicyChangePage.vue`, and
   `AutoPolicyNewBusinessPage.vue` (wizard). Read-only driver display is in
   `AutoPolicyDetailPage.vue`. The `AutoDriver` TS type lives in
   `frontend-primevue/src/services/autoApi.ts`. The drift-check banner
   should live on the Member detail page (`MemberDetailPage.vue`) since
   that's where someone edits a member profile directly; the "apply
   elsewhere" pre-fill target is `DriverCard.vue`'s existing fields.
5. **Drift-check trigger scope (new)** — run the check synchronously right
   after every driver save (simple, immediate feedback) vs. a periodic
   background job surfaced on the Members audit page (catches drift from any
   source, including direct DB edits/imports, at the cost of being delayed).
   Leaning synchronous-after-save for the common case plus a column on the
   existing `/members/audit` endpoint for the periodic/global view — needs
   confirmation before Phase 3.
6. **Pre-fill chooser UX — Resolved 2026-10-17** — simple pick list (policy #,
   last updated, differing fields), defaulted to the most-recently-updated
   candidate, with an explicit "start blank" option. No side-by-side diff
   view needed.

## Status

| Phase | Status |
|---|---|
| 1 — Backfill match report | 🔲 Not started |
| 2 — Schema migration | 🔲 Not started |
| 3 — Application code changes | 🔲 Not started |
| 4 — Verification | 🔲 Not started |

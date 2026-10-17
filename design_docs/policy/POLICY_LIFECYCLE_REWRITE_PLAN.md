# Policy Lifecycle Rewrite — Plan

Companion to [POLICY_LIFECYCLE_MODULE_AUDIT.md](POLICY_LIFECYCLE_MODULE_AUDIT.md)'s
"If rewriting this module from scratch" section. This is a planning document —
**nothing here is implemented yet.** It exists to scope impact, surface open
questions, and propose a phased rollout once those questions are answered.

---

## Key discovery before anything else: this rewrite was already started once

`migrations/versions/policy_transaction_rewrite_001.py` (2026-08-29) is titled
*"Introduce PolicyTransaction, CommissionAllocation, PolicyChangeLog,
HomePolicyDetail"* and its own docstring says:

```
Replaces: policy_event, commission_calculations, billing_ledger (COMMISSION_EARNED only)
```

This is **exactly** structural idea #2 from the audit (merge `PolicyEvent` and
`PolicyTransaction`). It got partway there and then stopped:

| Planned (per migration docstring) | What actually happened |
|---|---|
| `commission_calculations` → `commission_allocations` | ✅ Done — `CommissionCalculator` only writes `CommissionAllocation` now, confirmed live in `app/api/commission_calculations.py`, `app/api/analytics.py`, `app/api/organizations.py`. |
| `policy_event` → `policy_transactions` (i.e. retire `PolicyEvent`) | ❌ Did not happen — `PolicyEvent` is still the canonical model everywhere (routes, lifecycle service, event handler, frontend). `PolicyTransaction` was kept as a **hand-synced mirror row with the same id**, created/updated alongside every `PolicyEvent` purely so `CommissionAllocation.transaction_id` has something to point at. |
| `billing_ledger` → dropped ("all rows are COMMISSION_EARNED duplicates") | ❌ Did not happen — `BillingLedger` (`models.py:3103`) is still actively written by `ledger_service.write_transaction_entries()` for `PREMIUM_RECEIVABLE` / `COMMISSION_EARNED` / `REMITTANCE_DUE`, and read by `get_ar_balance()` / `get_trust_balance()`. |
| `policy_change_logs` (generic cross-domain change log) | ❌ Reversed — dropped entirely by a later migration (`c48fd484f68c_drop_legacy_homecoverage_and_...`), replaced by a **Home-policy-specific** `HomePolicyChangeLog` / `home_policy_change_log` table (`app/services/home_policy/state_service.py`) that has nothing to do with `PolicyTransaction`. |

So this isn't a greenfield "what would I do differently" exercise — it's
**finishing (or formally abandoning) a migration that was already attempted
and left half-done**. That changes the shape of the questions I need answered
(see "Open questions" below) before I can write an actual implementation plan
for structural idea #2.

---

## Impact map, per structural idea

### 1. Renewal chain has no DB-level "only one active term" guarantee

**Proposed change:** add `Policy.supersedes_policy_id` (nullable self-FK, set
by `_renew()` on the *new* term pointing at the old one) + a partial unique
index `ON policy (policy_number) WHERE is_active = true`.

**Partial unique index — ✅ IMPLEMENTED** (the `supersedes_policy_id` FK itself
is not — superseded by the Phase D identity-split design below, see "Revisited
at scale"). Migration
`migrations/versions/6b32d7f647e1_fix_duplicate_active_policy_terms_and_.py`:
first runs the generic data-fix pass (groups by `(client_customer_code,
policy_number)`, keeps only the latest-`start_date` row active per group,
sets every other row to `policy_status='renewed'`, `is_active=False`), prints
a before/after report, then creates
`ix_policy_unique_active_policy_number` (`UNIQUE ... WHERE is_active = true`).
Applied to the local dev DB: fixed exactly the same 13 ids documented in the
table below, confirmed 0 remaining duplicate-active groups, index confirmed
present via `pg_indexes`. **Important divergence found while doing this:**
the `Remote_dev_18` Postgres-extension/MCP connection is a **different**
dataset from the local dev DB used for all this session's work — same total
row count (647) by coincidence, but 0 duplicate-active groups exist there
already (the 13 "old term" ids from the table below already show
`renewed`/inactive on `Remote_dev_18`, while every "new/latest term" id
referenced in the same table doesn't exist on `Remote_dev_18` at all). The
migration is written generically (query-based, not hardcoded ids) so it's a
safe no-op wherever no violations exist — but this means **the migration
still needs to be run against whatever environment is actually deployed to**;
it has only been applied to the local dev DB so far.

**Backend impact:**
- `app/services/policy/policy_lifecycle_service.py` — `_renew()` sets the new
  FK; `hard_delete()`'s "find the one `renewed` prior term" lookup and
  `revert_to_quote()`-adjacent logic could use the FK instead of re-deriving.
- `app/services/policy/policy_event_handler.py` — `rebuild_policy_state()`,
  `_determine_is_renewal()` (currently re-derives "is this a renewal" via a
  `policy_number` + `start_date` query — could simplify to check the FK).
- `app/api/policy_event.py` `delete_event()`'s RWL-deletion branch (currently
  finds "the prior term" via a query very similar to `_determine_is_renewal()`).
- One data-backfill migration needed: for every existing `policy_number` with
  >1 row, order by `start_date`, link consecutive rows via the new FK.
- The partial unique index is the actual safety net — it turns "two active
  terms" from an application bug into a hard constraint violation (500, not
  silent corruption). Given finding #2 from the audit was already fixed at
  the application layer, this is **defense in depth**, not required to fix a
  live bug — lower urgency than it would otherwise be.

**Frontend impact — lower than expected:**
- `ClientPoliciesTab.vue` already renders **all** `Policy` rows for an account
  as a flat list split into Active/Historical via `policy_status` (not a
  nested "chain" UI) — adding a FK is additive and doesn't require a UI change.
- `RenewalsPage.vue` / `app/api/renewals.py` query `Policy.renewal_status`
  directly (a separate CRM-pipeline field: pending/contacted/quoted/renewed/
  lost/non_renewed) — **not** cross-term chain logic at all. No impact.
- `DataCleanupPage.vue` has UI copy describing "prior term… will be restored
  to active" for the hard-delete flow — would keep working unchanged (still
  reads `policy_status == 'renewed'`), but could be simplified to use the FK.

### 2. `PolicyEvent` / `PolicyTransaction` duplication

**This is the big one** — see "Key discovery" above. Impact if a direction is
chosen:

**If finishing the original migration (retire `PolicyEvent`, `PolicyTransaction` becomes canonical):**
- Every route in `app/api/policy_event.py` (`GET/POST/PUT/DELETE /policy-events`)
  would need to read/write `PolicyTransaction` instead.
- `app/services/policy/policy_event_handler.py`, `policy_event_service.py`,
  `policy_lifecycle_service.py` — all three currently built around `PolicyEvent`
  as the primary object passed through the call chain; would need real rework,
  not just a rename (e.g. `PolicyTransaction.status` pending/confirmed/paid is
  a *richer* state model than `PolicyEvent` has today and nothing currently
  reads/writes it except the migration's own insert).
- `ledger_service.write_transaction_entries(policy, event)` takes a `PolicyEvent`
  today — would need to take a `PolicyTransaction`.
- Frontend: `policiesApi.ts`'s `PolicyEvent` type, `EditEventDialog.vue`,
  `ClientPoliciesTab.vue`'s event-history display — would need new types/fields
  if `PolicyTransaction`'s richer status model is surfaced.
- `CommissionAllocation`, `StatementItem` (statement reconciliation) already
  point at `PolicyTransaction.id` — **no change needed there**, which is the
  one thing this direction gets for free.

**If reversing course (fold `PolicyTransaction`/`CommissionAllocation` fields back onto `PolicyEvent`, drop `PolicyTransaction`):**
- `CommissionAllocation.transaction_id` would need to be repointed at
  `PolicyEvent.id` (same id values today since they're mirrored 1:1, so this
  is mechanically a rename/re-point, not a real data migration).
- `app/api/commission_calculations.py`, `app/api/analytics.py`,
  `app/api/organizations.py` (all currently join through `PolicyTransaction`)
  would need to join through `PolicyEvent` instead.
- `ledger_service.py`'s `PolicyTransaction.query.get(event.id)` lookup for
  `gross_commission` goes away — that field would just live on `PolicyEvent`.
- No frontend impact (frontend never directly queries `PolicyTransaction`).

**Either direction is a real, multi-file change — not something to decide by
default.** See open question #1.

### 3. Optimistic-locking mixin — ✅ IMPLEMENTED

**Smallest, safest structural idea — good first candidate regardless of what
happens with #1/#2.**

**Current inventory** (confirmed via code read): exactly 3 models carry
`_version`/`version`: `Account`, `Policy`, `CommercialPolicyCoverage` (v2
commercial coverage). All three now correctly have `unknown = EXCLUDE` on
their schema (Policy was the one gap, fixed this session). `account.py` and
`commercial_coverage_v2/coverage.py` already call `check_version`/
`increment_version` by hand; `policy.py` now does too (fixed this session).

**Done:** added `VersionedMixin` in `models.py` (column + `version` property/
setter in one place) and switched `Account`, `Policy`, and
`CommercialPolicyCoverage` to `class Foo(VersionedMixin, db.Model):`,
removing the 3x duplicated column+property block. Verified against the live
DB (version reads/writes work identically) — no schema or wire-contract
change. The route-level `check_version`/`increment_version` call sites were
left as-is (already functionally correct and not worth the behavior-change
risk of touching 409 response wording for a purely cosmetic dedup).

### 4. Consolidate the 3 "apply a transaction" entry points — ✅ IMPLEMENTED

`perform_action()` (lifecycle service), `PolicyEventService.create_event()`,
`PolicyEventService.create_new_business()` each had their own
ledger-writing condition (e.g. `premium is not None` vs `issued_at is not
None` vs transaction-type set checks), plus `_renew()` had no condition at
all (always wrote ledger entries). I was not able to find any caller of
these outside the routes already documented in the audit (`app/api/policy.py`,
`app/api/policy_event.py`, `app/api/auto_policy/policies.py`'s `bind_quote()`)
— no bulk-import script or migration calls them directly.

**Done:** added `ledger_service.should_write_ledger_entries(policy, event)` —
the single canonical rule (issued + transaction type carries premium impact +
premium is known) — and routed all 4 call sites (`create_new_business`,
`create_event`, `perform_action`'s non-renewal branch, `_renew`) through it.
This also fixed a real latent bug: the direct `POST /policy-events` path
(`PolicyEventService.create_event()`) was writing zero-amount `BillingLedger`
rows for `NRW`/`LAP`/null-premium events — the exact business rule
`perform_action()` already enforced was silently not applied on this second
entry point. Verified via a smoke test (direct NRW event now writes 0 ledger
rows, was previously writing 1).

### 5. RBAC scoping decorator

Not Policy-specific — the same manual `*_in_scope()` + `abort(404)` pattern is
used across every domain (accounts, members, activities, documents,
commissions). Converting it to a decorator is a cross-cutting change that
would touch every blueprint file, not just the policy ones. **Recommend
treating this as its own separate initiative**, not bundled into the Policy
rewrite, given the blast radius is app-wide rather than module-specific.

**Revised: design it now (Phase A), apply it opportunistically during Phase D, don't chase the rest of the app yet.**
The app-wide rollout (accounts, members, activities, documents, commissions
blueprints) stays a separate initiative — that reasoning doesn't change. But
the scope decorator typically sits on the *exact same line* as the
`Policy.query.get_or_404(...)` call that Phase D's D2 step is already
rewriting (fetch → scope-check is one block in every route). Redesigning the
query there without also converting its adjacent scope-check is leaving
money on the table. So: build a small, generic `@scoped_to(model, scope_fn)`
decorator as part of Phase A's mixin work (cheap — it's a design exercise,
not an app-wide audit), then apply it specifically to the Policy/PolicyTerm/
PolicyEvent/PolicyTransaction routes as each one gets touched in Phase D.
Every other blueprint keeps its current manual pattern until/unless a
separate initiative picks it up — this isn't scope creep into the rest of the
app, just not re-doing the same lines twice in two different initiatives.

**— ✅ IMPLEMENTED (ahead of Phase D).** Built `scoped_to(model, in_scope_fn,
*, param='id', target=None)` in `app/api/utils.py` — wraps a view, replaces
`get_or_404` + `*_in_scope` + `abort(404)` with a single decorator, injecting
the loaded instance under `target` in place of the raw id kwarg. Applied to
all 8 single-record routes in `app/api/policy.py` and all 3 in
`app/api/policy_event.py` (removed now-dead `abort` imports in both files).
Verified end-to-end via the Flask test client with a real JWT
(`generate_token`): existing record → 200, nonexistent id → 404 on both
`/policies/<id>` and `/policy-events/<id>`, plus a full `perform_policy_action`
→ `update_policy` round trip. Test data created during the live-HTTP smoke
test (one `PCH` event + ledger rows) was cleaned up via `PolicyEventHandler.delete_event()`
afterward. Other blueprints (accounts, members, activities, documents,
commissions) are unchanged — still a separate initiative per the scope note
above.

### 6. `CommissionCalculationError` → 400 instead of 500 in `perform_policy_action()` — ✅ IMPLEMENTED

Trivial, contained, no migration/frontend impact. **Done:** `issue()` already
converted `CommissionCalculationError` → `PolicyLifecycleError`; the same
pattern was missing from `perform_action()`'s non-renewal branch, `_renew()`,
and both `PolicyEventService.create_new_business()`/`create_event()` — all
four now catch it and re-raise as the route-recognized error type
(`PolicyLifecycleError`/`PolicyEventError`, both already mapped to proper
4xx responses by their routes) instead of falling through to the generic
`except Exception` → 500 handler. Verified with a passing-case smoke test.

---

## Proposed phasing (if the open questions below are resolved)

**Superseded by "Final phasing (A → C → D; Phase B folded into Phase D)" below** —
kept here for history only.

1. **Phase A (safe, no schema change):** optimistic-locking mixin (#3) +
   `CommissionCalculationError` → 400 fix (#6) + consolidate the 3
   apply-transaction entry points (#4). All behavior-preserving refactors,
   covered by existing + new tests, no migration, no frontend change.
2. **Phase B (additive schema change only):** renewal-chain FK + partial
   unique index (#1). New nullable column + backfill script + index. Does not
   change any route's behavior on day one — purely a safety net — so it can
   ship independently and be verified in production before anything depends on it.
   — **The data-fix + partial unique index half is ✅ IMPLEMENTED** (see
   structural idea #1 above); the `supersedes_policy_id` FK half was dropped
   in favor of Phase D's `policy_identity`/`term_sequence` design.
3. **Phase C (the big one, needs a direction decision first):** finish or
   reverse the `PolicyEvent`/`PolicyTransaction` migration (#2). This is the
   only item that touches the frontend and genuinely changes data model
   shape. Should get its own dedicated planning/review cycle once a direction
   is chosen — not bundled with Phase A/B.
4. **RBAC decorator (#5):** `scoped_to` built and applied to Policy/
   PolicyEvent routes as part of Phase A. App-wide rollout to other
   blueprints remains a separate initiative.

---

## Decisions

- **RBAC decorator (#5):** `scoped_to` built and applied to the Policy/
  PolicyEvent routes as part of Phase A (see section above). The app-wide
  rollout to other blueprints (accounts, members, activities, documents,
  commissions) remains deferred as its own initiative.
- **Scope:** the full `PolicyEvent`/`PolicyTransaction` consolidation (#2) is
  now in scope for this rewrite (not deferred to additive-only).
- **PolicyEvent → PolicyTransaction direction:** finish the migration (see
  below) — confirmed, including adding reconciliation tracking to
  `PolicyTransaction` via a shared `ReconciliationMixin` (not a copy of
  `PolicyEvent`'s columns — see Phase C step 1) to keep the Earnings
  month-detail checkmark working.
- **Renewal chain:** formalize with a real `Policy` identity table +
  `PolicyTerm` (renamed from today's `Policy`) — confirmed, FK churn
  accepted given the 10,000+ policies / 10+ years-of-renewals scale target.
  Supersedes the earlier `policy_chain_id` self-reference idea (see "Revisited
  at scale" section below). Rolled out as Phase D via expand → migrate →
  contract, done last.
- **Phase A implementation:** #3, #4, #5, #6 all implemented and
  smoke-tested this session (see sections above). Phase A is complete.

## Decision: finish the migration, don't reverse it

Compared the two models field-by-field (`models.py:980` `PolicyEvent` vs.
`models.py:3181` `PolicyTransaction`). Recommendation: **finish the original
migration — retire `PolicyEvent`, `PolicyTransaction` becomes canonical.**

| | Finish (PolicyTransaction canonical) | Reverse (fold back onto PolicyEvent) |
|---|---|---|
| **Field completeness** | `PolicyTransaction` is a strict superset: nullable financial fields that correctly model the `pending` (asset change, no premium yet) state, proper `DateTime` audit columns, an explicit `status` state machine, and a built-in `allocations` relationship. | Would need to add `status`/`gross_commission`/`statement_date`/nullable-financial-fields support back onto `PolicyEvent` — recreating work that already exists on the other table. |
| **Downstream FKs already correct** | `CommissionAllocation.transaction_id` and `StatementItem` already point at `PolicyTransaction`. This is the *already-completed* half of the migration — keeping it avoids re-touching commissions/statements code that works today. | Would need to re-point `CommissionAllocation`/`StatementItem` back to `PolicyEvent.id` — undoing work that's currently correct and tested, for no functional gain. |
| **Reconciliation model** | `PolicyEvent`'s manual `reconciled`/`reconciled_at`/`reconciled_by` checkbox (used by the Earnings month-detail UI, `app/api/analytics.py:544-686`) has no equivalent on `PolicyTransaction` yet — needs those 3 columns added. Small, mechanical gap. | No gap (stays where it is), but this is the *only* real gap in the "finish" direction, so it doesn't meaningfully tip the balance. |
| **Effort shape** | Rework is concentrated: `app/api/policy_event.py` routes, `policy_event_service.py`, `policy_event_handler.py`, `policy_lifecycle_service.py`, plus frontend `PolicyEvent` type / `EditEventDialog.vue` / `ClientPoliciesTab.vue`. One clear direction, one careful pass. | Looks smaller (just repoint 2 tables) but actually means walking back functioning code in `commission_calculations.py`, `analytics.py`, `organizations.py`, `commission_calculator.py` *and* still doing the `PolicyEvent` rework above — net more total change than finishing. |
| **Risk** | Medium — one big, well-scoped data/behavior migration, but every call site needs updating together (no partial state). | Medium-high — undoes already-correct work *and* still requires the same `PolicyEvent` rework, so it's strictly more total change for a worse end state. |

**Bottom line:** `PolicyTransaction` is already the better-designed table and
is already wired into commissions/statements correctly. Reversing would mean
redoing work twice. Recommend finishing the cutover.

## Decision: keep "renewal = new Policy row" (don't split into Policy + PolicyTerm) — but formalize the chain identity properly

Checked whether a `Policy` (stable identity) + `PolicyTerm` (one row/term)
split is the "proper" normalized design by classifying every field on
`Policy` (`models.py:798`) as identity-invariant vs. term-varying:

- **Truly invariant across terms:** `client_customer_code`, `policy_number`,
  `line_of_business_id` — effectively 3 columns.
- **Everything else varies per term** (and already does, in practice):
  `start_date`/`expiry_date`, `premium`/`latest_premium`/`commission_rate`,
  `policy_status`/`renewal_status`, `issued_at`, `is_active`,
  `commission_agreement_id`, `branch_id`/`writing_user_id`/`servicing_user_id`
  (agents/branches change over a policy's life — this is *why*
  `PolicyTransaction` independently snapshots branch/writing-user per
  transaction already), `auto_policy_id`, `events`/`events_json`,
  `actual_commission`, even `insurance_company_id`/`billing_type` can change
  at renewal.

A `PolicyTerm` split would move ~90% of the table's columns onto the term
row and leave a near-empty "identity" row — for that little payoff, it would
force every child FK (`PolicyTransaction.policy_id`, `PolicyInsured.policy_id`,
`Document` paths keyed by `policy_id`, `AutoPolicy.linked_policy_id`,
home-policy tables) to add a `term_id` indirection. **Not worth it** — the
real entity boundary in this domain already is "one row per term."

**What *is* a genuine problem, found by tracing how "find the other terms of
this policy" is implemented today:** there is no formal chain identity at
all — `policy_number` (a plain string) is the only link, and **at least 6
separate call sites** independently re-derive "the other term(s)" by
string-matching it: `policy_event_handler.py:382,420,471,527-532` and
`policy_lifecycle_service.py:259-262,634-640`. Each is a near-duplicate
implementation (and a candidate bug site — e.g. nothing stops two unrelated
records from colliding on `policy_number` today, since it isn't even unique
without the index proposed below). There's also no way today to query "every
document/note across every term of this policy" — a document uploaded against
one term's `policy_id` doesn't surface when viewing the renewed term.

**Proper fix — formalize the chain as real, indexed FK data (still fully
additive to existing child tables, no FK churn on `PolicyTransaction`/
`PolicyInsured`/documents):**

1. `Policy.policy_chain_id` (self-referencing FK to `policy.id`, NOT NULL) —
   every term in a renewal series stores the `id` of the original NBS term;
   the NBS term points at itself (`policy_chain_id == id`). Replaces string
   matching with one indexed integer join.
2. `Policy.term_sequence` (integer: `0` for NBS, `1`, `2`, … per renewal) —
   deterministic ordering, replacing ad-hoc `ORDER BY start_date` sorts.
3. Partial unique index on `(policy_number) WHERE is_active = true` (as
   already proposed) — the hard DB-level "only one active term" guarantee.
4. Drop the earlier, weaker `supersedes_policy_id` idea — `policy_chain_id`
   + `term_sequence` supersede it (chain + sequence gives you "previous term"
   for free: same chain, `term_sequence - 1`).
5. Backfill migration: group existing rows by `policy_number`, order by
   `start_date`, assign `term_sequence` and `policy_chain_id` = the earliest
   row's `id` in each group.
6. Replace all 6 scattered `Policy.policy_number == policy.policy_number`
   query sites with `Policy.policy_chain_id == X` — this is the actual
   fault-tolerance win: one correct implementation instead of 6 near-duplicates.
7. Unlocks (not required now, but now possible): "show all documents/notes
   across the whole chain" by joining on `policy_chain_id` first.

This is still schema-additive (2 nullable-then-backfilled columns + 1 index,
no existing FK moves), but now also includes replacing the 6 internal query
call sites — wider than the original proposal, in exchange for removing a
real duplicated/fragile pattern rather than just adding a safety net on top
of it.

## Revisited at scale: a real `Policy` identity + `PolicyTerm` split beats `policy_chain_id`

The `policy_chain_id`/`term_sequence` self-reference design above is **correct
in spirit but has a structural weakness at 10,000+ policies / 10+ years of
renewals**: the "chain identity" is the `id` of a real, mutable `Policy` row
(the original NBS term) — not an independent, permanent anchor. Concretely:

- If the oldest term in a 10+-year chain is ever hard-deleted (data cleanup,
  correcting a bad entry, future archiving/partitioning of old terms), every
  other term's chain pointer breaks, because the "identity" is piggybacking
  on a row that also holds that one term's own premium/dates/status.
- There's nowhere to cache chain-level facts (current active term, lifetime
  premium/commission totals, first-written date, term count) without
  awkwardly bolting them onto "term #1," which becomes more and more stale
  and irrelevant the longer the chain grows.
- At this scale (~10,000 policies × ~10 terms average = ~100,000 term rows),
  cold-storage/partitioning of old terms is a realistic future need — that's
  much easier if the identity row is never one of the rows you'd archive.

**Given FK churn is acceptable for a stronger long-term result, the better
design is a real split:**

- **`Policy`** (new, lean identity table): `id`, `client_customer_code`,
  `current_term_id` (FK → `policy_term.id`), `created_at` (first-written
  date). Plus a small set of **cached display fields** refreshed only by the
  one function that changes `current_term_id` (ties directly into structural
  idea #4 — consolidating the 3 "apply a transaction" entry points means
  there's exactly one write path responsible for keeping this cache correct,
  not several): `policy_number`, `insurance_company_id`, `line_of_business_id`,
  `policy_status`, `is_active`, `branch_id`, `writing_user_id`. These are
  cached for fast list/search queries (e.g. "show me this account's active
  policies") without joining into the term table — a real win at 100k+ term
  rows. `is_active` is **not** the same as "is this the current term" —
  `current_term_id` can legitimately point at a just-cancelled term (not
  active) until it's renewed or formally non-renewed.
- **`PolicyTerm`** (renamed from today's `Policy`): everything that's
  genuinely term-scoped stays here unchanged — `start_date`/`expiry_date`,
  `premium`/`latest_premium`/`commission_rate`, `policy_status`,
  `renewal_status` (the CRM renewal-pipeline field — belongs to the *current*
  term being renewed), `issued_at`, `is_active`, `commission_agreement_id`,
  `branch_id`/`writing_user_id`/`servicing_user_id`, `auto_policy_id`,
  transactions (post-Phase-C), `actual_commission`, mailing/risk address,
  `_version` (optimistic lock stays at term level — that's what's actually
  being edited). Adds `policy_id` (FK → `policy.id`, NOT NULL) and
  `term_sequence`. **`policy_number` moves here too** — it's stored per term
  (not force-fixed on the identity), since real-world renewals occasionally
  reissue a new number; the identity's cached copy is just the current one
  for display/search.
- **Unique-active-term guarantee becomes cleaner:** instead of a partial
  index on the (potentially-changing) `policy_number` string, it's
  `CREATE UNIQUE INDEX ON policy_term (policy_id) WHERE is_active = true` —
  tied to the real FK relationship, not a denormalized string match.

**The move that keeps this from becoming a simultaneous frontend rewrite:**
`/api/policies/<id>` keeps returning the same flattened JSON shape it does
today — identity fields + current term's fields merged into one object by
the route/schema layer. The existing `Policy` TS type in
`policiesApi.ts` and every component that consumes it (`ClientPoliciesTab.vue`,
`PolicyActionDialog.vue`, `RenewalsPage.vue`) **do not need to change** for
the common case. New capabilities (full term history, lifetime totals) are
exposed via *additional* endpoints/fields, not a breaking change to the
existing contract — same pattern already used for the `/policy-events` URL
staying stable through the Phase C cutover.

### Blast radius (measured, not estimated)

`grep` for `Policy.query` / `models.Policy(` / `from models import Policy`:
**115 call sites across 34 files** — `app/api/policy.py`, `policy_event.py`,
`renewals.py`, `account.py`, `migration.py`, `analytics.py`, `organizations.py`,
`data_integrity.py`, `document.py`, `search.py`, `marketing.py`,
`email_template.py`, every `app/api/auto_policy/*`, `app/api/home_policy/*`,
`app/api/commercial_coverage_v2/*`, every `app/services/policy/*`, plus
`document_service.py`, `field_resolver.py`, `template_service.py`,
`legacy_migration_service.py`. **This is the largest single change in the
entire rewrite** — bigger than Phase C — because `Policy` is the most
widely-referenced model in the codebase. Every one of those 115 sites needs
auditing: does it want the *identity* (list/search by account, find by
policy_number) or the *current term's data* (status, premium, dates) — most
term-data call sites just need `.current_term` added once the rename lands.

### Phase D — identity/term split (supersedes Phase B's `policy_chain_id` idea; do this instead, not in addition)

Recommend an **expand → migrate → contract** rollout rather than a big-bang
rename, given the blast radius above:

1. **D1 (expand, fully backward-compatible):** Add the new identity table
   under a temporary name (e.g. `policy_identity`) + `PolicyTerm` gets a new
   `policy_id` FK column pointing at it, `term_sequence`, and the partial
   unique index. Backfill: group existing rows by `policy_number`, order by
   `start_date`, create one identity row per group, set `current_term_id` to
   the active (or most recent) term, backfill `policy_id` on every term.
   **No existing model/route is touched or renamed yet** — the old `Policy`
   table and all 115 call sites keep working exactly as today. Ship and
   verify this alone first.
2. **D2 (migrate reads):** Introduce `policy.current_term` /
   `policy_term.identity` relationship accessors. Update the 115 call sites
   incrementally, in logical groups (policy.py routes first, then
   policy_event/lifecycle services, then the peripheral modules —
   auto_policy, home_policy, commercial_coverage_v2, documents, analytics,
   migration scripts last since those are lower-traffic admin tools) to use
   whichever side (identity vs. current term) is actually correct for that
   call site. Each group is independently shippable and testable.
3. **D3 (contract):** Once every call site is proven correct and the system
   has run on the identity table in production, do the final rename —
   `Policy` (old table) → `PolicyTerm`, `policy_identity` → `policy`. By this
   point it's a naming/clarity pass; the semantic work is already done and
   load-bearing, which is what makes this step safe.

**Sequencing relative to Phase C:** do Phase C (PolicyEvent/PolicyTransaction
merge) first — it's smaller, independent, and simplifies the system (one
ledger model instead of two) before tackling the largest structural change.
Phase D is the last, biggest phase, and — given the blast radius just
measured — deserves its own dedicated review/test cycle rather than being
scoped alongside Phase A/B/C work.

### What this unlocks later (not being built now — noted for future planning only)

- Lifetime rollups (`total_premium_lifetime`, `total_commission_lifetime`,
  `renewal_count`) computed incrementally by the same single write-path that
  already maintains `current_term_id` — deferred until there's a concrete
  feature asking for them, to avoid caching numbers nobody's using yet.
- A true "everything about this policy relationship across every renewal"
  view (documents, notes, activity timeline) joined through `policy_id`
  instead of one term's `id` — not built now since no current feature needs
  it, but the identity table makes it straightforward later.
- Cold-storage/partitioning of term rows older than N years, independent of
  the (never-archived) identity row.

### Phase D migration mechanics — checked against real data

Queried the live DB rather than assume. Current state:

- **647 total policies, 0 with null/empty `policy_number`.** (The frontend's
  `"Unassigned Policy"` fallback text in `ClientPoliciesTab.vue` suggests this
  *can* happen — e.g. quote-stage rows — so the backfill still has to handle
  it defensively: group by `(client_customer_code, policy_number)` and treat
  every null-`policy_number` row as its own 1-row chain, never group nulls
  together. `GROUP BY` in SQL treats all `NULL`s as one group — a naive
  backfill query would otherwise silently merge every unrelated quote into a
  single bogus identity.)
- **0 `policy_number` collisions across different accounts** — safe to group
  by `(client_customer_code, policy_number)` without a false-merge risk today.
  Still grouping on the pair (not `policy_number` alone) as defense in depth.
- **392 renewal chains, sizes: 141×1-term, 248×2-term, 2×3-term, 1×4-term.**
  Confirms chains are still short — exactly why doing this now, before they
  grow to 10+ terms over the coming years, is the right time.
- **13 groups already have 2 simultaneously-`is_active=true` terms** — this
  is finding #2 from the module audit, not hypothetical: it already happened
  13 times. Inspected 3 of them directly: all 3 have the identical, explainable
  shape — a renewal created the new term (`is_active=True`, `policy_status='active'`)
  but never flipped the prior term to `policy_status='renewed'`/`is_active=False`
  (the exact bug Finding #2 fixed going forward this session — these 13 predate
  that fix). **The partial unique index cannot be created until these are
  resolved** — Postgres will reject index creation on a violating table.

**Required pre-step, before adding the unique index:** a one-time data-fix
migration that, for every group with >1 active term, sets `policy_status =
'renewed'`, `is_active = False` on every term except the one with the latest
`start_date` — deterministic, matches what the lifecycle service does for
every renewal already, safe to automate. Given only 13 cases, generate a
report of exactly which rows get changed as part of the migration output for
a quick manual sanity check before/after, rather than silently auto-fixing.

**Given current scale (647 rows, not yet 10,000+), the data-volume concerns
that justify careful technique (batched backfill, `NOT VALID` constraints,
`CREATE INDEX CONCURRENTLY`) aren't actually binding yet** — a single-
transaction migration is perfectly safe to run today. The **expand → migrate
→ contract phasing is still the right call**, but the reason is the 115-call-
site *code* risk, not data volume. Worth doing the harder schema change now
while the data is still small and cheap to fix (13 rows, not 13,000), rather
than waiting.

**Concrete migration (D1), in order:**
1. `CREATE TABLE policy_identity (id, client_customer_code, current_term_id, created_at, <cached display fields>)`.
2. Add nullable `policy_term.policy_identity_id`, `policy_term.term_sequence` columns (table still named `policy` at this point, not renamed yet).
3. Data-fix pass: resolve the 13 double-active groups (with a printed before/after report). — **✅ Already done** ahead of D1, as its own standalone migration (`6b32d7f647e1`, see structural idea #1 above) since the data-fix + a partial unique index stand on their own value regardless of which later design (chain FK vs. full identity split) is eventually chosen. D1's step 6 below will still need its own `policy_identity_id`-based unique index once the identity table exists, but it won't hit any violating rows since this pass already resolved them.
4. Backfill: for each `(client_customer_code, policy_number)` group (nulls treated as singleton groups) ordered by `start_date`, create one `policy_identity` row, set `term_sequence` (0-indexed) and `policy_identity_id` on every term, set `current_term_id` to the group's latest-`start_date` term.
5. `ALTER TABLE policy ALTER COLUMN policy_identity_id SET NOT NULL` (safe now — step 4 guarantees every row has one; at 647 rows this validation scan is instant).
6. `CREATE UNIQUE INDEX CONCURRENTLY ON policy (policy_identity_id) WHERE is_active = true` — run outside the Alembic transaction block (Postgres forbids `CONCURRENTLY` inside a transaction; needs `op.get_bind().execution_options(isolation_level='AUTOCOMMIT')` or a dedicated non-transactional migration).
7. `downgrade()`: drop the index, drop the 2 new columns, drop `policy_identity` — fully reversible, nothing renamed yet.

A migration test should assert: every term has a non-null `policy_identity_id`;
no group spans more than one `client_customer_code`; `current_term_id` is
always a member of its own chain; the unique index creation succeeds (i.e.
the data-fix pass actually resolved all 13 cases first).


### The 13 groups needing the pre-migration data-fix (pulled from live data, 2026-10-17)

**Re-verified 2026-10-17 (after Phase A implementation):** re-ran the same
group-by-`(client_customer_code, policy_number)` scan against the live DB.
Still exactly 13 groups, identical ids/dates/statuses to the table below —
no new violations have appeared since the first scan, confirming (again)
that no live write path is currently producing these. Safe to treat the data
-fix migration as a one-time cleanup whenever it's written.

One group (`204125`/`X321051602`) has 4 terms, not 2 — a leftover middle
term (`id=360`) was never deactivated when it was itself superseded by a
later renewal (`id=361`, already correctly `renewed`), then `id=589` renewed
again. The general rule — **keep only the term with the latest `start_date`
active; set every other term in the group to `policy_status='renewed'`,
`is_active=False`** — fixes this one the same way as the 12 simple 2-row
cases, no special-casing needed.

| Customer | Policy # | Account | id | status | active | start → expiry | term_type | Action |
|---|---|---|---|---|---|---|---|---|
| 236984 | P96983551HAB | Barb Fuller | 93 | active | ✅ | 2025-01-11 → 2026-01-11 | RWL | → `renewed`, inactive |
| | | | 357 | active | ✅ | 2026-01-11 → 2027-01-11 | RWL | keep active (latest) |
| 255682 | 500248063 | Hendrickson, Sherry | 95 | active | ✅ | 2025-01-10 → 2026-01-10 | RWL | → `renewed`, inactive |
| | | | 349 | active | ✅ | 2026-01-10 → 2027-01-10 | RWL | keep active (latest) |
| 431234 | A96806758PLA | Gary Ankenmann | 4 | active | ✅ | 2025-01-13 → 2026-01-13 | RWL | → `renewed`, inactive |
| | | | 343 | active | ✅ | 2026-01-13 → 2027-01-13 | RWL | keep active (latest) |
| 174085 | H50000111785 | Alfons Pashollari | 101 | active | ✅ | 2025-01-08 → 2026-01-08 | RWL | → `renewed`, inactive |
| | | | 354 | active | ✅ | 2026-01-08 → 2027-01-08 | RWL | keep active (latest) |
| 276842 | 501202075 | Michael Chislett | 161 | active | ✅ | 2025-03-30 → 2026-03-30 | RWL | → `renewed`, inactive |
| | | | 571 | active | ✅ | 2026-03-30 → 2027-03-30 | RWL | keep active (latest) |
| 742394 | A97346122PLA | Rowan Campbell | 88 | active | ✅ | 2025-01-18 → 2026-01-18 | NBS | → `renewed`, inactive |
| | | | 342 | active | ✅ | 2026-01-18 → 2027-01-18 | RWL | keep active (latest) |
| 818135 | 44459960 | Chabilal Khan, Saleena | 310 | active | ✅ | 2025-01-13 → 2026-01-13 | RWL | → `renewed`, inactive |
| | | | 345 | active | ✅ | 2026-01-13 → 2027-01-13 | RWL | keep active (latest) |
| 255682 | 500496225 | Hendrickson, Sherry | 94 | active | ✅ | 2025-01-10 → 2026-01-10 | RWL | → `renewed`, inactive |
| | | | 348 | active | ✅ | 2026-01-10 → 2027-01-10 | RWL | keep active (latest) |
| 204125 | X321051602 | Curtis Buchanan | 87 | expired | ❌ | 2025-01-06 → 2026-01-06 | RWL | already correct, no change |
| | | | 360 | active | ✅ | 2025-07-06 → 2026-01-06 | RWL | → `renewed`, inactive |
| | | | 361 | renewed | ❌ | 2026-01-06 → 2026-07-06 | RWL | already correct, no change |
| | | | 589 | active | ✅ | 2026-07-06 → 2027-01-06 | RWL | keep active (latest) |
| 236984 | A10996114PLA | Barb Fuller | 92 | active | ✅ | 2025-01-11 → 2026-01-11 | RWL | → `renewed`, inactive |
| | | | 356 | active | ✅ | 2026-01-11 → 2027-01-11 | RWL | keep active (latest) |
| 358827 | 501116854 | Natalie Coram | 189 | active | ✅ | 2025-01-25 → 2026-01-25 | RWL | → `renewed`, inactive |
| | | | 344 | active | ✅ | 2026-01-25 → 2027-01-25 | RWL | keep active (latest) |
| 699631 | A000851406 | Jasinski, Jonathan | 96 | active | ✅ | 2025-01-17 → 2026-01-17 | RWL | → `renewed`, inactive |
| | | | 355 | active | ✅ | 2026-01-17 → 2027-01-17 | RWL | keep active (latest) |
| 143308 | 502380424 | Fonseca, Laurie | 91 | active | ✅ | 2025-01-18 → 2026-01-18 | NBS | → `renewed`, inactive |
| | | | 347 | active | ✅ | 2026-01-18 → 2027-01-18 | RWL | keep active (latest) |

**Pattern:** every single one is the same shape — a Jan-2026 batch renewal
(`issued_at` clustered around 2026-01-09) created the new term but never
flipped the prior term's `policy_status`/`is_active`. Checked whether a
separate bulk-import/migration script was responsible (`app/api/migration.py`,
`test scripts/`) — found no other code path that sets `term_type='RWL'` or
creates renewal terms besides `policy_lifecycle_service.py`'s `_renew()`
(line 487, the real app renewal path). These 13 are legacy rows from before
this session's Finding #2 fix — `_renew()` itself used to not deactivate the
prior term; that's exactly the bug already fixed this session. No live write
path is still producing new ones, so the pre-migration data-fix is a true
one-time cleanup, not a recurring issue.

## Final phasing (A → C → D; Phase B folded into Phase D)

1. **Phase A — safe, no schema change:** optimistic-locking mixin (#3),
   `CommissionCalculationError` → 400 fix (#6), consolidate the 3
   apply-transaction entry points (#4), **design** the generic `@scoped_to(...)`
   RBAC decorator (not yet applied app-wide — see #5).
2. **Phase C — the PolicyEvent → PolicyTransaction cutover (#2):**
   1. Add reconciliation tracking to `PolicyTransaction` — **not** a direct
      copy of `PolicyEvent`'s columns. Found 3 inconsistent copies of this
      same "mark reconciled" pattern already in the codebase:
      - `PolicyEvent`: `reconciled` (bool) + `reconciled_at` + `reconciled_by`
        (plain `String(256)` — stores an operator *email string*, not a FK).
      - `BillingLedger` (`models.py:3159`): bare `reconciled` boolean, no
        audit trail at all (no `_at`/`_by`).
      - `InsurerStatement`: no separate boolean — folds reconciliation into
        its own `status` enum (`STATUS_RECONCILED`), with `reconciled_at` +
        `reconciled_by` (properly FK'd to `users.id`) as the audit trail for
        *reaching* that status.

      Proposed fix: extract a small reusable `ReconciliationMixin`
      (`reconciled` bool, `reconciled_at` DateTime, `reconciled_by` — FK to
      `users.id`, matching `PolicyTransaction.processed_by_user_id` and
      `CommissionAllocation.calculated_by`, not a free-text string) and use
      it on `PolicyTransaction` going forward. Same spirit as the Phase A
      optimistic-locking mixin: stop hand-copying the same audit pattern
      per model with 3 subtly different shapes.

      Keep `reconciled` **orthogonal to `status`** — don't fold it into
      `pending`/`confirmed`/`paid` the way `InsurerStatement` does. `status`
      tracks the system's automatic financial-processing stage (premium
      known → commissions allocated → paid out); `reconciled` tracks a
      human's manual visual check against the insurer's statement PDF. A
      transaction can be `confirmed` long before anyone has manually ticked
      it off in the Earnings UI — collapsing the two would reintroduce the
      same "one field, two concerns" problem this rewrite is trying to get
      away from.
   2. Point `app/api/policy_event.py` routes at `PolicyTransaction` instead
      of `PolicyEvent` (keep the `/policy-events` URL — internal model swap,
      not a URL-contract break).
   3. Update `policy_event_service.py`, `policy_event_handler.py`,
      `policy_lifecycle_service.py` to operate on `PolicyTransaction`
      directly instead of creating `PolicyEvent` + mirroring.
   4. Update `ledger_service.write_transaction_entries()` to take a
      `PolicyTransaction`.
   5. Update frontend: `policiesApi.ts`'s `PolicyEvent` type → rename/align
      to `PolicyTransaction` fields (additive — new fields like `status`
      can be ignored by the UI initially), `EditEventDialog.vue`,
      `ClientPoliciesTab.vue`'s event-history display.
   6. Data migration: no new data needed (`PolicyTransaction` rows already
      exist 1:1 with `PolicyEvent` rows from the original migration, mirrored
      ever since) — this phase is a *code* cutover, not a *data* migration.
   7. Once verified, drop the `PolicyEvent` table and its mirroring code.
3. **Phase D — `Policy` identity / `PolicyTerm` split** (see above;
   expand → migrate → contract, D1/D2/D3). The largest phase — 115 call
   sites across 34 files — done last, once the system is already simpler
   from Phase C. Apply the Phase A `@scoped_to(...)` decorator to each
   Policy/PolicyTerm/PolicyTransaction route as it's touched in D2 (not a
   separate pass).
4. **RBAC decorator app-wide rollout (#5):** separate initiative — everything
   outside the Policy module (accounts, members, activities, documents,
   commissions) is out of scope here.

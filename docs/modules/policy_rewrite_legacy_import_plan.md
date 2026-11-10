# Legacy → Policy Rewrite Import Plan

Status: **planned, not implemented**. This is an approved exception to the
"no migration" boundary in [policy_rewrite_isolation.md](./policy_rewrite_isolation.md);
record the implementation there when it lands.

## Baseline (live data, 2026-11-10, after repair batches 1–3 and A2)

| Item | Count |
|---|---|
| Chains / terms in scope, all lines | 380 / 659 (P96393154HAB term 155 is that chain's only term, so excluding it drops the chain) |
| — of which Auto, Commercial Auto, Home, Commercial, Garage | 367 / 637 |
| — of which Rental / Boat / Fleet (decision 10) | 5 / 9, 6 / 10, 2 / 3 → 13 / 22 |
| Legacy pending/quote terms (skipped) | 8 |
| Accounts holding legacy policies | 243 |
| Accounts receiving ≥1 imported chain (to be enrolled) | 240 — 1 already enabled, 0 test-data, 3 inactive, 0 missing (Rental/Boat/Fleet add 1 account) |
| Active financial transactions | 874 on the five main lines + 23 on Rental/Boat/Fleet — all have statement months and allocations; writer/branch match the account; gross = premium × agreement rate = Σ allocations (re-verify the 23 Rental/Boat/Fleet rows in the dry run) |

Adapter resolution: Auto + Commercial Auto + Fleet → `auto`; Home + Rental → `home`;
Commercial (template 18) + Garage (template 19) + Boat (template 20) → `template`.

## Decisions

| # | Decision |
|---|---|
| 1 | Import **full chain history** (every term), not just current terms. |
| 2 | Legacy chains stay **visible and editable**. Import does not hide or freeze them (see Drift). |
| 3 | **Enable accounts:** set `account.policy_rewrite_enabled = true` for every account that receives an imported chain (239 to change, 1 already on). Accounts and members are not copied (see Account enrollment). |
| 4 | The 23 PCH dated in the unrecorded prior term go onto a **historical stub prior term** (opening premium unrecorded). |
| 5 | DQZCXLPI fixed in legacy data: XLC now sits on renewal term 780. |
| 6 | P96393154HAB term 155 (PAD −52 / REW −52, no opening premium): **do not import** that term. |
| 7 | Assets imported as **unrecorded** for every line; filled later via [Edit Assets](./policy_rewrite_edit_assets_plan.md). |
| 8 | Legacy pending/quote terms are **skipped**; re-quote in the rewrite. |
| 9 | Delivered as a **Flask CLI** command: dry-run report by default, `--commit` to write, one DB transaction per chain. |
| — | A chain's first rewrite term may be RWL with no predecessor NBS. |
| 10 | **Rental, Boat and Fleet are imported** on existing adapters: Rental = Home (`coverage_type='home'`), Fleet = Auto (`coverage_type='auto'`; fleet-specific questions later), Boat = coverage template 20 (see Rental, Boat and Fleet lines). |
| — | The 21 imported terms with no recorded opening premium import with opening premium `0` and an unrecorded flag. That is the 22 remaining B2 terms minus term 155, which is not imported; it includes Boat term 48. |

## Schema changes (one Alembic migration)

- `policy_rewrite_quotes`: `legacy_policy_term_id` (unique, nullable, no FK so legacy
  edits/deletes stay independent), `import_source` (`legacy_import` | null),
  `opening_premium_unrecorded` (bool, default false), `assets_unrecorded` (bool, default false),
  `is_historical_stub` (bool, default false).
- `policy_rewrite_transactions` and `policy_rewrite_lifecycle_transactions`:
  `legacy_transaction_id` (unique, nullable).
- `policy_rewrite_changes`: `legacy_transaction_id` (unique, nullable).
- Relax `ck_rewrite_renewal_context` only as far as needed. Imported renewals keep
  `renewal_of_id` + `renewal_source_snapshot` (the predecessor's import snapshot). A
  chain-opening RWL has `renewal_of_id IS NULL`; allow `transaction_type = 'RWL'` on a
  quote without `renewal_of_id` only when `import_source = 'legacy_import'`.
  This needs an import-aware check on the opening transaction type, because the
  current code derives NBS/RWL from `renewal_of_id`.

## Mapping

| Legacy | Rewrite |
|---|---|
| `policy` chain | Ordered sequence of issued quotes linked by `renewal_of_id` (by `start_date`, `term_sequence`) |
| `policy_term` | `policy_rewrite_quotes` (`status='issued'`), plus an `issue` revision whose snapshot comes from `contract_snapshot()` |
| `policy_insureds` | `named_insureds` via `snapshot_named_insureds` |
| Mailing/risk address columns | `policy_information` |
| Commission agreement + allocations | `commission_basis` built from the legacy term's company agreement and the BBA/UCA active on the term start. If none is active, fall back to the percentages on the legacy allocations, with a `source: legacy_allocation` marker |
| NBS / RWL / REW (opening) | Opening `NBS` or `RWL` transaction, confirmed, with legacy `statement_month` and **copied** gross/brokerage/branch/agent amounts |
| PCH / RII | Issued `policy_rewrite_changes` (snapshot = term baseline, no asset delta) + `PCH` transaction (delta premium, copied amounts) |
| XLC | `policy_rewrite_cancellations` (`effective_at` = legacy `cancellation_date`/XLC start) + `XLC` lifecycle transaction, copied amounts |
| REI | Restore the preceding cancellation (`restoration_type='reinstate'`) + `XLC_REV` (`inverse_of_id` = that XLC). Validate that the premium exactly negates it |
| LAP / NRW | No transaction. They set `renewal_status` (`lost` / `non_renewed`) and are kept in the import notes |
| Term status `renewed` / `lapsed` / `expired` / `non_renewed` | `renewal_status` `renewed` / `lost` / `lost` / `non_renewed`; active/cancelled come from dates + cancellation |
| `documents.policy_id` / `client_document.policy_id` | Set `policy_rewrite_quote_id` so documents appear only in the rewrite Documents panel |
| Activities, billing ledger, `commission_calculations` | Stay in legacy (reachable via `legacy_policy_term_id`) |
| Contract data | Adapter-shaped empty contract, `assets_unrecorded=true`. Template lines are bound to the line's current template version |

Import bypasses `validate_term` length rules (historical 5- and 6-month terms exist)
and review-time asset validation, but still enforces DB constraints
(`expiry > start`, premium ≥ 0 on openings).

### Stub prior terms (decision 4)

For the 23 PCH transactions dated one year before their chain's first term, create one
`is_historical_stub` quote per affected chain covering the prior period
(start = PCH `start_date`, expiry = first term start). It gets an opening `RWL`
of `0` with `opening_premium_unrecorded=true`, and those PCHs attach to it. The
original first term then links to the stub with `renewal_of_id`. The stub inherits
the first term's insurer, LOB, policy number and insureds.

Affected chains include 258450927, 500261182, 500332808, 500534723 (2 PCH),
501089506, 501089509, 6741165687, 6741199508, 711596275, 7M7998863H,
A000818944 (2), A000846850 (2), A000914967, A96451229PLA, A96806758PLA,
A97117977PLA (2), A97266392PLA, KR76DS644A and X321553730.

## Rental, Boat and Fleet lines (decision 10)

All three use existing adapters; no new adapter code. Line settings (live, 2026-11-10):

| Line (id) | Setting | Adapter | Status |
|---|---|---|---|
| Rental (14) | `coverage_type='home'` | `home` | **To set** in Line of Business → Coverage Form → "Home Coverage Form" (option added 2026-11-10) |
| Boat (13) | coverage template 20 (`boat`) | `template` | Set |
| Fleet (12) | `coverage_type='auto'` | `auto` | Set; fleet-specific questions to be added later |

Set these on live **before** taking the restored copy for the dry run.

Behaviour:
- Imported terms get the adapter's empty/unrecorded contract with `assets_unrecorded=true`,
  like every other line. Rental terms fill in property details through Edit Assets like
  Home; Fleet like Auto.
- Rental and Fleet appear in the Home / Auto line pickers for new rewrite quotes; Boat in
  the template-line picker.
- Legacy side effect: with `coverage_type` set, new **legacy** Rental/Fleet policies
  created after this get a `HomePolicy` / `AutoPolicy` stub (`app/api/policy.py`) and use
  the Home / Auto layout in the legacy tabs. Existing legacy policies are unchanged.
- COC0008608 (builders risk, flexible term dates) is on the Rental line; it imports with
  its 4 short terms. Import bypasses term-length rules. Renewing it in the rewrite will
  follow Home term rules.
- Pre-flight blocker: any in-scope line that resolves to no adapter aborts the whole run,
  not just the chain.

Pre-flight (live, 2026-11-10): all 22 terms have a commission agreement and at least
one named insured; 23 financial transactions, all with statement months.
Boat term 48 (P44276721WRP, cancelled, XLC −171, no opening) is in the B2 unrecorded
list.

## Account enrollment (decision 3)

Accounts, members and `AccountMemberLink` rows are **shared, not migrated**. Imported
quotes reference the existing account through `policy_rewrite_quotes.client_customer_code`
(FK `account.customer_code`, `RESTRICT`). Named insureds are snapshotted from
`policy_insureds` → existing `account_members`. No account, member or link row is
created, copied or rewritten.

The only account write is enrollment, which mirrors the admin endpoint
`PUT /api/accounts/<code>/policy-rewrite` (`app/api/account.py`):

- **When:** inside the same per-chain transaction as the account's **first successfully
  imported chain**. Lock the account (`SELECT … FOR UPDATE`). If it is
  already enabled, do nothing. Otherwise set `policy_rewrite_enabled = true`; the ORM
  bumps `_version`. If that chain rolls back, enrollment rolls back with it, so
  an account is only enrolled if it actually holds imported terms.
- **Audit:** one `audit_logs` row per changed account, in the same shape as the endpoint:
  `operation='update'`, `entity_type='account'`, `entity_id=customer_code`,
  `changes={'policy_rewrite_enabled': {'old': false, 'new': true}}`,
  note `Enabled by legacy import.`, operator = `--operator`. No row is written for
  accounts that were already enabled.
- **Global switch:** the endpoint refuses enrollment while the
  `policy_rewrite.enabled` system setting is off. `--commit` checks the switch under a lock
  once before importing anything. If it is off, the command aborts with no writes. The dry
  run reports the switch state but still runs. Enrollment alone does nothing
  visible until the switch is on (`is_policy_rewrite_available`).
- **Which accounts:** derived from the chains, never from a list. Accounts with only
  pending/quote terms or term 155 are not enrolled. The 3 inactive accounts are enrolled
  like any other. `active` is left untouched.
- **What enrollment changes:** the account can now start new rewrite quotes and
  renewals (`ClientQuotesTab`, rewrite quote pages, `rewrite_auto_quote_service`).
  Imported rewrite terms are readable whether or not the account is enrolled.
- **Not reversed by drift:** if a legacy chain changes after import, the account
  stays enrolled. Disenrolling is a manual admin action through the existing toggle.
- **Report:** dry run and commit list per account: `customer_code`, chains imported,
  and enrollment action (`enable` / `already_enabled` / `skipped_no_chain`).

## CLI

```bash
flask policy-rewrite import-legacy [--account CODE] [--chain POLICY_ID] [--commit] [--report PATH]
```

- Dry run (default): builds every chain in a SAVEPOINT, rolls back, and writes a CSV/JSON
  report. The report lists, per chain: terms, transactions, mapped types, stubs created,
  flags, and blocking errors.
- `--commit`: one transaction per chain; a failure rolls back only that chain.
- Idempotent: chains whose terms already have `legacy_policy_term_id` are skipped;
  already-enabled accounts are left alone.
- `--commit` aborts before any write if the global `policy_rewrite.enabled` switch is off.
- Writes an `audit_logs` row per chain (operator = the CLI `--operator`, required).
- Excludes: `quote`/`pending` terms, term 155 (P96393154HAB).
- Refuses to run if any in-scope line has no adapter (e.g. Rental not yet set to Home).

## Pre-flight blockers (abort chain, reported)

The live pre-flight on 2026-11-10 found none of these except the noted
exceptions.

- More than one opening transaction on a term (0 found).
- A transaction outside its term, other than the stub-term PCH (0 after the DQZCXLPI fix).
- No named insureds (0).
- Account missing brokerage/branch/writer (0).
- Policy number shared across chains for one insurer (0).
- Overlapping terms in a chain: 1, KT38GM773H (B5, intentional), allowed by the
  explicit allow-list.
- A REI that does not exactly negate its preceding XLC (0).

## Reconciliation (must pass before commit is considered done)

- Per chain and per statement month: Σ premium and Σ gross/brokerage/branch/agent
  match between legacy (non-deleted) and rewrite, including stubs.
- Term counts, cancellation counts and renewal links match the legacy chain.
- No rewrite term exists without exactly one opening transaction.
- Every account with an imported chain has `policy_rewrite_enabled = true`.
  The number of enrollment audit rows equals the number of accounts changed
  (expected 239). No account without an imported chain was changed.

## Drift (decision 2)

Legacy stays editable, so the two stores can diverge after import, and both
report the same premium. The import must therefore support:

- `flask policy-rewrite import-legacy --drift-report`: compares imported chains to current
  legacy rows (premiums, transactions, dates, statuses), plus new legacy terms on
  imported chains, and lists differences. Read-only.
- Earnings / Book of Business views should not sum legacy and rewrite together for
  the same chain. If combined totals are needed, exclude chains whose terms have a
  rewrite counterpart.

## Implementation steps

1. Migration (schema above) + model columns; update the isolation log.
2. `app/services/policy/rewrite_legacy_import/` containing:
   - Chain loader + pre-flight.
   - Mapper (term, transactions, cancellations/reinstatements, stub terms).
   - Commission-basis builder with copied amounts.
   - Document re-linking.
   - Account enrollment (lock, enable, audit), inside the chain transaction.
3. CLI command (global-switch check, dry run, commit, report, drift report).
4. Import-aware adjustments in rewrite services:
   - RWL opening without `renewal_of_id` for imported chains.
   - Renewals created in the rewrite from imported terms copy an unrecorded contract and
     require assets at review.
   - The UI shows "Premium unrecorded" and "Assets unrecorded" badges.
5. Tests:
   - Each mapping row and stub creation.
   - REI→XLC_REV.
   - Idempotent rerun.
   - Per-chain rollback on failure, including rollback of that chain's account enrollment.
   - Account enrollment: enabled once with one audit row; already-enabled accounts
     unchanged; excluded-only accounts not enrolled; commit refused when the global
     switch is off.
   - Reconciliation totals.
   - Drift report.
   - Exclusions.
6. Run the dry run against a restored copy of the live database, review the report, then
   `--commit` on live.

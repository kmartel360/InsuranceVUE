# Legacy → Policy Rewrite Import Plan

Status: **test import into Remote_dev_18 completed and backend-verified
2026-11-13; UI acceptance pending**. This is an approved exception to the
"no migration" boundary in [policy_rewrite_isolation.md](./policy_rewrite_isolation.md).
The captured-baseline migration check passed on disposable PostgreSQL 18 with zero
ORM/schema drift. The November 13 target import committed 380 chains with 0 blocked
and 11 skipped. Drift and independent financial checks passed; a repeat commit
changed nothing. Earlier rehearsal results and resolved blockers are retained below.
This is a test migration, not authorization to migrate production data.

## Baseline (live data, 2026-11-10, after repair batches 1–3 and A2)

| Item | Count |
|---|---|
| Chains / terms in scope, all lines | 380 / 660 (P96393154HAB term 155 is that chain's only term, so excluding it drops the chain; batch 4 split KV66PG673H into two terms) |
| — of which Auto, Commercial Auto, Home, Commercial, Garage | 367 / 638 |
| — of which Rental / Boat / Fleet (decision 10) | 5 / 9, 6 / 10, 2 / 3 → 13 / 22 |
| Legacy pending/quote terms (skipped) | 8 |
| Accounts holding legacy policies | 243 |
| Accounts receiving ≥1 imported chain (to be enrolled) | 240 — 1 already enabled, 0 test-data, 3 inactive, 0 missing (Rental/Boat/Fleet add 1 account) |
| Active transactions | 888: 872 financial (849 main lines + 23 Rental/Boat/Fleet) + 16 LAP/NRW. All financial rows confirmed, with statement months and 3 allocations; writer/branch match the account; gross = premium × rate = Σ allocations |
| Chains by adapter (chains / terms) | auto 191 / 336, home 102 / 184, template 87 / 140; 0 unsupported |

Commission amounts come from `commission_allocations` (and `policy_transactions.actual_commission`),
never from `commission_calculations`. That table is stale history: 43 transactions have
duplicate rows (15 with differing amounts) and the app stopped writing it in `d10db19a`.

Adapter resolution (verified live 2026-11-10 09:15): Auto + Commercial Auto + Fleet → `auto`;
Home + Rental → `home`; Commercial (template 18) + Garage (template 19) + Boat (template 20) → `template`.

## Decisions

| # | Decision |
|---|---|
| 1 | Import **full chain history** (every term), not just current terms. |
| 2 | Legacy chains stay **visible and editable**. Import does not hide or freeze them (see Drift). |
| 3 | **Enable accounts:** set `account.policy_rewrite_enabled = true` for every account that receives an imported chain (239 to change, 1 already on). Accounts and members are not copied (see Account enrollment). |
| 4 | The 24 PCH dated in the unrecorded prior term go onto a **historical stub prior term** (opening premium unrecorded). |
| 5 | DQZCXLPI fixed in legacy data: XLC now sits on renewal term 780. |
| 6 | P96393154HAB term 155 (PAD −52 / REW −52, no opening premium): **do not import** that term. |
| 7 | Assets imported as **unrecorded** for every line; filled later via [Edit Assets](./policy_rewrite_edit_assets_plan.md). |
| 8 | Legacy pending/quote terms are **skipped**; re-quote in the rewrite. |
| 9 | Delivered as a **Flask CLI** command: dry-run report by default, `--commit` to write, one DB transaction per chain. |
| — | A chain's first rewrite term may be RWL with no predecessor NBS. |
| 10 | **Rental, Boat and Fleet are imported** on existing adapters: Rental = Home (`coverage_type='home'`), Fleet = Auto (`coverage_type='auto'`; fleet-specific questions later), Boat = coverage template 20 (see Rental, Boat and Fleet lines). |
| — | The 21 imported terms with no recorded opening premium import with opening premium `0` and an unrecorded flag. That is the 22 remaining B2 terms minus term 155, which is not imported; it includes Boat term 48. |
| 11 | Ignore legacy `client_document` records during import. They stay linked to legacy terms, are not displayed in the rewrite for now, and do not block importing policies or their terms. |

## Schema changes (one Alembic migration)

- `policy_rewrite_quotes`: `legacy_policy_term_id` (unique, nullable, no FK so legacy
  edits/deletes stay independent), `import_source` (`legacy_import` | null),
  `opening_premium_unrecorded` (bool, default false), `assets_unrecorded` (bool, default false),
  `is_historical_stub` (bool, default false).
- `policy_rewrite_transactions` and `policy_rewrite_lifecycle_transactions`:
  `legacy_transaction_id` (unique, nullable).
- `policy_rewrite_changes`: `legacy_transaction_id` (unique, nullable).
- Preserve `ck_rewrite_renewal_context`: imported renewals keep `renewal_of_id` and
  `renewal_source_snapshot` (the predecessor's import snapshot), while a chain-opening
  term stores a SQL `NULL` snapshot. A chain-opening RWL has no `renewal_of_id`, so
  opening transaction selection is import-aware rather than relying only on that link.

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
| `documents.policy_id` | Set `policy_rewrite_quote_id` so documents appear only in the rewrite Documents panel |
| `client_document.policy_id` | Leave unchanged in legacy and do not display in rewrite for now; these records do not block import. |
| Activities, billing ledger, `commission_calculations` | Stay in legacy (reachable via `legacy_policy_term_id`) |
| Contract data | Adapter-shaped empty contract, `assets_unrecorded=true`. Template lines are bound to the line's current template version |

Import bypasses `validate_term` length rules (historical 5- and 6-month terms exist)
and review-time asset validation, but still enforces DB constraints
(`expiry > start`, premium ≥ 0 on openings).

### Imported Home assets

Home and Rental use the Home adapter, not an assigned Coverage Builder form.
Their property and coverage details are deliberately unrecorded at import.
New imports use `{"schema_version":2,"locations":[]}`; the UI also recognizes the
earlier `{"locations":[]}` shape without rewriting issued history or remote data.
Details show an unrecorded notice instead of failing to render. Administrators
can populate property type, locations and coverages through
[Edit assets](./policy_rewrite_edit_assets_plan.md); Auto/Fleet use the same
audited workflow for vehicles/drivers. Corrections leave policy changes and
both financial ledgers untouched.

### Imported Commercial coded-form conversion

The Commercial line on Remote_dev_18 now selects the coded Commercial form.
Its 125 imported terms had retained the earlier pinned builder-form contract.
On 2026-11-13, the user explicitly approved discarding those old assets rather
than retaining a second asset representation. All 125 contracts and their 191
saved asset sources (issue/change revisions, changes, cancellations and renewal
source snapshots) were converted to empty coded Commercial contracts. Only
`contract_data` inside snapshots changed; policy history, dates, named insureds,
addresses outside the contract, commission basis and financial ledgers stayed
unchanged. Each quote received one version increment and one conversion audit.
The existing coded Commercial policy and all other lines stayed unchanged.
A repeat commit converted zero records and changed no stored rows.

Administrators can fill the new contract through **Edit assets**, without
creating a policy-change transaction. Assets remain marked unrecorded until an
administrator saves a correction. Future legacy imports also initialize coded
Commercial contracts when the line selects that adapter.

The explicit maintenance command is dry-run by default:

```bash
flask policy-rewrite convert-imported-commercial --line-id 9 --operator NAME
flask policy-rewrite convert-imported-commercial --line-id 9 --operator NAME --commit
```

It requires the selected line to use coded Commercial, converts only its issued
legacy imports with unrecorded form/template assets, and skips already-coded
contracts without overwriting manual entries. A validation failure rolls back
the whole batch. This approved test-data asset replacement is an exception to
normal immutable snapshot handling, not a financial or general legacy migration.

### Stub prior terms (decision 4)

For the 24 PCH transactions dated before their chain's first term (20 chains), create one
`is_historical_stub` quote per affected chain covering the prior period
(start = PCH `start_date`, expiry = first term start). It gets an opening `RWL`
of `0` with `opening_premium_unrecorded=true`, and those PCHs attach to it. The
original first term then links to the stub with `renewal_of_id`. The stub inherits
the first term's insurer, LOB, policy number and insureds.

Affected chains: 258450927, 500261182, 500332808, 500435409 (PCH +390.29 dated
2024-10-07, left there by batch 4), 500534723 (2 PCH),
501089506, 501089509, 6741165687, 6741199508, 711596275, 7M7998863H,
A000818944 (2), A000846850 (2), A000914967, A96451229PLA, A96806758PLA,
A97117977PLA (2), A97266392PLA, KR76DS644A and X321553730.

## Rental, Boat and Fleet lines (decision 10)

All three use existing adapters; no new adapter code. Line settings (live, 2026-11-10):

| Line (id) | Setting | Adapter | Status |
|---|---|---|---|
| Rental (14) | `coverage_type='home'` | `home` | Set |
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
  inside each chain transaction. If it is off, that chain is blocked with no writes. The dry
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
flask policy-rewrite import-legacy --operator NAME [--account-code CODE] [--chain-id POLICY_ID] [--commit] [--dry-run] [--drift-report] [--format json|csv] [--output PATH]
```

- Dry run (default): builds every chain in a SAVEPOINT, rolls back, and writes a CSV/JSON
  report. The report lists, per chain: terms, transactions, mapped types, stubs created,
  flags, and blocking errors.
- `--commit`: one transaction per chain; a failure rolls back only that chain.
- Idempotent: chains whose terms already have `legacy_policy_term_id` are skipped;
  already-enabled accounts are left alone.
- `--commit` checks the global `policy_rewrite.enabled` switch under a lock inside each
  chain transaction; a disabled switch blocks that chain without affecting other chains.
- Writes an `audit_logs` row per chain (operator = the CLI `--operator`, required).
- Excludes: `quote`/`pending` terms, term 155 (P96393154HAB).
- Refuses to run if any in-scope line has no adapter (e.g. Rental not yet set to Home).
- Ignores legacy `client_document` rows; they remain on the legacy terms and do not
  block the policy chain.

## Pre-flight blockers (abort chain, reported)

Re-run live on 2026-11-10 09:15 across all 380 chains after the line assignments.

Clean at the 2026-11-10 baseline (0 found): unsupported line; more than one opening per term; term premium ≠ opening
amount; negative opening; no named insureds; no commission agreement; no insurer; bad
term dates; account missing brokerage/branch/writer; policy number shared across chains
for one insurer; chain spanning two adapters or two accounts; REI that does not exactly
negate a preceding XLC; LAP/NRW with a premium. Runtime preflight also blocks ignored
LAP/NRW transactions containing financial data.

Expected, handled by rules:
- 21 terms with no opening (B2): 5, 29, 36, 38, 47, 48, 50, 51, 55, 70, 73, 104, 111, 140,
  148, 154, 176, 198, 218, 241, 248.
- 24 PCH before their chain's first term, in 20 chains → stub prior terms (decision 4).
  Re-checked after batch 4: these are the only transactions outside their term.
- 16 LAP/NRW dated exactly on term expiry → notes only.
- KT38GM773H overlap (B5) → allow-list.
- X400066906 term 60: XLC −6463 → REI +6463 → XLC −5024. Imports as cancellation,
  restoration, second cancellation (only one *unrestored* cancellation per quote is
  enforced by `uq_rewrite_active_cancellation`).

**Resolved by legacy repair batch 4 (B7), committed and verified 2026-11-10:**

| Chain | Fix |
|---|---|
| A97515618PLA | NBS 654 re-dated to the term (2026-03-10 → 2027-03-10); its stored number ARIB299135 corrected |
| ARIB488425PH → **SXAQCZZOB** | Renamed on policy, term and transaction; NBS 684 re-dated to 2026-03-31 → 2027-03-31 |
| 500435409 | Term 283 moved to 2025-10-07 → 2026-10-07, flat cancelled 2025-10-07; PCH 428 left for a stub prior term |
| KV66PG673H | Term 24 (2024–25): NBS 510 (new), PCH +2642, PCH +537, renewed. New term 781 (2025–26): RWL 7764, XLC −7764, flat cancelled 2025-08-30. PCH −3761 and RII +3761 deleted |

**Legacy repair batch 5 (B8), the last pre-flight blockers. Applied on Remote_dev_18
and verified in a restored copy:**

| Chain | Fix |
|---|---|
| ALS-TEO-2162 | Term 536 re-dated to 2026-05-12 → 2027-05-12 (matches NBS 747) |
| ARIB374029PA → **KM79KP922A** | Renamed on policy, term, transaction 986 and auto record 316; term and auto record re-dated to 2026-10-22 → 2027-10-22 |
| A50000179791 | Not changed. Terms 185 and 538 keep member 15 (Patricia Chislett), the original named insured. Member 318 has the same name but is a different person |
| X400163702 | Jack Andaloro (member 17, no longer on the account) removed as named insured on term 544; James Andaloro remains |

Named insureds are never auto-reassigned by the importer. Each must be an insured or entity
member linked to the term's account. Unlike a new rewrite quote, a legacy term may
keep a member whose link has since ended, so history keeps the person insured at the time.
A member never linked to the account still blocks the chain. A future renewal of such a
term may require an active insured.

Transactions carry no expiry of their own for import purposes: changes belong to the term
that contains their start date.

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

Completed:
1. Migration (schema above) + model columns; updated the isolation log.
2. `app/services/policy/rewrite_legacy_import/` containing:
   - Chain loader + pre-flight.
   - Mapper (term, transactions, cancellations/reinstatements, stub terms).
   - Commission-basis builder with copied amounts.
   - Document re-linking.
   - Account enrollment (lock, enable, audit), inside the chain transaction.
3. CLI command (per-chain global-switch check, dry run, commit, report, drift report).
4. Import-aware adjustments in rewrite services:
   - RWL opening without `renewal_of_id` for imported chains.
   - Renewals created in the rewrite from imported terms copy an unrecorded contract and
     require assets at review.
   - The UI shows "Premium unrecorded" and "Assets unrecorded" badges.
5. Tests added:
   - Root-RWL behavior and analytics.
   - Dry-run, commit, financial reconciliation, REI→XLC_REV and idempotent rerun.
   - Historical prior-term stubs and unrecorded opening premiums.
   - Per-chain rollback after a mapping failure, enrollment/audit rollback, and refusal
     while the global switch is disabled.
   - Drift detection for changed legacy financials.
   - CLI report formatting/registration.
   - Import migration downgrade/upgrade round trip and model-column parity.
   - Legacy `ClientDocument` rows do not block chain import and remain unchanged; ordinary
     policy documents still link to the rewrite term.
Restored-copy rehearsal (2026-11-10):
- The local copy contains 380 eligible chains, 660 eligible terms, and 888 active
  transactions in scope; 872 financial transactions have 2,616 allocation rows.
- The importer sees 391 policy rows: 11 have no eligible terms and are reported as
  skipped; 320 eligible chains are ready and 60 are blocked.
- Blockers include allocation percentages not totaling 100% (72 transactions
  across 56 chains), named-insured validation (3 terms across 2 chains),
  effective-date reconciliation (2 transactions across 2 chains), and incomplete
  REI reversal allocations (1 transaction). All 72 percentage-blocked transactions
  have three allocation rows whose amounts sum to gross commission within $0.01;
  60 totals are within 0.10 percentage points of 100%, while 12 differ by more.
  Of those 12, 11 differ from gross commission by exactly $0.01; the other balances
  exactly but its reconstructed percentages use an older calculation total.
- The user considers a difference of up to $0.01 between historical allocation
  totals and gross commission immaterial. Preserve the recorded dollar allocations;
  do not use this decision to bypass missing or invalid allocations or discrepancies
  greater than $0.01.
- After implementing that rule, the restored-copy dry run reports 376 ready chains,
  4 blocked chains, 11 skipped chains, and 0 imported. No commission-allocation
  blockers remain. The remaining blockers are 3 named-insured validation errors
  across 2 chains and 2 effective-date mismatches across 2 chains. The database
  currently has 2 rewrite quotes, none marked as legacy imports.
- Financial allocations now require exactly one brokerage, branch, and agent row,
  valid finite amounts/percentages, and dollar totals within $0.01 of gross
  commission. Historical transaction amounts and percentages remain unchanged in
  their snapshots. When opening percentages do not total 100%, the term's future
  commission basis is reconstructed from active agreements; without active
  agreements to establish the split, the chain remains blocked.
- [FR-08](../../design_review/financial_reporting_review.md) already tracks
  deterministic handling of residual cents in the older independently rounded
  allocation path. Rewrite calculations currently assign the residual to the branch;
  retain and test that behavior rather than introducing a second rounding rule.
- The original rehearsal backup's source timestamp was not confirmed. Detailed
  dry-run reports stay in the local rehearsal folder and must not be committed.

- With batch 5 applied to the restored copy (6 audit entries), the dry run reports 391
  candidates: 380 ready, 0 blocked, 11 skipped, and 0 imported.
- Batch 5 was applied on Remote_dev_18, and a fresh backup (2026-11-10 12:39) was
  restored as the rehearsal copy. Its dry run again reported 380 ready, 0 blocked,
  and 11 skipped.
- Commit rehearsal on that copy: 380 chains imported and 11 skipped in about 18
  seconds. The drift report checked 660 terms and found 0 differences. The 872 financial legacy
  transactions (888 in scope, less 16 LAP/NRW notes) are covered. A second dry run
  reports all 391 chains skipped, so a rerun imports nothing twice.
- A newer backup taken at 2026-11-10 12:46:51 was restored to the separate local
  database `policy_rehearsal_20261110_1246`. Chain 394 changed from ARIB014247PA to
  A97605619PLA, and chain 395 changed from ARIB014247PH to P97605625HAB. Both
  imported with their original named insured. The 11 previously skipped chains
  remained unchanged.
- On the new copy, the normal CLI dry run found 380 ready, 0 blocked and 11
  skipped; the normal CLI commit imported all 380 chains. All 660 eligible terms
  were imported, and each of the 872 financial transactions mapped exactly once.
  An independent comparison found no differences in amounts, statement months,
  rates or allocation percentages.
- During final verification an unrelated in-progress coverage-builder API
  registration prevented normal Flask startup. The drift report and repeat-commit
  checks therefore used an isolated Flask CLI harness loading the actual importer
  and schemas without the unrelated API initializer. Drift checked 660 terms with
  0 differences; a second commit imported nothing and left row counts and content
  hashes unchanged in eight tracked tables. Recheck normal Flask startup and the
  normal CLI after that unrelated issue is resolved.
- A subsequent full-app recheck succeeded: the normal CLI drift report checked 660
  terms with 0 differences, and a fresh restore of the 12:46 backup produced 380
  ready, 0 blocked and 11 skipped through the normal CLI. All 18 focused importer
  tests passed. The historical named-insured link fix is included in local commit
  `54570225`, alongside the coverage-builder module and migration; deployment to
  Remote_dev_18 has not been verified.
- A release rehearsal of commit `54570225` restored the same backup to
  `policy_rehearsal_release_20261110_1323` and upgraded it to
  `coverage_builder_rewrite_001`. The normal CLI dry run found 380 ready, 0
  blocked and 11 skipped; the commit imported 380 chains and 660 terms. All 872
  source financial transactions mapped exactly once, the normal drift report found
  0 differences, and a repeat commit imported nothing. The focused importer and
  coverage-builder backend suites passed all 28 tests.

### Remote_dev_18 target dry run (2026-11-13)

- The user confirmed a complete backup and paused edits. The target is PostgreSQL
  18.6, its Alembic revision matches checkout head `rewrite_document_selection_001`,
  and the global rewrite switch is enabled. The ordinary application environment
  points to a different local database; the target connection is supplied
  separately through Git-ignored `.env.migration` and its server identity was
  verified before running the normal Flask CLI.
- The initial run found 302 ready chains and 78 Commercial chains blocked because
  their current adapter is `form`, not the older `template` adapter. The importer
  now binds an empty contract through the assigned published form, pinning its ID
  and version without inventing answers or locations. Assets remain unrecorded.
  An unpublished form blocks its chain with an explicit error and no saved import.
- Two new regressions first reproduced these failures. All 22 focused importer,
  form-adapter and form-lifecycle tests now pass on disposable PostgreSQL 18.
- The fresh target dry run found 391 candidates: **380 ready, 0 blocked, 11
  skipped, 0 imported**. It covers 660 legacy terms plus 20 historical stubs,
  913 rewrite transactions and 298 document relinks. The 913 transactions include
  all 872 source financial rows plus 41 synthesized openings (21 missing historical
  openings and 20 stub openings); the 16 LAP/NRW rows remain notes only.
- The run would enroll 238 distinct accounts; 2 are already enabled. After both
  dry runs, the target still has its 5 pre-existing rewrite quotes, no imported
  legacy terms and no import-source markers. Detailed reports remain local and
  must not be committed.

### Remote_dev_18 test import completed (2026-11-13)

- With the backup available and edits paused, the normal CLI committed **380
  chains, 660 legacy terms and 20 historical stubs**, with 11 skipped and 0
  blocked. It created 913 transactions, relinked 298 documents and enrolled 238
  accounts. All 240 accounts receiving imported chains are enabled.
- The target now has 685 rewrite quotes: 680 imported records including stubs,
  plus the 5 pre-existing quotes. Hashes confirm that pre-existing rewrite rows
  and every row in the legacy policy, term, transaction, allocation and
  `client_document` tables are unchanged.
- Independent row comparisons verified that all 872 source financial
  transactions mapped exactly once, with identical premiums, commissions,
  allocations, rates, percentages, statement months and effective dates
  (reinstatements use the cancellation's restoration date).
- Account checks confirmed that only enrollment, one version increment and the
  ORM's automatic `updated_at` date changed on the 238 newly enrolled accounts.
  Other accounts and document fields are unchanged apart from the 298 planned
  document links.
- Structural checks passed: 380 chain roots, 300 renewal links matching legacy
  term order, exactly one opening per imported quote, 54 cancellations, 2
  reinstatements, 380 operator chain audits and 238 enrollment audits.
- The normal CLI drift report checked 660 terms with **0 differences**. A repeat
  `--commit` imported 0, skipped all 391 candidates and left row counts and
  content hashes unchanged in all 14 checked tables, including accounts,
  documents and audit logs.
- UI acceptance remains outstanding. The ordinary local `.env` still points to
  local PostgreSQL 16; it was not changed. UI testing of this migration must use
  a backend connected to Remote_dev_18, not that local database.

Remaining:
1. Spot-check imported Auto, Home and form/template policies in a UI backed by
   Remote_dev_18, including renewal history, cancellations/reinstatements,
   unrecorded assets, corrections and document access.
2. Before any production migration, repeat the backup/write pause, target identity,
   schema, dry-run, approval, reconciliation and idempotency checks on that target.
3. Review FR-08's older rounding path and verify the rewrite's existing branch-residual
   rule with regression tests.

Retiring the legacy system after the production import is planned in
[Legacy Policy System Retirement Plan](./legacy_policy_retirement_plan.md).

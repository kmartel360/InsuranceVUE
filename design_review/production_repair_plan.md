# Production repair and release plan

Status: proposed, not authorized for production execution.

Latest status (2026-11-03): the user performed the contact cleanup and recreated
the invalid-date Policy records. Read-only verification confirms all 26 exact
DR-14 preflight predicates now return zero violations in one statement.
No assistant repair apply or migration was executed. The contact/date repair
steps below are retained as history; do not reapply the old preview. Next is a
separately approved migration rehearsal on the restored copy, while ownership,
projection and financial reconciliation remain independent open work.

User decision: approved empty arrays as the intended representation for the six
JSON-null contact fields. This approves the proposed treatment, not production
execution. Date inspection was approved; source-backed replacement dates remain
unconfirmed.

Implementation: [guarded contact repair command](../scripts/repair_account_contacts.py)
and [operator runbook](../docs/account-contact-repair.md) now provide private
read-only manifests, target/version/before-state checks, atomic audited apply,
and replay protection. Rehearsal uses synthetic disposable PostgreSQL only;
No production apply has been run. A subsequent read-only MCP query captured a
fresh production preview with the same candidate-selection semantics, saved
outside the repository in a restricted session directory (0600 file). The
manifest passed the command's schema validation: three Accounts, six JSON-null
fields. No names or contact values were retrieved. This was not a CLI connection
or a restored-copy rehearsal; the saved versions still require apply-time checks.
Validation: nine targeted PostgreSQL tests passed, including CLI approval/file
permissions, stale/missing rows, exact before-state conflicts, audit-failure
rollback and idempotent replay. Pylance syntax checks passed for command/tests.
This is a synthetic rehearsal, not a restored production-data rehearsal.

Next gate: DBA-confirmed restorable backup and an explicitly approved,
access-controlled disposable production copy. No such copy has been identified
or accessed. Never load the production manifest/data into the synthetic test
service. A copy needs its own fresh target-bound preview; do not edit the
production manifest to bypass target verification.
The user selected a DBA-preparation handoff; backup/restore and isolated-copy
steps are in the [repair runbook](../docs/account-contact-repair.md#dba-handoff-backup-and-isolated-copy-rehearsal).
Rehearsal and production execution remain pending, not implicitly approved.

Based on the [read-only assessment](./production_data_assessment_2026-11-03.md).
No repair script or production mutation has been run. The repair groups below
are separate approval units, not one bulk data cleanup.

## 1. Prepare and rehearse the migration-blocker repair

Scope:

- Three Accounts with JSON `null` in phones and emails.
- Term 729 and transaction 974 with expiry before start.

Proposed contact treatment: change only the six JSON-null fields to empty
arrays, subject to approval. Preserve SQL NULLs, valid arrays, and independent
Account contacts. Preview each affected Account's loaded version and exact
before-state; retain the before-state in the repair audit.

Dates require verified source dates from the policy document or authoritative
insurer record. Do not swap start/expiry automatically, copy today's date, or
guess which field is wrong. Review term/event chronology and any downstream
financial or coverage impact together.

Read-only inspection found both term 729 (loaded version 1) and its RWL
transaction 974 store start `2026-07-06`, expiry `2026-01-06`. Transaction date is
`2026-07-06`; the term is active and the transaction confirmed/unreconciled with
one linked ledger entry. A year typo is only a hypothesis. Do not assume expiry
should be 2027 or change the start without original policy evidence.

Subsequent read-only recheck after the user's request: transaction 974 now has
expiry `2027-01-06` and valid chronology (updated timestamp
`2026-11-03 16:51:11.982493`). Term 729 still has expiry `2026-01-06`, start
`2026-07-06`, and version 1. The transaction correction does not update the
term automatically; the original two-row blocker count is now historical.
This assistant made neither change and has not verified the corrected date
against the source document.

Latest recheck: both original records are now absent. Full term and transaction
chronology predicates return zero violations. Do not repair those absent IDs or
describe their dates as corrected in place. If they were deleted/recreated,
verify replacement coverage and financial/history cleanup separately. The
assistant performed no deletion or mutation.

The user confirmed deletion/recreation and supplied the policy number for a
targeted lookup (not persisted here). Replacement term 764 and RWL transaction
1008 belong to identity 86, whose current pointer selects term 764. Both store
`2026-07-06` through `2027-01-06`; the term is issued/active and the transaction
confirmed with known premium/month. Account ownership matches throughout.
There is one insured, three allocations matching gross within the assessment
two-cent tolerance, and one linked accrual with no term or amount discrepancy.
Auto shell 318 has reciprocal linkage and matching dates, but zero drivers and
zero vehicles. The user confirmed that empty asset lists are expected for most
policies: the Edit Assets action progressively maintains coverage/drivers/vehicles
when needed. Empty asset lists are not a defect or release blocker, and no
asset backfill is required solely because those lists are empty.
No ledger/allocation rows reference deleted transaction 974, and no legacy
calculation references deleted transaction 974 or term 729.
Earlier terms 87 and 360 still lack linked accruals; this replacement does not
resolve the wider historical reconciliation findings.

Asset-data interpretation: missing shell/coverage candidates from the initial
assessment require review only for lost previously recorded data, broken links,
or an explicit workflow requirement. The existence of prior-term assets alone
does not establish that the renewed term must be fully populated. Do not copy
or invent assets merely to eliminate an optional-data gap.

Before implementation:

1. DBA verifies a restorable backup and an access-controlled disposable copy.
   The existing schema-only test baseline is not a production-data rehearsal.
2. Record approved date replacements and contact representation decision without
   putting customer documents or contact values in this repository.
3. Implement a narrowly scoped preview/apply command following existing audit,
   aggregate-lock/version and financial-history protections. Application mode
   requires explicit approval and an exact reviewed preview; no silent retries
   with freshly fetched versions.
4. Test JSON null versus SQL NULL, unchanged valid contacts, stale versions,
   exact date before-state guards, rollback on failure, and rerun/no-op behavior.
5. Rehearse on the copy, execute only the separately approved production repair,
   and rerun all 26 exact preflight predicates before migration.

Acceptance: every preflight predicate returns zero violations; applied changes
match the approved preview; unrelated fields and financial history are unchanged.
These acceptance conditions have not yet been met.

## 2. Resolve relationship and ownership ambiguity

Review the one ambiguous primary group before deriving address repairs.
Business owners select the intended primary; do not choose by ID as a repair.

For 26 null transaction Account fields, verify the linked term/identity owner
and transfer/merge history. For the two non-null conflicting owners, require
explicit historical ownership evidence rather than treating null and conflict
as equivalent. Changes must preserve transaction and audit provenance.

For 12 unassigned Accounts, supply approved brokerage, branch and writer
assignments. Do not use the executing operator as the historical writer.
Review the two empty identities/null pointers independently; no deletion by
count coincidence or guessed current-term selection.

Acceptance: reviewed cases have consistent ownership and valid assignments;
intentional historical exceptions are documented. Version conflicts abort and
leave state unchanged.

## 3. Repair Account projections and assess renewal retention

After primary selection is unambiguous, preview the 77 name and 34 address
projection candidates using the actual Member projection service, not an
independently reimplemented SQL formatter. Candidate sets may overlap and may
change after preceding repairs. Preserve independently owned contact fields and
historical issued evidence. A projection repair is not an insured-name rewrite.

Review 33 Auto and one Home renewal-shell candidates against original renewal
evidence; 32 Auto and the Home candidate are selected current terms. Do not copy
prior-term vehicles/drivers/ratings/coverage wholesale without verifying what
was actually renewed. The 276 renewals without an adjacent predecessor require
an explicit evidence-gap disposition, not fabricated missing terms.

Acceptance: exact before/after previews approved; current coverage independently
verified; snapshots do not share mutable child records; preserved historical
fields remain unchanged.

## 4. Reconcile finances as a separate accounting operation

### Additional read-only evidence

Follow-up classification of the 637 financially ready transactions missing a
linked commission accrual:

| Transaction year | Missing accruals |
|---|---:|
| 2024 | 68 |
| 2025 | 468 |
| 2026 | 101 |

These are transaction-date years, not accounting periods or statement months.
Every candidate has a same-term linked legacy calculation:

- 631 have exactly one; none of those totals differs from transaction gross
  commission by more than two cents.
- Six have multiple calculations; one has differing calculation totals.
- None has unknown transaction gross commission.
- One candidate's term also contains an eventless ledger posting.

This supports a historical-posting-gap hypothesis, not proof that all 637 rows
should be inserted. Legacy calculation agreement does not certify balances,
cash, accounting cutover, or insurer settlement.

### Required accounting decisions and evidence

- Identify the ledger adoption/cutover date and whether pre-cutover history is
  represented by opening balances or another accounting system.
- Define closed periods, the authoritative statement/ledger source, and an
  approved discrepancy/rounding tolerance. Two cents was only an assessment
  filter, not an accounting policy.
- Resolve the six multiple-calculation cases and the overlapping eventless
  posting before selecting any amount or linking any existing row.
- Trace the nine amount differences, 18 eventless accruals on six terms, the
  one posting outside readiness, and five confirmed financial transactions
  missing required inputs.
- Do not infer settlement from zero reconciled transactions, absent cash entries,
  or empty statement-item tables.

Only after accounting approval choose among leaving documented pre-cutover
history, an opening-balance reconciliation, or transaction-level corrections.
Never bulk call the present-day commission calculator over historical rows:
today's agreements/writers may differ from the original evidence.

Any approved correction command needs provenance, operation identity and rerun
protection, before-state guards, reconciliation/paid/cash history checks, and
transactional audit. Test duplicates, partial failures, zero/negative/null
amounts, protected periods and concurrent edits. Correct posted history through
an approved accounting mechanism rather than a blanket destructive rollback.

Acceptance: approved opening and closing balances reconcile to external source
evidence; discrepancies have an explicit disposition; no double posting or
silent rewriting of paid/reconciled history.

## 5. Finish DR-15 measurement and the release gate

Performance work is independent of historical repair approval:

- Derive the exact scoped Account list/search, Policy list/includes and Member
  audit queries from current API implementations.
- Capture representative plans and bounded database execution measurements.
  Do not equate SQL execution time with endpoint latency.
- Measure authenticated endpoint p50/p95, response sizes and query counts with
  an approved sample count and concurrency. The current read-only DB profile
  does not provide authenticated API access.
- The query tool overrides the requested role timeout defaults; establish an
  effective per-query timeout before running execution-plan benchmarks.
- Keep workload/filters, page sizes, timing boundary, sample count, warm/cold
  behavior and environment in the benchmark report. Do not invent latency targets.

Release only after the approved blocker repairs, complete preflight rerun,
financial/coverage risk dispositions, backup/recovery rehearsal, and final
backend/frontend/migration validation. Deploying code does not repair old data.

## Immediate decision

The JSON-null-to-empty-array treatment is approved. Supply verified dates for
term 729/transaction 974 through an appropriate private workflow. Until then,
prepare preview/rehearsal tooling only. Production remains read-only under the
current authorization.

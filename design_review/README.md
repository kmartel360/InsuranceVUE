# Member, Account, and Policy design review

- Date: 2026-11-02
- Code baseline: `676632e0`, plus the existing working tree
- Status: review complete; foundation and eighteen finding repairs/guardrails implemented (uncommitted)

## Verdict

**The domain model is heading in the right direction, but mutation boundaries and
invariant enforcement are not yet reliable enough.** Keep the global Member,
AccountMemberLink, stable Policy identity, PolicyTerm, and canonical
PolicyTransaction design. A rewrite is not warranted.

The highest-value improvement is to make each business operation an atomic,
validated command with one owner for its derived state. Adding more fields or
more frontend guards will not fix the underlying consistency problems.

This fresh review records **22 findings: 15 High and 7 Medium**. Twenty-one
findings have isolated executable reproductions; one is supported by static
tracing of live frontend request sequences. Severity describes potential business
impact, not observed production incidents.

### Start here

For the new `development` business-rule discovery, start with the
[development business contract](./development_business_contract.md).
It distinguishes confirmed rules from proposals and unresolved decisions; the
review below remains historical evidence, not approval of the new contract.

1. [Detailed findings and acceptance criteria](./findings.md)
2. [Current architecture, strengths, and recommended boundaries](./architecture.md)
3. [Prioritized repair plan and business decisions](./roadmap.md)
4. [Executable review probes](../tests/test_review_probes.py)

## Most important risks

| Area | Finding | Why it matters |
|---|---|---|
| Account ownership | DR-01 | Account merge commits moved terms before failing to remove the source; Policy identities retain the old owner. |
| Financial correctness | DR-04, DR-08 | Transaction deletion leaves ledger amounts behind; the operator can be used as commission beneficiary instead of the writing agent. |
| Policy history | DR-05, DR-06, DR-22 | Creation and replay disagree; historical operations can promote the wrong term. |
| Renewal continuity | DR-07 | Custom mailing/risk addresses are lost, and Auto/Home renewal coverage is not carried through by the generic renewal implementation. |
| Destructive edits | DR-12, DR-20, DR-21 | Insured replacement can empty a valid list; member merge discards contact data; an ordinary account edit can clear omitted fields. |
| Ordinary-user workflows | DR-16, DR-17 | Newly created unassigned accounts are outside a branch agent's scope; member detail fails for members with driver roles. |
| Concurrency | DR-09 | Two writers can both accept the same version and overwrite each other. |

## Scope and method

Reviewed current model definitions, Marshmallow schemas, relevant migrations,
Account/Member/Policy APIs, lifecycle and event services, ledger/commission
integration, and representative PrimeVue creation/edit/renewal/merge workflows.
Auto/Home integration was followed where it crosses these core boundaries; this
is not a complete audit of either standalone coverage module.

Earlier material in [design_docs](../design_docs/) and
[module documentation](../docs/modules/) was background, not evidence that an
issue is still present or has been fixed. The actual current design uses a stable
Policy identity, separate PolicyTerm rows, and PolicyTransaction as the financial
record. Several historical documents describe superseded structures.

No production data was queried or changed. No application source was changed as
part of this review. Pre-existing Google reconnection changes and unrelated
working-tree files were left alone. No commit was created.

### Implementation follow-up: test foundation and schema baseline

The original review above remains a record of the inspected code. Subsequent
work hardened the shared PostgreSQL fixtures and captured a
[verified, schema-only remote baseline](../migrations/baselines/README.md).
The unsafe cleanup noted below has now been replaced in the test fixtures.
Baseline restore/source-catalog checks pass. The subsequent schema reconciliation
reduced the [ORM drift report](./baseline_drift.json) from 52 operations to zero:
18 indexes are renamed in place by a new forward migration, existing partial
uniqueness and coverage uniqueness are declared in metadata, the five blocking
transaction FKs are preserved by explicit user decision, and the extension-owned
session table has a narrowly scoped comparison policy. Upgrade/downgrade and
constraint behavior are tested on disposable PostgreSQL; no remote migration or
data repair was executed.

### First safety batch

Implemented DR-12 (all-or-nothing insured replacement, including Auto/Home bind),
DR-16 (creation ownership), DR-17 (driver Member detail DTO/navigation), and DR-21
(complete Account detail/edit fields). See
[current implementation status and exact behavior](./findings.md#implementation-status-2026-11-02).
Backend HTTP regressions cover ordinary agents, invalid assignment, no-op edit,
invalid/mixed/duplicate replacement, rollback, binding, and standalone/removed
driver roles. Frontend component tests cover branch selection and role links.

Validation: **157 backend tests passed**, **17 frontend tests passed** (including
the existing Google reconnect tests), and the production frontend build, focused
lint, and formatting checks passed. The strict migration check still reports
**zero ORM drift**. The disposable service has no leftover test schemas,
temporary databases, or public tables. No remote changes or commits were made.

### Merge safety batch

DR-01's Account merge and DR-20's Member contact preservation are implemented using
the user's approved rules. Account merging transfers the complete reference graph
atomically, preserves source link history and document paths, and retains policy
assignments. Member merging preserves distinct contact entries and requires
explicit primary-conflict selection. Both commands audit provenance in their
transaction and use row locks and preview fingerprints. See
[merge regressions](../tests/test_merge_safety.py) and the
[Account](../docs/modules/accounts.md) / [Member](../docs/modules/members.md)
contracts. Sixteen findings remain open; the older change-code path also remains
a related follow-up. No historical data repair is performed.

Validation: **191 backend tests passed**, **23 frontend tests passed**, and the
production build, focused lint/formatting, and Python syntax checks passed.
Migration validation still reports **zero ORM/schema drift**. The merge suite
includes real PostgreSQL blocking/competing transactions and injected
audit/deletion/commit failures; these are not live production/browser tests.

### Financial/history guardrail batch

Implemented the approved DR-04/06/08/18/22 protections. Unreconciled posted
transactions remain mutable; matched, reconciled, and paid records are protected.
Eligible deletion removes financial impact atomically. Issue/actions/renewal keep
the writer and branch, recording the operator separately. Superseded terms cannot
be promoted or destructively edited. Latest-only Auto/Home undo and chain-aware
current-term cleanup preserve coverage/documents and audit provenance.

[Financial/history regressions](../tests/test_financial_history.py) cover real
commission agreements, all destructive HTTP entry points, statement protection,
eligible edits/deletion/reversion, retained evidence, audit-failure rollback, and
PostgreSQL blocking against concurrent payment/matching/reconciliation.
The combined backend suite passes **301 tests with 11 expected failures** for
remaining review gaps. Baseline-to-head validation, including the concurrent
marketing retirement migration, reports **zero ORM/schema drift**. The index
round-trip test now explicitly isolates the rename-only revision before checking
later migrations. No new financial schema migration or frontend change is needed.

Earlier runs saw transient `TOKEN_INVALID` responses in different financial
tests; the focused and final financial-batch combined runs passed. Subsequent
projection-batch diagnostics identified the timestamp discrepancy described below.

At this checkpoint eleven other finding areas remained open. The next batch below
addresses DR-05/10. Existing production inconsistencies are not repaired by these
code changes. No remote changes, deployment, or commit was made.

### Deterministic projection and edit-boundary batch

Implemented DR-05/10 using the approved rules: all recorded transactions apply
immediately, sorted by effective date then ID; no as-of scheduler or current-term
reselection is introduced. Premium replacement/deltas, cancellation date,
reinstatement, term origin, commission totals, identity/coverage status, and cache
use one reducer across creation, eligible edit/delete, issue/reversion, renewal,
standalone recalculation, and explicit replay. Superseded renewal caches are
updated without promoting history.

Generic writes reject derived state and Account/identity transfers. Quotes have
validated ownership/financial context and synchronize existing NBS inputs.
Issued terms allow metadata corrections without rewriting posted transaction
snapshots; financial/ownership changes require explicit commands. Policy number
is now editable in the issued-policy information panel. Quote dialogs use typed
domain commands, explicitly clear deselected agreements, and retain version checks.
Changing insurer in the information panel visibly clears stale commission context.
Event and issue service response wrappers match their backend command contracts.

[Projection regressions](../tests/test_policy_projection.py) contain **83 tests**.
The final combined PostgreSQL suite passed **386 tests with 9 expected failures**
for unresolved review gaps. **32 frontend tests**, production build, focused lint/
formatting, Python syntax, and whitespace checks passed. Baseline-to-head migration
validation still reports **zero ORM/schema drift**; no new migration is needed.

Timestamp diagnostics caught an issued-at value of `1793660832` against verification
time `1793660830.878298`, explaining the intermittent domain-test authentication
failure. Financial-domain fixtures now mint established-session tokens with a
historical issued-at and current expiration instead of testing fresh-token timing.
Production authentication, signature/claim validation, and dedicated authentication
tests are unchanged; no retries or relaxed token acceptance were introduced.

At this checkpoint nine finding areas remained open. The next batch below
addresses DR-11/13. No deployment, commit, remote migration, data backfill, or
production mutation was performed.

### Confirmation and null/zero batch (2026-11-03)

Implemented DR-11/13 using the user's approved rules. Financial confirmation
requires an issued policy, known premium (zero valid), and statement month.
Missing inputs remain pending with no allocations/accruals. NRW/LAP confirm without
financial rows. Issue/renewal require known premium; issue does not invent a month.
Later completion calculates atomically; confirmed premium/month cannot be cleared.
Repeated writes replace financial rows, and calculation/audit failure rolls back.
Current financial-history protections remain unchanged.

Null and zero remain distinct in event/action/Account-financial DTOs, active-book
totals, renewal estimates, and Home conversion. Quote dialogs preserve blank
premium, reject unknown issue premium, and accept zero. Renewal prefilling retains
zero, and event editing explains pending confirmation and rejects clearing.

[Confirmation regressions](../tests/test_transaction_confirmation.py) cover
**52 cases**, including concurrent confirmation retries; the two review probes
are now normal regressions. Validation:
**440 backend tests passed, 7 expected failures** for unresolved findings;
**42 frontend tests passed**, with production build and type checking passing.
Focused lint/formatting, Python syntax, and whitespace checks passed.
Baseline-to-head migration validation reports **zero ORM/schema drift**, and the
disposable service has zero leftover databases, test schemas, or public tables.
No new schema migration or legacy-status/data repair is introduced.

Seven finding areas remain open, plus paid-history correction and the older
customer-code rename follow-up. Next: DR-07's per-LOB renewal carry/reset matrix.
Concurrent marketing retirement changes remain preserved. No production/browser
mutation, deployment, remote migration, or commit was performed.

### Renewal continuity batch (2026-11-03)

DR-07 now follows the approved
[carry/reset matrix](../docs/modules/policies.md#renewal-snapshot-contract-dr-07-2026-11-03).
The older implementation already copied Commercial coverage and named insureds;
this batch completes address and Auto/Home continuity, deep-copy isolation and
explicit insured-selection validation. Auto ratings and quoted vehicle premiums
remain prior-term references by user choice. Commercial confirmation status is
retained. Financial/change history and documents remain attached to their source.

[54 PostgreSQL renewal cases](../tests/test_renewal_snapshots.py) pass, including
consecutive renewals, paid-history preservation, legacy link directions, invalid
links/selection, calculation/audit rollback, HTTP isolation/history guards, and
real concurrent coverage-write lock waits. Commercial creation, relinking and
child mutations now share the current-term lock boundary. The original address
probe is promoted to a normal regression.

Validation: **44 frontend tests passed**, production build/type checking and
changed-file lint/format checks passed. Baseline-to-head migration validation
still reports **zero ORM/schema drift**. Python syntax/compilation and whitespace
checks passed; the disposable database has no leftover test schemas/databases or
public tables.

The final combined backend gate recorded **494 passed, 6 expected failures and
one intermittent fresh-token fixture failure** (`TOKEN_INVALID`, HTTP 401 instead
of the expected bind-validation 422). The isolated Domain/Home suites then
passed **61 tests**. An earlier intermediate combined gate passed 489 tests;
the later six Commercial-boundary cases all pass in the final renewal suite.
This is the previously observed authentication-fixture timing sensitivity,
not a relaxed assertion or a production-authentication change. It remains a test
infrastructure limitation; the combined final run is not represented as green.

Six finding areas remain open. Next: DR-02/03 shared Member projections and link
intervals. Existing incomplete renewals are not backfilled. No schema migration,
remote mutation, deployment, or commit was performed.

### Member projection and link integrity batch

DR-02/03 now use the approved
[projection/link contract](../docs/modules/members.md#projection-and-link-interval-contract-dr-0203).
Global, Account-scoped and Google app-side profile mutations refresh all actively
linked Accounts in one audited transaction. Source clears/removal propagate;
independent Account contacts, ended-only Accounts, issued snapshots and stored
document paths stay unchanged. Direct conflicting derived-field edits reject.
Primary is optional per Account/member type; relinking creates a fresh interval
without reopening history. Both merge commands refresh the resulting projections.

[48 Member regressions](../tests/test_member_integrity.py) cover entry-point
parity, source selection/clears, primary changes, invalid input and audit rollback,
unchanged history, merge parity, concurrent relinks and real row-lock waits.
Combined testing exposed an import/request-order schema-session bug in Account
creation after dictionary-based updates; explicit canonical session binding
fixes it, with a normal creation regression.

Final validation: **546 backend tests passed, 3 expected failures** for remaining
review invariants. Python compilation/Pylance syntax and whitespace checks pass;
baseline-to-head validation reports **zero ORM/schema drift**. Earlier focused
runs encountered the documented fresh-token fixture timing issue; the final
combined run is green without changing production authentication or assertions.
This batch changes no frontend code.

Three finding areas remain open: DR-14, DR-15 and DR-19. Paid-history correction,
customer-code transfer and legacy data assessment remain separate follow-ups.
No backfill, remote mutation, deployment or commit was performed.

### Concurrency rollout (DR-09, implemented locally)

The user approved mandatory versions for existing-record mutations, aggregate
boundaries (Account fields/links, Member profile, Policy term/events/insureds/
lifecycle), checks on both records for merges, and explicit reload/review after
conflicts while preserving unsaved input. Automatic fresh-version retries are
not allowed.

The shared version mixin predicates ORM updates/deletes on loaded counters and
advances changed rows automatically. The `member_version_001` migration adds
the Member counter without rewriting profiles or relationships. Command APIs
now require positive loaded versions for Account, Member and Policy mutations:
missing/invalid tokens return 422 and stale tokens return 409 without applying
the command. Account links use the Account version; global Member profile
changes use the Member version; scoped combined profile/link edits check both;
merge checks both affected records; Policy fields, transactions, insureds and
lifecycle commands use the Policy-term version. Child-only changes touch their
owning aggregate, and guarded bulk writers participate in the same contract.

The PrimeVue callers pass server-returned tokens, including sequential Account
link creation and merge previews. The 409 UI leaves the form open with unsaved
input and requires explicit reload/review before another submission. No
automatic fresh-version retry is performed.

[40 concurrency foundation cases](../tests/test_optimistic_concurrency.py) cover
all six versioned models, simultaneous writers, automatic/manual counter
advancement, stale deletion/whole-transaction rollback, unchanged flushes,
Member DTOs, HTTP conflict adapters and synthetic migration upgrade/downgrade/
re-upgrade. Counters are opaque and can advance more than once in a multi-flush
command; the Policy regression now verifies returned-token reuse and old-token
rejection rather than assuming `old + 1`. Account type-change projection still
retains its tested single-increment behavior.

The complete disposable-PostgreSQL backend suite passes **612 tests with 2
expected failures**. Migration validation reached the expected head with **zero
ORM/schema drift**. PrimeVue validation passes: type-check, production build and
44 tests. `git diff --check` passes. These checks are local only; no production
migration, deployment, data backfill or commit was performed.

### Reproduction results

Run from the repository root:

```bash
.venv/bin/python -m pytest tests/test_review_probes.py -q -rx --disable-warnings
```

Historical results below predate the PostgreSQL fixture migration and do not
describe the current test run. Re-run the command above with the disposable
PostgreSQL test service configured before relying on counts.

The remaining expected failures deliberately assert invariants that current code violates.
They are evidence of defects, **not passing regression tests**. An unexpected
pass fails the suite so that its finding must be revisited. DR-02 and DR-22 each
have multiple reproductions. DR-19 is statically traced rather than fault-injected.
Warnings are primarily existing SQLAlchemy legacy-API warnings.

After schema reconciliation, the query-count fixture uses distinct policy
numbers so that it satisfies the real active-number constraint. DR-22's two
historical-deletion probes initially recognized the known uniqueness failure
rather than requiring silent promotion of a wrong term; the financial/history
batch subsequently converted both to normal regression tests.

### Important limitations and test safety

- Probes use the shared application factory and guarded, run-owned PostgreSQL
  schemas from the backend test fixtures. They never target the development or
  production database.
- Relevant authorization checks, filesystem operations, and commission
  calculations are stubbed where a probe needs to isolate another invariant.
  The scope-visibility probe calls the real scope predicate separately.
- These are not end-to-end browser tests, complete authorization tests, actual
  commission payout tests, or migration/constraint certification.
- The original probes lacked active-term uniqueness constraints. Schema
  reconciliation now declares the partial indexes in ORM metadata and verifies
  them against baseline-upgraded PostgreSQL. A constraint can turn a demonstrated
  inconsistent state into a failed operation instead; see DR-22.
- At review time, the default backend fixture terminated other sessions without
  a schema-specific predicate and was **not run**. The replacement
  [fixtures](../tests/conftest.py) now use guarded disposable PostgreSQL targets
  and isolated schemas without terminating sessions.
- Neither production incidence nor the number of affected historical records is
  known. Data reconciliation needs a separate, read-only assessment before repairs.

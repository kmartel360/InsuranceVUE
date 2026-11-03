# Production data assessment - 2026-11-03

## Earnings comparison and rate display corrected locally (approximately 16:48)

FR-04 and the remaining FR-07 rate display issue are addressed locally. Earnings
card/chart comparisons now use the same zero-filled expected-payment calendar,
including prior-only and adjustment-only months even with an empty current year.
Current year ends at the current payment month; historical years include twelve
months. December defaults to the current payment year while keeping the next
statement-based FY selectable. Detail explicitly labels Insurer Rate and converts
0.10 to 10.00%, retaining cents and valid zero amounts.

Full frontend: **83 passed**, type-check and focused lint passed. No backend or
production financial data changed; deployment remains pending. Outstanding
financial items are FR-05 (Account reporting basis), FR-06 (zero-agent premium)
and FR-08 (allocation residual policy). See the current list in the
[financial reporting review](financial_reporting_review.md).

## Payment YTD window corrected locally (approximately 16:41)

User approved restricting dashboard YTD to expected payments January through
the current month and the identical prior-year window. December now contains
twelve months, not thirteen; January contains one. Next month's adjusted expected
earnings and its adjustment subtotal are displayed separately, with year rollover,
explicitly excluded from YTD and not described as confirmed receipts.

Frontend validation: **75 passed**, type-check and focused lint passed, including
exact request-window assertions for all twelve months and rendered copy checks.
This supersedes the earlier note below that the 13-month behavior was unchanged.
No backend, production data or deployment changes were made for this correction.

## Dashboard and adjustment fixes implemented locally (approximately 16:22-16:36)

After the user granted column-scoped SELECT on earnings_adjustment, fresh
read-only checks verified payment-month adjustments of $0.00 for April 2026,
-$248.00 for May and -$1,626.00 for July: **-$1,874.00 total**. The previously
verified FY2026 transaction total $114,161.75 becomes $112,287.75 after these
adjustments. No production amounts were edited; the connection is closed.

User-approved dashboard scope is the same as My Book of Business: current
writer's issued/in-force terms, including unassigned insurers, with recorded net
agent commission instead of an annual forecast. Dashboard now consumes the full
server aggregate, not a capped first page; deleted/pending/nonfinancial
transactions and other recipients do not inflate allocation totals.

Earnings now shows signed manual adjustments in its chart and month detail, with
transaction subtotal, adjustment rows/subtotal and adjusted total. Detail retains
cents. Dashboard YTD has a separate adjustments row included in comparison
totals. Monthly production remains transaction-only; adjustments are not assigned
to NBS/RWL, policies, insurers or LOBs. Multiple and adjustment-only months are
covered by regression tests.

The 13-month December window and sparse prior-year comparison logic are
intentionally **unchanged**. These fixes are local, not deployed. Full backend
suite: **700 passed**; frontend: **62 passed**, type-check and focused lint passed. Mocked
browser checks verified complete book totals, negative adjustment rendering and
390px detail layout without page-level overflow.
See [updated financial reporting review](financial_reporting_review.md).

## Active financial reporting verification (approximately 15:45-15:54 local)

New [financial reporting review](financial_reporting_review.md) traces active
Account Financials, dashboard, Earnings/detail and Book of Business sources.
Fresh read-only production checks found 882 issued/nondeleted financial
transactions: $230,925.08 agent commission and $355,269.96 insurer gross.
Every agent allocation matches its transaction amount; none is missing, none
requires the Account gross fallback, and none has unknown financial inputs.
Signed cancellation amounts and historical renewal terms remain part of history.

Confirmed reporting defects include a hard-coded zero dashboard book commission,
single-page book aggregation, incompatible book eligibility, adjustments absent
from earnings drill-down/chart, thirteen-month December YTD, omitted prior-only
comparison months, and fractional-rate/currency display errors. Synthetic checks
also demonstrate latent Account gross/agent mixing and zero-agent premium loss.
Independent allocation rounding produces 252 one-cent split residuals (net +$0.02)
without agent-amount mismatches; no historical amounts were changed.

SELECT on earnings_adjustment was denied, so production adjustment impact is
unknown. Deployed-code parity and production HTTP displays were not certified.
No application behavior or production data was changed; the remote connection
was closed. See the review for period definitions, evidence and recommended
implementation sequence.

Validation: nine backend characterization checks passed; with existing Account,
financial-history and confirmation tests, 165 passed. All four frontend reporting
checks passed within the full frontend suite (56 passed across 15 files).
Frontend type-check also passed. Characterization checks demonstrate the observed
discrepancies; these results do not mean the reporting defects have been fixed.

## Test failure investigation (approximately 15:26-15:33 local)

The six backend failures shared one cause: the completed user-run migration
cleanup SQL ended in COMMIT, contrary to its documented default rehearsal mode.
Restored its final ROLLBACK; the test helper explicitly substitutes COMMIT for
commit-path tests. No application behavior or test assertions were changed.
The full disposable-localhost PostgreSQL suite now passes: **694 passed**.
The six cleanup tests also pass in a separate focused run.

The frontend failures are intermittent, not six established application defects:

- The four originally failing files passed unchanged: **21 passed**.
- Full-suite reruns initially passed **52/52**, but a repeated run during
  overlapping backend/type validation failed ten tests across eight files.
  These failures involved click-driven actions not taking effect, including
  unrelated Google reconnect and merge dialogs. Overlap is an observation,
  not a proven cause.
- Temporary event-dispatch diagnostics did not reproduce or establish a cause
  and were removed. No frontend application or test changes remain.
- The final **five consecutive unmodified full-suite runs passed 52/52 each**.
- Frontend type-checking passed.

Backend failures are resolved. Frontend interaction-test instability remains
unexplained; passing reruns do not establish that it is fixed. No production
connection or mutation was used during this investigation.

## Full test run (approximately 15:18-15:22 local)

Executed the configured backend suite against disposable localhost PostgreSQL
and the active PrimeVue frontend suite, plus frontend type-checking:

- Backend: **688 passed, 6 failed** (694 collected). All six failures are the
  previously identified migration cleanup COMMIT versus rehearsal ROLLBACK
  mismatch in `tests/test_migration_account_cleanup.py`.
- Frontend: **46 passed, 6 failed** across 14 files (four files failing).
  Failures cover two Account creation/branch/contact cases, two confirmed-event
  input-clearing cases, quote insurer/context clearing, and explicit-zero quote
  issue. These require investigation; this run does not establish whether the
  cause is stale test fixtures, changed interaction contracts or product bugs.
- Frontend `pnpm run type-check`: passed.

No application code, test expectations or repair-script defaults were modified
to obtain these results. Production was not touched by the test run. This is
not a green regression baseline or production-readiness sign-off.

## Historical transaction repair committed and verified (approximately 15:17 local)

Fresh read-only checks confirm transaction 490 / term 340 has statement month
2025-11 in both canonical and cached history. User-corrected 644 remains 2026-04.
Transactions 640, 796 and 984 are absent; zero allocation, linked ledger or legacy
calculation references remain for the two script-removed REIs (796/984).
Three transaction audits and three term audits are present, all three historical
term counters advanced exactly once, and their other business fields match
audited before-state snapshots. Current renewal pointers remain 758, 569 and 742;
removed REIs no longer appear in historical-term caches.

The refreshed issued/nondeleted financial-transaction query now finds **zero**
rows with missing premium or statement month. This resolves the five incomplete
transactions identified in the earlier assessment, not all financial/reporting
review items or historical ledger completeness. No production mutations were
performed by the assistant.

## Five incomplete financial transactions: reviewed correction prepared

User confirmed transaction 490 / term 340 belongs to statement month 2025-11;
ordinary editing correctly rejects this superseded term. User already handled
644 (now 2026-04, term version 5) and 640 (no longer present in the fresh query).
User conditionally approved removal of REIs 796 / term 172 and 984 / term 64
if dependency inspection supports it.

Read-only inspection found no statement or coverage-log dependencies and no
paid/reconciled transaction history on the affected terms. Removed REIs carry
NULL premium and zero agent commission; their terms contain NBS/PCH history,
not cancellation events whose state removal would undo. Dependencies are six
zero allocations, zero earned ledger row 95 for 796, and zero legacy calculation
2828 (same term and transaction, also identified by allocation migration
provenance). All are snapshotted for the audit before deletion.

Prepared [user-run historical repair](repair_reviewed_financial_transactions.sql).
It verifies exact versions/current pointers and dependency scope, corrects only
490's month, removes the two approved artifacts and their zero dependencies,
refreshes the three affected historical-term caches, advances their counters
and writes six audit records. Current renewal pointers and monetary/lifecycle
fields remain unchanged. The cache for term 340 also had an obsolete
`2025-11-18` month for 491, whereas canonical transaction 491 already holds
`2025-11`; cache refresh resolves that stale representation without changing 491.

Synthetic PostgreSQL checks passed: correction, FK cleanup, six audits, cache
rebuild, unchanged current pointer, replay rejection, and atomic rejection of
paid history, coverage dependencies, changed term version or nonzero allocations.
No historical-edit safeguard was removed. Production application remains pending;
the assistant performed no production mutations.

## Ledger usage reassessment (2026-11-03, after Account cleanup)

The user questioned whether BillingLedger is an operational accounting source.
Direct tracing of the current workspace supports a narrower classification:
**partially integrated accounting infrastructure, not the source of the traced
active earnings/Account Financials displays**. Deployed-code parity and actual
endpoint traffic were not verified.

- Active Account Financials mounts `ClientFinancialsTab.vue`, calls
  `/accounts/<code>/financials`, and aggregates `PolicyTransaction` premium and
  actual commission (gross fallback), not BillingLedger.
- Dashboard earnings reads PolicyTransaction. Traced analytics earnings uses
  transaction actual commission; other analytics reads agent allocations.
  Their totals do not depend on filling the missing ledger accruals.
- Current PrimeVue Commissions page is a `coming soon` placeholder. The Admin
  link to `/commissions?tab=statements` does not provide a functioning statement
  screen in that page.
- Ledger AR/trust/earned-vs-received/remittance reporting helpers have no
  application callers found. Manual `record_payment` has a test caller but no
  application caller found.
- Ledger is nevertheless not dead code: issue, lifecycle actions and transaction
  creation/editing write entries; recalculation refreshes existing entries.
  History guards read ledger payment/reconciliation state before permitting
  edits/deletes/reversion. Flask-Admin registers ledger and statement views.
- Registered `/statements` backend routes and reconciliation service exist;
  finalization creates COMMISSION_RECEIVED entries. The separate analytics
  transaction reconciliation checkmark updates transaction fields directly,
  without posting a ledger cash entry.

Accordingly, the earlier 637 missing accruals and other ledger exceptions are
**current-rule ledger completeness findings**, not proof that current earnings
reports are wrong or that money is missing. Do not treat historical ledger
backfill as an Account cleanup/release prerequisite without adopting that
accounting subsystem. Preserve existing rows and financial-history protections;
do not remove or bulk populate them merely because the dedicated UI is unfinished.
If accounting is adopted later, settle source/cutover rules and reconcile then.
Missing transaction premium/month and inconsistent transaction/allocation values
remain independent operational-data concerns deserving their own review.

## Default-only address clearing verified (approximately 14:50 local)

The user approved clearing the eight ON-only defaults rather than copying
partial addresses into Members. Prepared and synthetic-PostgreSQL-tested
[user-run SQL](clear_default_account_provinces.sql), including successful clears,
eight audits, version increments, unrelated-record preservation, replay rejection
and atomic rejection of changed addresses or versions.

After user execution, fresh read-only checks confirmed all eight Accounts still
exist, all five address fields are NULL, each counter advanced by exactly one,
and eight distinct matching repair audits record the expected counter changes.
The full Account/source comparison now reports zero address differences
(empty strings normalized to NULL). This verifies consistency, not complete or
externally verified mailing addresses; those eight records remain without a
known address. The assistant performed no production mutations.

## Address backfill committed and verified (approximately 14:47 local)

Fresh read-only verification confirmed 14 distinct Member repair audits and
14 distinct Account aggregate audits. All 14 current Member address lists match
their audited new values and corresponding Account address fields. All audited
Member and Account counters increment by exactly one, with current counters at
least their repaired values. Account, Member and Policy-term nonpositive-counter
counts remain zero.

No full Account addresses remain missing on their defining Members, and no
populated Account/source address conflicts remain in the comparison. The only
eight remaining address candidates are incomplete province-only Account values
against empty Member address lists; they were intentionally excluded. This
supersedes the pending-backfill status below. No production mutations were
performed by the assistant.

## Address backfill approved and prepared (approximately 14:44 local)

User corrected the two populated formatting differences; fresh checks confirmed
both Account/source addresses agree, leaving 14 full Account addresses absent
from their source Members and eight province-only cases. The user reviewed and
approved copying the 14 recorded Account addresses to their defining Members.
Each target Member has one active Account link; household co-insureds are not
targets.

Prepared [guarded user-run SQL](backfill_member_addresses.sql), with exact
Account/Member IDs, versions, address values, empty-list and primary-link checks.
It populates primary mailing addresses, advances both aggregate counters and
records 14 Member plus 14 Account audits. Account address values remain unchanged;
eight province-only cases are excluded. Replay or changed scope aborts.

Synthetic local PostgreSQL validation passed: 14 backfills, 28 audits, counter
increments, Account address/co-insured preservation, replay rejection, and
atomic rejection of changed addresses, existing Member addresses, changed
versions, shared Members or changed primary links. Production application has
not yet been verified; the assistant performed no production mutations.

## Name normalization committed and verified (approximately 14:33 local)

After recovery from the user's failed/incomplete PSQL input, a fresh read-only
connection confirmed zero remaining Member-derived Account name differences.
There are exactly 72 repair audits for 72 distinct Accounts; all current names
match their audited new values, all audited counters advance by exactly one,
and all current counters are at least their repaired values. Account and
Policy-term nonpositive-counter counts remain zero. This supersedes the
earlier uncommitted-name status below. No production writes were performed by
the assistant. Address review and the previously recorded local cleanup-script
test failures remain separate outstanding items.

## Post-application verification (approximately 14:23 local)

The user reported running the name repair, but fresh read-only checks on
`insurance_db` still show all 72 name differences and zero matching repair
audits (including a check without filtering entity type). Sample Account 012156
remains `Cater, Vanessa`, version 1. The supplied snapshot ends in COMMIT.
The execution target, selected statements or client transaction outcome must be
checked; do not report the name normalization as applied.

All 246 Accounts remain present, with zero missing ownership, invalid Account
or term counters, ambiguous primaries, transaction Account gaps or
transaction/term/identity Account conflicts. Zero Accounts now lack active
Member links, confirming the previously flagged Patricia association is no
longer outstanding. There remain 24 address comparison candidates.

Focused local PostgreSQL tests: 144 passed, six failed. All six failures are
in the historical migration-Account cleanup tests: the user-run deletion SQL
now ends in COMMIT while its documented rehearsal default and tests expect
ROLLBACK. The default-rehearsal test therefore commits deletions in synthetic
test data, and the remaining tests reject the unexpected terminator before
execution. The script was not changed during this verification. This is not
evidence of a name-repair failure or production application regression, but the
selected test suite is not green.

## Name normalization prepared (approximately 14:18 local)

Fresh read-only comparison confirmed 72 name differences: 69 exact single-
Member `Last, First` conversions, two commercial names with trailing spaces,
and one two-Member conversion on Account 746287 from
`Vidhani, Emanuela & Mebelli, Eoglent` to
`Emanuela Vidhani & Eoglent Mebelli`. All proposed names use the existing
defining-Member ordering; no person/company spelling corrections are inferred.

Prepared [user-run SQL](normalize_account_names.sql). It locks Accounts,
Members and links briefly, requires either exactly 72 formatting-only candidates
or an already-normalized zero-candidate state, updates names/dates/versions,
and audits each before/after in one transaction. Other fields, files and
document paths are untouched. Synthetic local PostgreSQL checks passed for all
72 changes and audits, household ordering, preserving standalone names,
idempotent replay, and rejecting a changed scope/substantive mismatch.
Production application is not yet verified; no production writes were performed.

## Policy-term counter repair verified (approximately 14:14 local)

Fresh read-only verification after the user ran the normalization SQL:
zero remaining nonpositive Policy-term versions; 325 repair audits for 325
distinct existing terms across 218 Accounts. All 325 terms currently have valid
positive counters, and all 325 audit payloads record the reviewed 0-to-1 change.
This resolves the legacy term-version blocker recorded below. The assistant
performed no production mutations.

## Account recheck after ownership repair (approximately 14:08 local)

Fresh read-only queries checked all 246 remaining Accounts. The three ownership
repairs are confirmed: versions are 7, 2 and 4 respectively, all assigned to
brokerage/branch/writer 2, with one matching repair audit each.

Zero findings for missing or inconsistent ownership, inactive owners, nonpositive
Account/Member versions, blank Account names, malformed codes/types/contact
containers, duplicate active Member links, ambiguous primary groups, orphan
links, transaction/term/identity Account conflicts, incorrect current-term
ownership chains, or reversed term/transaction dates. Member address arrays
contain no non-object entries. These are scoped checks, not a financial or full
schema certification.

Remaining findings:

- **325 Policy terms across 218 Accounts** still have nonpositive versions.
  This is the known legacy edit/delete blocker, not an Account ownership defect.
- **72 name and 24 address projection candidates**, compared against the current
  Member-projection selection/ordering rules. Counts may overlap. SQL name
  trimming and address comparisons are screening approximations, not a repair
  manifest: address comparisons normalize empty strings to NULL and choose the
  first primary address (otherwise the first address). Many name differences are
  legacy `Last, First` versus `First Last` formatting. Do not blanket-update
  addresses or assume a textual name difference means the wrong person.
- **One Account without an active Member link**: 129852, Patricia Chislett,
  still has two terms and one Policy identity. Its insured link to Member 15
  ended 2026-08-05; that Member is actively linked to Account 803213, which has
  three terms. This may be an intentional historical split or a consolidation
  candidate. Neither deletion nor relinking is authorized by this finding.

No production writes were performed. Earlier population/findings below are
historical and superseded by these fresh results where applicable.

## Latest DR-14 verification

Subsequent migration-catalog review (approximately 12:57 local time): all 26
DR-14 constraints are now installed and validated on their expected public
tables. Their catalog definitions match the local migration's predicates.
Member `_version` is present and no `marketing%` public tables remain. The local
Alembic head is `dr14_domain_constraints_001`, but `testuser` lacks SELECT on
`public.alembic_version`, so the recorded remote revision is not yet verified.
These observations supersede the earlier constraint-absence finding below.
No migration or database mutation was performed by this assistant.

After the DBA granted version-table SELECT, a fresh read-only query confirmed
exactly one recorded remote revision: `dr14_domain_constraints_001`, matching
the local head. Together with the installed/validated constraint inspection,
this verifies the recorded migration head and checked DR-14 schema surfaces;
it is not a full remote ORM/schema-drift comparison or financial clearance.

Following the user's contact cleanup and Policy deletion/recreation, all 26 exact
DR-14 migration preflight predicates were rerun together in one read-only
statement on `Remote_dev_18` / `insurance_db` as `testuser` on 2026-11-03
(approximately 12:39 local time). **All 26 passed, with zero violating rows.**
The previously failing contact-container and chronology checks are resolved.
The initial findings below are retained as historical assessment evidence.
No migration was applied by this verification. This certifies the current
DR-14 data predicates only, not the full migration chain, installed constraints,
schema parity, financial reconciliation, or overall release readiness.

## Scope and decision

Authorized read-only assessment of the production database identified by the
user as the `Remote_dev_18` profile, database `insurance_db`, role `testuser`.
No production writes, migrations, repairs, recalculations, or deployment were
performed. The initial data blocked DR-14; the latest verification above
supersedes that initial preflight result.

Access verification initially found SELECT on the 30 explicitly granted tables, no
superuser/role-management privileges, and no effective public-table
INSERT/UPDATE/DELETE/TRUNCATE/TRIGGER or schema CREATE privileges. The query tool
reported `transaction_read_only = on`. Its session reported default read-only
off, statement timeout around nine minutes, and lock timeout zero, not the
requested role defaults. Do not assume those defaults constrain tool sessions.
The DBA subsequently granted ledger SELECT; a new connection confirmed read-only
execution and no ledger write privileges before the follow-up queries.
Queries used aggregate counts and bounded technical-ID samples; no customer
names, Account codes, addresses, contact values, or credentials are recorded.

These are separate live SELECT statements, not one repeatable-read snapshot.
Counts may change with normal application activity. Identity of the production
target relies on the user's confirmation, not the profile's development name.

## Population

| Table | Rows |
|---|---:|
| Account | 255 |
| Member | 299 |
| Account-member link | 314 |
| Policy identity | 398 |
| Policy term | 667 |
| Policy transaction | 901 |
| Commission allocation | 2,655 |
| Legacy commission calculation | 850 |
| Statement item | 0 |
| Home change log | 0 |
| Billing ledger | 262 |

Empty statement-item and Home-change tables mean their integrity checks provide
no evidence about behavior with populated production history.

## DR-14 migration preflight

Executed the exact `WHERE NOT (expression)` predicates from
[the migration](../migrations/versions/dr14_domain_constraints_001.py).
This preserves PostgreSQL's NULL/check-constraint semantics.

All **26 predicates were assessed: 22 passed and four failed**. The ledger
statement-month predicate passed after the additional SELECT grant.

| Failed constraint | Violating rows | Classification |
|---|---:|---|
| `ck_account_phones_array` | 3 | Stored JSON `null`, not SQL NULL or an array |
| `ck_account_emails_array` | 3 | Stored JSON `null`, not SQL NULL or an array |
| `ck_policy_term_expiry_after_start` | 1 | Expiry precedes start; term ID 729 |
| `ck_policy_transactions_expiry_after_start` | 1 | Expiry precedes start; transaction ID 974 |

The contact violations affect three distinct Accounts, not six. The invalid
transaction belongs to the invalid term. Neither date violation is equal-date.
Do not swap dates or invent replacements without checking source evidence.

Later targeted recheck: transaction 974 now expires `2027-01-06` and passes
chronology; term 729 still expires `2026-01-06` and fails chronology against its
`2026-07-06` start. The counts above describe the initial assessment, not a
fresh full preflight. No correction was performed by this assistant.

Latest recheck after the user's next correction: neither original term 729 nor
transaction 974 exists in the queried tables. Both full chronology preflight
predicates now return zero violations. This verifies removal of the date
blockers, not corrected dates on those original records or downstream deletion
integrity; no replacement record was identified. Contact and other preflight
predicates were not rerun in this targeted check.

The other assessed predicates passed: Member/insurer contact containers, term
commission rate, commission structure percentages/dates, company agreement
rate/dates, branch and user agreement types/percentages/dates, and transaction
types/statuses/rates/statement months plus insurer statement months.

The deployed catalog contains none of the 26 DR-14 constraint names. Its only
`ck_`-prefixed public constraint is `ck_commission_structure_total_100`.
This is constraint-presence evidence, not proof of the complete Alembic revision.

Array-entry checks found no non-object entries, invalid required phone/email
string shapes or lengths, invalid type string shapes/lengths, or non-boolean
explicit primary flags. Member addresses had no unsupported address types,
invalid field shapes/lengths, or multiple explicit contact primaries.
Full Marshmallow email syntax, unknown-key validation, coercion behavior, and
Google fallback contacts were not exhaustively assessed.

## Ownership and identity integrity

| Check | Findings |
|---|---:|
| Term Account differs from identity Account | 0 |
| Transaction Account missing | 26 |
| Non-null transaction Account differs from term Account | 2 |
| Null current-term pointers | 2 |
| Empty Policy identities | 2 |
| Current pointer selects another chain | 0 |
| Selected-term identity cache mismatch | 0 |
| Chains with multiple `is_active = true` terms | 0 |
| Accounts missing brokerage/branch/writer | 12 |
| Account brokerage differs from assigned branch's brokerage | 0 |
| Ambiguous active primary groups per Account/member type | 1 |
| Duplicate active links per Account/Member | 0 |
| Policy insured without any active or ended owning-Account link | 0 |

All 12 incomplete Account assignments are missing all three assignment fields.
Do not infer a writer from the operator. Null pointers and empty identities have
the same count, but these counts alone do not prove they are the same identities.
The active-term query uses the stored flag, not date-effective coverage.
Ended insured links remain valid historical evidence.

## Account projections

Compared stored fields with the selection/order in
[Member projection service](../app/services/member_service.py): active defining
links, primary then ID ordering, first Commercial entity, ordered personal
insured names, and first primary Member address with first-address fallback.

| Check | Findings |
|---|---:|
| Accounts with defining links | 254 |
| Defining links without a usable projected name | 0 |
| Stored name differs from derived name | 77 |
| Derived names longer than 128 characters | 0 |
| Accounts with a selected address-source link | 249 |
| Stored address differs from selected Member address | 34 |

These are candidates for an approved projection repair, not automatic changes.
The SQL uses space trimming rather than Python's broader whitespace stripping.
Resolve the ambiguous primary group before adopting its derived address.
Account phone/email independence is not treated as a projection defect.

## Financial/history checks

All 901 transactions currently have status `confirmed`. The 16 NRW/LAP rows
correctly have no allocations and may have null financial inputs; they are
nonfinancial and were excluded from financial-readiness anomalies.

Of 885 financial transactions:

- All have three allocation rows; no duplicate recipient groups were found.
- Three REI transactions have unknown premium; two also have unknown gross
  commission. Confirm their intended financial state using source evidence.
- Statement month is missing on one NBS, one REI, and one RWL.
- Five distinct financial transactions lack premium and/or statement month.
- None of these financial transactions belongs to a term lacking `issued_at`.

No orphan allocations, orphan linked legacy calculations, legacy calculation
term mismatches, user allocations differing from the transaction writer, or
allocation-sum/gross differences greater than two cents were found.
The gross comparison excludes unknown gross commission and is not full ledger
or cash reconciliation. It does not certify agreement validity or historical
writer transfers.

### Billing-ledger follow-up

The 262 ledger rows are all `COMMISSION_EARNED`; none is reconciled. There are
no recorded cash-entry types and no reconciled transactions. Statement items are
also empty, so this database cannot demonstrate cash/statement reconciliation.

Using the readiness and amount rules in
[the ledger service](../app/services/policy/ledger_service.py):

| Check | Findings |
|---|---:|
| Issued, nondeleted financial transactions with premium and valid statement month | 880 |
| Ready agency-bill transactions | 0 |
| Expected transaction-linked commission accruals | 880 |
| Ready transactions missing their linked accrual | 637 |
| Recorded ready accrual amounts differing by more than two cents | 9 |
| Duplicate linked transaction/entry-type groups | 0 |
| Eventless commission accruals | 18 |
| Terms containing eventless commission accruals | 6 |
| Linked ledger entries outside current financial readiness | 1 |
| Ledger/transaction statement-month mismatches | 0 |
| Ledger/transaction date mismatches | 0 |
| Ledger insurer differs from transaction/term fallback insurer | 0 |
| Missing term/transaction references or transaction-term mismatch | 0 |
| Ledger entries attached to soft-deleted transactions | 0 |

Expected commission uses known `gross_commission`, otherwise premium times the
commission rate rounded to cents, matching the current service. The nine amount
differences exclude missing entries and use a two-cent review tolerance, not an
approved accounting tolerance. The 18 eventless rows are accruals, not cash.
They may be historical imports or detached postings; provenance must be reviewed.
They are not automatically credited against missing transaction-linked accruals.
No inference about missing cash receipts can be made from empty cash tables/types.

Historical imports and earlier posting rules may explain some missing entries;
these counts do not authorize creating 637 postings, changing nine amounts, or
attaching 18 rows by guesswork. Source statements, period boundaries, opening
balances and audit provenance must establish the correct accounting treatment.

## Renewal and coverage candidates

Business clarification after assessment: the user confirmed that most policies
intentionally have no recorded vehicles/drivers. Edit Assets populates coverage
and assets progressively when needed. Empty asset lists are expected, not
integrity defects or release blockers. The shell comparisons below are triage
candidates for possible loss/broken relationships, not mandatory backfill counts.

Of 547 renewal-flagged terms, 271 have an adjacent sequence predecessor available
for comparison. The other 276 have no such predecessor; historical imports may
explain this and coverage retention cannot be certified for them. No renewal
sequence is null and no duplicate chain/sequence group was found.

Among the 271 comparable renewals:

- 33 have no Auto shell although their predecessor has one; 32 are selected
  current terms.
- One has no Home shell although its predecessor has one; it is selected current.
- None lacks commercial coverage when its predecessor has commercial coverage.

These are retention candidates, not proof that missing historical fields can be
reconstructed. Compare source policy evidence and the approved per-LOB renewal
matrix before repair. Presence checks do not certify every coverage field,
vehicle, driver, location, or coverage snapshot.

No blank explicitly independent mailing/risk address lines were found on
renewal terms. No nonreciprocal term/Auto or term/Home shell links were found.
Home change-link checks returned zero on an empty change-log table.

## Remaining work and safe sequence

1. Ledger access and the 26th preflight predicate are now verified. All 26
   predicates were assessed, with the original four failures still unresolved.
2. Obtain source evidence for missing/different/eventless accruals and establish
   an approved historical reconciliation scope before any financial repair.
3. Review source evidence and approve a separate repair plan for the known
   migration blockers, conflicting ownership, ambiguous primaries, incomplete
   financial confirmations, assignments, projection drift, and renewal gaps.
   Preview repairs with aggregate versions and preserve accounting/audit history.
4. Validate any approved repair on a suitable disposable copy first, then rerun
   all preflight predicates on production immediately before migration.
5. Perform DR-15 query-plan and p50/p95 endpoint benchmarking separately.
   This assessment ran no EXPLAIN ANALYZE, repeated load tests, or endpoint
   benchmarks and establishes no production latency target.

This report is an initial production assessment with explicit access and scope
limitations, not a clean bill of health or authorization to mutate production.

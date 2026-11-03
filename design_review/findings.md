# Findings

See [review scope and limitations](./README.md) before interpreting reproductions.

**High:** potential financial misstatement, ownership/history corruption, loss of
business data, or failure of a core workflow. **Medium:** material inconsistency,
input/contract weakness, or scalability issue with a narrower immediate impact.

`R` means reproduced against current Python/ORM behavior in the isolated review
suite. `S` means a concrete static request-path trace. Confidence is confidence in
the described code behavior, not an estimate of production frequency.

## Implementation status (2026-11-02)

The descriptions below retain the original review evidence. The first safety
batch implements **DR-12, DR-16, DR-17, and DR-21**; their strict expected-failure
markers have been removed. HTTP regressions are in
[test_domain_safety.py](../tests/test_domain_safety.py). The next batch implements
**DR-01's Account merge path and DR-20** with approved preservation/collision
rules and [PostgreSQL merge regressions](../tests/test_merge_safety.py).
Their strict expected-failure markers are also removed. The financial/history
batch implements the approved guardrails for **DR-04, DR-06, DR-08, DR-18, and
DR-22**, with [PostgreSQL regressions](../tests/test_financial_history.py).
The deterministic projection/edit-boundary batch implements **DR-05 and DR-10**
with [PostgreSQL command regressions](../tests/test_policy_projection.py).
The confirmation batch implements **DR-11 and DR-13** with
[PostgreSQL regressions](../tests/test_transaction_confirmation.py).
The renewal batch implements **DR-07** with
[PostgreSQL snapshot regressions](../tests/test_renewal_snapshots.py).
The Member integrity batch implements **DR-02 and DR-03** with
[PostgreSQL regressions](../tests/test_member_integrity.py); all three related
probes are now normal tests. DR-09's API and frontend rollout is implemented
locally. DR-14, DR-15, and the four scoped DR-19 command workflows are now
implemented locally. DR-14's database migration is guarded by a preflight that
blocks on invalid existing rows. The initial
[production assessment](./production_data_assessment_2026-11-03.md) found
migration blockers and legacy repair candidates, including missing/different
ledger accruals. Approved reconciliation remains required before deployment.
An explicit paid-history reversal/correction command and DR-01's older change-code
path remain follow-ups; these changes do not repair existing data.

- **DR-04:** unreconciled posted transactions remain editable/deletable by explicit
  user choice. Transaction reconciliation/paid status, statement links, reconciled
  ledger entries, and cash movements block destructive edits, deletion, and
  recalculation before mutation. Eventless cash protects its entire term. Eligible
  edits/recalculations refresh accruals; deletion removes accruals and allocations
  atomically instead of leaving detached money. Reversion and ordinary/admin term
  deletion share protection. Request-audit commits cannot salvage failed work:
  callers roll back, and provenance audit is part of the mutation transaction.
- **DR-06 / DR-22:** superseded terms reject lifecycle, transaction, metadata,
  insured, and bound Auto/Home mutations. Historical rebuild never changes the
  selected current term or its display cache. Current-term deletion clears mutual
  FKs before deleting an empty identity or restoring the immediate predecessor
  after flushing the old active row. Documents, activities, and standalone coverage
  survive with explicitly detached links; coverage shells return to quote status.
  Future-effective semantics follow the approved DR-05 rule below.
- **DR-08:** issue, direct events, actions, and renewal retain the existing writer
  and branch. No missing-writer fallback to the operator/servicer is permitted.
  The operator is recorded independently on transactions, allocations, and ledger
  entries. Calculation cannot override an established beneficiary through `user_id`.
- **DR-18:** eligible event deletion undoes only the latest linked Auto/Home
  coverage change. Home financial-only logs do not delete coverage detail.
  Nonlatest changes and unsupported linked Commercial corrections return business
  errors without financial mutation. Whole-term cleanup retains coverage history
  and audits detached transaction provenance rather than replaying older snapshots.
- **DR-05:** all recorded transactions apply immediately, including future-dated
  records. One reducer orders nondeleted transactions by effective `start_date`
  (legacy nulls first), then ID for same-day ties. Inception/renewal/restatement/
  rewrite replace premium; endorsements add deltas. Cancellation return premiums
  affect finances, not displayed policy premium. Reinstatement clears cancellation
  date. Creation, eligible edit/delete, issue/reversion, renewal, and standalone
  recalculation refresh the same state/cache. Renewal projects the superseded term
  too; replay never selects a different current term. NBS/RWL term origin is
  preserved. This is an administrative latest-recorded view, not an as-of scheduler.
- **DR-10:** generic updates deserialize into an explicit input dictionary before
  assigning fields. Derived lifecycle/commission fields and Account/identity
  transfers are rejected, with rollback on validation/business/version failures.
  Quotes may edit validated owner/quote inputs and synchronize an existing NBS.
  Issued terms allow policy number, addresses, servicing agent, and renewal tracking,
  even with reconciled history, without rewriting transaction snapshots. Writer/
  branch, billing, dates, insurer/LOB, and financial inputs require explicit commands.
  Event edits reject derived commission and context overrides; cancellation sign,
  date order, statement month, and selected agreements are validated. Generic
  transfer is forbidden; a new transfer command is not introduced.
- **DR-11 / DR-13:** issued + known premium (including zero) + valid statement month
  confirms a financial transaction. Otherwise it remains pending without money
  rows; quotes never allocate. NRW/LAP confirm as nonfinancial. Issue and renewal
  require known premium, while issue without a month remains financially pending.
  Later completion calculates atomically, and retries replace allocations/accruals.
  Clearing confirmed inputs is rejected. Null, zero, positive, and negative amounts
  remain distinct in DTOs; active-book/renewal/Home projections preserve zero, and
  Account financial history no longer replaces zero agent commission with gross.
  Invalid monetary/month inputs reject instead of becoming unknown. No historical
  statuses or balances are backfilled.
- **DR-07:** renewal carries custom addresses, insured roles and independent
  Commercial/Auto/Home coverage snapshots using the approved matrix. Auto copies
  current assets/coverage, maps principal-vehicle IDs, preserves Member/vehicle
  identity and prior rating/quoted-premium references, and resets term-local
  provenance. Home details/endorsements and Commercial JSON/locations are deep
  copied; Commercial confirmation status is retained. Historical finances/logs/
  documents stay on the prior term. Explicit insured selections are validated,
  including intentional clearing. Coverage writes cooperate with renewal locks;
  Commercial historical mutation paths are guarded too. Calculation/audit failure
  rolls back the complete graph. Existing incomplete renewals are not repaired.

Financial producers use compatible chain/term/transaction locks: manual payments,
statement matching/reconciliation, and the reconciliation checkmark cooperate with
destructive commands. Closed discrepancy statements cannot be received twice.
These command locks do not replace the broader optimistic-locking and multi-request
workflow work in DR-09/19, or make legacy bulk migration tools a supported
historical correction workflow.

- **DR-01:** Account merging transfers every declared FK and known denormalized
  Account reference in one locked transaction with deletion/audit. Source Member
  overlaps become ended history; target primary selections win per member type.
  Duplicate Google junction metadata and source fields remain in the audit.
  The preview covers all reference categories and has a stale-data fingerprint.
  Policy assignments and physical document paths stay unchanged. Tests cover
  complete graph transfers, ordinary-agent scope, audit/deletion/commit rollback,
  competing merges, and real PostgreSQL lock waits. The related older
  **change-code command remains a follow-up**; no old partial merges are repaired.
- **DR-20:** Member contact arrays use a survivor-first, exact-deduplicated union.
  Competing primary entries require a preview-bound explicit selection; both
  values remain. Scalar overrides are schema-validated. Account/Member locks,
  role/Google/driver reassignment, Account projection sync, deletion, and full
  before/after provenance audit share a transaction. Bound driver snapshots are
  not rewritten. Existing policy-role collision choices remain visible in preview.
- **DR-12:** a required list of unique positive integer IDs is validated and all
  members resolved before deletion. Missing IDs, booleans, strings, duplicates,
  null, and mixed valid/unknown IDs fail without replacing existing rows.
  `[]` deliberately clears. Successful full replacement assigns `named_insured`;
  failed replacements preserve existing secondary roles. Policy, Auto bind, and
  Home bind use the same replacement service and one transaction, with parent/
  member locks and an audit record. This does not redesign renewal payloads.
- **DR-16:** creation defaults branch/writer from the creator and derives brokerage
  from the branch. Explicit branches must be active and within Account scope;
  brokerage must match. Explicit other writers must be active and in that branch.
  A creator without a default branch must select one (422 otherwise); the creation
  dialog now supports this. Duplicate Account creation returns 409 without editing
  the existing row. Existing unowned Accounts are not backfilled.
- **DR-17:** driver roles resolve linked terms or serialize standalone Auto shells,
  with distinct `policy_kind`, nullable term ID, Auto ID, nullable account, removal
  date, and a nonnull role label. Removed drivers are not reported as active.
  The Member page links Auto roles using the Auto ID and does not create null-
  Account links. Insured-role behavior remains compatible.
- **DR-21:** detail explicitly includes all drawer-editable fields without expanding
  the list projection. A real ordinary-agent GET/PUT round-trip preserves notes,
  ownership, follow-up, solicitation preference, estimated premium, and visibility.

## Index

| ID | Severity | Evidence | Finding |
|---|---|---|---|
| [DR-01](#dr-01-account-merge-is-incomplete-and-non-atomic) | High | R | Account merge is incomplete and non-atomic |
| [DR-02](#dr-02-account-projections-drift-after-member-edits) | Medium | R | Shared-member edits and address clears leave stale Account projections |
| [DR-03](#dr-03-re-linking-erases-relationship-history) | Medium | R | Re-linking erases the ended relationship interval |
| [DR-04](#dr-04-transaction-deletion-does-not-remove-its-financial-impact) | High | R | Deleted transactions leave ledger impact; edits lack reconciliation guards |
| [DR-05](#dr-05-creation-and-replay-produce-different-policy-state) | High | R | Append-order updates disagree with effective-date replay |
| [DR-06](#dr-06-historical-events-can-promote-an-old-term) | High | R | Historical events can replace the current-term pointer |
| [DR-07](#dr-07-renewal-does-not-carry-a-complete-term-snapshot) | High | R | Renewal loses addresses and omits Auto/Home context |
| [DR-08](#dr-08-operator-and-writing-agent-are-conflated) | High | R | Operator identity can determine commission recipient |
| [DR-09](#dr-09-optimistic-locking-is-not-atomic) | High | R | Version checks do not prevent concurrent lost updates |
| [DR-10](#dr-10-generic-updates-can-bypass-domain-invariants) | High | R | Derived state and ownership can be changed through generic schemas |
| [DR-11](#dr-11-unknown-premium-is-treated-as-confirmed) | Medium | R | Unknown premium gets confirmed status and enters calculation |
| [DR-12](#dr-12-insured-replacement-commits-a-destructive-partial-result) | High | R | Invalid full replacement deletes existing insureds |
| [DR-13](#dr-13-zero-premium-is-treated-as-missing) | Medium | R | Zero latest premium falls back to original premium |
| [DR-14](#dr-14-input-schemas-do-not-enforce-consumer-contracts) | Medium | R | Contact JSON and several domain inputs are weakly validated |
| [DR-15](#dr-15-serialization-hides-per-row-database-work) | Medium | R | Serializers issue per-term SQL and list payloads are over-broad |
| [DR-16](#dr-16-created-accounts-can-be-outside-the-creators-scope) | High | R | Account creation does not establish ordinary-user ownership |
| [DR-17](#dr-17-member-detail-fails-for-driver-members) | High | R | Driver-role serialization uses the wrong model contract |
| [DR-18](#dr-18-deleting-a-home-transaction-does-not-undo-coverage) | High | R | Home endorsement deletion leaves changed coverage behind |
| [DR-19](#dr-19-single-user-actions-span-multiple-committed-requests) | Medium | S | Frontend commands can partially complete |
| [DR-20](#dr-20-member-merge-discards-contact-data) | High | R | Duplicate-only contact arrays are deleted during merge |
| [DR-21](#dr-21-account-detail-is-not-safe-for-an-edit-round-trip) | High | R | A projected detail DTO is written back as a complete editable record |
| [DR-22](#dr-22-term-deletion-does-not-preserve-chain-invariants) | High | R | Historical deletion restores the wrong term; NBS deletion leaves an empty identity |

## DR-01: Account merge is incomplete and non-atomic

**High; confidence 10/10.**

Sources: [merge implementation](../app/api/account.py#L605),
[change-code implementation](../app/api/account.py#L766),
[Policy ownership](../models.py#L811).

The merge moves PolicyTerm, PolicyTransaction, activities, and selected member
links, then commits. It deletes the source in a second transaction and records
the audit in a third. Stable Policy identities are not moved.

**Observed:** with one source-owned term, merge returns 500 after committing the
term's new owner. Its Policy identity still belongs to the source, which remains
present. Rollback cannot undo the earlier commit.

The ownership graph also includes documents, client documents, Google links,
referrals, and marketing references. Some cascade, some prevent deletion, and
some become null. Merely adding the missing Policy UPDATE is not a complete fix.
Change-code similarly enumerates selected tables rather than the complete graph;
that omission was inspected, not separately executed.

**Recommendation:** one ownership-transfer service, one database transaction,
FK-complete preview, explicit collision rules, and audit in the same commit.
Make document-path work recoverable separately.

**Acceptance:** successful merge preserves all intended children; injected failure
at every stage leaves both accounts and all ownership unchanged; no term/identity
ownership divergence; same-source/target and colliding relationships are explicit.

## DR-02: Account projections drift after Member edits

**Medium; confidence 10/10.**

**Implemented:** one profile/projection service serves global, scoped, Google and
merge entry points under the
[approved contract](../docs/modules/members.md#projection-and-link-interval-contract-dr-0203).
All actively linked Accounts refresh, explicit clears propagate, derived direct
overrides reject, and independent contacts/history/file paths remain unchanged.
Ordered locks and transaction-local audit cover mutation/rollback. No legacy
projections are backfilled.

Sources: [projection helpers](../app/api/account_members.py#L114),
[global update](../app/api/account_members.py#L595),
[account-scoped update](../app/api/account_members.py#L956),
[Google sync entry point](../app/api/google_contacts.py#L976).

Members are global. The global update refreshes linked accounts, but the
account-scoped edit changes the same global profile and refreshes only that
account. Address synchronization skips absent/empty source fields rather than
clearing the corresponding projection.

**Observed:** edit a member linked to two accounts: the first name projection
changes, the second stays old. Clearing the source address preserves the old
Account street/city. Frontend member-first fallbacks can hide this drift.

**Recommendation:** one shared profile-mutation/projection path for all callers.
Define which Account fields are independent versus derived, including what
clearing or removing the selected source means.

**Acceptance:** each entry point gives identical results for every affected
account; individual-field clears, empty arrays, primary-source changes, unlink,
and merge have explicit regression tests.

## DR-03: Re-linking erases relationship history

**Medium; confidence 10/10.**

**Implemented:** unlink ends the current interval; relink creates a fresh row.
Primary is optional per Account/member type, a new primary demotes its peers,
and removal does not auto-promote. PostgreSQL tests cover retained dates/IDs,
role edits/audit rollback, simultaneous relinks and actual row-lock waits.
The active-pair database index remains authoritative; broader durable primary
constraints and command versions remain DR-14/09 work.

Source: [account link creation](../app/api/account_members.py#L879).

Re-linking an ended Member/Account association reuses an old row and sets
`end_date=None`. The original `created_at` remains, making the relationship appear
continuous.

**Observed:** after unlink and re-link, the original ended row is no longer ended.

**Recommendation:** preserve the ended interval and create a new link interval.
Do not treat rejoining as correction of an erroneous unlink unless explicitly
requested. Define primary-link cardinality separately.

**Acceptance:** link, end, and re-link retain both intervals; concurrent re-links
still satisfy the active-pair unique constraint.

## DR-04: Transaction deletion does not remove its financial impact

**High; confidence 10/10.**

Sources: [event deletion](../app/services/policy/policy_event_handler.py#L477),
[FK nullification](../app/services/policy/policy_event_handler.py#L620),
[event update](../app/api/policy_event.py#L151).

Ordinary transaction deletion clears `BillingLedger.policy_event_id` and
statement references but does not reverse or remove that transaction's amounts.
Updates delete/recreate ledger rows without first rejecting reconciled/paid
financial history.

**Observed:** deleting a PCH transaction with a $10 earned entry leaves $10 in the
ledger, now detached from its transaction.

**Recommendation:** agree a financial correction policy. Unposted draft cleanup
may delete rows atomically; posted/reconciled history should normally use linked
reversals/corrections. Reject unsupported edits before touching allocations,
statement matches, or ledger rows.

**Acceptance:** totals and provenance reconcile after create/edit/delete/reversal;
reconciled and paid cases are protected; failure leaves the entire original
financial state intact.

## DR-05: Creation and replay produce different Policy state

**High; confidence 10/10.**

Sources: [creation handler](../app/services/policy/policy_event_handler.py#L111),
[state rebuild](../app/services/policy/policy_event_handler.py#L375).

Creation incrementally changes the current premium/status from the newly inserted
transaction. Rebuild sorts by effective date and ID. Those are different
algorithms for the same source history.

**Observed:** existing March RII at $2,000, followed by insertion of February RII
at $1,500: immediately after create the premium is $1,500; replay gives $2,000.

**Recommendation:** one deterministic reducer or shared ordering-aware update
algorithm for create, edit, delete, import, and rebuild. Decide future-effective
versus current-in-force semantics rather than accidentally using insertion order.

**Acceptance:** identical history produces identical premium, status, cancellation
date, flags, and caches regardless of insertion sequence or subsequent replay.

## DR-06: Historical events can promote an old term

**High; confidence 10/10.**

Sources: [current-term synchronization](../app/services/policy/policy_event_handler.py#L579),
[generic event creation](../app/api/policy_event.py#L63).

The synchronization helper unconditionally assigns the term being processed as
the identity's current term. Generic event paths do not apply the lifecycle
action's superseded-term guard.

**Observed:** create a cancellation on an old renewed term, then rebuild it:
the identity points to that old term rather than the newer current term.

**Recommendation:** distinguish updating a term's projections from promoting a
term. Only an explicit chain transition may promote. Historical corrections must
not change the chain pointer.

**Acceptance:** old-term event creation/edit/delete either rejects the operation
with a business reason or updates only that history; the current pointer and its
cache remain consistent.

## DR-07: Renewal does not carry a complete term snapshot

**High; confidence 10/10 for address loss; 9/10 for coverage-path omission.**

**Implemented (2026-11-03):** approved
[carry/reset matrix](../docs/modules/policies.md#renewal-snapshot-contract-dr-07-2026-11-03),
independent per-term snapshots, validated selection, provenance audit and
concurrent-write protection. The original evidence below is retained as history.
The address probe is now a normal regression; 54 PostgreSQL renewal cases cover
all three coverage families, isolation, repeated renewals, legacy links, rollback
and actual lock waits.

Source: [renewal construction and copying](../app/services/policy/policy_lifecycle_service.py#L466).

The renewal whitelist carries core financial/context fields, commercial coverage
and locations, and insureds. It omits mailing/risk overrides and the Auto/Home
associations and coverage/assets. The generic renewal path contains no equivalent
Auto/Home clone operation.

**Observed:** custom mailing and risk addresses become default flags and null
values on the new term. Auto/Home omission is statically traced; a full renewal
asset integration test was not run.

**Recommendation:** an explicit per-LOB renewal-copy contract: carry, reset, or
require review for each field. Clone versioned coverage into the new term; do not
silently point both terms at the same mutable coverage.

**Acceptance:** Commercial, Auto, and Home renewals preserve the agreed initial
snapshot; editing the new term cannot change the prior one; address, insured,
writer, billing, and coverage policies are tested.

## DR-08: Operator and writing agent are conflated

**High; confidence 10/10 for passed identity; allocation impact statically traced.**

Sources: [issue actor selection](../app/services/policy/policy_lifecycle_service.py#L136),
[renewal writer selection](../app/services/policy/policy_lifecycle_service.py#L482),
[commission calculation](../app/services/commissions/commission_calculator.py#L85).

Issuing selects the logged-in user ahead of the term's writing user. Event
creation also gives a supplied actor precedence, and renewal can replace the
writer with the operator. The calculator uses its explicit user to select
agreements and allocation recipients, not just for audit.

**Observed:** writer 11, issuing operator 22: calculator receives user 22.

**Recommendation:** separate `writing_user_id`/beneficiary from
`processed_by_user_id`/actor. Writer transfer must be an explicit, audited command.

**Acceptance:** assistants/admins can act for a writer without changing recipients,
agreement selection, branch assignment, or renewal writer; audit still records
the actual operator.

## DR-09: Optimistic locking is not atomic

**High; confidence 10/10.**

**Implemented locally:** the shared mapper predicates ORM updates/deletes on
loaded versions and automatically advances changed rows. `member_version_001`
adds the Member counter. APIs require positive versions on Account, Member and
Policy mutations; missing/invalid tokens return 422 and stale tokens return
409. Account fields/links use the Account version, Member profile changes use
the Member version (both tokens for a combined scoped edit), merges check both
records, and Policy fields/events/insureds/lifecycle commands use the term
version. Aggregate-touch and guarded bulk paths are included.

PrimeVue callers pass the server-returned token. A conflict keeps unsaved form
input, requires explicit reload/review, and is never retried automatically.
Prospect conversion returns its updated Account version so a subsequent drawer
update does not reuse the stale pre-conversion token.
Mapper counters are opaque and may advance more than once during a multi-flush
command; clients must use the returned version, not compute `old + 1`.

Sources: [VersionedMixin](../models.py#L12),
[locking helpers](../app/utils/core/optimistic_locking.py),
[account update](../app/api/account.py#L432).

The original review reproduced the lost update before mapper-level versioning
and mandatory command tokens were implemented.

**Observed:** two independent sessions load version 1, both pass the check, and
both commit version 2. The second overwrites the first.

**Recommendation:** database-enforced version predicates or mapper versioning;
require command versions at the relevant aggregate boundary. Use row locks where
necessary for chain transitions and uniqueness races.

**Validation:** the focused PostgreSQL concurrency module passes 41 tests,
including simultaneous writers, stale updates/deletes, the prospect-conversion
version contract, and injected HTTP conflicts. Domain HTTP tests now use a
signed established-session test token with a historical `iat`; this isolates
domain regressions from host-clock skew while dedicated authentication tests
continue to cover production token generation and validation. The complete
backend suite passes **648 tests**. The frontend suite passes 48 tests;
type-check and production build pass. Migration reconciliation reaches
`dr14_domain_constraints_001` with zero ORM/schema drift. No production
assessment, migration, or deployment was performed.
PrimeVue type-check, build and all 44 frontend tests pass. No production
migration or deployment was performed.

## DR-10: Generic updates can bypass domain invariants

**High; confidence 10/10 for schema loading; related route effects statically traced.**

Sources: [PolicySchema](../app/api/schemas.py#L184),
[issued update restrictions](../app/api/policy.py#L532),
[transaction schema](../app/api/schemas.py#L307),
[transaction update](../app/api/policy_event.py#L151).

The generic schema accepts derived status, active flags, latest premium, actual
commission, and ownership fields. Issued-field restrictions cover only a subset.
This permits changes outside lifecycle/financial commands. Billing changes are
not necessarily accompanied by a ledger rebuild.

**Observed:** loading an issued term update directly changes latest premium from
$1,000 to $1 and marks it cancelled/inactive without any transaction.

The transaction update schema also permits moving `policy_id`; the route records
the old ID but rebuilds only the new parent's state.

**Recommendation:** separate create, metadata-edit, lifecycle, transfer, and
financial-correction schemas. Derived fields are output-only. Transfers must
validate and update both sides atomically, not be ordinary PUT fields.

**Acceptance:** forbidden fields are rejected, not silently ignored; all supported
changes preserve identity, transaction context, financial projections, and caches.

## DR-11: Unknown premium is treated as confirmed

**Medium; confidence 10/10.**

Sources: [transaction status contract](../models.py#L3182),
[creation handler](../app/services/policy/policy_event_handler.py#L111),
[calculator](../app/services/commissions/commission_calculator.py#L85).

The documented transaction lifecycle says unknown premium is pending. Creation
instead chooses status largely from whether the policy is issued, and invokes
calculation for an issued PCH with null premium. The calculator treats null
premium as zero.

**Observed:** null-premium PCH on an issued policy is confirmed and the calculator
is called. The ledger gate correctly skips null-premium entries; preserve that.

**Recommendation:** define confirmation inputs explicitly and use one status
transition path. Unknown, confirmed zero, and non-financial events are distinct.
Also reconcile issue-time behavior with the same contract instead of relying on
the calculator to determine lifecycle state incidentally.

**Acceptance:** unknown premium remains pending without allocations; explicit
zero follows the agreed confirmation rule; later premium confirmation calculates
and writes financial entries exactly once.

## DR-12: Insured replacement commits a destructive partial result

**High; confidence 10/10.**

Source: [full-replace insured endpoint](../app/api/policy.py#L799).

The endpoint deletes existing insureds before validating every replacement.
Invalid/missing members are skipped and a successful partial result is committed.
A missing `member_ids` key means empty replacement. Roles are recreated as named
insured rather than preserved.

**Observed:** replacing a valid insured list with `[999999]` leaves no insureds.

**Recommendation:** validate the complete list, resolve every member, handle
duplicates/roles, then replace atomically. Missing input must not mean deliberate
clear. Have the Auto/Home bind surfaces use the same validated operation.

**Acceptance:** invalid input changes nothing and returns 422; explicit clearing
is distinguishable; duplicate IDs and secondary roles have defined behavior;
frontend handles failure rather than assuming success from HTTP 200.

## DR-13: Zero premium is treated as missing

**Medium; confidence 10/10.**

Source: [Account premium calculation](../app/api/schemas.py#L151).

`latest_premium or premium or 0` treats a valid zero as absent.

**Observed:** original $1,000 and latest $0 produces an Account total of $1,000.

**Recommendation:** explicit `None` checks. Apply the same rule to transaction
response construction, which also converts zero values to null in some paths.
Keep active-book premium separate from transaction-period totals.

**Acceptance:** zero, null, negative adjustments, and positive amounts serialize
and aggregate distinctly.

## DR-14: Input schemas do not enforce consumer contracts

**Medium; confidence 10/10 for contact shape; 9/10 for static validation gaps.**

Sources: [Member schema](../app/api/schemas.py#L20),
[Account schema](../app/api/schemas.py#L93),
[event normalization](../app/services/policy/policy_event_handler.py#L145).

Phones/emails/addresses are raw JSON, although consumers assume arrays of objects.
Account name validation permits 200 characters while the column is 128.
Transaction codes, semantic month validity, chronology, and rate constraints
are not uniformly validated at the boundary. Invalid premiums can be converted
to null rather than rejected.

**Observed:** `phones: "not-an-array"` passes Member schema validation.

**Recommendation:** nested schemas for contact structures, aligned length
limits, supported enums, finite Decimal/rate validation, and cross-field date
rules. Add database checks for durable invariants after validating existing data.

**Acceptance:** malformed structures and semantically invalid values return clear
422 errors before mutation; the UI and backend accept the same valid domain.

**Implementation status:** implemented locally with nested contact schemas,
aligned field limits, policy-event and commission input validation, and durable
PostgreSQL check constraints. Member merges also validate stored contact entries
with the same nested schemas before mutation, and the account-creation form
filters blank optional rows to avoid rejecting otherwise valid submissions.
Regression coverage includes malformed contacts, domain boundaries, and
migration/schema parity. The migration intentionally fails with a
table/constraint/count diagnostic if stored rows violate a new constraint;
assess and reconcile production data separately before deployment. The initial
[read-only production assessment](./production_data_assessment_2026-11-03.md)
found three Accounts with JSON-null contacts and one reversed-date term with
one reversed-date transaction. All 26 preflight predicates were assessed:
22 passed and four failed, including the subsequently assessed ledger predicate
which passed. Ledger reconciliation candidates are documented separately in the
report. No production data was changed. Validation on the isolated
disposable PostgreSQL database: 645 backend tests passed and 1 expected failure;
the migration checker upgraded to head with zero ORM comparison operations.
The PrimeVue frontend type-check, all 53 tests, and production build also pass.

## DR-15: Serialization hides per-row database work

**Medium; confidence 10/10 for measured query count.**

Sources: [Policy serializer](../app/api/schemas.py#L184),
[query optimizer](../app/utils/core/query_optimization.py),
[Policy list](../app/api/policy.py#L399),
[Member audit](../app/api/account_members.py#L382).

`has_commercial_coverage` performs an existence query on each serialized term.
The default schema also accesses events/client/insureds despite optional include
flags; eager loading covers only part of that graph. Policy pagination is opt-in.
Member audit materializes its candidate pool for contact checks before paging.

**Measured:** serializing only ID and coverage existence for three loaded terms
issues three SQL statements. This is a lower-bound component measurement, not a
production latency benchmark or a measured count for the complete endpoint.

**Recommendation:** explicit list/detail DTOs, bulk coverage flags, correctly
gated includes, batch relationship loading, and server-side pagination coordinated
with callers. Use SQL-side JSON predicates or normalized searchable contact
projections for audit filters when volume justifies them.

**Acceptance:** assert bounded SQL counts at 1/25/100 rows and bounded response
size; no nested events without include; representative PostgreSQL query plans
and UI paging behavior are verified.

**Implementation status:** policy listing now always returns a bounded page,
with deterministic ID tie-breaking and a batched commercial-coverage existence
query. The list serializer omits events/client data unless requested and the
query optimizer eager-loads the remaining displayed relationships in batches.
The PrimeVue API helper follows pages while retaining its array return contract.
Member-audit JSON contact filters now run in PostgreSQL before count/pagination;
Google fallback checks are included, and page-only relationship summaries use
bounded batch queries. PostgreSQL regressions cover coverage batching for
1/25/100 terms, 100-term list query/payload bounds, optional includes, and audit
filter pagination across phone/email/address data. The measured policy-list
request uses 10 SQL statements for each of 1, 25, and 100 terms (including auth
and settings lookups); this synthetic count is a bounded regression, not a
latency benchmark. Production query plans and latency were not measured.

## DR-16: Created Accounts can be outside the creator's scope

**High; confidence 10/10.**

Sources: [creation](../app/api/account.py#L423),
[Account scope predicate](../app/api/utils.py#L172),
[creation UI](../frontend-primevue/src/components/accounts/ClientFormDialog.vue#L1120).

Ordinary creation persists the submitted Account without resolving branch,
brokerage, or writer context. The creation UI does not assign that context.
Scope checks require an ordinary agent's Account to belong to an allowed branch.

**Observed:** a newly created unassigned Account fails the real scope predicate
for an ordinary branch agent. All-client/admin visibility masks this case.
Subsequent member/detail calls in the creation workflow can therefore fail.

**Recommendation:** resolve a valid owner during creation; reject ambiguous
assignment before saving. Keep visibility and ownership-transfer rules aligned.

**Acceptance:** a standard agent can create, link members, reload, and edit the
Account end-to-end; corporate/admin creation and explicitly shared ownership
have separate tests.

## DR-17: Member detail fails for driver Members

**High; confidence 10/10.**

Sources: [driver role serialization](../app/api/account_members.py#L575),
[AutoDriver relationship](../models.py#L4008),
[AutoPolicy](../models.py#L3897).

For driver roles, `pd_row.policy` is AutoPolicy, not PolicyTerm. Detail
serialization assumes `account_rel`, `line_of_business_rel`, and `is_active`
from PolicyTerm. Those attributes are not on AutoPolicy.

**Observed:** fetching a member with one driver role raises `AttributeError`
for `AutoPolicy.account_rel`.

**Recommendation:** resolve the linked term when present and deliberately
serialize standalone AutoPolicy roles otherwise. Include model kind and the
correct navigation identifier instead of treating both ID namespaces alike.

**Acceptance:** members with insured roles, driver roles, both, standalone auto
quotes, and historical removed drivers render successfully and navigate to the
correct policy surface.

## DR-18: Deleting a Home transaction does not undo coverage

**High; confidence 10/10.**

Sources: [event deletion's Auto-only undo](../app/services/policy/policy_event_handler.py#L520),
[Home delete guidance](../app/api/home_policy/changes.py#L97),
[Home undo implementation](../app/services/home_policy/state_service.py#L169).

A bound Home change log cannot be deleted directly; the API instructs callers to
delete its linked event. Event deletion undoes Auto changes only, not Home.

**Observed:** deleting the PCH that changed dwelling coverage from $500,000 to
$600,000 leaves $600,000 in HomePolicyDetail.

**Recommendation:** symmetrical coverage undo orchestration, latest-change
checks, and one transaction with the financial correction. If posted coverage
must be corrected rather than undone, expose that explicit operation instead.

**Acceptance:** latest Home change deletion restores prior state or is explicitly
blocked; non-latest deletion never clobbers newer coverage; linkage and ledger
remain correct on success and failure.

## DR-19: Single user actions span multiple committed requests

**Medium; confidence 9/10; initially found by static trace, now covered by
PostgreSQL command and rollback regressions.**

Sources:
[Account creation](../frontend-primevue/src/components/accounts/ClientFormDialog.vue#L1120),
[Policy creation](../frontend-primevue/src/components/policies/NewPolicyDialog.vue#L453),
[event editing](../frontend-primevue/src/components/policies/EditEventDialog.vue#L283),
[Home bind workflow](../frontend-primevue/src/modules/home-policy/pages/HomePolicyChangePage.vue#L862).

Examples:

- Account commit precedes member creation/linking.
- Policy creation precedes insured replacement.
- Event edits precede a separate insured update.
- Home coverage/log save, main-policy action, and change-log linkage are separate.

Failure of a later request cannot roll back earlier successful requests. Retry
can create collisions or duplicate business effects, while the UI presents the
action as failed.

**Implementation:** `POST /accounts` accepts initial `members`;
`POST /policies` accepts initial `named_insured_ids`;
`PUT /policy-events/<id>` accepts `member_ids` with the event edit; and
`POST /home-policy/<id>/changes/bind` combines the coverage change, Policy
action, and log linkage. The core writes share one database transaction, and
fault-injection regressions verify rollback for each workflow. Account/policy
key collisions return 409, while event/Home retries with stale aggregate
versions return 409 rather than applying the command twice. Home change-letter
generation remains post-commit and reports a warning without misrepresenting a
successful bind.

**Remaining limitation:** these are conflict-safe commands, not durable
idempotency-key workflows. A replay can receive 409 rather than the original
success response; operation IDs/outbox processing remain future work if clients
need transparent replay or external side effects become transactional
requirements. Other multi-request flows outside these four remain out of scope.

**Acceptance:** satisfied for the four implemented workflows by
`tests/test_dr19_atomic_commands.py`: injected failures leave the core state
unchanged, and duplicate/stale-version retries do not duplicate accounts,
insured changes, events, or bindings.

## DR-20: Member merge discards contact data

**High; confidence 10/10.**

Sources: [merge implementation](../app/api/account_members.py#L713),
[merge UI](../frontend-primevue/src/components/members/MergeMemberDialog.vue).

Merge intentionally retains only the survivor's phones/emails/addresses.
Overrides cover scalar fields, and the duplicate is hard-deleted. The preview's
relationship/Google collision warnings are useful but do not provide equivalent
field selection for these arrays.

**Observed:** a survivor with no phones merged with a duplicate's unique phone
still has no phones afterward; the duplicate holding the number is gone.

**Recommendation:** union/dedupe contact entries with explicit primary selection,
or require an explicit previewed discard decision. Preserve merge provenance.
This is a lossy product policy in current code, not an accidental omitted loop;
change it with an agreed merge contract.

**Acceptance:** duplicate-only contact data survives by default; conflicting
primary values are resolved visibly; an audit record explains retained/discarded
values and identity reassignment.

## DR-21: Account detail is not safe for an edit round-trip

**High; confidence 10/10.**

Sources: [shared projection fields](../app/api/account.py#L27),
[detail serialization](../app/api/account.py#L405),
[drawer initialization](../frontend-primevue/src/components/accounts/ClientEditDrawer.vue#L70),
[drawer save](../frontend-primevue/src/components/accounts/ClientEditDrawer.vue#L155),
[detail caller](../frontend-primevue/src/pages/accounts/AccountDetailPage.vue#L903).

Detail uses the list-oriented field allowlist, omitting notes, ownership fields,
and several editable prospect fields. The drawer interprets omissions as empty/
null/default values and submits them in its update.

**Observed:** load an Account with notes and assigned brokerage/branch/writer,
map the response using the drawer's defaults, then save: the notes and all three
ownership fields are cleared. This was reproduced using the actual backend
read/write functions and equivalent drawer payload mapping, not a browser test.

**Recommendation:** separate Account list and complete edit/detail DTOs; missing
must not mean cleared. Load required edit fields before enabling save and submit
only fields intentionally changed.

**Acceptance:** opening and saving without edits preserves every field,
especially ownership, notes, follow-up, solicitation preference, and estimated
premium; ordinary-user visibility survives the round-trip.

## DR-22: Term deletion does not preserve chain invariants

**High; confidence 10/10 for reproduced application behavior.**

Sources: [ordinary deletion](../app/api/policy.py#L712),
[hard deletion](../app/services/policy/policy_lifecycle_service.py#L620),
[transaction-driven term deletion](../app/services/policy/policy_event_handler.py#L483),
[migration active-term constraint](../migrations/versions/d9e8c7b6a5f4_add_policy_identity_table.py#L171).

Ordinary/hard deletion restores another renewed term without first establishing
that the deleted term is the identity's current term. The candidate query is not
limited to terms before the one being deleted. Transaction-driven NBS deletion
also deletes the last term without deleting the now-empty identity.

**Observed:** in a three-term chain, deleting the middle historical term through
either delete path promotes the original term instead of retaining the actual
current term. Deleting the sole NBS transaction leaves an empty Policy identity.

**PostgreSQL qualification:** the migrated partial unique index rejects
reactivating another term while the actual current term remains active. Thus the
historical-deletion case can be a failed/rolled-back operation rather than an
inconsistent committed state. It is still incorrect deletion logic.

**Schema-reconciliation follow-up:** the same partial indexes are now declared
in ORM metadata and verified against baseline-upgraded PostgreSQL. The historical-
deletion probes now run against the disposable PostgreSQL test service and expect
the uniqueness failure (ordinary deletion: IntegrityError; hard deletion: wrapped
lifecycle error), consistent with the production constraint. DR-22 remains open.

**Recommendation:** one chain-aware deletion/correction service. Reassign
current only when deleting current; choose the valid surviving predecessor using
explicit chronology; clean up empty identities and dependent records safely.
Restrict ordinary deletion of issued financial history per DR-04.

**Acceptance:** delete first/middle/current/only term and NBS/RWL transactions;
current-term membership, active-term cardinality, ownership, caches, dependent
financial references, and empty-identity cleanup hold under migrated PostgreSQL.

## Additional contract and documentation debt

These are not counted as additional reproduced findings:

- [policiesApi.issue](../frontend-primevue/src/services/policiesApi.ts#L52)
  unwraps `data`, but the route returns `policy`.
  [updateEvent](../frontend-primevue/src/services/policiesApi.ts#L147) expects a
  direct event or `data`, but the route returns `{message, event}`. No active
  call site for those two wrappers was found in the reviewed frontend; treat
  these as latent contract defects, not demonstrated user-facing failures.
  The live `action` wrapper does match the route's `created_event` shape.
- Member delete confirmations still describe removing links/roles, while the
  backend now correctly refuses to delete members with any relationship/driver
  history. Align [MembersPage](../frontend-primevue/src/pages/members/MembersPage.vue#L296)
  and [MemberDetailPage](../frontend-primevue/src/pages/members/MemberDetailPage.vue#L496)
  with that restriction.
- Module docs and some model comments still describe obsolete PolicyEvent,
  Client, or standalone coverage behavior. Maintain current source-of-truth
  documentation when fixes land; do not mark historical audit items fixed solely
  because a similarly named test passes.
- The backend test cleanup predicate is database-wide despite its schema-scoped
  comment. See [test safety](./README.md#important-limitations-and-test-safety).

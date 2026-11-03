# Recommended repair plan

This records the repair sequence and current progress. Findings are detailed in
[findings.md](./findings.md); design rationale is in [architecture.md](./architecture.md).

## Completed foundation and first batch (2026-11-02)

- Disposable PostgreSQL, fail-closed fixtures, verified schema-only baseline, and
  zero-drift forward migration checks are implemented. Historical empty replay
  is still blocked by the missing original schema.
- DR-21, DR-16, DR-12, and DR-17 are implemented with normal regression tests.
  Creation ownership and empty-list semantics follow the user's explicit approval.
- DR-01's Account merge and DR-20's Member contact preservation are implemented
  with normal PostgreSQL/HTTP and UI regressions. Approved rules preserve policy
  assignments and file paths, retain source link history, keep survivor primary
  selections per member type, and require explicit Member contact-primary choices.
  Both commands have transaction-local audit, ordered locks, and preview tokens.
- No remote migration, data backfill, or deployment has been run.
- Financial/history guardrails for DR-04/06/08/18/22 are implemented. The user
  approved mutable unreconciled posted transactions, writer/operator separation,
  and protection of superseded history without changing current-term selection.
  PostgreSQL regressions cover financial protection, rollback, coverage undo,
  chronological current-term cleanup, and concurrent financial producers.
- DR-05/10 are implemented using the approved latest-recorded projection and
  quote-versus-issued edit rules. Projection and cache share effective-date/ID
  order; all recorded future transactions apply immediately without changing
  current-term selection. Derived/transfer fields are rejected, quote ownership
  is validated, and issued metadata edits do not rewrite financial history.
- DR-11/13 implement the approved financial-readiness and null/zero rules.
  Pending transactions create no allocations/accruals; explicit zero is valid.
  Issue/renewal require known premium, and confirmed premium/month cannot be cleared.
- DR-07 implements the approved renewal carry/reset matrix: addresses and
  independent Commercial/Auto/Home snapshots, preserved prior rating references,
  validated insured selection, term-local history reset, audit and coverage locks.
- DR-02/03 implement global profile/projection parity, explicit address clears,
  Member-derived Account override guards, optional primary-per-type semantics,
  preserved link intervals, audit rollback and ordered concurrency locks.
- DR-09 cross-command version enforcement is implemented locally. The older
  customer-code rename still needs its separate FK-complete transfer treatment;
  existing partial merges need a separate data assessment.

## Before implementation

1. Establish an isolated, disposable PostgreSQL test database. Remove the
   database-wide session-termination behavior from shared test cleanup.
2. Test against Alembic migrations as well as ORM metadata; the two currently
   differ on important active-term constraints.
3. Convert each applicable strict-xfail review probe into a normal regression
   test as its fix lands. Do not make the review suite green by weakening the
   asserted invariant.
4. Capture current API response contracts and ordinary-agent fixtures, not only
   admin fixtures.
5. For behavioral/schema changes, read the exact current models, schemas, FK
   actions, and migration history before editing.

## Priority 1: Prevent irreversible loss and misleading success

### Ownership and edit safety

- **DR-21:** separate complete Account detail/edit data from list projections;
  no-op save must preserve notes, assignment, and prospect settings.
- **DR-16:** assign/validate Account ownership at creation.
- **DR-01:** replace piecemeal merge with one FK-complete atomic transfer;
  define collisions and include affected records in preview.
- **DR-12:** validate an insured replacement completely before deleting anything.
- **DR-20:** preserve or explicitly resolve duplicate-only contact data in merge.

These fixes can be developed independently where their files/commands do not
overlap. They do not require a new Account key or a redesigned Member model.

### Financial and historical guardrails

- **DR-04:** protection/atomic cleanup implemented, including unreconciled posted
  mutation by explicit approval. The paid-history reversal/correction workflow
  still needs a separately approved command contract.
- **DR-08:** writer/branch retention and independent operator recording implemented
  across issue, actions, renewal, direct events, and recalculation.
- **DR-06 / DR-22:** historical mutation/promotion protection and chain-aware
  deletion implemented. Unsupported historical correction returns a business error.
- **DR-17:** correct the AutoPolicy/PolicyTerm role adapter so driver Members can
  open their profile.

Apply real transactions and concurrency safeguards to these operations now;
DR-09 is not a reason to postpone integrity while other features are repaired.

## Priority 2: Make all policy state follow one rule set

- **DR-05:** approved deterministic latest-recorded projection implemented across
  transaction create/edit/delete, issue/reversion, renewal, recalculation, and
  explicit rebuild. No automatic as-of/current-term scheduler is introduced.
- **DR-10:** generic derived/transfer writes are rejected; validated quote edits
  and issued metadata edits are implemented. Unsupported transfer/correction
  workflows remain explicit follow-ups, not alternate generic field updates.
- **DR-11 / DR-13:** approved readiness and null/zero semantics implemented across
  create/edit/issue/renewal/calculation and related API/UI amount projections.
  No legacy-status backfill or new reconciliation workflow is introduced.
- **DR-07:** approved Commercial/Auto/Home term cloning is implemented, including
  addresses, insured roles, writing/servicing context and all coverage. Prior
  ratings/quoted premiums remain reference data; no historical rows are backfilled.
- **DR-18:** latest-only Auto/Home undo now shares financial protection and rollback;
  financial-only Home logs preserve coverage. Full correction/reversal remains later.
- **DR-22:** NBS/RWL/current/last-term cleanup and historical rejection are covered
  by real PostgreSQL regressions; no historical rows are backfilled.

Dependencies:

- Confirmation and replay behavior depend on agreed financial/temporal rules.
- Renewal follows the approved
  [carry/reset matrix](../docs/modules/policies.md#renewal-snapshot-contract-dr-07-2026-11-03).
- Coverage undo/correction depends on the financial-history policy and latest-
  change guard; do not fix it by blindly restoring an arbitrary older snapshot.

## Priority 3: Shared profile integrity, concurrency, and contracts

- **DR-02 / DR-03:** shared profile/projection commands and preserved link intervals
  are implemented under the approved contract, including Google/merge parity,
  optional primary-per-type, source removal/clear semantics and direct-override
  rejection. Issued snapshots, independent contacts and stored file paths remain
  unchanged; no legacy data backfill is performed.
- **DR-09:** implemented locally. ORM writes/deletes predicate on loaded counters;
  Account, Member and Policy APIs require command versions at their approved
  aggregate boundaries; child-only/bulk writers participate; PrimeVue passes
  returned versions and requires explicit reload/review after a 409 without
  automatic retry. The Account edit drawer now uses the updated version returned
  by prospect conversion before its subsequent save. Domain HTTP tests use
  established-session test credentials to avoid host-clock `iat` skew; dedicated
  authentication tests still exercise production token behavior. The full
  backend suite passes 648 tests, the focused PostgreSQL concurrency module
  passes 41 tests, and the frontend suite passes 48 tests with type-check/build.
  Migration reconciliation reaches the current head with zero drift. A subsequent
  [read-only production assessment](./production_data_assessment_2026-11-03.md)
  found legacy data candidates; no production migration or deployment was run.
- **DR-14:** implemented locally with nested contact/domain schemas and guarded
  database constraints. The initial read-only production assessment found four
  failing predicates in the initial assessment: JSON-null contacts on three
  Accounts and reversed dates on one term/transaction pair. After user cleanup
  and deletion/recreation, the full read-only rerun passes all 26 predicates
  with zero violations. No production migration was applied. Rehearse the
  migration on the restored copy; historical reconciliation remains separate.
- **DR-15:** implemented locally with bounded policy pages, batched coverage
  flags, gated relationship includes, and PostgreSQL-side contact audit filters.
  Query-plan and p50/p95 benchmarking against a representative authorized
  workload remains a separate measurement step; the data assessment is not
  an endpoint latency benchmark.
- **DR-19:** four targeted Account/Member, Policy/insured, event/insured, and
  Home change/bind workflows now use atomic backend commands with rollback and
  retry-conflict regressions. Durable operation IDs remain a follow-up if
  transparent request replay is needed; see the limitation in
  [findings](./findings.md#dr-19-single-user-actions-span-multiple-committed-requests).
- Fix latent response-wrapper mismatches, Member deletion copy, and obsolete
  module documentation alongside the related changes.

This phase completes cross-cutting enforcement; it does not mean Priority 1
operations should ship without protection against concurrent destructive writes.

## Priority 4: Efficiency backed by measurements

DR-15's bounded loading and compatible server-side pagination are implemented.
Representative production query plans and p50/p95 behavior are still to be
measured against an authorized workload; do not infer latency targets from the
synthetic fixture.

Initial regression budgets:

- The isolated coverage-flag component uses at most one batched query for
  1/25/100 terms, not one query per term.
- List query counts remain bounded as rows grow; set the complete endpoint
  budget after measuring all requested includes.
- No complete event history in responses that did not request it.
- List payload size and Member-audit memory remain bounded by page size.

Then measure representative PostgreSQL plans and p50/p95 endpoint behavior.
Set latency targets against actual workload and environment; this review does
not supply invented production thresholds.

## Business decisions to record

| Decision | Recommended starting point | Affects |
|---|---|---|
| Who receives commission when another user acts? | Approved: retain existing writer/branch; record operator separately, with no operator fallback. | DR-08 |
| What does current/active mean for future-effective renewals? | Distinguish administratively selected term from date-effective coverage; choose an explicit as-of rule. | DR-05, DR-06, DR-22 |
| Can issued/reconciled transactions be deleted? | Approved: unreconciled posted edits/deletes allowed; matched/reconciled/paid history protected. Explicit paid-history correction remains to be designed. | DR-04, DR-18, DR-22 |
| What confirms a transaction? | Explicit required premium/statement inputs; null is unknown, zero is known. Define allocation failure handling. | DR-11 |
| What is carried to renewal? | Reviewed per-LOB matrix; copy independent historical snapshots, not shared mutable coverage. | DR-07 |
| What is the Account communications/address authority? | Explicit selected Member contact or independent Account override, never entry-point dependent. | DR-02 |
| How many primary links are allowed? | Define cardinality per meaningful relationship category before adding uniqueness. | DR-03, merge behavior |
| Can merge discard unique contact data? | Preserve by default; visible conflict selection and audit for discards. | DR-20 |
| What is the legal-name history source? | Preserve bound evidence in a term snapshot or immutable document record; do not silently rewrite issued history. | Member/insured architecture |
| How should Account ownership differ from term ownership? | Make intentional cross-branch servicing explicit; do not assume all historical terms always share today's Account branch. | DR-01, DR-10, DR-16 |
| Are loaded versions mandatory? | Approved: every existing-record edit/delete/lifecycle/relationship command checks relevant versions; missing/invalid 422, stale 409 without mutation. | DR-09 |
| Which aggregate owns each version? | Approved: Account fields/links, global Member profile, Policy term fields/events/insureds/lifecycle. Combined profile/link edits check Member and Account; merges check both records. | DR-09 |
| What happens after a conflict? | Approved: keep unsaved input and require explicit reload/review; never automatically fetch a current version and retry a stale write. | DR-09, frontend |

## Data assessment before repair scripts

Do not assume code fixes repair earlier records. In a separate read-only,
authorized production assessment, count and sample:

- Term/identity/transaction Account ownership mismatches.
- Identities with null, foreign-chain, or stale current pointers/caches.
- Empty identities and multiple active terms.
- Orphaned financial postings and detached statement matches.
- Null-premium confirmed transactions and missing/duplicate allocations.
- Possible operator/writer allocation mismatches, reviewed against valid transfer
  history rather than automatically reassigning commissions.
- Stale Account name/address projections and unassigned Accounts.
- Missing renewal coverage/addresses and detached Home change logs.
- Invalid contact JSON and ambiguous relationship primary selection.

Do not bulk rebuild money or rewrite history until reconciliation, accounting
periods, audit provenance, and correction approval have been agreed. Lost fields
may require backups/audit evidence; they cannot be reconstructed by guessing.

Initial assessment results and remaining access/scope limits are recorded in
[the 2026-11-03 production report](./production_data_assessment_2026-11-03.md).
Known migration blockers and historical repair candidates remain unresolved;
no production changes were made.
The [staged repair and release plan](./production_repair_plan.md) separates
migration-blocker fixes, ownership/projections, coverage evidence, financial
reconciliation and DR-15 measurements. It is proposed, not production-write
authorization.

## Exit criteria

- All reproduced invariants have passing normal regression tests after fixes.
- Migrated PostgreSQL tests cover FK ordering, active-term uniqueness,
  concurrency, and rollback.
- Fault injection demonstrates truthful failure/retry behavior for compound
  operations.
- Ordinary agent and delegated-operator flows pass, not just admin happy paths.
- Financial totals reconcile to allocations, postings, and statement matches.
- Historical term and coverage evidence survives current-profile changes.
- Frontend/backend contracts and current module documentation match.
- Production data findings, if any, have an approved reconciliation plan.

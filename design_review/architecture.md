# Architecture assessment

## What exists today

```text
AccountMember --< AccountMemberLink >-- Account
      |                                  |
      +--< PolicyInsured >-- PolicyTerm --+
      |                          |
      +--< AutoDriver            +-- belongs to stable Policy identity
              |                  |        |
          AutoPolicy <----------+        +-- current_term_id --> PolicyTerm
                                 |
                                 +--< PolicyTransaction
                                 |          |
                                 |          +--< CommissionAllocation
                                 |          +--< BillingLedger / StatementItem
                                 |
                                 +-- Commercial / Auto / Home coverage
```

The diagram simplifies optional and duplicated coverage links. In particular:

- The ORM `Policy` is the stable renewal-chain identity.
- The ORM `PolicyTerm` is the dated contract/quote.
- The existing `/policies/<id>` API and frontend `Policy` type generally refer to
  **term IDs**, not identity IDs.
- `PolicyTransaction.policy_id` and `PolicyInsured.policy_id` reference terms.
- `AutoDriver.policy` references AutoPolicy, which can link to a main term.
- `Account.policies` contains identities, while the API `policies` field maps to
  `Account.policy_terms`. That compatibility choice needs to remain explicit.

Sources: [core models](../models.py#L557),
[identity and term models](../models.py#L811),
[schemas](../app/api/schemas.py#L93).

## What is correct and worth keeping

### Global identity separate from account relationship

A person can participate in multiple accounts and policies. AccountMemberLink is
the right place for account-specific role, primary selection, and end date.
Do not return to embedding members inside a single account or storing a single
authoritative account code on each person.

The active-pair unique index is valuable. Re-link/history semantics and primary
cardinality need tightening, not removal of the association model.

### Stable Policy identity separate from contract term

Renewal is not an edit of last year's contract. Separate term rows, with a stable
chain identity, are the right structure for history, carrier number changes,
renewal reporting, and coverage snapshots.

The present failures are mostly around maintaining that structure through older
mutation paths. Another wholesale rename will not solve them.

### One canonical transaction and separate allocations/postings

Removing the former PolicyEvent/transaction mirroring is an improvement.
PolicyTransaction can own the premium-bearing business event; allocations explain
its commission split; BillingLedger represents posting effects. Those are related
but different responsibilities, not necessarily duplicate tables to collapse.

Keep Decimal money storage and agreement/allocation snapshots. The term's
`actual_commission` and `latest_premium` should be projections, not independent
editable money sources.

### Existing reusable safeguards

- The shared [ledger gate](../app/services/policy/ledger_service.py#L70) correctly
  excludes quotes, null premiums, and no-financial transaction types.
- Named-insured uniqueness and active member-link uniqueness prevent some
  duplicate relationships.
- Migrations include a one-active-term-per-identity partial unique index.
- Member hard-delete checks preserve relationship/driver history.
- Account deactivation avoids routine destructive account deletion.
- Many lifecycle/event service methods flush without committing, allowing the
  route to own the transaction. Preserve this pattern and remove exceptions where
  they break compound commands.
- Merge preview already exposes several role/Google-link collisions.

## Recommended source-of-truth contract

| Information | Authoritative owner | Projection / snapshot rule |
|---|---|---|
| Current person/entity profile | AccountMember | Shared edits do not implicitly endorse every issued policy. |
| Account relationship, role, primary, interval | AccountMemberLink | Never infer relationship history from global profile fields. |
| Account assignment and servicing context | Account | Established at creation; transfers are explicit commands. |
| Account display name / selected address | Agreed member-selection rule OR independent Account field | Pick one authority per field; projection updates must clear as well as set. |
| Account communications destination | Explicit Account setting or selected Member contact | Do not alternate authority between forms, imports, and Google sync. |
| Renewal-chain identity / selected term | Policy | Pointer changes only through chain transitions. Cached display fields follow that term. |
| Contract dates, insurer, writing agent, billing context | PolicyTerm | Financially consequential changes use dedicated operations. |
| Coverage and insured roster for a term | Term-specific coverage and PolicyInsured | New term starts from an explicit renewal snapshot. |
| Driver identity resolution | AutoDriver.member_id | Driver fields remain independently versioned policy snapshots. |
| Premium movement, confirmation inputs, effective date | PolicyTransaction | All term financial state comes from one deterministic projection. |
| Commission recipients, rates, amounts | CommissionAllocation | Preserve calculation inputs/snapshot and correction provenance. |
| Posted amounts and reconciliation | BillingLedger / StatementItem | Corrections must preserve a reconcilable financial trail. |
| Who performed the operation | Operator / processed-by audit fields | Never substitute operator for writing agent. |

### Do not eliminate all duplication indiscriminately

Some duplication is necessary historical evidence. An issued AutoDriver's identity
fields may differ from today's Member profile because coverage was bound using
the earlier snapshot. The existing
[driver unification design](../design_docs/members/MEMBER_DRIVER_UNIFICATION_PLAN.md)
correctly prefers drift detection and guided per-policy updates over silently
cascading every global Member edit into issued coverage.

Account display projections are different: they are intended to represent today's
profile selection and must stay synchronized. Classify data as **authority,
current projection, or historical snapshot** before deciding whether to copy,
derive, or synchronize it.

For PolicyInsured, the current link reads live Member names. Decide whether issued
documents/term history must retain the bound legal name, or whether immutable
generated-document records are the historical evidence. Do not silently introduce
profile cascades or blanket freezing without that product decision.

## Invariants that need one enforcing boundary

### Account and Member

1. A real user's newly created Account has valid ownership and is readable by
   that user under the same visibility rules as subsequent mutations.
2. Profile edits produce identical shared-profile/projection results regardless
   of entry point.
3. Ended relationship intervals remain historical records.
4. At most one active link exists for an account/member pair. Define whether
   primary uniqueness is per account, per role, or per entity/person category.
5. Account merge/code change either transfers the complete agreed graph or makes
   no database changes. Contact/role collisions require explicit decisions.
6. A no-op edit round-trip preserves all values.

### Policy chain and term

1. Each term belongs to one identity with compatible Account ownership.
2. A non-empty identity's selected current term belongs to that identity.
3. The identity cache equals the selected term's display context.
4. There is at most one administratively active term per identity.
5. Editing historical data is not promotion of that term.
6. Renewal applies a reviewed carry/reset rule to every relevant field/coverage.
7. Deleting a historical term does not activate another historical term.
8. Empty-chain cleanup is consistent across ordinary, admin, and event paths.

The nullable current pointer is useful during circular-FK bootstrap. It should
not become an accepted permanent orphan state accidentally.

### Transactions and financial effects

1. Identical ordered history produces identical projections after any mutation.
2. Effective date, broker action date, and insurer statement period are distinct.
3. Unknown money is not zero.
4. Confirmation is an explicit business transition, not a calculator side effect.
5. Beneficiary and actor remain separate.
6. Reconciled/paid history cannot be silently rewritten or detached.
7. A failed operation changes none of the transaction, allocations, postings,
   coverage, insured roster, or chain state it claims to update.
8. Retry does not create another financial effect.

## Simplest useful service design

Use the existing service architecture; no new framework or microservices:

```text
route -> command schema -> domain service -> invariant checks -> one commit
                                |
                                +-- existing calculators / coverage services
                                +-- audit record in same transaction
```

Useful boundaries:

- Member profile/link/merge operations, including affected Account projections.
- Account creation and ownership transfer/merge.
- Policy chain transitions: issue, renew, cancel, reinstate, delete/correct.
- Transaction create/confirm/correct with allocations and ledger effects.
- Term insured replacement and term-specific coverage operations.

These are responsibilities, not a requirement for a new class per action.
Prefer small existing services and shared helpers over a generic command bus.
Services should normally flush; the outer operation owns commit/rollback.

For a database-plus-filesystem operation, validate and commit domain state/audit
atomically, then perform explicitly recoverable file work. Introduce a durable
outbox only where retries/external work warrant it; do not make a local file
rename the reason an already-committed business operation appears wholly failed.

## Model changes: targeted, not a redesign

### Immediate

- Align input schemas with column lengths, JSON structures, enums, dates, and
  precision/ranges.
- Add real optimistic concurrency enforcement and command-specific inputs.
- Mirror migration-created constraints/indexes in ORM metadata where supported.
  Existing `create_all()` fixtures are not a substitute for migrated-DB tests.
- Decide primary-link uniqueness before adding its database constraint.

### After behavior is stable

- Consider an intrinsic Member person/entity discriminator if profile shape
  cannot reliably identify it; account relationship type should not be the only
  identity classification.
- Consider unique `(policy_id, term_sequence)` and stronger pointer-membership/
  owner-consistency enforcement after cleaning data and defining transition
  semantics. A simple row CHECK cannot validate every cross-table invariant.
- A surrogate Account ID would reduce the cost of mutable six-character business
  keys across FKs and storage paths. It is not required for the immediate repair.
  Evaluate it only after determining how often code changes/merges are expected;
  preserve customer code as the public business identifier.
- Normalize contact data only where lookup, uniqueness, or provenance needs
  justify it. Nested JSON validation and SQL-side filters may suffice initially.

## Efficiency

The main observed bottleneck pattern is unnecessary work, not a proven need for
new infrastructure:

- Lists should serialize summary fields, not complete term/event graphs.
- Include flags must control serialization as well as eager loading.
- Batch coverage existence and other projections instead of executing SQL in
  serializer properties.
- Prefer bounded select-in loading for child collections; avoid broad joined
  graphs multiplying account/term/event rows.
- Make pagination explicit end-to-end before removing legacy unpaginated
  behavior.
- Push Member-audit contact predicates into the database where appropriate.
- Measure realistic row counts and PostgreSQL query plans before proposing
  indexes, caching, materialized views, or a search service.

The isolated review measured three coverage-existence queries for three terms.
It did not measure production throughput, index usage, query latency, or payload
percentiles.

## Documentation and contract hygiene

Update the current Account/Member/Policy module references alongside repairs.
Use explicit `identity_id` and `term_id` language even while keeping legacy route
names. Introduce list/detail/command DTO names rather than reusing a broadly
optional `Policy` or `Account` type for every response.

Do not change all response envelopes or public routes in one unrelated migration.
Correct mismatches and add contract tests first; any larger API evolution should
be versioned or compatible.

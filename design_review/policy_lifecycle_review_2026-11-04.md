# Policy lifecycle: business-logic review

Date: November 4, 2026.

## Executive assessment

The central policy/term/transaction architecture is sound, and its normal command
paths have substantial regression coverage. However, business rules are not
consistently enforced across all entry points. The most important problems are
the Renewals page's invalid version token, expiry outside the projection engine,
direct RWL creation outside the renewal workflow, and insufficient validation of
explicit commission agreements and renewal chronology.

**Validation:** 421 existing regression cases passed, plus 12 focused observation
cases reproducing the findings below. These were real HTTP/service/CLI tests
against the repository's guarded, disposable PostgreSQL service, not production
data. Application code was not changed.

This is a source-and-test business-logic review, not a production-data audit,
regulatory certification, security review, or exhaustive proof of correctness.
The frontend call paths were inspected; browser interaction was not exercised.

## 1. The actual domain model

There are several independent kinds of state. Treating them as one status is a
major source of misunderstanding.

| Layer | Responsibility | Important fields |
|---|---|---|
| Policy identity | Stable renewal chain | `Policy.id`, `current_term_id`, cached display fields |
| Policy term | One contract period | Dates, insurer/LOB, assignments, premium, billing, `issued_at`, `policy_status`, `is_active`, `term_type` |
| Policy transaction | One recorded change or financial event | Type, effective date, processing date, premium, statement month, confirmation status |
| Financial allocations and ledger | Commission split and receivables/cash | Allocation amounts/snapshots, accruals, payments, reconciliation |
| Renewal pipeline | CRM progress, not coverage state | `renewal_status`: pending/contacted/quoted/renewed/lost/non_renewed |
| Coverage modules | Auto/Home/Commercial details | Linked shells, assets, drivers, locations, coverage JSON and change logs |

Sources: [models](../models.py),
[confirmation rules](../app/services/policy/confirmation_service.py),
[renewal pipeline](../app/api/renewals.py).

### Critical distinctions

- The IDs used by `/api/policies/<id>` identify **PolicyTerm**, not the stable
  Policy identity.
- The legacy `/policy-events` name now operates on **PolicyTransaction**; there is
  no separate mirrored PolicyEvent model in the current flow.
- `issued_at IS NULL` identifies an unissued quote. Main-term quote status is
  `pending`; standalone Auto/Home shells call the same stage `quote`.
- `is_active` alone does not mean coverage is issued and currently in force:
  unissued quotes can have `is_active=True`.
- `term_type` identifies NBS versus RWL origin. A later restatement/rewrite should
  not change that term origin.
- `premium` is the stored original term input. `latest_premium` is replayed from
  transaction history. Transaction `premium` can instead mean a delta or refund.
- Transaction `pending` is not the same as a pending quote. An issued, active
  policy can contain a financially pending transaction.
- `actual_commission` represents the agent's share; `gross_commission` represents
  the full insurer commission.
- Version counters are opaque concurrency tokens, not command counts.

The database enforces at most one `is_active=True` term per identity and per policy
number globally. Historical inactive terms are allowed. Because quotes may also
be active in this technical sense, this uniqueness rule can reserve a policy
number before issue.

## 2. Lifecycle map

```text
Standalone Auto/Home quote or main-term quote
                    |
                 issue/bind
                    v
                 ACTIVE
                    |
       +------------+--------------+-------------+
       |            |              |             |
    PCH/RII/REW    XLC             NRW           LAP
    change/       CANCELLED      NON_RENEWED     LAPSED
    restate          |              |             |
       |             +--------------+-------------+
       |                            |
       |                           REI
       |                            |
       +------------------------> ACTIVE
                                    |
                                  renewal
                                    |
                     +--------------+----------------+
                     |                               |
               old term RENEWED                new term ACTIVE
               historical/read-only            origin RWL
```

Separately, a CLI command can mark issued active terms `expired`. That path does
not currently integrate correctly with replay or ordinary renewal.

Revert-to-quote is a restricted correction for an accidental original issue.
Deletion is also a protected correction, not the ordinary way to cancel coverage.
There is no supported `reactivate` action despite references in older comments
and documentation; the current action vocabulary uses `reinstate`.

### Current action gates

All ordinary actions require the selected current term and an issued policy.

| Action | Required source state | Result | Main inputs |
|---|---|---|---|
| Issue | Current, unissued, financially mutable quote | Same term active, NBS created/synchronized | Known premium; optional month/date/agreement |
| Policy change | `is_active=True` | Same term; PCH adds premium delta | Effective date defaults to term start if omitted |
| Cancel | `is_active=True` | Same term cancelled | Effective date; refund can be unknown, zero or negative |
| Reinstate | `is_active=False`, not superseded | Same term active after effective-order replay | Effective date; financial inputs may be pending |
| Non-renew | `is_active=True` | Same term non_renewed | Effective date defaults to expiry |
| Lapse | `is_active=True` | Same term lapsed | Effective date defaults to expiry |
| Renewal | `is_active=True` | New active RWL term; old term renewed/inactive | Start and known premium; expiry optional |
| Revert to quote | Eligible issued original term | Same term pending/unissued | No other non-NBS events or other terms; no protected finances |
| Delete current term | Current term, no protected financial history | Term removed; predecessor restored if valid | Current version for ordinary endpoint |

These are **action endpoint rules**. The direct transaction endpoint does not
currently enforce equivalent transition gates; see finding 3.

## 3. Detailed workflow

### A. Quote creation

Entry points include main policy creation, direct NBS creation, PDF quote import,
and standalone Auto/Home quotes.

- A main policy quote receives a stable identity and initial term.
- Main `POST /policies` can create the quote without an NBS transaction; issue
  creates it later. Direct NBS creation creates both the quote and NBS.
- Normal main creation validates account access, branch/writer context, selected
  insurer/LOB/agreement, dates, and optional named insureds.
- Named-insured replacement is validated and atomic: omitted preserves the
  applicable selection; explicit `[]` clears; unknown/duplicate IDs reject.
- Auto/Home stubs can be attached for the corresponding LOB.
- An unissued quote does not receive commission allocations or accruals.

Not every creation path uses identical validation/transaction boundaries. PDF
import constructs models directly; normal creation commits the quote before
best-effort coverage stub setup. These are additional hardening surfaces, not
independently reproduced findings in this review.

### B. Issue / bind

The shared [issue service](../app/services/policy/policy_lifecycle_service.py):

1. Rejects already-issued policies and unknown premium; explicit zero is valid.
2. Requires a current mutable term and valid writer/branch.
3. Checks insurer/LOB/selected-agreement context.
4. Sets issue timestamp and active status.
5. Synchronizes an existing NBS or creates a new NBS.
6. Calculates financials only when ready.
7. Writes appropriate accruals and rebuilds term projections.
8. Updates linked Auto/Home lifecycle status.

The route owns commit/rollback. Auto/Home quote bind delegates to this service,
after resolving or creating the linked main term and optional insureds.

The account Issue dialog first saves quote edits, then issues in a second HTTP
request. Thus quote-edit-plus-issue is not one atomic command: a failed issue can
leave the edited quote saved. Optional user activity logging is another request.

### C. Active-term transactions and projection

[Event replay](../app/services/policy/policy_event_handler.py) ignores soft-deleted
transactions and orders the rest by effective `start_date`, then transaction ID;
legacy null dates sort first.

| Code | Displayed premium effect | Lifecycle effect | Financial treatment |
|---|---|---|---|
| NBS | Replace baseline | Active, subject to quote override | Financial when ready |
| RWL | Replace baseline | Active | Financial when ready; ordinary renewal creates a new term |
| PCH | Add signed delta | Does not itself activate/deactivate | Financial when ready |
| XLC | Does not reduce displayed baseline | Cancelled; records cancellation date | Signed refund, zero/negative when known |
| REI | Does not change displayed baseline | Active; clears cancellation date | Financial when ready |
| NRW | No premium projection change | Non-renewed/inactive | Nonfinancial; no allocations/accruals |
| LAP | No premium projection change | Lapsed/inactive | Nonfinancial; no allocations/accruals |
| RII | Replace baseline | Active | Financial when ready |
| REW | Replace baseline | Active | Financial when ready; may replace same-date RWL transaction |
| PAD | No premium/status replay rule | None | Recognized type; uses financial readiness, but business semantics need clarification |

Important intentional behavior:

- This is **latest-recorded state**, not current-as-of-date state. Future-effective
  changes apply immediately when recorded.
- Backdating is resolved by replay order, not request arrival order. A successful
  backdated cancellation can leave the final projection active if a later
  reinstatement already exists.
- Same-day ties resolve by transaction ID.
- A cancellation refund affects finances, not displayed annual premium. For
  example, NBS 1,000 + PCH 100 + XLC -200 leaves displayed premium 1,100 and the
  term inactive; the -200 remains a financial refund.
- Superseded terms replay as inactive/renewed and cannot repoint the identity.

### D. Financial confirmation

For financial transaction types:

```text
issued policy + known premium + valid statement_month
                         |
                         v
                     CONFIRMED
          + allocations + billing accruals
```

Without those inputs, the transaction is pending and carries no calculated
financial allocations/accruals. Explicit zero is known, not missing.

NRW/LAP confirm on an issued term without financial inputs but remain
nonfinancial. Confirmation is not payment or insurer reconciliation.

Eligible event edits can supply missing premium/month later and calculate in the
same transaction. Confirmed financial inputs cannot be cleared back to null.
Paid/matched/reconciled history blocks ordinary destructive changes.

### E. Commissions and billing

The [calculator](../app/services/commissions/commission_calculator.py) resolves:

1. Insurer commission agreement/rate.
2. Brokerage-to-branch split.
3. Agent's share within the branch.

The assigned writer receives commission; the operator is recorded separately as
processor/calculator/ledger creator. Effective agreement lookup uses processing
`transaction_date`, falling back to event effective date, then today.

Insurer rate matching uses event type; branch/user split lookup uses term origin
for endorsements/cancellations/reinstatements. Negative amounts can charge back
commission; where the user agreement disables chargeback, the agent's negative
share is absorbed by the branch.

Allocation snapshots preserve the rates used at calculation time. For mutable
history, recalculation replaces allocations/accruals rather than appending
duplicates.

| Billing mode | Generated accruals |
|---|---|
| Company bill | COMMISSION_EARNED |
| Agency bill | PREMIUM_RECEIVABLE, COMMISSION_EARNED, REMITTANCE_DUE |

Cash receipt/remittance is recorded separately. An unattributed cash movement can
protect the entire term because it cannot safely be assigned to one transaction.

### F. Renewal

The [renewal workflow](../app/services/policy/policy_lifecycle_service.py):

1. Locks/checks the current issued active source term and version.
2. Resolves dates, premium, agreement and displayed rate.
3. Creates a new term on the same identity, incrementing term sequence.
4. Marks the predecessor inactive/renewed before inserting the active successor.
5. Promotes the new term as the identity's selected current term.
6. Copies assignments, billing, addresses and named insureds.
7. Creates independent Auto/Home/Commercial coverage snapshots.
8. Creates the RWL transaction and, when ready, new financial rows.
9. Audits the renewal; the route commits everything together.

Snapshot copy retains current Auto assets, remaps driver/vehicle relationships,
deep-copies relevant JSON and preserves prior rating/quoted-premium references.
It is a latest-recorded copy, not an as-of reconstruction or a fresh carrier quote.

Prior payments, allocations, statements, change logs and documents are not copied.
Paid prior history does not itself prevent a new renewal.

The new term starts active/issued even when its RWL remains financially pending
because the statement month is unknown.

### G. Reversion, correction and deletion

[Shared history protection](../app/services/policy/history_service.py) uses
chain-first locking and rejects destructive changes to statement-linked, paid,
reconciled or cash-protected history.

- Ordinary issued metadata edits do not rewrite posted transaction snapshots.
- Eligible transaction edits recalculate and replay atomically.
- Deleting a transaction removes its accruals and allocations.
- Linked Auto/Home coverage changes can be undone only in a safe latest-change
  order; linked Commercial corrections are blocked until a supported undo exists.
- Deleting a sole NBS/RWL inception transaction deletes its term.
- Current-term deletion explicitly resolves blocking references, retains
  independent coverage/documents/activities, and restores the valid predecessor.
- Deleting the last term removes the empty identity.
- Historical term deletion is rejected, including through admin hard-delete.
- Reversion to quote deletes the eligible NBS and financial rows; a later issue
  creates a new NBS. Some comments incorrectly say that the NBS is retained.

## 4. Prioritized findings

Severity reflects business impact, not an exploitability/security classification.
All observations below were reproduced; recommended behavior is distinguished
from current behavior.

### 1. HIGH — Renewals page submits a fabricated version token

Sources: [RenewalsPage](../frontend-primevue/src/pages/renewals/RenewalsPage.vue),
[renewals DTO](../app/api/renewals.py).

`buildPolicy()` sets `version: 1`, while the renewal-list response omits version.
The shared action dialog submits that fabricated token.

**Reproduced:** issue a term, retrieve it through `/renewals`, then submit the
page-equivalent renewal with version 1. The DTO has no version, the actual term
version is greater than 1, and renewal returns HTTP 409.

**Impact:** ordinary renewal/non-renewal actions from the dedicated Renewals page
can fail despite no competing user edit.

**Recommendation:** expose the actual aggregate token and use it, or load the
complete current term before opening the dialog. Do not fetch a fresh token merely
to automatically retry a rejected mutation.

### 2. HIGH — Expiry is neither replay-stable nor synchronized

Sources: [expiry CLI](../app/__init__.py),
[projection](../app/services/policy/policy_event_handler.py).

`update-expired-policies` directly changes term status/active flag without updating
the identity cache or linked coverage shells. Replay has no expiry rule.

**Reproduced:** expire an issued term linked to Home. Term becomes expired/inactive
while identity and Home remain active. Rebuild and commit the same term: it
becomes active again without a reinstatement.

**Impact:** contradictory views and reporting; ordinary financial/event replay
can undo an expiry decision.

**Recommendation:** make expiry an explicit, consistently projected state or
derive a separate as-of coverage state. Use shared chain locking and synchronize
all mirrors. Do not introduce a clock-based replay rule without resolving the
existing latest-recorded contract.

### 3. HIGH — Direct transaction creation bypasses lifecycle workflows

Sources: [direct event service](../app/services/policy/policy_event_service.py),
[handler](../app/services/policy/policy_event_handler.py),
[action gates](../app/services/policy/policy_lifecycle_service.py).

The direct endpoint accepts RWL and state-changing types but does not execute
equivalent term creation/transition rules.

**Reproduced:**

- Direct RWL returns 201, replaces displayed premium and creates financials on
  the existing NBS term. There is still only one term, the old expiry remains,
  origin remains NBS, and no new coverage snapshot exists.
- After cancellation, the policy-change action rejects a PCH, but direct PCH
  accepts the same effective change and creates three allocations on the
  cancelled term.

**Impact:** two entry points implement different business meanings for the same
transaction vocabulary; renewal can fail to preserve term history.

**Recommendation:** prohibit direct RWL or route it through renewal. Define a
shared transition validator for other types, preserving explicitly permitted
backdated historical recording rather than simply copying current-state gates.

### 4. HIGH — Explicit agreements can bypass insurer/date/type eligibility

Sources: [renewal/action construction](../app/services/policy/policy_lifecycle_service.py),
[explicit rate resolution](../app/services/commissions/commission_calculator.py).

Issue and event editing perform some context validation, but action/direct-create
paths do not consistently do so. The calculator returns an explicitly selected
agreement's rate without checking insurer/LOB/date/type eligibility.

**Reproduced:**

- Renew insurer A's policy using insurer B's agreement: HTTP 200 and 250 gross
  commission on a 1,000 premium at B's 25% rate.
- Issue an NBS using its explicitly assigned agreement despite that agreement
  ending in 2021 and being restricted to RWL: issue succeeds and calculates.

**Impact:** financially valid-looking allocations can be calculated under the
wrong contractual agreement.

**Recommendation:** centralize eligibility validation for explicit selections.
If overriding dates/types is a legitimate business exception, make it an explicit
authorized/audited override rather than treating selection as unconditional
eligibility.

### 5. HIGH — Renewal can make chain chronology invalid

Sources: [renewal](../app/services/policy/policy_lifecycle_service.py),
[predecessor restoration](../app/services/policy/history_service.py).

Renewal checks its own start/expiry ordering but not its relationship to the
predecessor. Deletion, however, requires every older term to start strictly before
the current term.

**Reproduced:** renew a January 1, 2026 term into a term starting either January 1,
2025 or January 1, 2026. Both succeed and become current. Ordinary deletion then
fails with "later or ambiguous terms."

**Impact:** semantically reversed/equal-date chains and blocked standard undo.

**Recommendation:** require strictly increasing term starts at minimum. Decide
separately whether gaps/overlaps relative to old expiry are permitted, and how
approved corrections are represented.

### 6. MEDIUM — Expired policies cannot use ordinary renewal

Source: [action gate](../app/services/policy/policy_lifecycle_service.py).

Every action except reinstatement requires `is_active=True`.

**Reproduced:** after the expiry CLI marks an issued term inactive, renewal
returns 400: "not currently active."

**Impact:** late renewal requires an artificial reinstatement or another manual
intervention, even where the business intention is simply the next contract term.
Expired terms are also excluded from the active-only renewal list.

**Recommendation:** define a separate late-renewal workflow with explicit rules
for gaps and effective dates. Do not require a fictitious coverage reinstatement
just to create the successor term.

### 7. MEDIUM — Linked Auto/Home bind silently ignores submitted dates

Sources: [Auto bind](../app/api/auto_policy/policies.py),
[Home bind](../app/api/home_policy/home_policies.py).

When no main term exists, bind reads supplied start/expiry dates. When a main
term is already linked, those same fields are not applied.

**Reproduced for both modules:** submit March dates while binding a linked January
quote. Response is 200, but term, shell and NBS all retain the January dates.

**Impact:** callers can receive apparent success while issuing a different
contract period from the one submitted.

**Recommendation:** validate/apply supported bind fields consistently to the
linked quote and shell, or reject unsupported fields explicitly. Keep changes
and issue atomic.

### 8. MEDIUM — Pipeline-status endpoint bypasses current-term/version contract

Source: [renewal-status PATCH](../app/api/renewals.py).

Unlike ordinary policy metadata commands, it accepts no client version and does
not require the current term or shared chain lock.

**Reproduced:** renew a term, then PATCH the old superseded term to `lost` without
a version. HTTP 200 and historical metadata changes.

**Impact:** stale browser state can overwrite newer pipeline decisions; the
historical read-only contract is inconsistent across metadata endpoints.

**Recommendation:** require the loaded token and shared command guards. If
historical pipeline annotation is intentional, document it as a specific
exception with appropriate audit and concurrency handling.

### 9. LOW — Optional renewal expiry fails on February 29

Source: [default expiry calculation](../app/services/policy/policy_lifecycle_service.py).

The default uses `start_date.replace(year=start_date.year + 1)`.

**Reproduced:** renewal starting February 29, 2028 with omitted expiry returns
400, exposing "day is out of range for month."

**Impact:** valid leap-day input fails although expiry is optional.

**Recommendation:** define the anniversary convention (February 28 or March 1)
and use calendar-aware arithmetic. Test frontend/backend agreement.

## 5. Business decisions to make explicit

These are not all defects; several are intentional existing contracts.

1. **Recorded versus in-force state:** should future cancellation/non-renewal and
   future renewal immediately change the displayed current book? Current answer:
   yes. If no, introduce explicit as-of/pending-effective concepts.
2. **Expiry boundary:** when exactly does a term expire, and should expiry be
   recorded history or a derived date-based view? Current CLI uses expiry < today.
3. **Late renewal:** can expired/lapsed/non-renewed/cancelled terms have successors,
   and which cases require reinstatement rather than renewal?
4. **Chronology:** are renewal gaps or overlaps allowed? Strictly increasing start
   dates are already assumed by deletion.
5. **Explicit agreements:** is selecting an expired/type-ineligible agreement an
   override or an error? Insurer/LOB mismatch should not be an implicit override.
6. **Reinstatement money:** REI affects financials but not displayed baseline.
   Define whether its premium means additional premium, reversal of prior refund,
   or another carrier-confirmed amount.
7. **RII/REW/PAD semantics:** clarify whether each is a same-term financial
   correction, rewritten contract, new term, or adjustment. PAD currently has no
   premium/status replay rule.
8. **Pipeline versus completion:** setting CRM `renewal_status='renewed'` is not
   the same operation as creating a successor term. Reports should not conflate
   them; actual renewed source terms leave the active-only upcoming list.
9. **Financial correction:** preserve protected history through explicit
   reversal/adjustment commands rather than relaxing deletion safeguards.
10. **Optional activities:** distinguish mandatory audit from optional CRM
    activity. Additional UI activity is cross-request; renewal UI associates
    that optional activity with the source ID rather than the returned new term.

## 6. What is working well

The executed suites cover substantial safeguards:

- Stable identity/current-term separation and active-term uniqueness.
- Effective-date/ID replay consistency after create/edit/delete/recalculation.
- Protection against historical term mutations on the central command paths.
- Writer ownership separate from the processing operator.
- Known-zero versus unknown financial inputs and delayed confirmation.
- Atomic allocation/accrual replacement and rollback on calculation/audit failure.
- Statement/payment/reconciliation protection and cooperating row locks.
- Independent renewal coverage snapshots, insured validation and deep-copy rules.
- Latest-change Auto/Home undo and preserved independent documents/coverage.
- Aggregate version checking and database-level stale-write protection.
- Atomic Home change bind and parent-plus-insured commands.

Passing these tests does not establish that all alternate endpoints obey those
same rules; the focused probes demonstrate the exceptions above.

## 7. Validation record and limits

Executed existing suites:

- `test_policy.py`
- `test_policy_projection.py`
- `test_financial_history.py`
- `test_transaction_confirmation.py`
- `test_renewal_snapshots.py`
- `test_optimistic_concurrency.py`
- `test_domain_safety.py`
- `test_dr19_atomic_commands.py`
- `test_auto_policy.py`
- `test_home_policy.py`

Results: **421 existing cases passed**. An additional **12 observation cases
passed**, meaning they successfully reproduced current incorrect/inconsistent
behavior, not that those defects are fixed. The probes are retained in the
review session's files outside the repository.

No application fixes or migrations were made. Existing unrelated working-tree
changes were left untouched. Production data, deployment scheduling of the expiry
CLI, all integrations and browser behavior were not verified. Historical design
plans contain stale descriptions; this report follows current implementation and
the current module contract instead.

## 8. Suggested remediation sequence

1. Fix the Renewals DTO/token wiring and add a real page-to-action contract test.
2. Close direct RWL bypass and centralize explicit-agreement validation.
3. Enforce renewal chronology and define late-renewal eligibility.
4. Unify expiry with projection, cache/shell synchronization and chain locking.
5. Align linked Auto/Home bind inputs and pipeline metadata guards.
6. Resolve leap-day arithmetic, transaction terminology and stale documentation.

Implement fixes separately from policy decisions. Convert observation probes to
desired-invariant regression tests as each behavior is approved and corrected.

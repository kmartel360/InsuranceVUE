# Development business contract

Date: 2026-11-03
Branch: `development`
Status: discovery draft; Member/Account decisions recorded, remaining domains
not yet approved as a complete implementation specification.

## Purpose and scope

Establish business rules and executable acceptance examples before changing
models, APIs, calculations, or screens. IAM is out of scope. Existing application
behavior is evidence to inspect, not automatic authority for the new contract.
This document does not authorize a wholesale rewrite or historical data changes.

Status labels:

- Confirmed: explicitly established in the business discussion.
- Proposed: recommendation awaiting approval.
- Open: requires a business decision.

## 1. Member and Account foundation

Confirmed:

- One shared person/organization identity can participate in multiple accounts.
- An account is either personal or commercial.
- Personal accounts do not allow organization members.
- Commercial accounts can include people and organizations. The same person can
  participate in both personal and commercial accounts. For example, John Smith
  operating as ABC Roofing remains the same person, not a second organization
  identity solely because of the operating name.
- For a sole proprietor, retain John Smith as the person member; store “John
  Smith o/a ABC Roofing” as that commercial account's display name. Different
  commercial accounts may use different operating names without creating new
  person or organization identities.
- A legally distinct corporation or partnership is a separate organization
  identity. It may belong to a commercial account without any person member
  linked to it; linking an owner/contact is optional and role-specific.
- An established account has exactly one primary customer. Incomplete drafts are
  allowed; the primary customer must be resolved before binding a policy.
- A member can have multiple account-specific relationship roles.
- Maintain a controlled, extensible list of account relationship roles. Multiple
  roles may apply to one member. Roles do not imply account ownership, primary
  status, servicing contact selection, or policy-insured status.
- The primary customer on a personal account must be a person. On a commercial
  account it may be a person or organization.
- Ending an account-member relationship preserves its history and does not
  automatically remove policy insureds; policy insureds are selected separately.
- Ending the primary member's relationship requires explicit selection of an
  eligible replacement. Preserve the ended primary relationship in history and
  block new policy binding until the account has a valid primary; do not
  automatically promote another member.
- Ending account membership affects the current account relationship only. It
  does not automatically edit policy relationships, historical policy records,
  or issued evidence.

Working domain responsibilities:

| Concept | Responsibility |
|---|---|
| Member | Confirmed reusable person or organization identity, independent of any one account. |
| Account | Confirmed branch-owned customer servicing relationship grouping members and policies; not itself a person. |
| Account-member relationship | Confirmed account-specific roles, primary designation, and relationship history. |
| Producer | Proposed: business identity with assignment and compensation history, independent of login access; detail belongs in the producer section. |
| Account assignment | Account owner and optional CSR as defined below; distinct from policy-term writing/commission attribution. |

Confirmed account and policy assignment:

- The account creator is its initial owner. An administrator may reassign the
  account owner and CSR within its branch at any time; this changes servicing
  assignment only.
- An account belongs to one branch for its lifetime. It cannot be reassigned to
  another branch.
- Existing policy terms retain their original user, branch, and compensation
  basis when account ownership changes.
- A new or renewal term defaults to the account's current owner and branch;
  an administrator may explicitly assign another eligible user.
- Cross-branch customer moves use a separate destination account and the
  controlled renewal handoff below. Toronto retains its customer relationship
  and historical terms; the destination branch gets a new term at renewal.

Confirmed external-party separation: keep mortgagees, lienholders, loss payees,
certificate holders, and third-party additional insureds in an external-party
directory, not as customer members merely because they appear on a policy.
Record their capacity on the policy relationship, not as a permanent party type.
Additional named insureds who are customers remain distinct from third-party
additional insureds. Preserve issued evidence when directory details change.

Confirmed account naming and servicing approach:

- Maintain an explicit account display name. Suggest an initial value from the
  selected members, but do not silently rename accounts after profile edits.
- Store identity-owned contact details on the shared member.
- Explicitly select the account's servicing contact and mailing address; do not
  automatically assume these belong to its primary member.
- Allow an explicitly marked account-specific contact/address when the servicing
  destination is not a member-owned contact. Avoid copying member contact values
  into independent account fields as the normal workflow.
- Treat linked member contact edits as affecting current servicing destinations.
  Show affected-account impact only within the operator's authorized branch
  scope; cross-branch impact may be summarized without exposing account details.
  Removal must not silently invalidate selections.
- Preserve issued policy/document contact evidence separately from current
  servicing selections.
- Shared identity legal-name and contact updates apply to every account already
  linked to that member, including links across branches. Account records remain
  private to their branch; branches do not see other account links or details.
  Issued policy/document evidence is not rewritten.
- Account servicing contact and mailing address are independently selected from
  an active member's shared contacts or explicitly maintained as account-specific
  destinations. They are not inferred from the primary customer or account name.
- If a selected member leaves, preserve the historical selection and require an
  explicit replacement before the next policy bind; do not silently substitute
  another member. A destination change applies prospectively and does not rewrite
  prior issued policy/document evidence.
- Suggest possible duplicate member identities, but never merge automatically.
  An explicitly authorized administrator may merge identities globally after a
  preview and audit. The preview may show affected-branch and record counts but
  not private account details. Preserve all branch accounts, policy history and
  documents; do not merge accounts or transfer policies as a side effect.
  Preview profile conflicts and explicitly choose canonical fields or retain
  both contacts.
- Permit authorized, previewed, audited Account merges only within the same
  branch. Never merge accounts across branches; transfers use the renewal
  handoff. A same-branch merge explicitly reassociates policies to the surviving
  account while preserving term history, ownership, commission and issued
  evidence; do not recalculate financials or move records across branches.
  Preview conflicts and require explicit target values for account settings;
  preserve membership and policy relationship history. Retain the source as a
  non-editable merged record/redirect with audit history, never hard-delete it.
- A cross-branch renewal transfer is initiated and approved by an administrator
  for the selected policy after customer request; it is not an automatic bulk
  account move. Send only the authorized minimum renewal packet (member
  identity/contact, insurer/LOB, policy number, renewal date and necessary
  coverage/risk facts). Source notes, documents and commission records remain
  private.
- Keep a restricted internal lineage reference. The destination branch cannot
  browse the source account or term; the new term is destination-owned with its
  own user, branch and applicable agreements. Do not copy/move source transactions
  or commissions. A pending transfer can be canceled; the source retains
  everything until the destination term is issued/bound.

Member and Account business rules are captured above. Safe correction mechanics
and implementation-specific authorization remain to be designed before coding.

## 2. Organization and insurance directory

Confirmed:

- Organization hierarchy is brokerage -> branch -> users.
- Each application user has one home branch for account ownership. Account owner
  and CSR assignments must be eligible in that account's branch; a CSR is
  optional. An incomplete draft may be unassigned, but an active account has one
  owner.
- Each account and policy term has one owning branch.
- A producer has one active branch at a time; preserve branch assignment history.
- Every producer must have an active application-user account. Producer
  compensation identity remains a business role, but is not allowed without a
  corresponding active login identity under this rule.
- Producer branch moves are effective-dated. Existing terms retain original
  writing producer, branch and compensation; future terms use the new branch's
  applicable agreements.
- The brokerage defines its eligible lines of business (for example Home, Auto,
  and Commercial). Insurer offerings and agreements reference that catalog.
- An insurer can have multiple agreements for the same brokerage-defined LOB.
- Use a flat brokerage-defined LOB catalog; distinguish insurer programs through
  named agreements rather than LOB hierarchy.
- A new LOB (for example Umbrella) must exist in the brokerage catalog before an
  insurer agreement can reference it.
- Staff explicitly select the applicable named agreement; the system validates
  eligibility rather than silently choosing a rate.
- Separate branch appointment from agreement availability. An appointment is
  insurer + LOB permission (e.g. North Bay may be appointed for Aviva Commercial
  but not Auto). Each named insurer agreement/program also needs explicit
  branch availability/configuration. Both checks are required; appointment alone
  does not enable every new agreement.
- Brokerage-wide insurer agreements may have branch-specific negotiated rates;
  selling permission and compensation rates are separate concerns.
- Illustrative example: Aviva Auto brokerage rate 12.5%, Milton rate 15%;
  North Bay prohibited from Aviva Auto but permitted Aviva Commercial.
  Figures are examples, not verified contracts.
- No separate insurer-offered-LOB setup is required: the first agreement for an
  insurer/LOB establishes that offering.
- Represent Roofers, Technology, and similar insurer programs as named
  agreements under insurer + LOB, with a plain-language eligibility description.
  Staff select the applicable program explicitly.
- Initially capture program eligibility as description/evidence; staff attest
  they selected the correct program. Do not build an automatic risk-classifier
  or structured underwriting-eligibility engine yet.
- Deactivate retired LOBs/offerings for future use; retain historical references
  and display names. Do not hard-delete referenced catalog entries.
- Branch insurer/LOB appointments have effective-dated history with no
  contradictory overlapping permission rows. Check permission at New Business
  binding and Renewal insurer issuance. Revocation affects new business and
  renewals, not existing-term policy changes.
- On each bound term, preserve an immutable snapshot of insurer/LOB/named
  program and agreement version/rate matrix; the branch's brokerage/custom terms
  selection and applicable version; transaction-specific internal schedules;
  and the eligibility description plus staff attestation/evidence. Later catalog
  changes do not alter the snapshot.
- Historical terms display the selected program name and eligibility snapshot
  as they were at binding/renewal, even if the current catalog is renamed or
  deactivated.
Confirmed branch agreement setup: manage branch availability against each named
brokerage insurer agreement, with explicit choices of unavailable, use brokerage
terms, or use branch-specific terms. Enabling all current agreements for an
insurer can be a bulk setup action, not an instruction to copy mutable rates or
automatically enable future agreements. Branch configuration can be reached from
either branch or insurer administration without creating separate authorities.
- A genuinely new named agreement requires explicit branch enablement, with bulk
  assignment to selected branches allowed. A new named agreement is distinct
  from a successor version of an existing agreement.

Confirmed directory responsibilities:

- Brokerage and branch describe the operating organization.
- Brokerage-defined LOB, insurer and named agreement/program describe available
  insurance and its eligibility/rate basis.
- Branch appointments describe permission to sell an insurer/LOB, separately
  from per-agreement availability and compensation.
- Producer relationships describe business assignment and compensation, not IAM.

Section 2 directory and branch permission behavior is captured. User and
producer assignment/admin authorization mechanics remain implementation details
to define outside IAM.

## 3. Policy lifecycle

Confirmed policy lifecycle structure:

```text
Account -> Policy identity -> Policy term -> Policy transaction
```

Each renewal creates a distinct term. Transactions are events within a term;
Renewal opens a new term. Once bound, a term's issued coverage snapshot is
preserved. Coverage status/history changes when an event is bound, independently
from financial readiness: a bound/effective change may have unknown premium and
pending financial calculation (unknown, not zero).

Policy identity is insurer-policy-specific: a same-insurer renewal continues the
identity as a new immutable term; changing insurers creates an independent policy
identity even if coverage dates are continuous. In a same-insurer cross-branch
handoff, continue the policy identity with a destination-branch-owned renewal
term while source-branch terms remain private and historical. If the destination
places coverage with a different insurer, create a new policy identity; the
source policy remains separate.

Confirmed lifecycle outcomes:

- Quotes are pre-policy proposals owned by an Account. Multiple insurer-specific
  quotes may be compared. Binding a selected quote creates a new insurer-specific
  policy identity and its first term; another carrier quote is not the same
  policy.
- Retain expired and declined quote outcomes. Quote revisions preserve prior
  offers; no quote creates coverage unless it is bound.
- A same-insurer policy purchased after the prior term expired is a new Policy
  identity, even with no long gap. Replacement after cancellation is also a new
  identity unless the insurer explicitly reinstates/restores the same term.
  Staff select new business, renewal, or reinstatement and record the
  insurer-issued reference; do not infer continuity from matching customer,
  insurer, asset, policy number, or dates.
- A non-renewed term receives a non-renewal outcome/reason and expires naturally
  on its contractual end date; do not create a cancellation event.
- If another policy replaces it at renewal, the new policy is independent
  New Business. Preserve each insurer-confirmed effective date as-is; do not
  force dates to align or create cross-policy overlap/gap warnings. A customer
  may hold multiple independent policies. Continuity/renewal chains apply only
  to the individual policy.
- Bound means coverage is confirmed. It is not conditional on complete
  financials.
- For New Business and midterm changes, staff use the coverage effective date;
  internal creation/update timestamp records when staff entered the operation.
  Keep both for audit/as-of history, but the normal frontend need not ask staff
  for a separate confirmation date. Renewal insurer agreement selection still
  requires the actual insurer renewal issuance date, even if entered later.
- Cancellation takes effect on its agreed effective date; coverage remains in
  force until then. Financial confirmation may follow.
- A cancellation or other transaction/request can be reversed. Preserve the
  original request/transaction and record the reversal rather than deleting the
  history. A cancellation withdrawn before its effective date is a rescission,
  not reinstatement; coverage remains uninterrupted. Reinstatement is for
  restoring a cancellation that already took effect.
- A processed PCH can be reversed (e.g. a vehicle addition effective March 5
  when the purchase falls through March 6). Reversal restores the prior
  coverage state as though the change never happened; it does not remain in
  force for even one day. Preserve the original and reversal in audit history,
  while the policy coverage projection excludes the reversed change entirely.
- Financial reversal is the exact linked inverse of the original recorded
  premium, insurer gross and allocations, preserving the original agreement/rate
  snapshots. Do not recalculate under current rates. An insurer-documented
  different amount is a separate approved adjustment.
- A term expires at its end date unless a renewal term is actually bound; no
  automatic extension.
- Reinstatement means the insurer restores the same canceled policy/term (for
  example after a missed premium is paid), returning it to in-force status as if
  the cancellation had not ended coverage. Preserve the cancellation and
  reinstatement history.
- Reinstatement may be retroactive when the insurer confirms that effective
  date. Preserve the cancellation and reinstatement events and record a separate
  financial adjustment reversing the insurer-confirmed cancellation amount.
- Each confirmed midterm transaction is retained as an event. Coverage is
  projected from events by effective date; for example, the March 1 coverage
  view can differ from the March 5 view after a PCH is entered on March 5 with
  March 1 effective date. Financials remain explicitly pending until known.
- Before financial reconciliation, staff may correct a transaction in place;
  its current view shows corrected values while an audit trail retains prior
  values, editor, timestamp and reason. After reconciliation, retain the
  original and record a linked, audited correction/reversal.
- A renewal starts with the expiring term's final coverage carried forward as
  the new term's coverage. Staff may amend coverage for the renewal. The old
  term's snapshot remains unchanged; after the new term is bound, subsequent
  changes are separate midterm transactions.
- For a cross-branch renewal, only the approved handoff packet is the source;
  the destination branch verifies/amends coverage and creates its own term
  snapshot without access to the source term.

## 4. Agreement rules established so far

Confirmed:

- New Business insurer agreement selection uses the actual binding date.
  New Business can be bound up to 45 days in advance. Binding December 2
  retains that applicable agreement regardless of later insurer issuance or
  coverage start.
- Renewal insurer agreement selection uses the insurer's actual renewal
  issuance date, not coverage start, receipt date, local processing date, or
  system entry timestamp.
  January 15 renewals issued December 12 and January 2 use the old and successor
  insurer agreements respectively, regardless of when staff enter them.
- This binding/issuance distinction applies only to insurer agreements. The
  earlier term-start selection rule for brokerage/branch and producer agreements
  remains unchanged.
- Record actual insurer issuance separately from the system entry/audit
  timestamp. Example: insurer issuance December 12, backlog entry January 2,
  coverage January 15 still selects the December 12 insurer agreement.
- The contractual basis is fixed for the term and reconsidered at renewal.
- A successor agreement for new term starts does not replace the agreement on an
  existing term, including its later-confirmed pending transactions.
- A fixed agreement may contain different compensation rules per transaction
  type. A producer can earn on new business and receive zero on policy changes.
- Producer and brokerage percentages use insurer gross as their basis; the exact
  branch amount is the remainder after both shares, not a split of a
  producer-reduced amount.
- Approved positive-gross example: $1,000 premium at 15% insurer commission
  gives $150 gross. Brokerage 20% receives $30; producer 60% receives $90;
  branch retains $30.
- An explicit producer zero leaves the remainder with the branch: on $150 gross
  with brokerage 20% and producer 0%, allocations are $30 / $0 / $120.
- Combined brokerage and producer percentages must not exceed 100%. A zero
  branch remainder is allowed; a negative remainder caused by over-allocation
  is not. Chargeback treatment remains a separate unresolved rule.
- Correcting an erroneous agreement requires strong confirmation and impact
  assessment; the correction and recalculation contract is not yet approved.
- Insurer agreements support separate rates for New Business, Renewal, Policy
  Change, Cancellation, and Reinstatement, with a same-rate entry shortcut.
- Each supported transaction type requires an explicit rate (including zero) or
  an explicit not-permitted designation. Incomplete agreements remain drafts.
- Normal contractual changes create effective-dated successor versions of the
  same named agreement. Retain prior versions and prevent overlapping
  applicability within that agreement's version history.
- Enabled branches using brokerage terms use the successor for applicable new
  term starts without re-enabling the named agreement.
- A brokerage successor must also address custom branch agreements as part of
  the change. Custom terms cannot be assumed to continue independently: the
  change may eliminate branch-specific arrangements brokerage-wide. The exact
  choices for each currently custom branch are successor custom terms, brokerage
  terms, or unavailable for new business/renewals. Retaining the same custom
  rates still requires an explicit reviewed choice.
- All required custom-branch decisions must be complete before publishing a
  coordinated brokerage successor. Publish the brokerage and branch decisions
  atomically; an unfinished draft does not extend contractual expiry dates.
- A branch-only negotiated change can have its own dated successor under the
  current brokerage version without creating a brokerage successor. The next
  brokerage successor still requires review of those custom terms.
- The New Business insurer agreement locks at binding, including future-dated
  terms. The Renewal insurer agreement is established by actual insurer renewal
  issuance. Later local entry or financial confirmation does not reselect it.
- Internal agreement selection remains based on term start; handling a future
  internal successor published after advance binding still needs definition.
- An unbound draft with an outdated agreement selection requires review and
  confirmation before binding.
- Binding requires an agreement in place; agreement-pending binding is not
  permitted.
- Both brokerage/branch and producer compensation schedules support independent
  percentages for New Business, Renewal, Policy Change, Cancellation, and
  Reinstatement, with a same-percentage shortcut and no silent type fallback.
- One brokerage/branch split agreement covers all insurers and LOBs for that
  branch; there are no insurer-specific internal split exceptions.
- Producers follow the branch/brokerage compensation structure and do not have
  separate agreements with insurers. Each producer has their own internal
  percentage schedule with the branch, covering all insurers and LOBs.
- A change to the brokerage/branch split requires compatibility validation of
  affected producer schedules. Only incompatible schedules require changes
  before publication; compatible producer schedules continue unchanged.
- Required internal schedules must be complete and applicable, and their
  combined shares compatible, before binding. Missing percentages are not zero;
  explicit zero compensation does not itself prohibit a policy transaction.
- A negative-premium Policy Change calculates commission on that signed premium
  adjustment using the term's agreements. It does not modify the original New
  Business transaction or its commission.
- Approved PCH example: -$100 premium at a term-fixed 15% PCH insurer rate
  gives -$15 gross. With brokerage 20% and producer 60% PCH rates, allocations
  are brokerage -$3, producer -$9, branch -$3. With producer exemption they
  are brokerage -$3, producer $0, branch -$12; original NBS amounts are unchanged.
- Producer agreements may exempt producers from commission chargebacks. The
  branch absorbs the exempted producer amount; the brokerage share is unchanged.
  Configure exemptions separately for each transaction type. An exemption
  prevents the corresponding negative producer commission, not positive earnings.
- Commission calculation is the same whether the producer was already paid.
  Payment status changes settlement/recovery, not the contractual calculation.
- Cancellation is a separate signed premium adjustment using the term-fixed
  Cancellation schedule; prior NBS and PCH transactions stay unchanged.
  Approved example: -$400 premium at 15% gives -$60 gross. At brokerage 20%
  and producer 60%, allocations are -$12 / -$36 / -$12. With producer exemption,
  allocations are -$12 / $0 / -$48.
- Use decimal arithmetic and nearest-cent rounding, with exact halves away from
  zero: $1.005 becomes $1.01; -$1.005 becomes -$1.01.
- Round insurer gross to cents first, then calculate and round brokerage and
  producer shares from recorded gross. The branch receives the remainder so
  recorded allocations sum exactly to gross. Example: $10 gross at 33.33%
  brokerage and 33.33% producer gives $3.33 / $3.33 / $3.34.
- If independent share rounding over-allocates gross, the producer has rounding
  priority: reduce the brokerage share by the over-allocation cent. On $0.01
  gross with 50% / 50% shares, allocations are brokerage $0.00, producer $0.01,
  branch $0.00. Apply symmetrically for negative gross before any producer
  exemption; then zero an exempt negative producer share and assign the resulting
  remainder to the branch.

### Financial confirmation and reconciliation

Confirmed:

- Financial completion occurs once all transaction information, including
  financials, is known. It does not depend on receiving or matching an insurer
  statement.
- Staff explicitly select the expected statement month when entering a policy
  change, New Business, cancellation, or other transaction. It is not necessarily
  the completion month or an already-observed insurer statement period.
- Insurer statements serve reconciliation, not as the gate for completing
  transactions.
- In the Earnings reconciliation workflow, transactions remaining unreconciled
  for the reviewed statement month roll forward to the next expected statement
  month, regardless of the reason. This supersedes clearing the month to null
  as the normal handling of missing transactions.
- Example: an unreconciled March transaction moves to April's expected statement
  period and therefore May's expected payment period. Its amounts and original
  business dates remain unchanged.
- Rollover uses an explicit Finish reconciliation action with preview and
  confirmation; opening Earnings or advancing the calendar does not move data.
- All statements will be available when reconciliation is performed.
- Reconciliation and Finish reconciliation apply to one selected producer/user
  and statement month at a time, across that user's applicable insurers, within
  authorized scope. Do not roll forward another user's transactions.
- Changing expected statement month does not undo financial completion or
  change the term-fixed commission calculation. Distinguish the editable expected
  period from evidence of actual statement inclusion.
- This clarification supersedes the earlier actual-statement-month-only rule;
  it describes the intended continuation of the current transaction workflow.
- Keep agreement-calculated expected commission separate from insurer-reported
  commission. Differences require explicit resolution, not silent rate changes.
- Financial entry mistakes may use audited replacement before payment or
  reconciliation. After either payment or reconciliation, preserve original
  postings and use linked corrective entries.
- Once premium and applicable agreement inputs are known, calculate expected
  commission and its expected allocations without requiring a statement month.
  An unknown premium leaves commission unknown, not zero.
- The earlier proposed separation of completed transactions into "awaiting
  statement" versus "statement-confirmed earnings" is superseded: completion
  does not wait for reconciliation. Incomplete transactions with unknown
  financials remain distinct from completed transactions.
- Statement matching is not evidence of an actual bank payment. These operational
  stages do not by themselves define an accounting revenue-recognition policy.
- An accepted difference between expected and insurer-reported commission is
  handled as an approved adjustment. Retain the expected and reported amounts;
  do not silently change the contractual agreement to fit the statement.
- Apply the same term-fixed transaction split, rounding, and producer chargeback
  rules to the adjustment. Approval is administrator-only, with a required
  reason and audit record.
- Each policy transaction matches one insurer statement in full. Splitting a
  transaction across statement items/months is not required.
- Suggest statement matches, but require staff confirmation before reconciliation;
  ambiguous items must not be silently matched.
- Producers are paid once per month based on statement date; chargebacks follow
  the applicable agreements.
- No manual mark-paid workflow is required. This supersedes the earlier proposal
  to track producer payout settlement: report monthly producer commission rather
  than introducing payout batches, approval, or payment-status tracking.
- Insurer receipt tracking and partial settlement are outside application scope.
- March statement-period commission is paid in April: expected payment month is
  the following calendar month. Show statement and expected payment periods
  distinctly; expected timing does not verify actual bank settlement.

Open: repeated rollover tracking, treatment of any otherwise unassigned
statement periods; confirmed-match period handling and controls; and the detailed
correction/approval contract, including protection boundaries without manual
payment tracking.

Open:

- Meaning of insurer not-permitted for existing-term lifecycle actions.
- Agreement date boundaries, scheduling, and already-created future terms.
- Define actual binding/issuance evidence and corrections. Earlier blanket
  insurer term-start or issuance-date wording is superseded by the New Business
  binding / Renewal insurer-issuance distinction above.
- Agreement eligibility, date boundaries, overlap prevention, and renewal gaps.
- Technical representation of term-fixed agreement versions and evidence.
- Treatment of corrections affecting paid or reconciled financial history.

## 5. Acceptance examples to settle before implementation

These are scenario outlines, not yet executable tests or fully approved outcomes.

| ID | Scenario | Outcome to establish |
|---|---|---|
| BC-01 | The same person participates in two accounts. | Identity reuse, independent roles, and effect of profile edits. |
| BC-02 | A household and a related business need servicing. | When they share an account versus use separate accounts. |
| BC-03 | An account changes servicing agent midterm. | Which assignments change and which contractual recipients remain fixed. |
| BC-04 | New Business binds under agreement A; a successor is published later. | The term retains A; internal agreements are selected by term start and insurer agreement by the New Business binding date. |
| BC-05 | An endorsement binds before premium and statement timing are known. | Coverage is recorded without fabricated financial values; later confirmation uses the original term basis. |
| BC-06 | Producer compensation is positive for NBS and zero for changes. | Zero is applied intentionally, not replaced by a fallback rate. |
| BC-07 | Same-insurer renewal is insurer-issued under successor B; a later local entry follows. | New term selects insurer agreement B by actual issuance date; prior term retains its snapshot. |
| BC-08 | Known premium and rates produce three allocations. | Approved hand-calculated amounts, rounding, and reconciliation to insurer gross. |
| BC-09 | A contractual rate was entered incorrectly. | Preview, approval, correction provenance, and treatment of protected financial history. |
| BC-10 | New Business binds December 2 before a January insurer rate change; insurer issues later. | Retain the December 2 insurer agreement for the term. |
| BC-11 | Two January 15 renewals are insurer-issued December 12 and January 2. | Select insurer agreements using their respective issuance dates, regardless of local entry date. |
| BC-12 | A same-insurer policy term expires, then the customer buys again after a gap. | New policy identity unless the insurer explicitly treats it as renewal or reinstatement. |
| BC-13 | A processed PCH is reversed after the customer cancels the underlying change. | Preserve both events; exclude the PCH from coverage projection and exactly reverse its recorded financials. |

## Delivery order

1. Approve Member/Account definitions and examples BC-01 through BC-03.
2. Approve organization, directory, and appointment rules.
3. Approve policy transitions and term/transaction boundaries.
4. Approve the complete agreement and allocation contract.
5. Implement and test one end-to-end policy workflow.
6. Extend through pending endorsements, cancellation, renewal, and correction.
7. Build reports from the agreed authoritative financial records.

Do not treat this sequence as approval of unresolved rules. Preserve existing
behavior until an intentional change has an approved contract and regression
coverage. Assess migration and historical-data impact before implementation.

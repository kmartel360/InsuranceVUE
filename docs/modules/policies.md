# Policies Module

A "Policy" is an insurance contract belonging to an account. Policies progress through statuses (quote → active → cancelled/expired). Each policy has one or more PolicyEvents which are the transactional ledger (new business, renewal, endorsement, cancellation).

Policies are a **sub-module of Accounts** — there is no standalone policies list page. All policy UI lives as tabs within `AccountDetailPage`.

---

## Data Model

**DB table:** `policy`  
**ORM class:** `models.Policy` — stable renewal-chain identity. Its
`current_term_id` selects a `PolicyTerm`; cached number, company, LOB, status,
branch, and writer are refreshed only from that selected term.

**DB table:** `policy_term`
**ORM class:** `models.PolicyTerm`

Term columns (the source of truth, not identity-cache fields):

| Column | Type | Notes |
|---|---|---|
| `id` | `INTEGER PK` | |
| `policy_id` | `FK → policy` | Stable renewal chain |
| `client_customer_code` | `FK → account` | Owning account |
| `policy_number` | `VARCHAR` | |
| `line_of_business_id` | `FK → LineOfBusiness` | |
| `insurance_company_id` | `FK → InsuranceCompany` | |
| `policy_status` | `VARCHAR` | `pending` (quote) \| `active` \| `cancelled` \| `lapsed` \| `non_renewed` \| `renewed` (superseded by a later term) \| `expired` |
| `start_date`, `expiry_date` | `DATE` | |
| `premium` | `NUMERIC` | Original premium |
| `latest_premium` | `NUMERIC` | Effective-date/ID-ordered transaction projection |
| `billing_type` | `VARCHAR` | `company_bill` \| `agency_bill` |
| `commission_rate` | `NUMERIC` | |
| `commission_agreement_id` | `FK → CommissionCompanyAgreement` | `SET NULL` on agreement delete |
| `is_renewal` | `BOOLEAN` | |
| `version` | `INTEGER` | Optimistic locking |

The shared version mixin now enforces loaded counters in ORM UPDATE/DELETE
predicates and advances them automatically for changed rows. Counters are opaque,
not command counts. Existing chain locks remain necessary for transitions and
uniqueness. Under DR-09, Policy-term `version` is required for term updates,
transactions, insured replacement, deletion and lifecycle actions. Event
responses expose the parent token as `policy_version`; event mutation requests
send that token in `version`. Child-only and bulk mutations explicitly validate
and touch the Policy-term aggregate. Missing/invalid versions return 422 and
stale versions return 409 without applying the command. The frontend preserves
unsaved input on conflict and requires explicit reload/review; it never retries
automatically.

Quote deletion in the Account Quotes tab sends the loaded term version through
`policiesApi.delete`. A missing/invalid loaded version is reported without a
request; failed deletion retains the confirmation and never fetches a fresh
version to retry automatically. Legacy nonpositive term counters require a
separate audited data repair, not bypassing required-version validation.

**DB table:** `policy_transactions`
**ORM class:** `models.PolicyTransaction`

Each row is one transaction on a term (new business, renewal, endorsement,
cancellation, etc.). The `/policy-events` API name and `PolicyEventSchema`
remain compatibility names. Current commission writes use `CommissionAllocation`
rows linked to the transaction.

**DB table:** `policy_insured`  
**ORM class:** `models.PolicyInsured`

Junction between a policy and its named insureds (members with role `named_insured` or `secondary_insured`).

---

## Policy Rewrite Pilot Rollout

The rewrite rollout is controlled separately from the existing policy workflow:

- `account.policy_rewrite_enabled` enrolls an account; it defaults off.
- The editable `system.policy_rewrite.enabled` setting is the global kill switch.
- New enrollment and new Auto quotes require both controls to be enabled.
  Disabling the global switch does not remove existing rewrite quotes or move
  issued rewrite policies back to the legacy workflow.
- Enrollment changes are admin-only, version-checked, and audited.
- The first live slice is Auto new business, in the existing account Quotes tab.
  Legacy quote controls remain unchanged and continue writing only to legacy
  tables.
- Rewrite Auto quote creation and editing open full-page workspaces in an app
  tab, matching the production Auto tab layout: Policy Information, Drivers,
  Vehicles and Coverages. There is no stepper or sequential
  Next/Previous navigation; saving is available from every tab. Saving returns
  to the account Quotes tab; review and issue remain explicit account-tab actions.
  Quote writes use only `policyRewriteApi`, never legacy Auto create/bind APIs.
- Vehicle and driver tabs reuse the same `VehicleCard` and `DriverCard` as Edit
  Assets / Make a Change, including collapsible cards, purchase/use/commercial
  details, lender lookup, licence information and driving-history tables.
  Driver selection uses the production member finder and read-only driving
  history lookup. Selecting a person outside the account requires explicit
  confirmation before an immediate, version-checked account link. Ambiguous
  histories offer a chooser; foreign policy/vehicle/history IDs are not copied.
  Correcting a driver's name or birth date requires an explicit before/after
  confirmation to update the shared member profile. Only explicitly corrected
  fields are sent through the existing version-checked member API; merely
  opening an older quote snapshot does not change the member. Member corrections
  save separately, before the quote, and remain saved if the quote save fails.
  A member conflict stops the quote save, preserves edits and offers an explicit
  member reload/review, never an automatic retry. Prior successful member
  corrections are visibly identified if a later operation fails. Existing issued
  contract snapshots remain unchanged. Other driving details remain contract
  snapshots. Licence classes are G/G1/G2/M1/M2/M.
  Substitution remains unavailable for a new-business quote.
  Extra Trim, Plate, Class Rating and Liability/Collision Star input rows are
  omitted by user choice; existing/imported values are still preserved.
- Policy Information uses the actual `PolicyInformationPanel` in controlled
  draft mode: its Save delegates to the rewrite API, never legacy policy APIs.
  Mailing/risk flags and every address override persist in `policy_information`.
  Review resolves account-derived addresses into its immutable snapshot; issue
  uses that reviewed snapshot even if the account address subsequently changes.
  The insurer agreement selector is always explicit; Statement month and Quote
  notes remain available alongside the production policy fields.
- Coverages reuse the actual production `VehicleCoverageGrid`, not a parallel
  rewrite-specific editor. Coverage status is binary Active checkboxes.
  Production initialization applies: mandatory coverages are included/locked,
  optional coverages unchecked, TPL $2M, DCPD deductible $0, standard Accident
  Benefits, and the same production limits/deductibles and endorsements.
  Leased/financed ownership forces OPCF 5A/23A active. OPCF 43 duration is stored
  in its row's notes. All Perils excludes the individual physical coverages;
  Comprehensive and Specified Perils are mutually exclusive.
  Unknown/missing draft or PDF values receive these defaults with an explicit
  notice, and persist only on Save. Custom numeric amounts and endorsement
  metadata survive adapters; older nested OPCFs migrate to standalone rows
  in-memory. Malformed Accident Benefits are preserved, visibly flagged and
  block saving until explicitly corrected or replaced with standard benefits.
- The company-bill/agency-bill selector is removed from this workspace. New
  quotes omit this optional API input; edits preserve existing compatibility
  metadata without asking the operator for it.
- Applied PDF import reuses the existing **extraction-only**
  `POST /auto-policy/parse-quote` endpoint. Choosing a PDF shows a preview;
  applying it replaces draft vehicles (when extracted), drivers, named-insured selection, premium,
  and the effective date when extracted. Nothing is saved by parsing/applying.
  Missing coverages receive production defaults. Optional waived coverages
  remain excluded; mandatory rules still apply. OPCF 44 uses its standalone
  checkbox row. The per-vehicle PDF import also previews before applying, but
  changes only that vehicle's coverages, rating data and quoted premium.
  Total premium is calculated
  only when every imported vehicle has a premium; otherwise it stays unknown.
  Expiry is not extracted: a default one-year term follows a changed effective
  date, while a custom expiry is retained for operator review. Carrier matching
  never substitutes an ineligible or ambiguous agreement.
- Imported drivers match unique account members by normalized name and
  compatible DOB. Unmatched or ambiguous drivers remain visible and block saving
  until the operator explicitly links an account member or creates and links a
  new one. Member creation uses the existing version-checked member API and
  saves immediately, independently of the unsaved quote; it is never automatic.
  Account-version conflicts preserve the draft and offer an explicit member-list
  reload before the operator reviews and retries; creation is never auto-retried.
  Imported coverage/driver data stays on the draft and is not written to legacy
  Auto tables.
- Frontend routes: `/accounts/:customerCode/policy-rewrite/auto-quotes/new`
  and `/accounts/:customerCode/policy-rewrite/auto-quotes/:quoteId/edit`.
- Rewrite Auto quote create/edit/review/issue requests are account-scoped and
  version-checked. New quotes require an explicit eligible insurer NBS
  agreement plus exactly one applicable NBS brokerage/branch agreement and
  writing-agent agreement on the term start date. The writing agent is copied
  from the account owner, never from the operator.
- Each issued quote gets an immutable contract revision and a separate NBS
  transaction. Issue requires a policy number and a known premium; zero is
  valid. Without a statement month the financial transaction remains pending.
  No rewrite data is dual-written to `policy_term`, `policy_transactions`,
  `auto_policy`, or their legacy coverage tables.
- Home, Commercial, renewal, endorsement, cancellation, reinstatement, and
  migration workflows are not part of this first live slice.

Do not dual-write a policy into both workflows or infer that enrollment migrates
existing policy terms.

**Rewrite Auto tables:**

- `policy_rewrite_quotes` — versioned account-scoped quote/issued-policy
  aggregate with Auto contract data, policy-information addresses and frozen
  NBS agreement basis. Migration `rewrite_quote_ui_001` adds the JSON column;
  existing records backfill to an empty object (account-derived addresses).
- `policy_rewrite_revisions` — immutable review and issue snapshots keyed to
  the quote version.
- `policy_rewrite_transactions` — isolated NBS financial record, pending until
  both premium and statement month are known.

**Rewrite Auto endpoints:**

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/accounts/<code>/policy-rewrite/auto-options?start_date=YYYY-MM-DD` | Eligible insurer agreements for the date |
| `GET` | `/accounts/<code>/policy-rewrite/auto-quotes` | List rewrite quotes and issued policies |
| `POST` | `/accounts/<code>/policy-rewrite/auto-quotes` | Create an enrolled account's Auto quote |
| `GET` | `/accounts/<code>/policy-rewrite/auto-quotes/<id>` | Read one rewrite quote |
| `PUT` | `/accounts/<code>/policy-rewrite/auto-quotes/<id>` | Update an unissued quote with its version |
| `POST` | `/accounts/<code>/policy-rewrite/auto-quotes/<id>/review` | Validate and snapshot the current contract version |
| `POST` | `/accounts/<code>/policy-rewrite/auto-quotes/<id>/issue` | Issue the reviewed quote and create its NBS transaction |

---

## Backend

**Files:**
- `app/api/policy.py` — policy CRUD + quote import
- `app/api/policy_rewrite.py` — isolated Auto rewrite quote lifecycle endpoints
- `app/api/policy_event.py` — event CRUD

**Services:**
- `app/services/policy/policy_lifecycle_service.py` — status transitions (issue, cancel, reinstate, renew)
- `app/services/policy/rewrite_auto_quote_service.py` — pilot gating, strict NBS agreement resolution, and Auto contract validation
- `app/services/policy/policy_event_service.py` — event creation logic
- `app/services/policy/policy_event_handler.py` — post-event side-effects (commission recalc)
- `app/services/policy/policy_edit_service.py` — validated quote inputs and issued metadata edits
- `app/services/policy/history_service.py` — history protection, locking, audit, and term cleanup
- `app/services/policy/ledger_service.py` — commission ledger operations

### Policy endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/policies` | List policies (filter by `customer_code`, `active`, `is_prospect`); always returns a bounded `data` page plus pagination metadata |
| `GET` | `/policies/<id>` | Single policy with events and insureds |
| `POST` | `/policies` | Create policy (starts as quote), optionally with named insureds |
| `PUT` | `/policies/<id>` | Explicit quote/metadata inputs; checks `version` when supplied |
| `POST` | `/policies/<id>/issue` | Issue quote → active policy |
| `POST` | `/policies/<id>/actions` | Policy lifecycle action (cancel, reinstate, renew, reactivate) |
| `GET` | `/policies/<id>/insureds` | List named insureds |
| `PUT` | `/policies/<id>/insureds` | Replace named insured list |
| `POST` | `/accounts/<code>/quotes/import-pdf` | Extract quote from PDF |
| `POST` | `/accounts/<code>/quotes/import` | Create policy from extracted quote |

### Policy event endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/policy-events` | List events (filter by `policy_id`) |
| `POST` | `/policy-events` | Create event manually |
| `PUT` | `/policy-events/<id>` | Edit event, optionally replacing root-event named insureds |
| `DELETE` | `/policy-events/<id>` | Delete event |

---

## Frontend

Policies have no standalone list page — all UI is within `AccountDetailPage`.
The shared `/policies` endpoint defaults to page 1 and the configured default
page size (currently 50, capped at 100). Responses always include `data` and
`pagination`; request `include=events` or `include=client` only when those
relationships are needed. The PrimeVue `policiesApi.list` helper traverses
pages and preserves its `Policy[]` return type for its existing callers.

```
components/accounts/
  ClientPoliciesTab.vue  — active policies tab on AccountDetailPage
  ClientQuotesTab.vue    — quotes (draft/pending policies) tab

components/policies/
  NewPolicyDialog.vue     — create policy / quote
  EditQuoteDialog.vue     — edit a quote before issuing
  IssueQuoteDialog.vue    — issue a quote (sets company, dates, premium)
  PolicyActionDialog.vue  — cancel / reinstate / renew / reactivate
  EditEventDialog.vue     — edit a policy event and its named insureds

services/
  policiesApi.ts  — policy + event API functions
                    (Policy, PolicyEvent, PolicyInsured types imported from
                     accountsApi.ts — kept there to avoid circular deps)
```

---

## Key Workflows

**New policy (quote flow):**  
`NewPolicyDialog` → `POST /policies` (optional `named_insured_ids`) → status is `quote` → appears in Quotes tab
→ `IssueQuoteDialog` → `POST /policies/<id>/issue` → status becomes `active` → moves to Policies tab

When supplied, `named_insured_ids` are validated and linked before the Policy
creation transaction commits; an invalid or missing Member rolls back the quote.
Duplicate active policy numbers return 409. This replaces the former second
insured-replacement request in the creation UI (DR-19).

**Edit event and named insureds:** `EditEventDialog` sends event fields and
optional `member_ids` together to `PUT /policy-events/<id>`. The event update,
financial projection, audit, and named-insured replacement commit or roll back
as one command. A stale `version` returns 409; clients should reload/review
rather than automatically retrying.

**PDF quote import:**  
Upload PDF → `POST /accounts/<code>/quotes/import-pdf` → preview extracted fields  
→ confirm → `POST /accounts/<code>/quotes/import` → creates policy + event

**Policy action (cancel/reinstate/renew):**  
`PolicyActionDialog` → `POST /policies/<id>/actions` with `{ action, effective_date, ... }`  
→ `PolicyLifecycleService` updates status + creates a new event → triggers commission recalc via `PolicyEventHandler`

**Named insureds:**  
Set via `EditEventDialog` → `PUT /policies/<id>/insureds` with `{"member_ids": [1, 2]}`.
Members must already exist in the members table.

### Validated named-insured replacement (2026-11-02)

The actual replacement payload is `{"member_ids": [1, 2]}`. The field is required;
it must contain unique positive JSON integers (not strings/booleans). Every
Member must exist. Invalid shape, duplicate IDs, or any unknown ID returns 422
without changing the original list. An explicit `{"member_ids": []}` clears it.
Successful replacement sets every role to `named_insured`; it does not accept a
per-item secondary-role payload. Existing secondary roles survive rejected writes.

The shared service locks the term and resolved members, validates before deletion,
and records the operator audit in the same transaction. The success response stays
`{"success": true, "count": n, "failed": []}`; there is no partial-success result.
Auto/Home bind use the same service for `named_insured_ids`: omit to preserve,
`[]` to clear, invalid input to reject/roll back the bind. Renewal now uses the
same validated replacement for explicit selection, as documented below.
The standalone insured-replacement endpoint remains available. The create and
root-event edit UI flows now include insured changes in their parent command
(DR-19), so their former cross-request partial-success window is removed.

---

## Commission Integration

Each `PolicyEvent` can generate a `CommissionCalculation` record. The link is:  
`Policy.commission_agreement_id` → `CommissionCompanyAgreement` → rates for the insurer/LOB combination.  
See [commissions module](../COMMISSION_SYSTEM_IMPLEMENTATION.md) for details.

## Schema reconciliation (2026-11-02)

The current model separates the stable `Policy` (`policy`) identity from each
`PolicyTerm` (`policy_term`); legacy API/schema names above still describe term
operations. `PolicyTransaction` (`policy_transactions`) is the canonical event.

Both deployed partial unique indexes are declared on `PolicyTerm`: at most one
active term per identity and at most one active term per policy number globally.
Inactive historical terms remain permitted. The schema reconciliation preserves
these existing rules rather than changing their business scope.

Transaction references from Auto/Home/Commercial change logs, BillingLedger,
and StatementItem use blocking NO ACTION foreign keys. Callers must explicitly
resolve these references before deletion; automatic SET NULL is not the database
policy. Shared history commands now resolve eligible references explicitly.

[schema_index_names_001](../../migrations/versions/schema_index_names_001.py)
renames legacy indexes without rebuilding them or altering data. See the
[verified baseline and tests](../../migrations/baselines/README.md).

## Financial/history command contract

`app/services/policy/history_service.py` centralizes chain-first locks, current-term
checks, financial protection, provenance audit, and term cleanup.

- Unreconciled posted transactions may be edited/deleted. Paid or reconciled
  transactions, statement-linked transactions, reconciled ledger rows, and actual
  cash movements block destructive changes/recalculation (HTTP 400). An unattributed
  cash movement protects the whole term.
- Eligible transaction edits/recalculation replace accruals; deletion removes
  accruals and allocations in the same transaction. Protected references are never
  silently detached. Identity/ownership/type relocation is not an event edit.
- Issue, direct events, actions, and renewal retain writer/branch. Missing writers
  fail instead of receiving an operator/servicer fallback. Transaction processor,
  allocation calculator, and ledger creator record the operator separately.
- Superseded terms reject ordinary metadata, insured, lifecycle, transaction, and
  bound Auto/Home mutations. They remain readable and can receive legitimate
  statement reconciliation/payment records; historical replay never selects them
  as current or refreshes the current identity cache from them.
- Auto/Home event deletion undoes only latest linked coverage changes. Financial-
  only Home logs leave coverage intact. Linked Commercial correction is rejected
  until its undo workflow exists.
- Ordinary/admin/sole-NBS-or-RWL term deletion uses one protected cleanup command.
  It removes ledger impact before transactions, explicitly detaches blocking
  nonfinancial links, and preserves documents, activities, and coverage history.
  Retained standalone coverage becomes a quote. It flushes current-term deletion
  before restoring the immediate chronological predecessor; last-term deletion
  removes the empty identity. Historical-term deletion is rejected even for admins.
- Reversion to quote applies the same financial protection, preserves coverage
  state, audits detached change-log provenance, and clears eligible financial rows.

Payment, statement matching/reconciliation, and reconciliation-checkmark writers
cooperate with these locks. Errors roll back explicitly because the application
also performs request auditing after error responses. See
[PostgreSQL regressions](../../tests/test_financial_history.py).
This does not implement paid-history reversals, global optimistic locking, or
remaining cross-request workflows (DR-19).

## Renewal snapshot contract (DR-07, 2026-11-03)

`PolicyLifecycleService._renew()` and
[`renewal_snapshot_service.py`](../../app/services/policy/renewal_snapshot_service.py)
create an independent snapshot on the new term, within the renewal transaction.
They copy every attached coverage family, not only the LOB's expected family.

| Surface | Carry | Reset / replace |
|---|---|---|
| Term | Account/identity, number, insurer/LOB, writer, servicing agent, branch, billing, mailing/risk flags and overrides | Command dates/premium; new issue timestamp, RWL origin, pending renewal tracking, no prior statement/cancellation state |
| Insureds | Omitted/null selection preserves Member IDs and named/secondary roles | Explicit unique positive integer IDs use validated replacement; `[]` clears; unknown/invalid IDs roll back |
| Commercial | Profile, template ID, specialty configuration, complete deep-copied JSON, all ordered locations, existing draft/confirmed status | New coverage/location IDs, version/timestamps; no change logs |
| Auto shell | Insured/carrier display names, broker metadata, notes | New ID, reciprocal new-term links, new dates/premium, active status, current term owner/insurer/branch |
| Auto assets | Currently non-removed vehicles/drivers; current non-superseded coverage, limits, deductibles, endorsements, driver identity/background and Member links | New row IDs, renewal-inception added dates; no removal/change-log provenance; principal vehicle IDs mapped to the copied vehicles |
| Auto reference data | Vehicle UUID, class/star ratings, quoted vehicle premium (including zero), convictions/claims/lapses | No aging, recalculation, or representation as a fresh carrier quote |
| Home | Shell metadata as for Auto; complete existing detail, mortgagee, coverage, deductibles and deep-copied endorsements | Independent shell/detail IDs and new-term links; no fabricated detail when none existed |

This is the **latest recorded snapshot**, not an as-of reconstruction. Removed
Auto assets and superseded coverages remain only on the source. A principal driver
assignment to a non-current vehicle, ambiguous/shared coverage links, or invalid
insured selection returns a validation error rather than silently dropping data.
Legacy forward-only or reverse-only shell links are supported without relinking
the original shell.

New term financial rows are created only by the RWL financial-confirmation rules.
Prior transactions, allocations, payments, reconciliation, change logs, documents
and generated letters are never copied or rewritten; prior paid history does not
prevent a new renewal.

Renewal shares chain locks with Auto/Home coverage writes. Bound Commercial
coverage creation, relinking, profile/location/specialty edits and change commits
also lock their affected current terms and coverage row, rejecting historical
mutations. Standalone unlinked drafts remain supported. Snapshot failures,
commission failures and audit failures roll back the new term and all children,
including current-term selection. The renewal audit records its source term.

The dialog omits an unchanged insured selection to preserve roles and sends an
explicit empty list after removing every selected insured. It explains that Auto
ratings/quoted premiums are prior-term references.

No schema migration, existing renewal backfill, or historical data repair is
performed. See [renewal regressions](../../tests/test_renewal_snapshots.py).

## Projection and edit contract

The policy view is **latest recorded**, not current-as-of: future-effective
transactions apply as soon as recorded. `PolicyEventHandler.rebuild_policy_state`
uses nondeleted transactions ordered by effective `start_date` (legacy nulls first),
then transaction ID. Processing `transaction_date` does not determine state.
Creation, edit/delete, issue/reversion, renewal, and recalculation use the same
projection and ordered `events_json` cache.

- NBS/RWL/RII/REW replace displayed premium; PCH adds its delta. XLC refund amounts
  affect commission/ledger finances without subtracting from displayed premium.
- XLC cancellation records its effective cancellation date; reinstatement clears it.
  Same-day transactions resolve by ID. Term origin stays NBS/RWL independently of
  restatement/rewrite, and replay never changes `Policy.current_term_id`.
- Generic PUT accepts only `PolicyUpdateSchema` inputs. Derived status, active/
  renewal flags, term origin, latest premium, commission totals, cancellation/
  statement dates, and Account/identity transfers are rejected.
- Quote edits validate branch scope, active writer/branch compatibility, servicing
  brokerage, insurer/LOB/agreement context, billing type, and date order. Existing
  quote NBS inputs and projection are synchronized atomically.
  Deselected agreements are explicitly cleared by quote edit/issue dialogs.
  Changing insurer in the information panel clears stale agreement/rate inputs
  with an explanation; select a matching agreement before issue. Issue validates
  the selected agreement against the insurer/LOB before changing quote state.
- Issued PUT allows number, addresses, servicing agent, and renewal tracking, not
  writer/branch, billing, insurer/LOB, dates, or financial inputs. Metadata remains
  editable with reconciled history and leaves posted transaction snapshots intact.
- Event PUT uses `PolicyEventUpdateSchema`: number, dates, premium, statement month,
  agreement, and notes only. Ownership, type, context, commission rate, and actual
  commission cannot be overridden. Existing financial-history protection still
  applies, and rejected edits roll back before request auditing can commit them.

See [projection/command regressions](../../tests/test_policy_projection.py).
Optional version checks do not constitute global optimistic locking.

## Financial confirmation and zero amounts

`confirmation_service.py` supplies the shared confirmation/readiness rule.
Policy lifecycle and transaction financial confirmation are separate:

- A financial transaction is confirmed only when its policy is issued, its premium
  is known (including explicit zero), and it has a valid `YYYY-MM` statement month.
  `statement_date` and insurer reconciliation are not prerequisites.
- Otherwise it remains pending, with no commission allocations, gross/actual
  commission, or accruals. Unknown premium is null, never an invented zero.
  Quotes remain pending even when premium and month are supplied.
- NRW/LAP confirm immediately on issued terms without financial inputs and never
  create allocations/accruals. XLC/REI retain the financial readiness rule.
- Issue and renewal require known premium; $0 is valid. Issue without a statement
  month is allowed but its NBS remains financially pending. No statement month is
  invented; an existing quote NBS month is retained if no replacement is supplied.
- Supplying missing inputs through event PUT confirms and calculates atomically.
  Confirmed financial inputs cannot be cleared; another known value can correct
  eligible unreconciled/unpaid history. Paid/matched/reconciled protections remain.
- Ledger writes replace eligible transaction accruals rather than append duplicates.
  Retrying confirmation does not duplicate allocations/accruals. Failed calculation
  or audit rolls back transaction, status, projection, allocations, and ledger.
  Direct recalculation rejects incomplete/nonfinancial/quote transactions.
- API event DTOs/cache expose confirmation status. Explicit-zero premiums and
  commissions serialize as zero. Account/renewal projections and Home conversion
  do not fall back from $0 to the original premium. Account financial-history
  transaction rows retain null amounts; numeric aggregates sum known amounts.
  Active-book premium remains distinct from transaction-period totals.

See [confirmation regressions](../../tests/test_transaction_confirmation.py).
These rules apply to commands, not a bulk repair of legacy transaction statuses.

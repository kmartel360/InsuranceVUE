# Commissions Module

The commissions system calculates how income from policy premiums is split between the brokerage, branch, and writing agent. It is one of the most complex domains in the application with three distinct sub-concerns: rate agreements per insurer, split structure definitions, and per-event calculation records.

---

## Data Model

### CommissionCompanyAgreement
The rate an insurer pays for a given line of business.

| Column | Type | Notes |
|---|---|---|
| `id` | `INTEGER PK` | |
| `insurance_company_id` | `FK → InsuranceCompany` | |
| `line_of_business_id` | `FK → LineOfBusiness` | |
| `commission_rate` | `NUMERIC` | Decimal (0.125 = 12.5%) |
| `effective_date` | `DATE` | When this rate takes effect |
| `end_date` | `DATE` | NULL = currently active |
| `transaction_types` | `VARCHAR` | CSV (e.g. `NBS,RWL`); NULL = applies to all types |
| `priority` | `INTEGER` | Higher priority wins when multiple agreements overlap |
| `label`, `notes` | `VARCHAR` | Optional description |

### CommissionStructure
The 3-way percentage split between brokerage, branch, and writing user.

| Column | Notes |
|---|---|
| `brokerage_percentage` + `branch_percentage` + `user_percentage` | Must sum to 100 |
| `transaction_types` | CSV; NULL = all types |
| `effective_date` / `end_date` | Date range this split is valid |
| `user_id` | Optional — scoped to a specific writing agent |
| `branch_id` | Optional — scoped to a specific branch |
| `is_active` | Soft deactivation flag |
| `is_default` | Marks the fallback structure |

### BrokerageBranchAgreement
What percentage of total commission goes to the **brokerage** (vs. the branch) for a given transaction type.

### UserCommissionAgreement
What percentage a specific **writing user** earns within their branch's share for a given transaction type.

### CommissionAllocation (current) / CommissionCalculation (legacy)

The canonical financial record is `PolicyTransaction`; current calculations
write three `CommissionAllocation` rows (brokerage, branch, agent).
`CommissionCalculation` is retained legacy data, not the current write target.
Allocation `calculated_by` is the processing operator, not the commission recipient.

| Column | Notes |
|---|---|
| `policy_event_id` | The event that triggered this calculation |
| `commission_structure_id` | NULL if resolved via `_SyntheticStructure` |
| `premium`, `commission_rate` | Inputs at time of calculation |
| `total_commission`, `brokerage_amount`, `branch_amount`, `user_amount` | Output split |
| `calculated_at`, `calculated_by` | Audit trail |

---

## Calculation Algorithm

`CommissionCalculator.calculate_for_policy_event()` runs 6 steps:

1. Resolve writing user & branch from the policy
2. Look up insurer rate via `CommissionCompanyAgreement` (matched by company + LOB + transaction type + date + priority)
3. `total_commission = premium × rate`
4. Resolve 3-way split via `BrokerageBranchAgreement` → `UserCommissionAgreement`
5. Write immutable `CommissionCalculation` record
6. Update `PolicyEvent.actual_commission` with the user's share

All three agreement tiers are **required** — there is no fallback to defaults. Missing any one raises `CommissionCalculationError`.

---

## Backend

**Aggregator:** `app/api/commissions.py` — registers three sub-blueprints onto `commissions_bp` (url_prefix `/commissions`)

### Structures — `app/api/commission_structures.py`

| Method | Path | Description |
|---|---|---|
| `GET` | `/commissions/structures` | List (filter: `is_active`, `user_id`, `branch_id`, `search`) |
| `GET` | `/commissions/structures/<id>` | Detail + usage stats |
| `POST` | `/commissions/structures` | Create (validates % sum to 100) |
| `PUT` | `/commissions/structures/<id>` | Update |
| `DELETE` | `/commissions/structures/<id>` | Soft-deactivate (`is_active=False`) |
| `POST` | `/commissions/structures/preview` | Preview split without saving |

### Agreements — `app/api/commission_agreements.py`

| Method | Path | Description |
|---|---|---|
| `GET` | `/commissions/agreements` | List (filter: `insurance_company_id`, `lob_id`, `is_active`) |
| `GET` | `/commissions/agreements/<id>` | Detail |
| `POST` | `/commissions/agreements` | Create |
| `PUT` | `/commissions/agreements/<id>` | Update |
| `PUT` | `/commissions/agreements/<id>/end` | Terminate by setting `end_date` |
| `DELETE` | `/commissions/agreements/<id>` | Hard-delete (NULLs FK refs on Policy + PolicyEvent first) |
| `POST` | `/commissions/agreements/conflicts` | Detect overlapping agreements |

### Calculations — `app/api/commission_calculations.py`

| Method | Path | Description |
|---|---|---|
| `POST` | `/commissions/calculate` | Calculate for a single `policy_event_id` |
| `POST` | `/commissions/recalculate` | Bulk recalculate for a date range |
| `GET` | `/commissions/calculations/<id>` | Fetch one audit record |
| `GET` | `/commissions/calculations/by-user/<user_id>` | User commission history + summary |
| `GET` | `/commissions/calculations/by-branch/<branch_id>` | Branch report by period |

**Services:**
- `app/services/commissions/commission_calculator.py` — calculation engine + bulk recalc
- `app/services/commissions/company_agreement_service.py` — agreement CRUD + conflict detection

**Schemas** (all in `app/api/schemas.py`):
`CommissionStructureInputSchema`, `CommissionStructureUpdateSchema`, `CommissionAgreementInputSchema`, `CommissionAgreementUpdateSchema`, `EndAgreementSchema`, `ConflictCheckSchema`, `CalculationRequestSchema`, `RecalculationRequestSchema`, `PreviewCalculationSchema`

---

## Frontend

```
pages/commissions/
  CommissionsPage.vue   — stub; no management UI built yet in PrimeVue frontend

pages/admin/
  InsuranceCompanyDetailPage.vue  — view/create/update company agreements per insurer

components/accounts/
  ClientFinancialsTab.vue  — displays lifetime/new-biz/renewal commission totals per account

components/policies/
  NewPolicyDialog.vue      — selects commission_agreement_id when creating a policy
  EditQuoteDialog.vue      — edits commission_agreement_id on a quote
  IssueQuoteDialog.vue     — sets commission_agreement_id when issuing
  PolicyActionDialog.vue   — sets commission_agreement_id on renewal/change actions

services/
  commissionsApi.ts  — all types (CompanyAgreement, CommissionStructure,
                       CommissionCalculation, StructurePreviewResult, etc.)
                       + full API wrappers for all three sub-modules
```

---

## Key Workflows

**Assign agreement to policy:** Policy dialogs call `commissionsApi.getAgreements({ insurance_company_id, line_of_business_id })` to populate the dropdown, then store `commission_agreement_id` on the policy.

**Calculate commission for an event:** `POST /commissions/calculate` with
`policy_event_id` → `CommissionCalculator.calculate_for_transaction` resolves
rates, replaces the three allocation rows, and updates transaction amounts.
Existing eligible accruals and term commission totals refresh in that transaction.
Writer/branch come from the transaction/term, never the processing operator or
servicing fallback. `user_id` cannot redirect an established writer's commission.
The authenticated operator is recorded independently on allocations, transaction,
and regenerated ledger rows.

Calculation rejects superseded terms and matched/reconciled/paid history,
including statement-linked or cash-backed ledger entries. `force=true` in bulk
recalculation does not bypass this protection. Missing writer/branch context is an
error, not an implicit assignment. Statement matching/reconciliation and payments
use compatible chain locks; closed discrepancy statements cannot be received twice.
An explicit paid-history correction workflow remains separate work.

Financial readiness is shared with policy commands: issued policy, known premium
(including zero), and valid statement month. Unknown or incomplete transactions
remain pending without allocations/accruals; direct calculation rejects them.
NRW/LAP are nonfinancial and never allocate. Confirming missing inputs through
event PUT writes allocations/accruals atomically and repeat requests replace rather
than duplicate those rows. Clearing confirmed premium/month is rejected.
Policy issue/renewal requires known premium; issue without a month can remain
financially pending. See the [policy contract](policies.md#financial-confirmation-and-zero-amounts).

**Bulk recalculate:** `POST /commissions/recalculate` with date range → processes all PolicyEvents in range, skips already-calculated unless `force=true`.

**End a rate agreement:** `PUT /commissions/agreements/<id>/end` — sets `end_date`; existing policies already linked to this agreement keep their `commission_agreement_id` but future lookups will not match the agreement after its end date.

**Conflict detection:** Before creating or updating an agreement, call `POST /commissions/agreements/conflicts` to check for overlapping active agreements (same company + LOB + overlapping date range + overlapping transaction types).

---

## Known Gaps

| Gap | Notes |
|---|---|
| No CommissionsPage UI | `CommissionsPage.vue` is a stub — no structure management or calculation dashboard built in the PrimeVue frontend yet |
| No commission report view | No admin UI for viewing pending/paid commission totals across agents or branches |

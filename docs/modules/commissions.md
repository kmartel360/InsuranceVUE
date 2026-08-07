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

### CommissionCalculation
Immutable audit record created for each PolicyEvent that was commissioned.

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

**Calculate commission for an event:** `POST /commissions/calculate` with `policy_event_id` → `CommissionCalculator` resolves rates, writes a `CommissionCalculation` record, and updates `PolicyEvent.actual_commission`.

**Bulk recalculate:** `POST /commissions/recalculate` with date range → processes all PolicyEvents in range, skips already-calculated unless `force=true`.

**End a rate agreement:** `PUT /commissions/agreements/<id>/end` — sets `end_date`; existing policies already linked to this agreement keep their `commission_agreement_id` but future lookups will not match the agreement after its end date.

**Conflict detection:** Before creating or updating an agreement, call `POST /commissions/agreements/conflicts` to check for overlapping active agreements (same company + LOB + overlapping date range + overlapping transaction types).

---

## Known Gaps

| Gap | Notes |
|---|---|
| No CommissionsPage UI | `CommissionsPage.vue` is a stub — no structure management or calculation dashboard built in the PrimeVue frontend yet |
| No commission report view | No admin UI for viewing pending/paid commission totals across agents or branches |

# Commission System — Technical Reference

This document describes how commissions are computed end-to-end, including data models,
lookup priority rules, split mechanics, and all special cases. It is derived directly
from the source code and is authoritative.

---

## Table of Contents

1. [Overview](#overview)
2. [Data Model](#data-model)
3. [Commission Rate Lookup](#commission-rate-lookup)
4. [Commission Split (Three-Way)](#commission-split-three-way)
5. [Calculation Formula](#calculation-formula)
6. [Step-by-Step Calculation Algorithm](#step-by-step-calculation-algorithm)
7. [Special Cases & Overrides](#special-cases--overrides)
8. [Worked Example](#worked-example)
9. [Agreement Conflict Detection](#agreement-conflict-detection)
10. [Admin Operations](#admin-operations)

---

## Overview

Every `PolicyEvent` (a transaction on a policy — new business, renewal, endorsement, cancellation, etc.)
can generate a `CommissionCalculation` record. The calculation answers three questions:

1. **What rate does the insurer pay the brokerage?** → `CommissionCompanyAgreement`
2. **How is that commission split between brokerage, branch, and agent?** → `CommissionStructure` or dynamic agreements
3. **What dollar amount goes to each party?** → `CommissionCalculation`

---

## Data Model

### Entity Relationships

```
InsuranceCompany ──┐
                   ├── CommissionCompanyAgreement  (rate the insurer pays)
LineOfBusiness ────┘
                            │
                            ▼
PolicyEvent ───────── CommissionCalculation  (audit record of one calculation)
    │                       │
    └── Policy              └── CommissionStructure  (legacy split)
          │
          ├── writing_user_id ──── User
          ├── branch_id ────────── Branch ─── BrokerageBranchAgreement (brokerage/branch split)
          └── insurance_company_id          └── UserCommissionAgreement (agent split)
```

---

### Models Reference

#### `LineOfBusiness` (table: `policy_type`)

| Field | Type | Notes |
|---|---|---|
| `id` | Integer PK | |
| `name` | String(128) | e.g., "Auto", "Home", "Commercial Property" |
| `commission_rate` | Numeric(5,4) | Fallback rate — used only if no `CommissionCompanyAgreement` matches |
| `business_segment` | String(20) | `'personal'` or `'commercial'` |
| `coverage_type` | String(20) | `'auto'`, `'commercial'`, or NULL |
| `is_active` | Boolean | |

---

#### `CommissionCompanyAgreement` (table: `commission_company_agreements`)

The core rate table. Each row defines what rate a specific insurer pays for a specific line of business
within a date window, for specific transaction types.

| Field | Type | Notes |
|---|---|---|
| `id` | Integer PK | |
| `insurance_company_id` | FK → InsuranceCompany | |
| `line_of_business_id` | FK → LineOfBusiness | |
| `commission_rate` | Numeric(5,4) | e.g., `0.1250` = 12.50% |
| `label` | String(100) | Optional descriptor (e.g., "Standard", "Preferred") |
| `transaction_types` | String(100) | CSV of applicable types (e.g., `"NBS,RWL"`); **NULL = all types** |
| `effective_date` | Date | Inclusive — agreement is active on this date |
| `end_date` | Date, nullable | Inclusive — agreement expires on this date; **NULL = ongoing** |
| `priority` | Integer, default 0 | Higher wins when multiple agreements overlap the same window |
| `notes` | Text | |

---

#### `CommissionStructure` (table: `commission_structures`) — Legacy Split

Defines a pre-configured three-way percentage split. The three percentages must sum to 100.

| Field | Type | Notes |
|---|---|---|
| `id` | Integer PK | |
| `code` | String(50), unique | e.g., `"STD_10_25_65"` |
| `name` | String(255) | |
| `brokerage_percentage` | Numeric(5,2) | e.g., `10.00` |
| `branch_percentage` | Numeric(5,2) | e.g., `25.00` |
| `user_percentage` | Numeric(5,2) | e.g., `65.00` |
| `transaction_types` | String(100) | CSV; NULL = all types |
| `user_id` | FK → User, nullable | If set: user-specific structure (highest specificity) |
| `branch_id` | FK → Branch, nullable | If set: branch-specific structure |
| `is_default` | Boolean | Fallback when nothing more specific matches |
| `effective_date`, `end_date` | Date | Date range for applicability |

---

#### `BrokerageBranchAgreement` (table: `brokerage_branch_agreements`) — New-Style

Defines the brokerage's share of gross commission for a specific branch and transaction type.
The branch's share is the remainder: `branch_percentage = 100 − brokerage_percentage`.

| Field | Type | Notes |
|---|---|---|
| `id` | Integer PK | |
| `brokerage_id` | FK → Brokerage | |
| `branch_id` | FK → Branch | |
| `transaction_type` | String(10) | `NBS` or `RWL` only |
| `brokerage_percentage` | Numeric(5,2) | 0–100; brokerage's share |
| `effective_date`, `end_date` | Date | |
| `is_active` | Boolean | |

---

#### `UserCommissionAgreement` (table: `user_commission_agreements`) — New-Style

Defines what percentage of gross commission the individual agent earns.

| Field | Type | Notes |
|---|---|---|
| `id` | Integer PK | |
| `branch_id` | FK → Branch | |
| `user_id` | FK → User | |
| `transaction_type` | String(10) | `NBS` or `RWL` only |
| `user_percentage` | Numeric(5,2) | 0–100 of **total commission** (not of branch's share) |
| `effective_date`, `end_date` | Date | |
| `is_active` | Boolean | |

---

#### `CommissionCalculation` (table: `commission_calculations`)

Immutable ledger entry. One record per calculation. Never updated after creation.

| Field | Type | Notes |
|---|---|---|
| `id` | Integer PK | |
| `policy_event_id` | FK → PolicyEvent | |
| `policy_id` | FK → Policy | Denormalized for reporting |
| `commission_structure_id` | FK → CommissionStructure, nullable | NULL if dynamic/synthetic split |
| `premium` | Numeric(12,2) | Input premium used |
| `commission_rate` | Numeric(5,4) | Rate applied |
| `total_commission` | Numeric(12,2) | `premium × commission_rate` |
| `brokerage_amount` | Numeric(12,2) | |
| `branch_amount` | Numeric(12,2) | |
| `user_amount` | Numeric(12,2) | Agent's earnings — copied to `PolicyEvent.actual_commission` |
| `override_reason` | Text, nullable | Set if manually adjusted |
| `calculated_at` | DateTime | |
| `calculated_by` | FK → User | |
| `notes` | Text | Records which structure/dynamic split was used and why |

---

## Commission Rate Lookup

Given a `PolicyEvent`, the system finds the applicable commission rate using this priority chain:

### Priority 1 — Explicit Agreement Override

If `PolicyEvent.commission_agreement_id` is set (event-level), or if that is NULL and
`Policy.commission_agreement_id` is set (policy-level), use that agreement's rate directly.
No auto-matching is performed.

```
event.commission_agreement_id      ← highest priority (event-level override)
  └── event.policy.commission_agreement_id  ← policy-level override
```

### Priority 2 — Auto-Match by Company + LOB + Type + Date

Find all `CommissionCompanyAgreement` rows where:

```sql
insurance_company_id = <event's company>
AND line_of_business_id = <event's LOB>
AND effective_date <= <transaction_date>
AND (end_date IS NULL OR end_date >= <transaction_date>)
AND (transaction_types IS NULL OR <event.transaction_type> IN transaction_types)
ORDER BY priority DESC, effective_date DESC
LIMIT 1
```

The first row is used. `priority` breaks ties; `effective_date` is a secondary tiebreaker
(more recent = preferred).

### Priority 3 — Line of Business Fallback

If no agreement matches, use `LineOfBusiness.commission_rate` if it is non-NULL.

### Priority 4 — Error

If no rate can be resolved, a `CommissionCalculationError` is raised. No calculation is created.
An admin must configure a `CommissionCompanyAgreement` for this company/LOB combination.

---

## Commission Split (Three-Way)

After the total commission is computed, it is split three ways: **brokerage → branch → agent**.

There are two split systems — the new-style dynamic agreements take precedence.

### New-Style (BrokerageBranchAgreement + UserCommissionAgreement)

Requires both tables to have matching active records for the given branch, user, and transaction type.

```
brokerage_pct  = BrokerageBranchAgreement.brokerage_percentage
user_pct       = UserCommissionAgreement.user_percentage
branch_pct     = 100 − brokerage_pct − user_pct
```

The result is a synthetic split with no `commission_structure_id` (NULL in the audit record).
The `notes` field on `CommissionCalculation` records the derived percentages.

### Legacy (CommissionStructure)

Used when new-style agreements are not present. Lookup priority:

| Priority | Condition |
|---|---|
| 1 | `CommissionStructure.user_id = user_id` (user-specific structure) |
| 2 | `CommissionStructure.branch_id = branch_id` (branch-specific structure) |
| 3 | `CommissionStructure.is_default = True` (global default fallback) |

Each candidate is further filtered by:
- `is_active = True`
- `effective_date ≤ transaction_date`
- `end_date IS NULL OR end_date ≥ transaction_date`
- `transaction_types IS NULL OR origin_type IN transaction_types`

> **Note on `origin_type`:** Endorsements, cancellations, and other derived types
> (PCH, XLC, REI, RII) use the policy's **origin transaction type** (NBS or RWL) for structure
> lookup — not the actual event type. This ensures derived events use the same split as their
> originating transaction.

---

## Calculation Formula

### Core Equations

$$\text{Total Commission} = \text{Premium} \times \text{Commission Rate}$$

$$\text{Brokerage Amount} = \text{Total Commission} \times \frac{\text{Brokerage \%}}{100}$$

$$\text{Branch Amount} = \text{Total Commission} \times \frac{\text{Branch \%}}{100}$$

$$\text{Agent Amount} = \text{Total Commission} \times \frac{\text{Agent \%}}{100}$$

### Constraint

$$\text{Brokerage \%} + \text{Branch \%} + \text{Agent \%} = 100$$

### Data Types

| Field | DB Type | Example |
|---|---|---|
| `premium` | Numeric(12,2) | `2000.00` |
| `commission_rate` | Numeric(5,4) | `0.1250` (= 12.5%) |
| All percentages | Numeric(5,2) | `65.00` (= 65%) |
| All dollar amounts | Numeric(12,2) | `162.50` |

---

## Step-by-Step Calculation Algorithm

**Entry point:** `CommissionCalculator.calculate_for_policy_event(event, user_id, commit=True)`

```
1. RESOLVE USER
   user_id = provided user_id
            OR event.policy.writing_user_id
            OR event.policy.servicing_user_id

2. RESOLVE BRANCH
   branch_id = event.policy.branch_id
   if branch_id is NULL and user_id is set:
       look up UserCommissionAgreement for user → use its branch_id

3. DETERMINE ORIGIN TRANSACTION TYPE (for split lookup)
   ORIGIN_TYPES = {NBS, RWL, REW}
   if event.transaction_type IN ORIGIN_TYPES:
       origin_type = event.transaction_type
   else:
       origin_type = event.policy.term_type
                  OR ('RWL' if event.policy.is_renewal else 'NBS')

4. DETERMINE LOOKUP DATE
   transaction_date = event.transaction_date
                   OR event.start_date
                   OR today()

5. LOOK UP COMMISSION RATE  (see Commission Rate Lookup section)
   explicit = event.commission_agreement_id OR event.policy.commission_agreement_id
   if explicit:
       commission_rate = explicit_agreement.commission_rate
   else:
       auto-match CommissionCompanyAgreement  →  commission_rate
       or fallback to LineOfBusiness.commission_rate
       or raise CommissionCalculationError

6. COMPUTE TOTAL COMMISSION
   premium = event.premium OR 0
   total_commission = premium × commission_rate

7. FIND SPLIT STRUCTURE  (see Commission Split section)
   try NEW-STYLE (BrokerageBranchAgreement + UserCommissionAgreement) first
   fallback to LEGACY CommissionStructure
   →  (brokerage_pct, branch_pct, user_pct)

8. APPLY SPLIT
   brokerage_amount = total_commission × brokerage_pct / 100
   branch_amount    = total_commission × branch_pct    / 100
   user_amount      = total_commission × user_pct      / 100

9. CREATE AUDIT RECORD
   CommissionCalculation(
       policy_event_id, policy_id,
       commission_structure_id,   ← NULL if synthetic/new-style
       premium, commission_rate, total_commission,
       brokerage_amount, branch_amount, user_amount,
       calculated_at, calculated_by,
       notes  ← which structure/dynamic split was used and why
   )

10. LINK TO EVENT
    event.actual_commission         = user_amount
    event.commission_calculation_id = calculation.id
    event.processed_by_user_id      = user_id
    if explicit_agreement_id and not event.commission_agreement_id:
        event.commission_agreement_id = explicit_agreement_id

11. COMMIT (if commit=True)
```

---

## Special Cases & Overrides

### New Business (NBS) vs Renewal (RWL)

`Policy.term_type` is the authoritative field (`'NBS'` or `'RWL'`). The deprecated
`Policy.is_renewal` boolean is only used as a fallback if `term_type` is NULL.

Both `CommissionCompanyAgreement.transaction_types` and `CommissionStructure.transaction_types`
can filter by NBS vs RWL, allowing different rates and splits for new business vs renewals.

### Derived Transaction Types

Endorsements, cancellations, and other mid-term events inherit the origin type for **split lookup only**.
The actual `event.transaction_type` is still used for **rate lookup** (agreement matching).

| Derived Type | Description | Origin for Split |
|---|---|---|
| `PCH` | Policy Change (endorsement) | From `Policy.term_type` |
| `XLC` | Cancellation | From `Policy.term_type` |
| `REI` | Reinstatement | From `Policy.term_type` |
| `RII` | Rider Issue | From `Policy.term_type` |

### Explicit Agreement Override

An admin can pin a specific `CommissionCompanyAgreement` to a policy or event. When set,
this bypasses the auto-match entirely. The explicit agreement ID is recorded in the calculation.

Precedence: `PolicyEvent.commission_agreement_id` > `Policy.commission_agreement_id` > auto-match.

### No Commission (Zero Premium)

If `event.premium` is NULL or 0, `total_commission = 0` and all split amounts are 0.
A `CommissionCalculation` record is still created to document that it was processed.

### No Agreement Found

If neither auto-match nor LOB fallback resolves a rate, a `CommissionCalculationError` is raised.
The error message identifies the company, LOB, and transaction type that failed to match.
No `CommissionCalculation` record is created.

### Manual Override

An admin can manually set `CommissionCalculation.override_reason` to document why an adjustment
was made. The `notes` field is updated with the reason.

---

## Worked Example

**Scenario:** New business auto policy with Intact Insurance; agent at Branch A.

| Field | Value |
|---|---|
| Premium | $2,000.00 |
| InsuranceCompany | Intact Insurance |
| LineOfBusiness | Auto (Personal) |
| transaction_type | NBS |
| transaction_date | 2026-03-15 |
| Writing Agent | Jane (user_id=42) |
| Branch | Branch A (branch_id=7) |
| Brokerage | ABC Brokerage (brokerage_id=1) |

**Step 1 — Rate Lookup:**

Auto-match finds `CommissionCompanyAgreement`:
- Intact Insurance + Auto + effective_date 2025-01-01 + end_date NULL + transaction_types "NBS,RWL" + priority 0
- `commission_rate = 0.1250` (12.50%)

**Step 2 — Total Commission:**

```
$2,000.00 × 0.1250 = $250.00 total commission
```

**Step 3 — Split Lookup:**

New-style agreements found:
- `BrokerageBranchAgreement`: brokerage_id=1, branch_id=7, NBS, brokerage_pct=10.00
- `UserCommissionAgreement`: user_id=42, branch_id=7, NBS, user_pct=65.00
- Derived: branch_pct = 100 − 10 − 65 = 25.00

**Step 4 — Apply Split:**

| Recipient | % | Amount |
|---|---|---|
| ABC Brokerage | 10% | $25.00 |
| Branch A | 25% | $62.50 |
| Jane (agent) | 65% | $162.50 |
| **Total** | **100%** | **$250.00** |

**Step 5 — Persist:**

`CommissionCalculation` created with all values.  
`PolicyEvent.actual_commission = $162.50` (Jane's share).

---

## Agreement Conflict Detection

The system detects when a new `CommissionCompanyAgreement` would overlap an existing one.

Two agreements **conflict** if:

1. Same `insurance_company_id` AND `line_of_business_id`
2. Date ranges overlap: `[A.effective_date, A.end_date] ∩ [B.effective_date, B.end_date] ≠ ∅`
   - NULL `end_date` is treated as "infinity"
3. At least one transaction type is shared (or either/both have NULL = all types)

When a conflict is detected, the API returns HTTP 409 with the list of conflicting agreement IDs.
The admin must resolve the conflict by adjusting dates, transaction types, or priorities before saving.

`priority` does **not** prevent conflicts — it only determines which agreement wins during
calculation. Two agreements with different priorities can still conflict.

---

## Admin Operations

### Create / Update / End Agreements

- **Create:** `POST /api/commissions/agreements` — conflict-checks by default
- **Update:** `PUT /api/commissions/agreements/<id>` — conflict-checks by default
- **End:** `PUT /api/commissions/agreements/<id>/end` — sets `end_date` (soft-terminates)
- **Check conflicts only:** `POST /api/commissions/agreements/conflicts` — dry-run, no save

### Commission Structures (Legacy)

- **List:** `GET /api/commissions/structures`
- **Create:** `POST /api/commissions/structures`
- **Update:** `PUT /api/commissions/structures/<id>`
- **Preview split:** `POST /api/commissions/structures/preview` — compute split for a given premium

### Recalculate

- **Single event:** `POST /api/commissions/calculate` — body: `{ policy_event_id, user_id }`
- **Bulk:** `POST /api/commissions/recalculate` — recalculate multiple events (migration tool)

### Bulk Reassignment (`/api/migration/`)

- `POST /api/migration/assign-user` — reassign writing user on policies
- `POST /api/migration/assign-agreements` — bulk-assign a company agreement to policies
- `POST /api/migration/recalculate-commissions` — recalculate all commissions after bulk changes

# Policy Changes & Premium Reconciliation Design

**Status:** Design Review  
**Date:** 2026-08-29  
**Scope:** Extend PolicyEvent model to support asset-level changes (vehicles, drivers, coverage) with two-stage financial reconciliation.

---

## Overview

Currently, policy changes are **financial-only**: user sets `premium_delta`, `statement_date`, `transaction_date`, and commission rules process immediately.

**New capability:** Support **asset-level changes** (add/remove vehicle, add/remove driver, modify coverage) that can be tracked independently of the financial amount, with two-stage reconciliation:

1. **Immediate stage**: Record structural asset changes + optional premium delta
2. **Reconciliation stage**: Fill in premium delta and statement date once insurer provides it

**Key principle**: Without `premium_delta` and `statement_date`, the event has **no financial ledger entry** → **no commission impact**. This aligns with the `newidea.md` financial ledger architecture.

---

## Data Model Changes

### PolicyEvent Extended Schema

```python
class PolicyEvent(db.Model):
    __tablename__ = "policy_event"
    
    # EXISTING FIELDS (unchanged)
    id = db.Column(db.Integer, primary_key=True)
    policy_id = db.Column(db.Integer, db.ForeignKey("policy.id"), nullable=False, index=True)
    policy_number = db.Column(db.String(64), index=True)
    transaction_type = db.Column(db.String(32))  # 'inception', 'renewal', 'endorsement', 'cancellation', 'non_renewal'
    transaction_date = db.Column(db.Date)  # When the change actually occurred (per audit trail)
    
    # Financial ledger fields (existing, nullable for stage 1 of asset-only changes)
    premium_delta = db.Column(db.Numeric(12, 2), nullable=True)  # Null = awaiting insurer premium
    statement_month = db.Column(db.String(7), index=True)  # YYYY-MM format
    commission_rate = db.Column(db.Numeric(5, 4))
    actual_commission = db.Column(db.Numeric(12, 2))
    
    # Statement reconciliation date (filled in on reconciliation, not transaction_date)
    statement_date = db.Column(db.Date, nullable=True)  # When we received/posted this from insurer statement
    
    # Commission tracking
    commission_calculation_id = db.Column(db.Integer, db.ForeignKey('commission_calculations.id'), nullable=True, index=True)
    commission_agreement_id = db.Column(db.Integer, db.ForeignKey('commission_company_agreements.id', ondelete='SET NULL'), nullable=True)
    
    # Metadata
    branch_id = db.Column(db.Integer, db.ForeignKey('branches.id', ondelete='SET NULL'), nullable=True, index=True)
    writing_user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    processed_by_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    
    created_at = db.Column(db.Date, default=date.today)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today)
    deleted_at = db.Column(db.Date)  # soft-delete
    
    # ===== NEW FIELDS (for asset-level changes) =====
    
    # Structural change data (JSON)
    transaction_data = db.Column(db.JSON, nullable=True)
    # {
    #   "vehicles_added": [
    #     {"vin": "...", "make": "...", "model": "...", "year": 2023}
    #   ],
    #   "vehicles_removed": [
    #     {"vin": "...", "make": "...", "model": "...", "year": 2020}
    #   ],
    #   "drivers_added": [
    #     {"license_number": "...", "first_name": "...", "last_name": "...", "dob": "..."}
    #   ],
    #   "drivers_removed": [
    #     {"license_number": "..."}
    #   ],
    #   "coverage_changes": [
    #     {"action": "added", "coverage_type": "collision", "limit": "500", "deductible": "500"},
    #     {"action": "modified", "coverage_type": "liability", "limit": "100/300/100"}
    #   ]
    # }
    
    # Reconciliation flag: awaiting insurer premium confirmation
    awaiting_premium_confirmation = db.Column(db.Boolean, default=False, nullable=False)
    # True = transaction_data is present but premium_delta is NULL → waiting for insurer statement
    # False = either no asset changes (financial-only) OR premium_delta is filled in
```

### Migration SQL

```sql
ALTER TABLE policy_event ADD COLUMN transaction_data JSON NULL;
ALTER TABLE policy_event ADD COLUMN awaiting_premium_confirmation BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE policy_event MODIFY COLUMN premium_delta DECIMAL(12, 2) NULL;  -- was NOT NULL
ALTER TABLE policy_event MODIFY COLUMN statement_date DATE NULL;  -- new column
```

---

## Three Workflows

### Workflow 1: Financial-Only Change (Legacy, Backward Compatible)

**User action**: Update only the financial impact (premium change, statement date, commission rate).

**Data entry**:
```json
{
  "transaction_type": "policy_change",
  "transaction_date": "2026-08-29",
  "premium_delta": 150.00,
  "statement_date": "2026-08-29",
  "statement_month": "2026-08",
  "commission_rate": 0.125,
  "transaction_data": null,
  "awaiting_premium_confirmation": false
}
```

**Commission impact**: Immediate. Commission ledger entries created using existing rules (BrokerageBranchAgreement + UserCommissionAgreement).

**Reconciliation**: None needed—this is the old behavior.

---

### Workflow 2: Asset + Financial Change (Known Premium)

**User action**: Record structural changes (add vehicle, add driver, modify coverage) AND provide the premium delta.

**Data entry**:
```json
{
  "transaction_type": "policy_change",
  "transaction_date": "2026-08-20",
  "transaction_data": {
    "vehicles_added": [
      {"vin": "5TDJKRFH0LS123456", "make": "Toyota", "model": "Highlander", "year": 2023}
    ],
    "coverage_changes": [
      {"action": "added", "coverage_type": "collision", "deductible": "500"}
    ]
  },
  "premium_delta": 300.00,
  "statement_date": "2026-08-25",
  "statement_month": "2026-08",
  "commission_rate": 0.125,
  "awaiting_premium_confirmation": false
}
```

**Commission impact**: Immediate. Commission ledger entries created using existing rules.

**Audit trail**: Asset changes are captured in `transaction_data` for future reference and certificate generation.

---

### Workflow 3: Asset-Only Change (Awaiting Premium)

**User action**: Record structural changes but leave premium unknown. System marks as "awaiting reconciliation."

**Data entry (Stage 1)**:
```json
{
  "transaction_type": "policy_change",
  "transaction_date": "2026-08-22",
  "transaction_data": {
    "vehicles_removed": [
      {"vin": "2T1FB1E31DC123456", "make": "Toyota", "model": "Corolla", "year": 2018}
    ]
  },
  "premium_delta": null,
  "statement_date": null,
  "statement_month": null,
  "commission_rate": null,
  "awaiting_premium_confirmation": true
}
```

**Commission impact**: **NONE**. No financial ledger entry is created (premium_delta is NULL).

**Later reconciliation (Stage 2)**: Once insurer statement arrives with the premium adjustment:
```json
PUT /policies/{policy_id}/events/{event_id}
{
  "premium_delta": -75.00,  # Removing vehicle reduces premium
  "statement_date": "2026-09-01",
  "statement_month": "2026-09",
  "commission_rate": 0.125,
  "awaiting_premium_confirmation": false
}
```

**Commission impact**: Commission ledger entries created retroactively, using the `statement_date` for reporting purposes.

---

## API Routes

### Create Policy Change

```
POST /api/policies/{policy_id}/changes

Request body:
{
  "transaction_type": "policy_change",  # required
  "transaction_date": "2026-08-29",     # required (when change occurred)
  "transaction_data": {...},             # optional (asset changes)
  "premium_delta": 150.00,              # optional (null = awaiting)
  "statement_date": "2026-08-29",       # optional (null = awaiting)
  "statement_month": "2026-08",         # optional (auto-derived if statement_date provided)
  "commission_rate": 0.125,             # optional (null = awaiting)
  "notes": "Added new vehicle to policy"
}

Response (201):
{
  "id": 12345,
  "policy_id": 999,
  "transaction_type": "policy_change",
  "transaction_date": "2026-08-29",
  "transaction_data": {...},
  "premium_delta": 150.00,
  "awaiting_premium_confirmation": false,
  "statement_date": "2026-08-29",
  "created_at": "2026-08-29"
}
```

### Update Policy Change (Reconciliation)

```
PUT /api/policies/{policy_id}/events/{event_id}

Request body (reconciliation with insurer premium):
{
  "premium_delta": 150.00,        # fill in if was null
  "statement_date": "2026-08-29",
  "statement_month": "2026-08",
  "commission_rate": 0.125
}

Response (200):
{
  "id": 12345,
  "policy_id": 999,
  "awaiting_premium_confirmation": false,
  "premium_delta": 150.00,
  "statement_date": "2026-08-29",
  "updated_at": "2026-08-29T14:30:00Z"
}
```

### List Unreconciled Changes

```
GET /api/policies/events/unreconciled

Query params:
- branch_id: Filter by branch
- writing_user_id: Filter by writing agent
- days_pending: Only show changes pending > N days (e.g. 30)
- transaction_type: Filter by type (e.g. 'policy_change')

Response (200):
{
  "data": [
    {
      "id": 12345,
      "policy_id": 999,
      "policy_number": "POL-2026-00123",
      "account_customer_code": "123456",
      "account_name": "John Doe",
      "transaction_date": "2026-08-22",
      "transaction_data": {
        "vehicles_removed": [...]
      },
      "premium_delta": null,
      "awaiting_premium_confirmation": true,
      "days_pending": 7,
      "created_by_user": "jane.smith@brokerage.com"
    }
  ],
  "total": 15,
  "pending_count": 15
}
```

---

## Frontend: Unreconciled Changes Page

**New page**: `/policies/changes/pending` (or under admin settings).

**Display**:
- Table of all `awaiting_premium_confirmation=TRUE` events
- Columns:
  - Policy # + Account Name
  - Change Date (transaction_date)
  - Change Description (parsed from transaction_data)
  - Status: "Awaiting Premium"
  - Days Pending
  - Action button: "Reconcile"

**Reconciliation UI**:
- Modal opens on "Reconcile" click
- Display change details (vehicle added/removed, coverage changes)
- Input fields: `premium_delta`, `statement_date`, `commission_rate`
- On submit: calls `PUT /api/policies/{id}/events/{id}` → updates event, triggers commission calculation

**Filtering**:
- By branch, user, days pending
- Show total count of pending items

---

## Commission Calculation Integration

### Existing Behavior (Workflows 1 & 2)

When `premium_delta` and `statement_date` are provided, commission is calculated **immediately** using existing rules:

1. Fetch `CommissionCompanyAgreement` matching policy/LOB/transaction_type
2. Calculate carrier commission: `premium_delta × commission_rate`
3. Fetch `BrokerageBranchAgreement` for split (brokerage % vs branch %)
4. Fetch `UserCommissionAgreement` for agent % within branch
5. Create `CommissionCalculation` + ledger entries

### New Behavior (Workflow 3, Reconciliation)

When reconciling (filling in `premium_delta` + `statement_date`):

1. **Existing event check**: Is there already a `CommissionCalculation` linked? If yes, recalculate/update it.
2. **No existing calc**: Trigger commission calculation as above, using the now-populated fields.
3. **Ledger atomicity**: Ensure all three tiers (company agreement, brokerage split, user split) are recalculated together.

**Note**: The `statement_date` (not `transaction_date`) is what goes into the ledger for reporting/monthly statements. This preserves reconciliation timing.

---

## Backward Compatibility

1. **Existing endpoints** (`POST /api/policies/{id}/changes` with financial-only data) continue to work
2. **Existing events** have `transaction_data=NULL` and `awaiting_premium_confirmation=FALSE`
3. **Commission calculation** is unchanged for events with `premium_delta` and `statement_date`
4. **New field defaults** ensure old workflows are unaffected

---

## Document Generator Integration

Policy change documents are generated via `PolicyChangeDocumentService` (mirrors the existing
`AutoChangeDocumentService` in `app/services/auto_policy/change_doc_service.py`).

**Flow:**
1. `PolicyChangeLog` is created with `changes` JSON and `awaiting_premium_confirmation`
2. User clicks "Generate Change Document" → calls `PolicyChangeDocumentService.generate(change_log_id)`
3. Service reads `changes` JSON and resolves human-readable sections:
   - Vehicles added/removed → vehicle details + lienholder
   - Drivers added/removed → driver details
   - Coverage changes → coverage type + limits + deductibles
4. Builds a `.docx` letter using `python-docx`, converts to PDF via LibreOffice
5. Saves as a `Document` record (category: "Policy Change", category ID 18)
6. Links `PolicyChangeLog.change_document_id = document.id`

**Template variables resolved from `PolicyChangeLog.changes`:**
```
{{change_effective_date}}, {{policy_number}}, {{insured_name}}
{{vehicles_added}}, {{vehicles_removed}}
{{drivers_added}}, {{drivers_removed}}
{{coverage_changes}}
{{premium_change}}  ← populated at reconciliation, blank if pending
```

**Future:** Allow admin-uploaded `.docx` templates with these placeholders via the existing
Document Template system (`DocumentTemplate` + `TemplateEngine`) so brokerages can customise
the change letter format without a code change.

---

## Future Enhancements

1. **Auto-calculation of premium delta**: Build rate tables per carrier/LOB to auto-suggest premium on asset changes (e.g., "adding a 2023 Honda typically costs +$15–20/month").
2. **Batch reconciliation**: Upload insurer statement CSV, auto-match and reconcile multiple pending changes.
3. **Change comparison UI**: Show before/after asset state (vehicles, drivers, coverage) for audit.
4. **Policy version snapshots**: Store full `vehicles` + `coverage` snapshot on each event for historical reconstruction.

---

## Implementation Checklist

- [ ] Database migration (add columns, modify constraints)
- [ ] Update `PolicyEvent` model with new fields
- [ ] Update `PolicyEventSchema` in `app/api/schemas.py`
- [ ] Create `POST /api/policies/{id}/changes` endpoint
- [ ] Create `PUT /api/policies/{id}/events/{id}` endpoint
- [ ] Create `GET /api/policies/events/unreconciled` endpoint
- [ ] Update `CommissionCalculator` to handle events with `awaiting_premium_confirmation`
- [ ] Create frontend page for unreconciled changes
- [ ] Add tests for all three workflows
- [ ] Update module documentation: [docs/modules/policies.md](../docs/modules/policies.md)


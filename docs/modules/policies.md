# Policies Module

A "Policy" is an insurance contract belonging to an account. Policies progress through statuses (quote → active → cancelled/expired). Each policy has one or more PolicyEvents which are the transactional ledger (new business, renewal, endorsement, cancellation).

Policies are a **sub-module of Accounts** — there is no standalone policies list page. All policy UI lives as tabs within `AccountDetailPage`.

---

## Data Model

**DB table:** `policy`  
**ORM class:** `models.Policy`

Key columns:

| Column | Type | Notes |
|---|---|---|
| `id` | `INTEGER PK` | |
| `client_customer_code` | `FK → account` | Owning account |
| `policy_number` | `VARCHAR` | |
| `line_of_business_id` | `FK → LineOfBusiness` | |
| `insurance_company_id` | `FK → InsuranceCompany` | |
| `policy_status` | `VARCHAR` | `pending` (quote) \| `active` \| `cancelled` \| `lapsed` \| `non_renewed` \| `renewed` (superseded by a later term) \| `expired` |
| `start_date`, `expiry_date` | `DATE` | |
| `premium` | `NUMERIC` | Original premium |
| `latest_premium` | `NUMERIC` | Computed from most recent event |
| `billing_type` | `VARCHAR` | `direct` \| `agency` |
| `commission_rate` | `NUMERIC` | |
| `commission_agreement_id` | `FK → CommissionCompanyAgreement` | `SET NULL` on agreement delete |
| `is_renewal` | `BOOLEAN` | |
| `version` | `INTEGER` | Optimistic locking |

**DB table:** `policy_event`  
**ORM class:** `models.PolicyEvent`

Each row is one transaction on a policy (new business, renewal, endorsement, cancellation, etc.). Commission calculations reference events.

**DB table:** `policy_insured`  
**ORM class:** `models.PolicyInsured`

Junction between a policy and its named insureds (members with role `named_insured` or `secondary_insured`).

---

## Backend

**Files:**
- `app/api/policy.py` — policy CRUD + quote import
- `app/api/policy_event.py` — event CRUD

**Services:**
- `app/services/policy_lifecycle_service.py` — status transitions (issue, cancel, reinstate, renew)
- `app/services/policy_event_service.py` — event creation logic
- `app/services/policy_event_handler.py` — post-event side-effects (commission recalc)
- `app/services/policy/ledger_service.py` — commission ledger operations

### Policy endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/policies` | List policies (filter by `customer_code`, `active`, `is_prospect`) |
| `GET` | `/policies/<id>` | Single policy with events and insureds |
| `POST` | `/policies` | Create policy (starts as quote) |
| `PUT` | `/policies/<id>` | Update policy fields (requires `version`) |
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
| `PUT` | `/policy-events/<id>` | Edit event |
| `DELETE` | `/policy-events/<id>` | Delete event |

---

## Frontend

Policies have no standalone list page — all UI is within `AccountDetailPage`.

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
`NewPolicyDialog` → `POST /policies` → status is `quote` → appears in Quotes tab  
→ `IssueQuoteDialog` → `POST /policies/<id>/issue` → status becomes `active` → moves to Policies tab

**PDF quote import:**  
Upload PDF → `POST /accounts/<code>/quotes/import-pdf` → preview extracted fields  
→ confirm → `POST /accounts/<code>/quotes/import` → creates policy + event

**Policy action (cancel/reinstate/renew):**  
`PolicyActionDialog` → `POST /policies/<id>/actions` with `{ action, effective_date, ... }`  
→ `PolicyLifecycleService` updates status + creates a new event → triggers commission recalc via `PolicyEventHandler`

**Named insureds:**  
Set via `EditEventDialog` → `PUT /policies/<id>/insureds` with list of `{ member_id, role }`  
Members must already exist in the members table.

---

## Commission Integration

Each `PolicyEvent` can generate a `CommissionCalculation` record. The link is:  
`Policy.commission_agreement_id` → `CommissionCompanyAgreement` → rates for the insurer/LOB combination.  
See [commissions module](../COMMISSION_SYSTEM_IMPLEMENTATION.md) for details.

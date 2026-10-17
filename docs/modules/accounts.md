# Accounts Module

An "Account" is the top-level customer record — a household, business, or individual that holds one or more policies with the brokerage.

---

## Data Model

**DB table:** `account`  
**ORM class:** `models.Account` (alias `models.Client` kept for backward compat)  
**Primary key:** `customer_code` (6-digit numeric string, e.g. `123456`)

Key columns:

| Column | Type | Notes |
|---|---|---|
| `customer_code` | `VARCHAR(6) PK` | Human-readable identifier, brokerage-assigned, exactly 6 digits |
| `customer_type` | `VARCHAR` | `personal` \| `commercial` \| `prospect` |
| `name` | `VARCHAR` | Auto-synced from primary member (no separate `first_name`/`last_name`/`company_name` columns on `Account` itself) |
| `address`, `address1`, `address2`, `city`, `province`, `postal_code` | `VARCHAR` | Auto-synced from primary member |
| `phones`, `emails` | `JSONB` | Array of `{type, value}` objects |
| `writing_user_id` | `FK → User` | Assigned broker |
| `branch_id` | `FK → Branch` | |
| `referral_id` | `FK → Referral` | |
| `active` | `BOOLEAN` | `True` = active; set `False` to mark inactive (there is no `end_date` column) |
| `version` | `INTEGER` | Optimistic locking — always pass current version on PUT |

Related models: `Policy`, `AccountMemberLink`, `Document`, `ClientActivity`, `CommercialApplication`

---

## Backend

**Blueprint:** `api_bp` (registered in `app/api/__init__.py`)  
**File:** `app/api/account.py`

| Method | Path | Description |
|---|---|---|
| `GET` | `/accounts` | Paginated list with filters (`customer_type`, `writing_user_id`, `branch_id`, `active`) |
| `GET` | `/accounts/search` | Full-text search across name, code, phone, email |
| `GET` | `/accounts/generate-code` | Generate next available customer code |
| `GET` | `/accounts/<code>` | Full account detail (includes policies, members) |
| `POST` | `/accounts` | Create account |
| `PUT` | `/accounts/<code>` | Update account (requires `version`) |
| `DELETE` | `/accounts/<code>` | **Hard delete** (not soft — see `design_docs/accounts/ACCOUNTS_MODULE_AUDIT.md` finding #1); fails with a 500 if the account has any policies, since `Policy.client_customer_code` has no `ondelete` rule |
| `POST` | `/accounts/<code>/merge/<src>` | Merge `src` account into `code` |
| `POST` | `/accounts/<code>/change-code` | Rename the customer code |
| `GET` | `/accounts/<code>/financials` | Premium/commission roll-up totals |
| `POST` | `/accounts/<code>/quotes/import-pdf` | Extract quote data from uploaded PDF |
| `POST` | `/accounts/<code>/quotes/import` | Create policy from extracted quote data |

**Schema:** `AccountSchema` in `app/api/schemas.py`

---

## Frontend

```
pages/accounts/
  AccountsPage.vue        — searchable list with "New Account" button
  AccountDetailPage.vue   — tabbed detail (Policies, Quotes, Members, Documents,
                            Activities, Financials, Commercial Apps)

components/accounts/
  ClientFormDialog.vue        — create / edit account form
  ClientEditDrawer.vue        — inline edit drawer on detail page
  ClientMembersCard.vue       — members summary card
  ClientPoliciesTab.vue       — active policies tab
  ClientQuotesTab.vue         — quotes tab
  ClientActivitiesTab.vue     — activities tab
  ClientDocumentsTab.vue      — documents tab
  ClientFinancialsTab.vue     — premium/commission financials tab
  ClientCommercialAppsTab.vue — commercial applications tab
  MergeClientDialog.vue       — merge two accounts
  MemberEditDrawer.vue        — edit member profile from account context
  MemberLinkEditDialog.vue    — edit member↔account link (role, type)
  clientFormPayload.ts        — shared form-to-payload transformer

services/
  accountsApi.ts  — all types (Account, Policy, PolicyEvent, PolicyInsured,
                    AccountMember, and all member types) + account API functions
```

**Router:** `/accounts` → `AccountsPage`, `/accounts/:id` → `AccountDetailPage`

---

## Key Workflows

**Create account:** `ClientFormDialog` → `POST /accounts` → router push to `/accounts/:code`

**Name auto-sync:** When the primary member's name changes, `account.py` calls `_sync_client_name()` and `_sync_client_address()` to keep the account record current.

**Merge:** Two accounts can be merged — policies, policy events, and activities move to the survivor via bulk SQL update; the source account is then hard-deleted. **Member/contact links (`AccountMemberLink`) are NOT re-pointed** and are lost (cascade-deleted) in the process — see `design_docs/accounts/ACCOUNTS_MODULE_AUDIT.md` finding #2.

**Customer code change:** `POST /accounts/<code>/change-code` renames the code and migrates the document directory on disk.

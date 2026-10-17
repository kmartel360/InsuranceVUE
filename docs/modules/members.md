# Members Module

A "Member" is a person or entity that can be linked to one or more accounts as an insured, contact, or named entity. Members are account-independent — the same person (e.g. a spouse) can be linked to multiple accounts.

---

## Data Model

**DB table:** `account_member`  
**ORM class:** `models.AccountMember`

Key columns:

| Column | Type | Notes |
|---|---|---|
| `id` | `INTEGER PK` | |
| `first_name`, `last_name`, `company_name` | `VARCHAR` | |
| `dob` | `DATE` | |
| `phones`, `emails`, `addresses` | `JSONB` | Array of typed entries |
| `google_contact_id` | `FK → GoogleContact` | Optional sync |

`member_type` is **not** a stored column on `account_member` — it's scoped per-account on `account_member_link` (the same person can be `insured` on one account and `contact` on another). `AccountMember.primary_member_type` is a computed property (entity > insured > contact priority across active links) used only when a member-level fallback is needed outside an account context; it defaults to `contact` when there's no active link (e.g. a driver-only member).

**Link table:** `account_member_link` (`models.AccountMemberLink`)  
Joins a member to an account with extra context:

| Column | Notes |
|---|---|
| `customer_code` | FK → account |
| `member_id` | FK → account_member |
| `member_type` | Override type for this account link |
| `relationship` | e.g. `spouse`, `child`, `employee` |
| `is_primary` | Exactly one member per account should be primary |
| `end_date` | NULL = active link |

---

## Backend

**Blueprint:** `member_bp` (registered on `api_bp`)  
**File:** `app/api/account_members.py`

### Global member endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/members/search` | Search members by name, DOB, phone, email |
| `GET` | `/members/audit` | Audit list (missing data, duplicates, no account) |
| `GET` | `/members/<id>` | Full member detail (all linked accounts + policy roles) |
| `PUT` | `/members/<id>` | Update member profile globally |
| `DELETE` | `/members/<id>` | Permanently deletes the member and cascades (removes all account links, policy-insured roles, driver links are nulled). Does **not** block on active links — the frontend shows a confirmation dialog listing the impact instead. |
| `GET` | `/members/<id>/merge-preview/<dup_id>` | Preview field diffs before merge |
| `POST` | `/members/<id>/merge` | Merge duplicate → survivor |
| `GET` | `/member-relationship-types` | Dropdown options for relationship field |
| `POST` | `/member-relationship-types` | Create new relationship type |

### Account-scoped member endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/accounts/<code>/members` | List members linked to an account |
| `POST` | `/accounts/<code>/members` | Link an existing member OR create + link |
| `PUT` | `/accounts/<code>/members/<id>` | Update link (role, relationship) or profile |
| `DELETE` | `/accounts/<code>/members/<id>` | Unlink member from account |

---

## Frontend

```
pages/members/
  MembersPage.vue       — global member search / audit view
  MemberDetailPage.vue  — member profile with all linked accounts + policy roles

components/members/
  MemberFinderDialog.vue      — search-and-select existing member
  MemberProfileEditDialog.vue — edit member profile fields
  MergeMemberDialog.vue       — step-through merge UI (field conflict resolution)

components/accounts/
  ClientMembersCard.vue    — members tab on AccountDetailPage
  MemberEditDrawer.vue     — edit member profile from within an account
  MemberLinkEditDialog.vue — edit the account↔member link (type, relationship)

services/
  membersApi.ts  — member API functions (imports all types from accountsApi.ts)
  accountsApi.ts — all member types live here to avoid circular deps with Policy
```

**Router:** `/members` → `MembersPage`, `/members/:id` → `MemberDetailPage`

---

## Key Workflows

**Link existing member to account:** `MemberFinderDialog` finds member → `POST /accounts/<code>/members` with `{ member_id, member_type, relationship, is_primary }`

**Create new member on account:** Same endpoint, payload omits `member_id` and includes profile fields.

**Primary member sync:** When the `is_primary` member's name or address changes, the account record auto-updates via `_sync_client_name()` / `_sync_client_address()` in `account.py`.

**Merge duplicates:** Navigate to `/members/:survivorId` → Merge button → `MergeMemberDialog` → `GET /members/:id/merge-preview/:dupId` shows field diffs → `POST /members/:id/merge` moves all links and policy roles to survivor.

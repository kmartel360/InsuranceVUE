# Members Module

A "Member" is a person or entity that can be linked to one or more accounts as an insured, contact, or named entity. Members are account-independent — the same person (e.g. a spouse) can be linked to multiple accounts.

---

## Data Model

**DB table:** `account_members`
**ORM class:** `models.AccountMember`

Key columns:

| Column | Type | Notes |
|---|---|---|
| `id` | `INTEGER PK` | |
| `first_name`, `last_name`, `company_name` | `VARCHAR` | |
| `dob` | `DATE` | |
| `phones`, `emails`, `addresses` | `JSONB` | Array of typed entries |
| `google_contact_id` | `FK → GoogleContact` | Optional sync |
| `_version` | `INTEGER NOT NULL` | Opaque ORM counter, exposed as read-only `version` |

`member_type` is **not** a stored column on `account_members` — it's scoped per-account on `account_member_links` (the same person can be `insured` on one account and `contact` on another). `AccountMember.primary_member_type` is a computed property (entity > insured > contact priority across active links) used only when a member-level fallback is needed outside an account context; it defaults to `contact` when there's no active link (e.g. a driver-only member).

**Link table:** `account_member_links` (`models.AccountMemberLink`)
Joins a member to an account with extra context:

| Column | Notes |
|---|---|
| `customer_code` | FK → account |
| `member_id` | FK → account_members |
| `member_type` | Override type for this account link |
| `relationship` | e.g. `spouse`, `child`, `employee` |
| `is_primary` | Optional; at most one active primary per Account/member type |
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
| `DELETE` | `/members/<id>` | Hard-delete only an unreferenced Member; any active/ended Account link, insured role, driver/history or Google reference blocks deletion with 400. |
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

### Policy-role response contract (2026-11-02)

`policy_roles` distinguishes `policy_kind: policy_term | auto_policy`.
`policy_id` is the term ID (null for a standalone Auto shell); `auto_policy_id`
identifies driver roles' Auto shell. `customer_code` and `client_name` can be null
for driver-only members without an Account.

Bound driver roles resolve their linked term for Account, number, LOB, and active
state. Standalone roles use the Auto shell, not PolicyTerm-only relationships.
`removed_date` exposes historical driver removal; a removed driver role is
inactive even when its policy is active. A missing driver role label is serialized
as `driver`. Insured roles keep their term contract and include null Auto/removal
fields. The Member page links driver policies by Auto ID, labels removed roles,
and does not render a link to a null Account.

---

## Key Workflows

**Link existing member to account:** `MemberFinderDialog` finds member → `POST /accounts/<code>/members` with `{ member_id, member_type, relationship, is_primary }`

**Create new member on account:** Same endpoint, payload omits `member_id` and includes profile fields.

**Shared profile sync:** Global, Account-scoped and Google app-side profile edits use
[`member_service.py`](../../app/services/member_service.py). All actively linked
Accounts refresh in the same transaction, including Accounts outside the
initiating screen. Ended-only Accounts and issued driver/document/policy snapshots
are not rewritten.

The Member audit evaluates missing phone, email, and address predicates in
PostgreSQL before counting and applying page limits; linked Google contact data
remains a fallback source. Page summaries load active-link counts and driver-role
flags in bounded batch queries rather than materializing all candidate Members.

### Projection and link interval contract (DR-02/03)

- Personal/prospect names combine all active insured names, primary first then
  oldest link. Commercial names use the primary entity or oldest active entity
  fallback. If no defining links remain, retain the Account name; if defining
  links remain but none has a usable name, reject the mutation with 422.
- Personal/prospect addresses use the primary insured only. Commercial addresses
  use the same entity as the name. Select that Member's marked primary address,
  otherwise its first address. Missing/blank individual fields clear the Account
  field; no addresses clears all derived fields. Invalid projection-required
  address structure/types fail explicitly with 422.
- Removing the last eligible address-source link, changing its role or changing
  Account type clears the previously derived address. Independent Account
  addresses without a Member source survive unrelated profile/contact edits.
  Account phones/emails remain independent.
- Direct differing edits of currently Member-derived Account name/address fields
  return 422; unchanged form round-trips remain valid.
- A new primary demotes other active primaries of that Account/member type.
  Removing a primary does not auto-promote another link. Commercial oldest-entity
  fallback still applies without a primary.
- Unlink ends the current interval. Relink always creates a new row; original
  IDs, creation dates and end dates remain history. Duplicate active pairs return
  409. Current-interval role/relationship/primary changes are audited.
- Accounts lock in code order before Members in ID order. Profile/link mutation,
  projection and operator audit commit together, with explicit rollback on
  failure. Changed projections increment Account versions once; an unchanged
  projection does not increment them.
- Member-derived account name changes rename/merge the current account document
  folder after the account transaction commits, updating document and archived
  email paths. An error explicitly reports that the account change was saved
  but folder synchronization failed. Existing misclassified members and older
  split folders are not automatically repaired. Durable primary/contact
  constraints remain DR-14 work.

### Concurrency contract (DR-09, implemented locally)

Member profiles now use the shared mapper version predicate: stale ORM updates
and deletes fail rather than overwriting a concurrent change. The
[`member_version_001` migration](../../migrations/versions/member_version_001.py)
initializes existing counters to 1 without rewriting profiles or relationships.
It was tested only on disposable PostgreSQL; deployment must apply it before
running the updated model.

Global profile changes and Member deletion require the current Member `version`.
Scoped profile changes require `member_version`; scoped link changes require
`account_version`; a combined change requires both. Member merges require
versions for the survivor and duplicate, and Account link mutations use the
Account version. Missing/invalid tokens return 422; stale tokens return 409
without mutation.

The shared Google Contact sync dialog sends `app.member_version` from its loaded
Member for app-only and bidirectional updates. Legacy Account-only links use
`app.account_version` only when there is no source Member. Google-only updates
do not require an app version. A conflict keeps the dialog and unsaved input open;
reopen it to reload and review before retrying.

The frontend uses returned tokens and does not retry conflicts. It preserves
unsaved input and requires the user to reload/review before reapplying. Mapper
conflicts explicitly roll back and return 409. The migration and rollout were
validated locally against disposable PostgreSQL only; apply the migration before
deploying the updated model.

**Merge duplicates:** Navigate to `/members/:survivorId` → Merge button → `MergeMemberDialog` → `GET /members/:id/merge-preview/:dupId` shows field diffs → `POST /members/:id/merge` moves all links and policy roles to survivor.

### Contact-preserving merge (2026-11-02)

The preview adds `contact_merge` groups (`field`, merged `entries`,
`primary_indices`, `requires_primary_choice`) and a `preview_token`.
Phones, emails, and addresses retain every distinct entry in survivor-first order
(a selected primary phone/email moves first for existing list consumers);
only structurally identical entries are deduplicated. Labels/extensions and other
metadata are not discarded through phone/address normalization.

The command accepts:

```json
{
  "duplicate_id": 42,
  "overrides": {"last_name": "Chosen name"},
  "primary_choices": {"addresses": 1},
  "preview_token": "<64-character fingerprint from preview>"
}
```

`primary_choices` indexes refer to the merged entries shown in that exact preview.
Competing primary entries require an explicit choice (422 otherwise); neither
value is dropped. Existing `is_primary` flags are updated, and a displaced
`type: "primary"` phone/email becomes `type: "other"`; its original metadata is
recorded in the audit. Selecting a work/mobile entry keeps that label and marks
it `is_primary: true` rather than overwriting its label. A choice requires a preview token. A stale token returns
400 and requires reviewing a new preview. The UI disables Merge until choices
are complete and reloads the preview after a rejected command.

Scalar overrides remain limited to company/name/DOB/notes fields and use the
Member schema. Invalid payloads or malformed stored contact arrays fail before
mutation. Contact preservation does not imply automatic scalar-field merging.

Account links retain existing collision behavior: survivor active links win,
overlapping duplicate links move as ended history. Policy-insured collisions
keep the survivor's role (preview warns about a differing role); all original
role/link records are audited. Active and historical Auto drivers are reassigned
without changing their independently stored identity or change-log snapshots.
All Google Contact reverse matches are reassigned; the survivor's preferred
Google link wins when both exist.

Related Accounts lock first in code order, then Members in ID order, then child
rows. A link added during lock acquisition causes a retryable changed-preview
response rather than acquiring out-of-order locks. Profile changes, reference
transfers, Account projection sync, duplicate deletion, and operator audit commit
together. Failures explicitly roll back. Stored document paths stay unchanged;
merge does not invoke a best-effort post-commit directory rename.

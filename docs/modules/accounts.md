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
| `name` | `VARCHAR` | Derived from active insureds or selected Commercial entity; independent when no defining links exist |
| `address1`, `address2`, `city`, `province`, `postal_code` | `VARCHAR` | Derived from primary insured/selected entity when a source exists |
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
| `POST` | `/accounts` | Create account, optionally with initial Members |
| `PUT` | `/accounts/<code>` | Update account (requires `version`) |
| `DELETE` | `/accounts/<code>` | **Hard delete** (not soft — see `design_docs/accounts/ACCOUNTS_MODULE_AUDIT.md` finding #1); fails with a 500 if the account has any policies, since `Policy.client_customer_code` has no `ondelete` rule |
| `POST` | `/accounts/<code>/merge/<src>` | Merge `src` account into `code` |
| `POST` | `/accounts/<code>/change-code` | Rename the customer code |
| `GET` | `/accounts/<code>/financials` | Premium/commission roll-up totals |
| `POST` | `/accounts/<code>/quotes/import-pdf` | Extract quote data from uploaded PDF |
| `POST` | `/accounts/<code>/quotes/import` | Create policy from extracted quote data |
| `POST` | `/prospects/import-auto-quote` | Atomically create/link an Auto quote's prospect, Members, and policy records |

**Schema:** `AccountSchema` in `app/api/schemas.py`

### Creation and detail safety (2026-11-02)

- Creation resolves an active owning branch (explicit or creator's default),
  derives its brokerage, and defaults the writing user to the creator. Explicit
  assignments must be valid and within the creator's Account scope; other writing
  users must be active and belong to that branch. Invalid/ambiguous ownership
  returns 422 without saving the Account. A missing default branch requires an
  explicit selection, supported by the creation dialog.
- Duplicate customer-code creation returns 409 without changing the existing row.
- `GET /accounts/<code>` includes notes, assignment, follow-up date, solicitation
  preference, estimated premium, and conversion metadata needed for edit round-
  trips. The list projection remains lightweight.
- Policy summaries are included only when requested. Their event history is
  omitted unless `include=events` is also present; list endpoints batch-load
  commercial-coverage flags and policy relationships rather than querying once
  per term.
- Ownership resolution and its operator audit are in the creation transaction.
  Existing unowned Accounts are not automatically repaired. Generic ownership
  transfers use the same branch/writer consistency and Account-scope checks.

### Prospect ownership follow-up (2026-11-03)

- `POST /prospects` creates an Account too. It now uses the same ownership
  resolver and transactional operator audit as `POST /accounts`; previously it
  saved nullable assignments directly, bypassing defaults and consistency checks.
- Prospect `assigned_user_id` is an alias for `writing_user_id`. IDs use the
  Account schema's strict positive-integer validation; conflicting aliases
  return 422 instead of silently choosing a writer.
- Ownership changes through either `PUT /accounts/<code>` or
  `PUT /prospects/<code>` must leave a complete, active, in-scope assignment.
  Clearing assigned fields or mixing unrelated branch/brokerage/writer IDs
  returns 422 without partial updates. Ownership audits commit with the update.
- Unrelated edits and unchanged legacy NULL ownership are preserved; editing an
  old Account does not silently assign the current operator as its writer.
  Repairing legacy ownership requires an explicit complete assignment.
- Nullable ownership FKs still use `ON DELETE SET NULL`; imports, direct SQL,
  or deletion of referenced organization/user records can leave gaps independently
  of these HTTP safeguards. These changes do not backfill production data.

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

pages/prospects/
  ProspectsPage.vue                 — prospect pipeline and Auto PDF import entry point
  ProspectAutoQuoteIntakePage.vue   — account and Member resolution for Auto quote PDFs

services/
  accountsApi.ts  — all types (Account, Policy, PolicyEvent, PolicyInsured,
                    AccountMember, and all member types) + account API functions
```

**Router:** `/accounts` → `AccountsPage`, `/accounts/:id` → `AccountDetailPage`

---

## Key Workflows

**Standard New Quote:** the account action opens a dialog containing only the
Line of Business selector. Selecting Auto opens the standard Auto tabbed workspace
(Policy Information, Drivers, Vehicles & Coverages), shared with Edit Assets via
`AutoPolicyWorkspace.vue`. It is not the policy-rewrite pilot and does not change
pilot enrollment or storage. Insurer, agreement, quote number, dates, premium,
named insureds, and addresses are completed on Policy Information. Driver and
vehicle edits stay in memory until Save Quote. Saving uses the existing policies
API followed by the standard Auto assets API. If assets fail after the policy
is created, the workspace keeps the created policy ID, locks already-saved policy
information, and permits an explicit assets retry without creating another quote.
Returning after save/cancel resets this cached workspace for the next new quote.
Other LOBs are not interpreted as Auto; their existing quote-information flow is
unchanged. Billing Type retirement is handled separately, not by this workflow.

**Create account:** `ClientFormDialog` → `POST /accounts` → router push to `/accounts/:code`.
The request may include a `members` array of Member-creation/link commands; the
Account, Member profiles, links, projection updates, and audit are committed
together. A validation or database failure rolls back the full creation.
Reusing an existing customer code returns 409 and does not create additional
Members. This avoids the previous follow-up request sequence that could leave a
partially-created Account (DR-19); it is conflict-safe, but does not yet support
durable idempotency keys that replay the original success response.

**Auto quote PDF intake:** The Prospects page's Import PDF action opens the
Auto-only intake. It parses the PDF with `POST /auto-policy/parse-quote`, searches
for an existing Account, and requires an explicit existing-or-new Member choice
for the named insured and each driver. Saving calls
`POST /prospects/import-auto-quote`; when no Account is selected it creates a
personal prospect, then writes Member links, the unissued PolicyTerm, AutoPolicy
state, named-insured association, and audit records in one database transaction.
Validation or database failure rolls back the complete database operation.
Home quote intake is not part of this flow.

Unknown parser values are accepted as JSON nulls; they do not prevent creating
a prospect or Member. A named insured matching an imported driver resolves to
one Member used for both roles. Carrier detail headers support PDFs with or
without a quote reference. Explicit six-/twelve-month premium labels determine
the imported expiry (clamped to month end); otherwise the intake retains its
one-year default. The displayed premium is the term total, not annualized.
Nested validation failures display their field paths and retain the draft.

Parsed carrier names resolve to an existing InsuranceCompany using a unique
case-insensitive exact match first, then a unique normalized match ignoring
trailing legal/insurance suffixes (for example, CAA Insurance Company → CAA,
JEVCO → Jevco Insurance Company). Ambiguous or partial brand matches are never
assigned automatically. The same resolver serves account PDF preview/import
and prospect quote intake; explicit company IDs still take precedence.

**Member-derived fields:** Shared profile commands refresh every actively linked
Account, not only the initiating Account. See the
[Member projection/link contract](./members.md#projection-and-link-interval-contract-dr-0203).
Differing direct edits to derived name/address fields return 422; unchanged
form values remain accepted. Fields without Member sources and Account
phones/emails remain independently editable. Source field clears and removal of
the last eligible address source clear prior derived addresses.

Account PUT validates dictionary input before mutation and locks the Account
before checking its supplied version. Customer-type changes recompute derived
fields and increment the Account version once. Validation/projection failure
explicitly rolls back. Account creation binds its schema to the canonical
database session explicitly, independent of schema import or prior request order.

The shared version mixin now puts the loaded `_version` in ORM UPDATE/DELETE
predicates and advances it automatically on changed rows. This prevents stale
ORM writes even without a request-level check. Counters are opaque; bulk SQL and
child-only mutations must explicitly enforce and touch their owning aggregate.
Existing Account edits, deletes, code changes, prospect conversion, merges, and
Account-member link mutations require the current Account version. A merge
checks both Accounts. Missing/invalid versions return 422; stale versions return
409 without mutation. Link creation returns the updated `account_version`, which
the frontend uses for the next sequential link. The conflict dialog keeps the
form open with unsaved input; users must explicitly reload/review before
reapplying, and the client never retries automatically. Mapper conflicts also
roll back and return 409. Prospect conversion returns the updated Account
version; the edit drawer uses it for any subsequent update in that save flow.

**Merge:** `POST /accounts/<target>/merge/<source>` transfers the complete Account
reference graph and deletes the source in **one transaction with its operator
audit**. Both Accounts must be in scope; self-merge is rejected. The service in
[`merge_service.py`](../../app/services/merge_service.py) covers policy identities,
terms, transactions, activities, documents (both tables), referrals (both
directions), marketing records, Auto/Home shells, commercial coverage, document
generation references, Google match/candidate strings, and Account link tables.

- `{ "dry_run": true }` returns a preview with counts/sample IDs for every reference
  category, ended/demoted Member link IDs, Google link coalescing, and a
  `preview_token`. The UI submits that token on confirmation. A changed preview
  returns 400 (`Merge preview changed`), not the optimistic-locking 409.
- Source Member links move intact. If both Accounts actively link the same
  Member, the source link moves as end-dated history instead of being deleted.
  The survivor's primary selection wins within each member type; conflicting
  moved links become non-primary. Original metadata remains in the audit.
- Duplicate Google-to-Account junctions coalesce into the target junction; original
  labels and other metadata are audited.
- The target's independent Account fields are retained; Member-derived name and
  address fields refresh from the resulting active links. The source Account's complete fields
  and original affected rows are captured in the merge audit. Policy branch,
  writing/servicing assignments, financial values, and driver/coverage snapshots
  are not changed.
- Document ownership changes, but stored file/PDF paths and physical files do not.
  No filesystem move is attempted as part of the database transaction.
- Account locks are acquired in customer-code order, followed by affected-row
  locks. Audit, deletion, or commit failures roll back every merge mutation.

This repair does not backfill old partial merges or repair unrelated ownership
mismatches. Customer-code renaming remains a separate, older command.
Generic field-boundary restrictions remain DR-10 work: merge row locks do not
give unrelated writers serializable semantics, especially for FK-free legacy
reference strings.

**Customer code change:** `POST /accounts/<code>/change-code` renames the code and migrates the document directory on disk.

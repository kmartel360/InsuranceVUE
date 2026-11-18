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
| `is_test_data` | `BOOLEAN` | Defaults false; dump-only in normal Account commands; explicit admin test designation only |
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
| `DELETE` | `/accounts/<code>` | Soft deactivate; requires the current Account version and leaves related records intact |
| `POST` | `/accounts/<code>/merge/<src>` | Merge `src` account into `code` |
| `POST` | `/accounts/<code>/change-code` | Rename the customer code |
| `GET` | `/accounts/<code>/financials` | Premium/commission roll-up totals |
| `POST` | `/accounts/<code>/quotes/import-pdf` | Extract quote data from uploaded PDF |
| `POST` | `/accounts/<code>/quotes/import` | Create policy from extracted quote data |
| `POST` | `/prospects/import-auto-quote` | Atomically create/link an Auto quote's prospect, Members, and policy records |
| `GET` | `/policy-rewrite/prospects/quote-options` | Rewrite Auto/Home agreements using the selected account or creator's ownership |
| `POST` | `/policy-rewrite/prospects/import-quote` | Atomically create/link a prospect and Members, and save a rewrite Auto/Home draft |
| `GET` | `/prospects` / `/prospects/<code>` | Prospect Account details with lightweight open rewrite quote summaries |
| `GET` | `/prospects/x-dates` | Account-scoped open rewrite drafts by effective date; excludes legacy, issued and withdrawn quotes |
| `POST` | `/prospects/<code>/log-email` | Audit mail-app opening and optionally schedule a next-year Account follow-up without changing quote dates |

**Schema:** `AccountSchema` in `app/api/schemas.py`

### Full fake-test-account reset

This is a separate administrator maintenance command, **not** normal Account
deactivation or a policy lifecycle operation. It intentionally supports deleting
issued legacy and rewrite test policies to repeat import, review and issue tests.
Never use it for real customer data.

1. Deploy migration `test_account_reset_001`. It adds `Account.is_test_data`,
   durable `test_account_resets` cleanup receipts and the disabled-by-default
   boolean System Setting `testing.account_reset_enabled` (category `system`).
   No existing Account is designated as test data.
2. An administrator explicitly enables that setting in System Settings.
3. Open the Account (including a prospect created by PDF intake), then
   **Actions > Advanced > Reset test account**.
4. Type the six-digit Account code to **Mark as fake test data**. This changes
   only its explicit designation. Normal create/update/import commands cannot
   set that flag.
5. Review the separate deletion preview: record counts, file count/bytes and
   preserved shared Member IDs. Type the code again and select
   **Permanently delete test account**. Removing the test designation instead
   also requires the typed code.
6. Successful deletion returns to Clients and removes Account-scoped open tabs
   and its browser recent-client entry. Reimport the same fake PDF to start over.
   Keep the server switch disabled outside controlled testing.

The explicit ownership allowlist removes the Account, account links, legacy
policy identities/terms/transactions, Auto/Home/commercial detail children,
rewrite quotes/review and issue revisions/financial transactions, commission
calculations/allocations/ledger entries, activities, document metadata and
generation logs. Members are removed only if they have no external references.
Historical links and other rewrite current/historical JSON snapshots count as
references. Google-linked Members are preserved; Google contacts, audit logs,
insurers, agreements, templates, categories and shared configuration are retained.

Unexpected external references, contradictory ownership and shared insurer
statement/referral links **refuse** the reset instead of silently cascading.
Legacy Google account-matching references must be unlinked first. The operation
does not delete insurer statements or modify external Google data.

Only exact Account directories below the configured
`documents.client_storage_path` are eligible (`<code>` or `<name>_<code>`,
including old names). Symlinks, external document paths and another record's
shared storage are refused. Original documents and generated PDF versions are
included. The preview fingerprint covers record contents and the file manifest;
changed records/files require an explicit reload and fresh confirmation. The
deletion transaction takes short database write locks, so concurrent work may
briefly wait or cause a retryable refusal. There is no automatic conflict retry.

Database deletion and physical files cannot share a transaction. The database
transaction retains an audit and exact cleanup manifest **before** deleting any
files. A cleanup failure returns HTTP **202**, explicitly stating that the
Account is already deleted and files remain pending. Do not repeat deletion or
reuse its code until cleanup is complete. On the admin Clients page, use
**Check pending test file cleanup > Retry file cleanup**; receipts survive
closing the page and deleting the Account. Changed/replaced files require manual
review and are never silently removed; unknown newly added files prevent an
empty directory from being removed. Failed database transactions leave files
untouched.

| Method | Path (relative to `/api`) | Contract |
|---|---|---|
| `GET` | `/accounts/<code>/test-reset` | Admin, scoped Account; switch/designation/version and deletion preview when eligible |
| `PUT` | `/accounts/<code>/test-reset` | Enabled switch, `version`, typed `confirmation_code`, `is_test_data`; audited designation only |
| `DELETE` | `/accounts/<code>/test-reset` | Enabled switch and test flag, `version`, typed `confirmation_code`, reviewed `preview_token`; full reset |
| `GET` | `/test-account-resets/pending` | Admin recovery list, available even with the reset switch disabled |
| `POST` | `/test-account-resets/<id>/cleanup` | Admin and enabled switch; idempotent retry of the existing manifest, not another deletion |

Implementation: `app/services/test_account_reset_service.py`,
`app/api/test_account_reset.py`, `TestAccountResetDialog.vue`,
`TestAccountCleanupPanel.vue` and `testAccountResetApi.ts`. Reset request schemas
live in `app/api/schemas.py`. Automated coverage includes legacy/rewrite issued
deletion, repeated issue with the same Account code/policy number, shared/historic
Member protection, Google preservation, document versions, stale previews,
reference/path refusal, rollback and durable post-commit cleanup recovery.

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
  AccountDetailPage.vue   — shared Members/contact summary and rewrite-only
                            Policies/Quotes, Activities and Documents tabs

components/accounts/
  ClientFormDialog.vue        — create / edit account form
  ClientEditDrawer.vue        — inline edit drawer on detail page
  ClientMembersCard.vue       — members summary card
  ClientPoliciesTab.vue       — retired legacy component; not mounted
  ClientQuotesTab.vue         — rewrite-only draft/withdrawn quotes and creation
  ClientActivitiesTab.vue     — activities tab
  ClientDocumentsTab.vue      — shared account documents, without legacy policy selectors
  ClientFinancialsTab.vue     — retired legacy financials component; not mounted
  ClientCommercialAppsTab.vue — retired commercial applications component; not mounted
  MergeClientDialog.vue       — merge two accounts
  MemberEditDrawer.vue        — edit member profile from account context
  MemberLinkEditDialog.vue    — edit member↔account link (role, type)
  clientFormPayload.ts        — shared form-to-payload transformer

pages/prospects/
  ProspectsPage.vue                 — prospect pipeline and Auto/Home PDF import entry point
  ProspectAutoQuoteIntakePage.vue   — shared account/Member resolution and rewrite Auto/Home save

services/
  accountsApi.ts  — all types (Account, Policy, PolicyEvent, PolicyInsured,
                    AccountMember, and all member types) + account API functions
```

**Router:** `/accounts` → `AccountsPage`, `/accounts/:id` → `AccountDetailPage`

---

## Key Workflows

**Current quote entry:** Actions → New Policy opens the Quotes tab, which offers
Auto, Home and Commercial creation directly. There is no enrollment mode, legacy
quote table, legacy issue/delete dialog, or on-demand legacy coverage conversion.
Only the global new-quote switch controls availability; existing records remain
accessible while paused. The deactivation warning counts current/upcoming
rewrite policies, not migrated legacy copies.

Account document actions remain available, but no longer offer legacy policy
assignments. Templates that require a policy are generated from the matching
policy/quote workspace instead; the account dialog offers general templates.
Filesystem imports cannot silently inherit a legacy policy suggestion.

The former legacy LOB-selection dialog and standard Auto workspace are no longer
reachable from account actions. Old workspace URLs redirect without interpreting
legacy IDs as rewrite quote IDs.

**Create account:** `ClientFormDialog` → `POST /accounts` → router push to `/accounts/:code`.
The request may include a `members` array of Member-creation/link commands; the
Account, Member profiles, links, projection updates, and audit are committed
together. A validation or database failure rolls back the full creation.
Reusing an existing customer code returns 409 and does not create additional
Members. This avoids the previous follow-up request sequence that could leave a
partially-created Account (DR-19); it is conflict-safe, but does not yet support
durable idempotency keys that replay the original success response.

**Quote PDF intake (rewrite-only):** Prospects → Import PDF opens
`/prospects/import-quote` with an Auto/Home selector. The old
`/prospects/import-auto-quote` frontend URL redirects here.
Parsing uses `POST /policy-rewrite/auto/parse-quote` or
`POST /policy-rewrite/home/parse-quote`. Review the extracted details, search/select
an Account or create a prospect, and explicitly resolve the named insured and
each Auto driver to existing/new Members. Home's current parser does not extract
the applicant's identity; enter or select that person explicitly.

Choose an eligible insurer/LOB/commission agreement from
`GET /policy-rewrite/prospects/quote-options`. Options use the selected Account's
ownership, or the creator's default branch/writer for a new prospect. Missing or
ambiguous agreements/ownership block saving with an explicit error.
`POST /policy-rewrite/prospects/import-quote` saves the personal prospect (when
needed), Member profiles/links, the named-insured snapshot, and the rewrite
Auto/Home draft in one transaction. Auto driver Member IDs are resolved by the
server from the reviewed person keys; Home keeps the imported property and
coverage data in its location contract. Validation, stale profile versions or
database failure rolls everything back. No Policy/PolicyTerm, AutoPolicy,
HomePolicy or legacy financial records are created. Success opens the rewrite
quote editor for further review.

**Prospect pipeline and X-Dates (rewrite-only):** Quote badges, LOB interests,
earliest X-dates, the X-Dates tab, dashboard card and sidebar count use only
`PolicyRewriteQuote.status == 'quote'`. Issued and withdrawn rewrite records and
all legacy Policy/PolicyTerm rows are excluded. Summaries contain rewrite IDs,
versions, contract/coverage types, insurer/LOB names, dates, reference and premium;
they omit full contracts and financial ledgers. Quote links open the appropriate
Auto/Home/Commercial/Form rewrite editor, never a legacy policy route.

X-Dates retain the 14-day overdue grace window and the selected look-ahead
(0–365 days). LOB and prospect-stage filters remain; won/lost prospects are
excluded unless explicitly requested. Account branch/brokerage visibility applies
to the list, including its dashboard/sidebar consumers.

The email dialog opens the local mail app; it does not prove that an email was
sent. It records **Mail app opened**, not **Email sent**. The optional
**Schedule next-year follow-up** sets the shared Account's `follow_up_date` to
one year after the selected draft's start date (February 29 clamps to February
28). It replaces an existing Account follow-up only when explicitly selected;
opting out leaves it unchanged. It does not advance X-Dates, modify quote dates,
re-resolve agreements, invalidate reviews or generate next year's quote.
The follow-up remains visible in the prospect pipeline's Follow-up column.

The log command requires `version` (Account), `quote_id`, `quote_version`,
optional `subject`, and `schedule_follow_up` (default false). Stale versions
return 409; a missing/foreign rewrite quote returns 404; issued/withdrawn quotes
return 409. Legacy `policy_id` / `advance_x_date` payloads are rejected rather
than interpreting a legacy ID as a rewrite ID. Account notes, follow-up and
operator audit commit atomically. Conversion preserves attached rewrite drafts.
Deleting a prospect with any rewrite history returns a clear 409; deactivate
the Account instead of deleting its retained policy history.

Per-account enrollment is retired: existing and newly created Accounts can use
rewrite without an enrollment step. The global new-quote switch remains a pause
control, not a legacy fallback.

Unknown parser values are accepted as JSON nulls; they do not prevent creating
a prospect or Member. A named insured matching an imported driver resolves to
one Member used for both roles. Carrier detail headers support PDFs with or
without a quote reference. Explicit six-/twelve-month premium labels determine
the imported expiry (clamped to month end); otherwise the intake retains its
one-year default. The displayed premium is the term total, not annualized.
Nested validation failures display their field paths and retain the draft.

The rewrite Auto preview includes `applicant_contact` with structured Member phones,
emails and addresses (including a unit/suite line where present). Extraction
reads the applicant header, not brokerage/insurer contact details. Contacts are
prefilled only for the named insured, including when that person is also a
driver; unrelated drivers do not inherit them. New Members save the reviewed,
editable contact arrays in the same transaction. Missing contacts remain empty.

Selecting an existing Member leaves their profile unchanged by default.
Operators can explicitly opt in to adding reviewed contacts after seeing the
current profile. The command then requires `merge_contacts: true` and a current
`member_version`. The append-only merge preserves existing values, ordering and
primary selections, skipping duplicates by normalized phone digits (including
the NANP country prefix), case-insensitive email and structured address.
Additional values never replace an existing primary. These are shared Member
profiles: common Member commands update derived addresses on eligible linked
Accounts and record the operator in audit; Account phones/emails remain separate.
Issued policy snapshots are not modified.

A stale profile returns 409 and rolls back the Account, links, contact additions
and quote together. The UI keeps contact edits but requires an explicit profile
reload, review and renewed merge consent; it does not automatically retry.
Invalid new or stored contact entries return field-level validation errors.
This enhancement is legacy-only; see the
[rewrite cross-impact review](./policy_rewrite_isolation.md#legacy-prospect-applicant-contact-import).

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

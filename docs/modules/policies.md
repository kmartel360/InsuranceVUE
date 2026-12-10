# Policies Module

A "Policy" is an insurance contract belonging to an account. Policies progress through statuses (quote → active → cancelled/expired). Each policy has one or more PolicyEvents which are the transactional ledger (new business, renewal, endorsement, cancellation).

Policies are a **sub-module of Accounts** — there is no standalone policies list page. All policy UI lives as tabs within `AccountDetailPage`.

---

## Data Model

**DB table:** `policy`  
**ORM class:** `models.Policy` — stable renewal-chain identity. Its
`current_term_id` selects a `PolicyTerm`; cached number, company, LOB, status,
branch, and writer are refreshed only from that selected term.

**DB table:** `policy_term`
**ORM class:** `models.PolicyTerm`

Term columns (the source of truth, not identity-cache fields):

| Column | Type | Notes |
|---|---|---|
| `id` | `INTEGER PK` | |
| `policy_id` | `FK → policy` | Stable renewal chain |
| `client_customer_code` | `FK → account` | Owning account |
| `policy_number` | `VARCHAR` | |
| `line_of_business_id` | `FK → LineOfBusiness` | |
| `insurance_company_id` | `FK → InsuranceCompany` | |
| `policy_status` | `VARCHAR` | `pending` (quote) \| `active` \| `cancelled` \| `lapsed` \| `non_renewed` \| `renewed` (superseded by a later term) \| `expired` |
| `start_date`, `expiry_date` | `DATE` | |
| `premium` | `NUMERIC` | Original premium |
| `latest_premium` | `NUMERIC` | Effective-date/ID-ordered transaction projection |
| `commission_rate` | `NUMERIC` | |
| `commission_agreement_id` | `FK → CommissionCompanyAgreement` | `SET NULL` on agreement delete |
| `is_renewal` | `BOOLEAN` | |
| `version` | `INTEGER` | Optimistic locking |

The shared version mixin now enforces loaded counters in ORM UPDATE/DELETE
predicates and advances them automatically for changed rows. Counters are opaque,
not command counts. Existing chain locks remain necessary for transitions and
uniqueness. Under DR-09, Policy-term `version` is required for term updates,
transactions, insured replacement, deletion and lifecycle actions. Event
responses expose the parent token as `policy_version`; event mutation requests
send that token in `version`. Child-only and bulk mutations explicitly validate
and touch the Policy-term aggregate. Missing/invalid versions return 422 and
stale versions return 409 without applying the command. The frontend preserves
unsaved input on conflict and requires explicit reload/review; it never retries
automatically.

Quote deletion in the Account Quotes tab sends the loaded term version through
`policiesApi.delete`. A missing/invalid loaded version is reported without a
request; failed deletion retains the confirmation and never fetches a fresh
version to retry automatically. Legacy nonpositive term counters require a
separate audited data repair, not bypassing required-version validation.

**DB table:** `policy_transactions`
**ORM class:** `models.PolicyTransaction`

Each row is one transaction on a term (new business, renewal, endorsement,
cancellation, etc.). The `/policy-events` API name and `PolicyEventSchema`
remain compatibility names. Current commission writes use `CommissionAllocation`
rows linked to the transaction.

**DB table:** `policy_insured`  
**ORM class:** `models.PolicyInsured`

Junction between a policy and its named insureds (members with role `named_insured` or `secondary_insured`).

---

## Policy Rewrite Default Workflow

**Ownership boundary:** legacy Auto and the rewrite now have separate
implementations. See [Auto rewrite isolation and legacy impact review](policy_rewrite_isolation.md)
for file ownership, shared-service boundaries, and the required impact log for
future legacy changes. Frontend quote entry, prospect Auto/Home PDF intake,
daily policy reporting and account policy/quote tabs now use rewrite exclusively.
Retired workspaces have redirect-only routes and are not imported by the active
router. Shared accounts, Members, agreements and account documents remain.

### Auto Editor Layout

Legacy **Edit Assets** and **Make a Change** combine the former Vehicles and
Coverages tabs into **Vehicles & Coverages**. Each vehicle expands once to show
compact vehicle detail inputs on the left and coverages, endorsements, and
Accident Benefits on the right. The panes stack on narrower screens. All optional
coverage rows remain visible. Add/remove/substitute actions, recorded-value
warnings, catalogue validation, and save/bind behavior are unchanged.

This layout is opt-in through `VehicleCard.compact`, its `coverages` slot, and
`VehicleCoverageGrid.embedded`. The rewrite quote editor now deliberately ports
this presentation through its own components, including embedded per-vehicle
PDF import. It does not import the legacy workspace or save/bind logic.

Account **New Policy** now opens the Quotes tab's Auto/Home/Commercial choices.
The former standard Auto workspace and its legacy policy/assets save sequence
are retired from the frontend. The active quote component has no legacy mode,
conversion action, legacy issue/delete dialog or enrollment client command.

The standard Auto **Drivers** editor uses `DriverCard.compact` in the shared
workspace and Make a Change. Populated compact cards open expanded with the
driver's name in the header. Identity, licence, vehicle assignments and insurance
history use compact inline fields on the left; convictions, claims, licence
suspensions and coverage lapses stay editable on the right. The read-only driver
expansion uses the same grouping with explicit empty-history states. Both layouts
stack below 1280px, and wide history tables scroll within their pane. Other
`DriverCard` consumers retain the default layout and collapse behavior; rewrite
driver components remain independent. Data, member linking and save/bind contracts
are unchanged.

Standard Auto Policy Information uses the shared panel's compact layout in
Edit Assets, Make a Change and policy detail, grouping Policy Details, Named
Insureds and Addresses into white field panels. The insurer's commission
agreement is selectable for the policy's insurer and line of business, and the
effective date filters eligible agreements. Saving a changed selection stores
both the agreement ID and its commission rate on the linked Policy; issue/bind
then uses that saved commission context. Issued terms keep the agreement locked.

### Rollout Controls

Rewrite is the default for every Account. Per-account enrollment and the account
toggle are retired; the old `account.policy_rewrite_enabled` value is retained
for history but no longer gates availability or creation.

- The editable `system.policy_rewrite.enabled` setting pauses new quotes globally.
  Disabling it does not prevent servicing existing rewrite quotes/policies and
  never falls back to legacy creation.
- Account scope, Member authorization, saved agreement eligibility and normal
  validation remain enforced.
- Prospects PDF intake supports Auto/Home through the rewrite parsers and the
  atomic `/policy-rewrite/prospects/import-quote` endpoint. Legacy frontend
  workspaces and quote controls are hidden/redirected.
- Rewrite Auto quote creation and editing open full-page workspaces in an app
  tab, matching the production Auto tab layout: Policy Information, Drivers,
  Vehicles & Coverages. There is no stepper or sequential
  Next/Previous navigation; saving is available from every tab. Saving returns
  to the account Quotes tab; review and issue remain explicit account-tab actions.
  Quote writes use only `policyRewriteApi`, never legacy Auto create/bind APIs.
- The rewrite-owned Policy Information panel uses the compact Policy Details /
  Named Insureds / Addresses layout. Driver cards open expanded with compact
  identity, licence and assignments beside editable history; vehicles show
  compact details beside coverage inputs. Panes stack below 1280px.
- Saved review and issued-contract views use the same presentation vocabulary:
  Policy Information, expandable Drivers, expandable Vehicles & Coverages, and
  a separate Financials tab for issued records. Selecting a different revision
  clears expanded rows. All displayed values come from the selected snapshot;
  no current shared profiles, editor defaults or live rates replace saved data.
  Financial finalization still changes only the issued transaction and version,
  never the snapshot. Policy changes open a separate rewrite-owned workspace;
  cancel and renew controls remain unavailable.
- The saved vehicle tab follows the legacy compact Vehicle / VIN / Use /
  Ownership table and expanded two-column layout: vehicle/purchase details,
  conditional commercial details and saved lender address on the left;
  coverages, endorsements and Accident Benefits on the right. Storage keys and
  empty lender fields are not displayed. Excluded lease/lienholder endorsements
  without notes are omitted for vehicles with no lender and no leased/financed
  ownership; included, unknown or annotated records remain visible. Missing
  coverage stays unrecorded, never defaulted to included or declined. In the
  editor, unset ownership does not automatically expand an empty lender form.
- Vehicle and driver tabs use rewrite-owned copies of `VehicleCard` and
  `DriverCard`, including collapsible cards, purchase/use/commercial
  details, lender lookup, licence information and driving-history tables.
  Driver selection uses the production member finder and read-only driving
  history lookup. Selecting a person outside the account requires explicit
  confirmation before an immediate, version-checked account link. Ambiguous
  histories offer a chooser; foreign policy/vehicle/history IDs are not copied.
  Correcting a driver's name or birth date requires an explicit before/after
  confirmation to update the shared member profile. Only explicitly corrected
  fields are sent through the existing version-checked member API; merely
  opening an older quote snapshot does not change the member. Member corrections
  save separately, before the quote, and remain saved if the quote save fails.
  A member conflict stops the quote save, preserves edits and offers an explicit
  member reload/review, never an automatic retry. Prior successful member
  corrections are visibly identified if a later operation fails. Existing issued
  contract snapshots remain unchanged. Other driving details remain contract
  snapshots. Licence classes are G/G1/G2/M1/M2/M.
  Substitution remains unavailable for a new-business quote.
  Extra Trim, Plate, Class Rating and Liability/Collision Star input rows are
  omitted by user choice; existing/imported values are still preserved.
- Policy Information uses `RewritePolicyInformationPanel` in controlled
  draft mode only: its Save delegates to the rewrite API, never legacy policy APIs.
  Mailing/risk flags and every address override persist in `policy_information`.
  Review resolves account-derived addresses into its immutable snapshot; issue
  uses that reviewed snapshot even if the account address subsequently changes.
  The insurer agreement selector is always explicit; Statement month and Quote
  notes remain available alongside the production policy fields.
- Coverages use `RewriteAutoVehicleCoverageGrid`, an independent copy of the
  previously integrated production editor. Coverage status is binary Active checkboxes.
  Production initialization applies: mandatory coverages are included/locked,
  optional coverages unchecked, TPL $2M, DCPD deductible $0, standard Accident
  Benefits, and the same production limits/deductibles and endorsements.
  Leased/financed ownership forces OPCF 5A/23A active. OPCF 43 duration is stored
  in its row's notes. All Perils excludes the individual physical coverages;
  Comprehensive and Specified Perils are mutually exclusive.
  Unknown/missing draft or PDF values receive these defaults with an explicit
  notice, and persist only on Save. Custom numeric amounts and endorsement
  metadata survive adapters; older nested OPCFs migrate to standalone rows
  in-memory. Malformed Accident Benefits are preserved, visibly flagged and
  block saving until explicitly corrected or replaced with standard benefits.
- Billing type is retired across all policy/quote workspaces, API contracts,
  and renewal copying. Financially ready legacy transactions generate only
  `COMMISSION_EARNED` ledger entries. The removal migration drops the obsolete
  term/quote columns and quote constraint without rewriting historical ledger
  entries, audit data, or reviewed/issued snapshots. Historical migrations and
  the captured schema baseline remain unchanged.
- Rewrite Applied PDF import uses its own **extraction-only**
  `POST /policy-rewrite/auto/parse-quote` endpoint and copied parser services.
  Legacy and prospect intake retain their existing implementations.
  Choosing a PDF shows a preview;
  applying it replaces draft vehicles (when extracted), drivers, named-insured selection, premium,
  and the effective date when extracted. Nothing is saved by parsing/applying.
  Missing coverages receive production defaults. Optional waived coverages
  remain excluded; mandatory rules still apply. OPCF 44 uses its standalone
  checkbox row. The per-vehicle PDF import also previews before applying, but
  changes only that vehicle's coverages, rating data and quoted premium.
  Total premium is calculated
  only when every imported vehicle has a premium; otherwise it stays unknown.
  Expiry is not extracted: a default one-year term follows a changed effective
  date, while a custom expiry is retained for operator review. Carrier matching
  selects a uniquely identified insurer independently of its agreements: multiple
  personal/commercial Auto agreements no longer clear the matched company.
  An agreement is selected only when exactly one eligible match exists; otherwise
  the company remains populated and the operator must choose an eligible agreement.
  Duplicate insurer records with the same carrier name remain an explicit choice.
- Imported drivers match unique account members by normalized name and
  compatible DOB. Unmatched or ambiguous drivers remain visible and block saving
  until the operator explicitly links an account member or creates and links a
  new one. Member creation uses the existing version-checked member API and
  saves immediately, independently of the unsaved quote; it is never automatic.
  Driver-only members are linked as contacts by default; creating a driver,
  including from an unmatched PDF driver, offers an explicit insured account
  role when they are also an account holder.
  Only insured account members and entities are eligible as named insureds.
  Account-version conflicts preserve the draft and offer an explicit member-list
  reload before the operator reviews and retries; creation is never auto-retried.
  Imported coverage/driver data stays on the draft and is not written to legacy
  Auto tables.
- Frontend routes: `/accounts/:customerCode/policy-rewrite/auto-quotes/new`
  and `/accounts/:customerCode/policy-rewrite/auto-quotes/:quoteId/edit`.
  The read-only contract route is
  `/accounts/:customerCode/policy-rewrite/auto-quotes/:quoteId`.
- The account Quotes tab's rewrite policy number and View action open stored
  contract revisions. Successful review opens this same detail page.
  Successful issue switches the account to **Policies**, removing the issued
  record from **Quotes** whether financials are pending or finalized. Both tabs
  and their counts use one account-scoped rewrite list partitioned by recorded
  issuance status, not statement month, coverage dates or financial readiness.
  Issued rewrite records remain separate from legacy policies and expose only
  rewrite contract/financial viewing, not legacy servicing actions. Returning
  from an issued contract opens Policies; returning from a quote opens Quotes.
  Account reactivation reloads records to reflect changes made in other tabs.
  Issue remains an explicit account-tab action; viewing never reviews, issues,
  links Members or writes legacy records.
- Unissued rewrite quotes and renewal drafts can be withdrawn from **Quotes**.
  Withdrawal archives the same record as `withdrawn`, retains its reviews and
  contract snapshots, and keeps it visible in quote history; it does not delete
  the record or create a transaction. Issued rewrite policies cannot be
  withdrawn. The account-scoped command requires the loaded aggregate version;
  conflicts require explicit reload and are never retried automatically.
- Contract detail defaults to the issued revision (latest review for an unissued
  quote). Transaction History appears only on Policy Information and combines
  recorded opening, change and lifecycle transactions, not review-only snapshots
  or drafts. Its columns are Effective Date, Type,
  Premium, Commission, Statement Month and Version (rightmost). The Type column
  labels New Business, Renewal, Policy Change, Change Reversal, Cancellation,
  Cancellation Withdrawal, Change Void, Change Restoration and Adjustment.
  Opening/PCH rows with an issued snapshot open the same detail route with
  `?revision=<id>`; other transaction rows remain visible without a fabricated
  snapshot link/version. Unrecorded versions show `-`. The rows share the account
  ledger builder and use namespaced opening/change/lifecycle IDs;
  reload and browser history preserve the selected revision. Invalid or foreign
  revision IDs show an error instead of substituting the latest snapshot.
  Account Policies' **Change** and Policy Details' **Policy Change** buttons
  both open the focused change workspace with `?action=new`, exposing the
  effective-date/time field at the top and start-draft controls, without a
  history list or preselected saved change. New-mode loads clear prior saved
  selections; explicit saved-draft links remain separate. Navigation alone never
  creates a draft. The normal
  workspace remains available for existing drafts and transaction financials.
  A matching Change Drafts table above Transaction History lists only active
  drafts and provides Open and Withdraw actions. Open uses
  `?change=<id>&action=edit` to load that exact current draft in the change editor;
  invalid/withdrawn links do not select another record, and stale-source drafts
  remain read-only. Draft-table Version is the loaded policy aggregate token.
  Both tables disappear on Drivers, Vehicles and Financials.
  Withdraw requires confirmation and the loaded aggregate version, retains
  the draft and saved reviews with status `withdrawn`, and changes no coverage
  or finances. Conflicts keep the row/dialog and require explicit reload rather
  than automatic retry. Migration `rewrite_change_withdrawal_001` widens the
  status constraint; its downgrade refuses to reactivate withdrawn drafts.
  The change workspace does not repeat draft/history tables; these remain on
  Policy Information in contract detail. It shows the selected saved contract
  in Policy Information, Drivers and Vehicles & Coverages tabs, plus a Changes
  tab for the before/after comparison and Financials when transactions exist.
  Without a selected change it shows the latest saved contract before draft
  creation. Driver grouping/calculations and vehicle panels match contract detail.
  The editing form also includes Changes; save/review returns to that pane.
  Internal vehicle keys are retained for matching but displayed as readable
  year/make/model labels, never as raw Vehicle key rows or assignment suffixes.
  Effective wall times display in 12-hour AM/PM format without a Toronto suffix;
  their underlying timezone interpretation is unchanged. Commission and statement
  month come from each recorded transaction, never a rate calculation. Unknown
  amounts display `-` and financials-pending tags; recorded zero remains $0.00.
  All history reads must have the same loaded policy version. A failed or
  inconsistent history lookup shows an unavailable/reload state rather than a
  partial ledger, while saved-snapshot viewing remains available. Tables scroll
  locally on small screens.
  Old reviews are explicitly labelled, including when
  a newer quote version requires review. Insurer, named insureds, addresses,
  drivers, assignments, history, vehicles, coverage selections and commission
  basis come exclusively from the selected snapshot. No live profile/catalogue
  normalization is applied. Missing historic resolved addresses are reported,
  not reconstructed from the current Account. Business kilometres null displays
  as zero; unknown coverage and premium remain distinct from declined and $0.
  Expanded vehicle details group the left side into Vehicle Details (year/make/
  model and VIN), Ownership (purchase details), Usage (use, annual kilometres,
  commute and business kilometres), and recorded Quoted Premium. Commercial
  details and recorded lender information remain visible when applicable;
  coverages, endorsements and Accident Benefits stay on the right. Missing
  commute values remain visible as a placeholder, not zero. Saved values and
  kilometre units retain their original case.
  The detail page omits the Commission Basis at Review section and the
  reviewed-contract/change-history explanatory banners. Transaction History,
  actionable historical-review warnings and Financials tab remain available.
  Driver headings and identity fields fall back to the selected revision's
  `member_snapshot` only when their top-level saved values are missing. No live
  Member lookup is performed. Expanded drivers use ordered Identity, Licence
  Information, Insurance Information and Vehicle assignments sections; first
  and last name stay adjacent and licence class remains visible. Missing driver
  values display `-`, recorded false displays No, and explicitly empty history
  lists display None. Imported years licensed are preserved, including zero;
  when missing, completed years are derived from G2 to the selected snapshot's
  policy start date. Invalid/future G2 dates remain `-`. This display calculation
  never modifies the saved snapshot. Accident Benefits codes display readable amounts,
  weekly limits and eligibility conditions; missing values remain "Not recorded"
  and unrecognized historic codes remain visible verbatim. Saved commission
  rates are fractions displayed as percentages (0.1250 → 12.5%); split shares
  are already percentage points and are not multiplied. Claim payments display
  as currency, including explicit zero.
- The issued NBS transaction is displayed separately from the contract revision.
  Pending commission amounts remain unknown until a statement month is recorded;
  confirmed zero commissions are valid. Issued is a recorded state, not an
  assertion that a future-dated term is already in force. Missing issued snapshots
  or transactions produce explicit errors. Reads work independently of account
  creation availability and the global new-quote switch, subject to normal Account scope.
- Rewrite Auto quote create/edit/review/issue requests are account-scoped and
  version-checked. New quotes require an explicit eligible insurer NBS
  agreement plus exactly one applicable NBS brokerage/branch agreement and
  writing-agent agreement on the term start date. The writing agent is copied
  from the account owner, never from the operator.
- Each issued quote gets an immutable contract revision and a separate NBS
  transaction. Issue requires a policy number and a known premium; zero is
  valid. The rewrite Issue action first opens a confirmation dialog using the
  current version's saved review, not live profiles or agreement rates.
  Operators must explicitly choose **Leave financials pending** or
  **Finalize financials now**; no option is preselected.
  Pending issues with no transaction statement month or commission amounts,
  even if a month was previously entered on the quote. Finalize requires a
  `YYYY-MM` statement month and uses the reviewed premium and saved agreements.
  The premium cannot be changed in this dialog; cancel, edit and re-review
  incorrect contract details before issue.
  Issue and financial finalization are one atomic command: a validation,
  calculation or audit failure rolls back issuance and all financial writes.
  The entered month belongs to the NBS transaction only; quote data and the
  reviewed/issued snapshots remain unchanged. Later corrections use the audited
  transaction editor described below, not the issue command.
  Stale/missing reviews block confirmation; a version conflict retains inputs
  and requires explicit reload/review, with no automatic retry.
  `POST /accounts/:code/policy-rewrite/quotes/:id/issue` accepts `version`
  and `financials`: `null` explicitly means pending, while
  `{"statement_month": "2026-11"}` finalizes at issue. For compatibility,
  existing version-only callers retain quote-statement-month behavior.
  No rewrite data is dual-written to `policy_term`, `policy_transactions`,
  `auto_policy`, or their legacy coverage tables.
- Issued rewrite policies with a pending NBS transaction can finalize financials
  from **View contract → Financials → Finalize financials**.
  `POST /accounts/:code/policy-rewrite/quotes/:id/finalize-financials` accepts
  only a positive integer `version` and a required `YYYY-MM` `statement_month`.
  The existing account authorization applies; the new-quote kill
  switch do not prevent servicing an issued policy.
  The command locks the quote and transaction, checks the loaded quote version,
  verifies the financial record against the issued snapshot, and calculates from
  the transaction's saved agreement basis and issued premium, including $0.
  It confirms the same NBS row, advances the quote aggregate version, and audits
  the operator, month, version, premium, saved basis and rounded amounts in one
  database transaction. Any calculation/audit failure rolls back the operation.
  Review/issue revisions, dates, contract premium, and quote-level statement
  month remain unchanged; the transaction contains the finalized statement month.
  Confirmed financials cannot be re-finalized; month/premium corrections use the
  separate audited transaction editor below. Duplicate/stale commands cannot add financial rows or
  change a confirmed record. Conflicts preserve input and require explicit
  reload/review, never an automatic retry. No allocations/accruals are written to
  legacy commission or ledger tables; this remains the isolated rewrite NBS
  financial record, not reconciliation or payout processing.
- Home, Commercial, and
  migration workflows are not part of this first live slice.

Do not dual-write a policy into both workflows or infer that enrollment migrates
existing policy terms.

### Audited rewrite transaction and policy-number corrections

All issued rewrite terms (including cancelled and expired terms) expose **Edit
policy number** and **Edit transactions** from their policy viewer and account
Policies actions. Expanded account transaction rows also have **Edit**.

- Transaction edits replace recorded values; they never create artificial
  premium reversals or change coverage. Editable inputs are signed premium,
  insurer commission rate, brokerage/agent shares and confirmed statement month.
  Branch share is the remainder to 100%; commission amounts use the existing
  half-up/remainder calculation. Recipient and agreement identities, effective
  date, transaction type and financial status cannot be edited.
- Pending rows remain pending with no month/commission amounts. Save their
  actual premium/rates first, then use the normal financial confirmation action.
  Opening premiums remain known and nonnegative; signed midterm amounts and
  explicit zero remain valid. Confirmed rows require a known premium and month.
- A month-only correction preserves premium, rates and all historical rounded
  allocations exactly, moving reporting months without new premium activity.
- Amount/rate corrections are made on the original. Every linked financial
  inverse (PCH reversal/void/restoration, renewal cancellation or cancellation
  withdrawal) receives the exact signed inverse and matching basis, recursively.
  Pending inverse commissions remain pending. Each statement month is independent.
  An inverse can edit its month directly, but not its amounts/rates.
- A visible warning and explicit acknowledgement are required if any affected
  row is reconciled. Saving clears reconciliation, timestamp and operator on
  every affected row; each must subsequently be checked against its statement.
  Changing only one inverse's month does not clear unrelated rows.
- Each edit requires a nonblank reason and the loaded aggregate version. All
  affected rows, version advances and individual before/after audit entries
  (including financial basis, reconciliation evidence, operator and time) commit
  atomically. Stale versions preserve UI inputs and require explicit reload.
  Existing immutable contract/review/cancellation evidence is not rewritten.
  An audited financial correction is recognized by subsequent finalization,
  reversal and cancellation commands; unrecorded basis tampering is not accepted.
- Policy-number edits replace a binder/provisional number on the selected issued
  term without changing coverage or financials. Current policy/transaction/
  earnings displays and newly generated documents use that number. Stored
  snapshots and previously generated documents retain their original contents.
  The viewer also identifies the number originally recorded in its snapshot.
  Another policy chain's number cannot be reused.
- The number editor lists existing direct draft renewals. Only explicitly
  selected drafts are updated, with their own version checks/audit entries.
  Their historical source snapshots and reviews remain intact; their version
  advances invalidate old reviews. Unselected drafts keep their number and must
  be corrected before issue. Prior and already issued future terms are unchanged.

Relative to `/api/accounts/:code/policy-rewrite/quotes/:id`:

| Method/path | Request / response |
|---|---|
| `GET /corrections` | Current version/number, both financial ledgers with their saved rates, reconciliation and inverse source, and available draft renewal IDs/versions |
| `PATCH /transactions/:ledger/:transactionId` | `version`, signed/null `premium`, confirmed month or pending null `statement_month`, fractional `insurer_rate` (0–1), percentage-point `brokerage_percentage` / `agent_percentage`, `reason`, boolean `clear_reconciliation`; returns updated version and affected rows |
| `PATCH /policy-number` | `version`, trimmed nonblank `policy_number` (max 64), `reason`, `draft_renewals: [{id, version}]`; returns updated term versions/number |

Ledger is `policy` for NBS/RWL/PCH/PCH_REV and `lifecycle` for cancellation
records; IDs are never interchangeable. These commands use existing Account
scope and remain available while new-quote creation is paused. No migration or
legacy policy/commission/ledger writes are involved. Genuine incremental
financial activity can still use the existing linked adjustment workflow.

### Rewrite Auto/Home asset corrections

Administrator **Edit assets** supports **Import from PDF** using the rewrite
Auto/Home parsers. Extraction remains a preview until explicitly applied and
never saves automatically. **Save assets** uses the loaded-version audited
correction endpoint; no policy-change or financial transaction is created.

- Auto can replace or append vehicles and drivers using the existing import
  preview. Named insureds, insurer/agreement, dates and policy premium remain
  unchanged, including in replace mode. Unmatched drivers still require explicit
  Member selection/creation before saving. Remarks tied to replaced vehicle IDs
  are cleared with a warning; policy-wide remarks remain.
- Home replaces the selected location's property details and coverages, keeping
  its stable location ID and existing mortgages. Other locations remain unchanged.
  An empty imported policy can populate its first location. Dates, policy premium
  and commission remain unchanged. Normal Home quote imports continue adding a
  location rather than replacing an existing populated one.

### Rewrite Auto policy changes

From **Policies → View contract → Policy changes**, start an independent draft
from the latest unreversed issued contract, including scheduled future coverage.
The original new-business data and opening review/issue snapshots are never edited.
Multiple drafts may coexist. Editing, saving or reviewing a draft does not alter
coverage. Insurer, policy number, term dates, writing-agent attribution and the
opening premium are locked; these are not midterm change fields.

- Set the effective date/time in **America/Toronto**. The default time is 00:01.
  Changes must be inside the term. Backdating more than 90 days from Toronto's
  current date requires an administrator, including the bootstrap admin role.
  Nonexistent/ambiguous DST wall times produce an explicit validation error.
- Change named insureds, drivers, vehicles, coverages and addresses in the
  existing rewrite editor. Existing recorded values are preserved on load;
  current agreement eligibility/rates are not re-resolved for a midterm change.
  A changed effective date reloads only coverage definitions for that date.
  Shared member creation/linking/corrections remain separate, explicit operations.
  Unchanged saved identities and resolved addresses are not refreshed from live
  profiles. Newly selected people must be active linked account members.
- Enter a **signed change premium for the remainder of the term**, not an
  annualized/replacement opening premium. Additional premiums, refunds, $0 and
  unknown (`null`) are distinct. Item-level quoted premiums are not summed into
  the financial transaction.
- Save, then **Issue Change**. The current saved change is validated and its
  immutable review snapshot is prepared automatically; there is no separate user
  Review button or acknowledgement. The before/after display uses
  saved contracts, not defaults or live data. It shows only changed nested fields
  and items, not every value in a changed section. Vehicles, drivers, coverages
  and other keyed lists are matched by saved identifiers; unchanged entries are
  omitted. Readable item labels provide context without restoring unchanged
  fields; additions/removals remain paired with a missing-side placeholder.
  Structured coverage notes are compared field by field; free-text notes remain
  text. Identifiers provide context without restoring unchanged item details.
  Review creates an immutable
  `change_review` revision for this draft and aggregate policy version.
  Financial-only or noted changes (with a change premium or notes) may be
  reviewed and issued even when no contract or asset fields changed; a draft
  with no contract difference, no change premium, and no notes is rejected.
  The editor offers **Issue Change** beside **Save change draft**. Issue
  Change validates the current edits, saves the draft, reviews that saved version
  and opens the existing issue confirmation without reopening the editor. Save
  or review failures keep the editor open; issuance is not attempted. Closing the
  confirmation leaves the saved, reviewed draft available for later issuance.
- **Issue reviewed change** requires an explicit pending/finalize choice. A
  known signed premium and statement month are required for finalization,
  including $0. Coverage can issue with premium unknown. Actual binding time may
  be entered separately from entry time; leaving it blank records binding now.
  Binding cannot be future-dated; contractual effectiveness can be.
  Issue atomically copies the reviewed snapshot into `change_issue`, writes one
  linked `PCH` transaction, advances the aggregate version and audits the operator.
  Validation, calculation, constraint or audit failures roll everything back.
  The confirmation also offers **Generate change letter**, on by default. After
  the change has committed, the policy's active change letter templates are
  written to its Documents; a letter that is skipped or fails never undoes the
  issue (see [automatic change letters](./templates.md#automatic-change-letters)).
- Changes are **sequential**, ordered by effective instant and recorded sequence.
  A change earlier than the latest issued change is blocked. Explicitly
  **Reverse change**, latest first, before creating the earlier change.
  The application never automatically merges fields or overwrites later coverage.
  A draft whose source contract was superseded/reversed remains viewable but
  cannot bind; start a fresh draft and explicitly reapply the intended edits.
  Version conflicts preserve inputs and require reload/review, not an auto-retry.
- Reversal restores the prior contract as if that change had not applied; it does
  not cancel the policy. Original drafts/reviews/issues remain in history.
  A linked `PCH_REV` transaction exactly negates the original finalized premium
  and commission amounts, using its original basis, with its own statement month.
  Coverage reversal may proceed while financials remain pending.
  If the original amount is unknown, finalize the original first, then its
  reversal. Finalizing the original updates the pending linked reversal's
  premium to its exact negative; reversal commissions/month remain pending until
  separately confirmed.
- Pending PCH financials accept the actual signed insurer premium and month.
  Calculations use the immutable term-opening commission basis and the same
  half-up/remainder rounding as NBS. Finalization never edits contract evidence.
  Confirmed financial corrections use the separate audited editor above, not
  finalization. Contract evidence remains unchanged.
- Account Policies shows net term premium across NBS/PCH/reversals and an explicit
  incomplete total if any amount is unknown. Its pending count includes all
  financial transactions, not just NBS. Financial readiness is separate from
  coverage applicability. Changes API exposes both the latest recorded contract
  and the contract applicable at the query instant; future issues do not replace
  today's coverage. Reversed changes are excluded from both projections.
  The saved viewer defaults to the latest unreversed issued revision and labels
  its effective time; original and reversed evidence remains selectable.

All commands below are account-scoped, use the parent policy's positive integer
`version`, and remain available when new-quote rollout switches are disabled:

| Relative to `/api/accounts/:code/policy-rewrite/quotes/:id` | Contract |
|---|---|
| `GET /changes` | Aggregate version, opening/latest/applicable contracts, net premium and change history/transactions |
| `POST /changes` | Start draft: `version`, `effective_at` (Toronto `YYYY-MM-DDTHH:mm`) |
| `PUT /changes/:changeId` | Full draft: `version`, `effective_at`, `named_insured_ids`, `contract_data`, `policy_information`, signed/null `premium`, optional `notes` |
| `POST /changes/:changeId/review` | `version` |
| `POST /changes/:changeId/issue` | `version`, required `financials` (`null` or `{"statement_month":"YYYY-MM"}`), optional Toronto `bound_at`, optional boolean `generate_change_letter` (default `true`; only issue accepts it, and the response then adds a `documents` block, see [automatic change letters](./templates.md#automatic-change-letters)) |
| `POST /changes/:changeId/reverse` | `version`, required `financials` as above; no automatic reversal of other changes |
| `POST /changes/transactions/:transactionId/finalize` | `version`, signed `premium`, `statement_month`; reversal premium must exactly negate its finalized original |

Storage: `PolicyRewriteChange` / `policy_rewrite_changes`; change review/issue
snapshots in `policy_rewrite_revisions`; NBS/PCH/PCH_REV in the existing isolated
`policy_rewrite_transactions`. The NBS row remains unique per policy. The existing
`transaction` field on quote/detail API responses still means NBS for compatibility.
Migration `rewrite_policy_changes_001` adds these structures without changing old
snapshots or financial values. Downgrade refuses to discard existing change history.
Guarded fake-account reset includes changes, their revisions and financial reversals,
and preserves shared members referenced by another account's draft.

#### Repeatable local PDF acceptance

`tests/test_policy_rewrite_pdf_lifecycle.py` uses all four local text-layer Auto
quote PDFs through the real parsing/quote/change APIs against the guarded
disposable PostgreSQL service. Applicant identities and driver-history details
are replaced with synthetic values before saving; vehicle/coverage/premium
expectations remain document-specific. See [backend test instructions](../../tests/README.md#rewrite-auto-real-pdf-acceptance).

The matrix covers pending NBS confirmation; positive, refund, zero and unknown
PCH amounts; saved-basis rounding; immutable review/issue evidence; exact
reversal and original-first confirmation; current/future applicability at the
Toronto effective minute; stale/sequential draft protection; no legacy policy
writes; and guarded reset followed by fresh parse/reissue. Non-Auto, image-only
and unreadable PDFs must fail explicitly.

The approved rated label `#5 Rent or Lease Inc.` maps to `opcf_5a`, like the
entered `#5a Rent or Lease` label; unrelated `#5` endorsements remain warnings.
This fix is rewrite-only and does not alter historical saved snapshots.
Missing expiry dates are explicit operator choices, not parser-inferred facts.
These API tests do not certify the Vue import mapper, browser workflow,
cancellation/reinstatement, renewal or expiry processing.

### Rewrite Auto cancellation and continuous restoration

The backend cancellation slice follows the agreed recorded/effective distinction:
recording a cancellation immediately returns `recorded_status: "cancelled"`;
`in_force` remains true only within the original term and before the Toronto
cancellation instant. Existing `status: "issued"` remains the issuance marker
for quote/policy partition compatibility, not the coverage status.
Quote list/detail, revision detail and change-list responses expose these
separate facts. Cancellation history/financials have a dedicated endpoint.

- Cancellation ends the entire term, never just one asset. Effective time must
  be within the original term; DST ambiguity/nonexistence is rejected.
  More than 90 calendar days of backdating requires an administrator.
  Binding time cannot be future-dated; reason is optional.
- Preview returns the aggregate version, exact reverse-ordered list of issued
  changes at/after cancellation, their financial impacts and the coverage
  snapshot immediately before cancellation. Commit must supply that same
  version and ordered list. No automatic date merge or silent coverage edits.
- Commit atomically retains cancellation evidence, excludes those later changes
  from active projections, and creates a pending `PCH_VOID` inverse for each.
  Original changes/review/issue evidence is not rewritten or deleted. Earlier
  issued changes remain the source of cancelled coverage.
- **Every PCH command is blocked immediately while cancellation is recorded**:
  start, edit, review, issue and reversal, including backdated PCHs. Existing
  drafts remain readable but are permanently invalidated by that cancellation;
  start a fresh draft after restoration. Financial servicing remains available.
- Cancellation (`XLC`) can have a signed known premium (including $0) or an
  unknown amount. Confirm now requires a known amount and its own statement
  month; otherwise commissions and month remain pending. No prorated amount is
  invented. All commissions use the term-opening saved basis.
- Before effectiveness, restoration is **rescind**; at/after effectiveness it
  is **reinstate**. Both restore continuous coverage, exactly the prior coverage
  and previously bound later changes, with retained cancellation/restoration
  history. There is no coverage-gap mode. A historical reinstatement after
  expiry is permitted but does not extend expiry or make the term in force today.
- Restoration writes `XLC_REV` and `PCH_RESTORE` exact linked inverses with
  independently confirmed months. Original-first financial confirmation is
  required. Pending linked premiums propagate when the original is confirmed;
  amounts are never recalculated using current agreement rates.
- If cancellation premium is still unknown at restoration, its premium and the
  restoration premium become explicit **$0**, with **financials still pending**
  until each month is supplied. Finalization alone cannot change those amounts.
  An audited correction can replace the original amount and synchronizes its
  linked inverse; genuinely incremental activity uses a separate adjustment.
- A confirmed `XLC` or `XLC_REV` can receive an audited signed `ADJ` with a
  required reason, pending or confirmed financials. It is an incremental amount,
  not a replacement total. **No counterpart is fabricated:** a later restoration
  adjustment is entered separately when evidenced. Net term premium may
  therefore temporarily differ, and includes every recorded adjustment. The
  Policies transaction ledger offers **Adjust** only for confirmed XLC/XLC_REV
  rows; the original row stays unchanged. The command uses the loaded aggregate
  version, retains inputs on conflict and requires explicit reload before retry.
- Repeated cancel/restore cycles retain independent evidence and financial
  links. The guarded test-account reset owns both new tables and preserves audit.
  All commands use existing account scope, quote row locks, positive aggregate
  versions and transactional audit rollback; rollout-off does not disable servicing.

Relative to `/api/accounts/:code/policy-rewrite/quotes/:id/cancellations`:

| Method/path | Request / response |
|---|---|
| `GET /` | Recorded/effective coverage state, history, lifecycle ledger, combined net premium/pending count |
| `POST /preview` | `version`, Toronto `effective_at`; returns impact list and cancelled coverage |
| `POST /` | Preview `version`, `effective_at`, exact ordered `affected_change_ids`, signed/null `premium`, required `financials` (null or month), optional `reason`, `bound_at` |
| `POST /:cancellationId/restore` | `version`, `action` (`rescind` or `reinstate`), required `financials` for the cancellation inverse (null or month) |
| `POST /transactions/:id/finalize` | `version`, signed `premium`, `statement_month`; inverse must exactly negate its confirmed source |
| `POST /transactions/:id/adjust` | `version`, signed incremental `premium`, nonblank `reason`, required pending/finalize `financials` choice |

`PolicyRewriteCancellation` / `policy_rewrite_cancellations` owns immutable
coverage/impact evidence. `PolicyRewriteLifecycleTransaction` /
`policy_rewrite_lifecycle_transactions` owns this slice's financial records;
its IDs are **not** interchangeable with NBS/PCH transaction IDs. Lifecycle
responses label them `ledger: "lifecycle"` and link PCH voids through
`original_change_transaction_id`; lifecycle inverses use `inverse_of_id`.
The original NBS `transaction` response remains unchanged. Migration
`rewrite_cancellation_001` adds the two rewrite-only tables and refuses downgrade
when cancellation history exists.

No legacy lifecycle/table writes, automatic renewal cancellation, or financial
reconciliation/payouts are added by the cancellation slice. Cancellation,
restoration and adjustment controls use the rewrite Policies transaction ledger;
end-to-end browser acceptance remains tracked below.

#### Ordered frontend/workflow acceptance backlog

Backend acceptance is not UX acceptance. Work through these individually with
the user, retaining the legacy Auto layout rather than introducing a new shell:

1. PDF import: correct carrier/vehicle association, visible warnings and explicit
   missing-date/member choices; save/reopen without losing entered information.
2. Quote review and issue: understandable review, pending/finalize confirmation,
   issued record moves from Quotes to Policies and survives tab reactivation.
3. Policy changes: find the action, prepare/review/issue, distinguish original,
   latest recorded and currently applicable coverage; preserve stale inputs.
4. Financial work: find each pending NBS/PCH item, confirm signed/zero amounts,
   see independent months and explicit incomplete totals.
5. Reversal: show impact, enforce latest-first order, verify restored coverage
   and retained immutable evidence without confusing cancellation with reversal.
6. Cancellation: show affected later changes and financial work before commit;
   immediately show cancelled plus effective date and actual in-force state;
   prevent all PCH actions while leaving financial work discoverable.
7. Withdrawal/reinstatement: use the correct action, show continuous restoration,
   restored later changes, explicit pending-$0 handling and separate adjustments.
8. For each workflow: field errors, version conflicts, double-submit prevention,
   failure recovery, keyboard/mobile behavior and browser-to-database assertions.

Use the four real PDFs against the isolated local backend for these browser
scenarios. Until executed, each item remains unverified even if API tests pass.

### Rewrite Auto same-insurer renewal and natural expiry

Each renewal is a new `PolicyRewriteQuote` term linked by `renewal_of_id` to its
issued predecessor, not an edit to the old term. The chain retains the same
insurer, policy number, account and Auto LOB. Start is exactly predecessor expiry
at Toronto 00:01. Personal Auto renewals choose a 6-month or 1-year term, and the
end date is calculated by calendar months (clamped for month ends/leap years),
not entered as New Expiry. Home/commercial term rules are not restricted by this
rule. Personal Auto create/update/issue requests also reject other term lengths.
A changed
insurer/number or actual coverage gap is not handled as a normal renewal.

The renewal dialog is a one-step **Renew Policy** action with a compact legacy-
style policy/insurer/premium summary. It copies the current issued drivers,
vehicles, coverages, insureds and addresses and issues the new term atomically;
there is no mandatory draft preparation or separate review/issue stage.
Personal Auto term selection is inside collapsed **Advanced Renewal Options**,
defaulting to the expiring term's 6/12-month length. Agreement options load
automatically for the renewal date; the selected insurer/label/rate is shown on
the main dialog. Advanced options allow an eligible agreement override and
Prepare Renewal Draft, which opens the copied renewal in its editor for varied
terms/coverages. Required premium and pending/finalized financial choice remain.
Validation, audit or response-building failure rolls back the entire renewal.
Existing draft preparation endpoints remain available for older integrations.

Renewal preparation accepts a known nonnegative premium (including zero) and an
optional RWL agreement override; insurer-issued time is no longer required:

- **Insurer commission eligibility uses renewal start date.** The current
  agreement is preferred when eligible; otherwise a unique equivalent/named
  successor or sole eligible agreement is selected. Ambiguity requires an
  advanced override rather than silently choosing a rate. Overrides use the same
  insurer/LOB/RWL/date/criteria and internal-tier checks. The operational premise
  is that agreements are prepared 60 days before validity; this does not change
  shared agreement-creation commands or backfill their timestamps.
- Internal RWL brokerage/branch and writing-agent agreements use renewal term
  start. Each tier must exist unambiguously; no NBS fallback is permitted.
  The account owner, not operator, is the new term's writing agent.
- Renewal issuance is allowed from 45 days before renewal start; draft preparation
  remains available earlier. Older recorded insurer-issued timestamps are retained
  and, when supplied by compatibility callers, cannot be future-dated. New renewals
  need no such timestamp and no date is invented. The selected RWL basis is saved for every transaction in that
  renewal term, including later PCH, cancellation and financial confirmation.
- Initial coverage, named-insured/member evidence and resolved addresses copy
  the predecessor's last applicable issued contract; drafts/reversed and
  cancellation-superseded changes are not sources. No current profile or
  fresh-quote coverage defaults replace copied evidence.
- A cancelled predecessor blocks preparation, editing, review and issuance until
  restored. An already-issued renewal remains independent if its predecessor
  is later cancelled; there is no cross-term automatic cancellation.
- If expiring contract evidence changes after preparation, issuance/review/edit
  of that stale draft is blocked. Retain it for reference, create a fresh draft
  and explicitly reapply renewal edits. No auto-merge. Financial-only changes
  that do not change issued contract evidence do not stale its source.
- The renewal can be amended through the existing draft update API, but its
  insurer, number, LOB, contiguous start and known premium remain mandatory.
  Renewal-date agreement selection does not depend on an issuance-date entry.
- Review/issue retain identical immutable snapshots with `_renewal` issuance/
  predecessor metadata. Issue writes one opening **RWL**, not NBS, transaction.
  The one-step UI prepares and issues that snapshot within one backend transaction;
  users need not create a draft, click Review Renewal or acknowledge a checkbox.
  Its financial choice can be pending or confirmed now. Later confirmation
  retains the insurer premium and saved RWL basis. Existing change/cancellation
  commands service that term only.
- Multiple drafts are retained; at most one issued renewal is allowed per
  predecessor. Original number uniqueness remains enforced for independent NBS
  roots; same-number linked renewal terms are deliberately permitted.
- Natural expiry is a **read-time `term_state` projection**, not a fake XLC event
  or extension. Before the boundary the old term remains in force and a
  prematurely recorded renewal is future. At expiry the old term becomes
  expired; only an issued, uncancelled renewal is in force from its own start.
  A renewal draft never provides coverage. No cron job or status mutation is
  needed for this effective-state result.

Relative to `/api/accounts/:code/policy-rewrite/quotes/:id/renewals`:

| Method/path | Contract |
|---|---|
| `GET /` | Predecessor version, retained renewal terms/drafts and `source_stale` |
| `GET /options` | Contiguous start, aggregate version, renewal-date agreement options/default, issue-window date and `can_issue`; no issuance-date input required |
| `POST /` | Predecessor `version`, optional `commission_agreement_id`, explicit `expiry_date`, known `premium`; returns predecessor version and a copied renewal draft for editing |
| `POST /issue` | Same renewal inputs plus required nullable `financials`; creates and issues the copied current contract atomically, returning the issued renewal and predecessor version |

The new draft uses existing `/quotes/:renewalId` update/review/issue/
finalize-financials commands. `transaction` is the opening NBS **or RWL** row;
`opening_type`, `renewal_of_id`, `insurer_issued_at` and `term_state` identify
the term without overloading the compatibility `status` issuance marker.
Quote/detail financial totals remain per term, never summed across the chain.
Migration `rewrite_renewal_date_basis_001` permits renewal context without an
insurer-issued timestamp. Historical dates and issued agreement snapshots are
unchanged; downgrade refuses to fabricate missing dates.

Migration `rewrite_renewal_001` adds renewal context and RWL opening-ledger
constraints without rewriting existing term evidence or NBS commissions.
Downgrade refuses retained renewal drafts/history. Guarded reset deletes a
fully-owned chain without nulling its constrained predecessor context.

The four source PDFs are Auto quote fixtures, **not real renewal notices**.
Acceptance uses their issued coverage and supplies explicit synthetic renewal
premiums/issuance dates and RWL agreement scenarios. This certifies backend term
logic, not insurer renewal-document parsing or browser workflow.
Cross-branch handoff, non-renewal outcome tracking, renewal PDF notice mapping
and frontend controls remain separate slices. No renewal or draft is created
automatically; renewal preparation is an explicit operator action.

### Rewrite Auto explicit Renewal Cancellation and withdrawal

This distinct action applies only to an already-issued RWL term. Ordinary
cancellation remains available separately with its operator-entered signed
refund. Renewal Cancellation always takes effect at that renewal's original
start, Toronto 00:01; staff cannot override its effective date or premium.

- Preview identifies the opening RWL and its full negative premium, plus the
  exact reverse-ordered list of later issued PCH impacts. Commit requires the
  current version, that exact list and an explicit pending/confirm-now choice.
- The XLC links to the immutable opening RWL, negating its premium and each
  recorded commission amount exactly, not recalculating current rates.
  A pending RWL must be confirmed before XLC, and XLC before XLC_REV.
  Zero-premium openings are supported; arbitrary finalization amounts are rejected.
- Later issued changes receive separate PCH_VOID transactions. Unknown amounts
  stay pending/unknown until their originals are confirmed, then propagate
  through their inverse chains. Nothing silently finalizes statement months.
- Withdrawal restores the **same renewal term** and later changes, with linked
  XLC_REV/PCH_RESTORE evidence. Use `rescind` before start and `reinstate`
  at/after start. Historical withdrawal never extends expiry.
- Cancellation immediately blocks PCH servicing, including future-effective
  preparation. Existing drafts remain readable but permanently invalidated;
  fresh drafts are required after withdrawal. Financial servicing stays available.
- The predecessor's coverage, expiry, finance and immutable history are untouched.
  Confirmed cancellation/restoration adjustments remain separately linked,
  explicit entries; no automatic adjustment counterpart is fabricated.

Relative to `/api/accounts/:code/policy-rewrite/quotes/:renewalId`:

| Method/path | Contract |
|---|---|
| `POST /renewal-cancellation/preview` | `version`; derived start, full inverse premium, opening transaction and ordered PCH impacts |
| `POST /renewal-cancellation` | `version`, `affected_change_ids`, explicit `financials` (null or statement month), optional `bound_at`/`reason`; no premium/date override |
| `POST /cancellations/:cancellationId/restore` | Existing `version`, date-appropriate `action` and explicit `financials` |

Cancellation history exposes `cancellation_type` (`ordinary`/`renewal`).
Lifecycle XLC exposes `renewal_transaction_id`. Existing cancellation history,
finalization and adjustment routes service the resulting ledger.
Migration `rewrite_renewal_cancel_001` adds these fields without converting
ordinary history; downgrade refuses retained renewal-cancellation evidence.

Backend acceptance uses all four PDF-derived policies with synthetic renewal
inputs. **Not Renewed follow-up/reopen tracking is deferred**, not automatically
created by cancellation or withdrawal.

### Rewrite Policies tab: legacy-aligned rows and lifecycle actions

`RewriteAccountPolicies.vue` follows the active frontend's legacy
`ClientPoliciesTab.vue` organization: an expandable row per term, Policy #,
Type, LOB, Insurer, Status, Term, Premium and compact icon actions. The rewrite
uses its own APIs/components. Main policy rows show only the status badge
(Issued, Cancelled or Expired), without effective-date/in-force subtext or a
Financials column. Financial readiness stays on the expanded transaction rows.

- Coverage opens the immutable rewrite detail; Policy Change opens the existing
  rewrite change workspace. Renew prepares an explicit same-insurer draft,
  reviews copied insureds/assets/coverage and issues with an explicit financial
  choice. Closing after preparation leaves the saved draft in Quotes.
- More actions exposes ordinary cancellation, full from-start cancellation for
  RWL terms, cancellation withdrawal, and transaction/financial history. No
  legacy document generation, non-renewal/lapse action or dual-write is invoked.
- Cancellation requires an impact preview and explicit acknowledgement of the
  ordered later changes before commit. Pending/confirm-now choices apply only to
  XLC or XLC_REV; later void/restoration financials are confirmed separately.
- Recorded cancellation status and its Toronto effective minute are separate
  from actual in-force coverage. PCH and renewal preparation are disabled while
  cancelled. Only expired terms are hidden by the historical-term toggle;
  future and cancelled terms remain visible, and an all-expired list stays shown.
- Expansion lazily loads opening NBS/RWL, recorded PCH/reversals, lifecycle
  cancellations/withdrawals/voids/restorations/adjustments. Unissued drafts are
  excluded, with no explanatory copy or draft-count prompt above the ledger.
  Financials still pending do not make an issued coverage
  transaction a draft. Unknown premium is not presented as $0.
- Ledger IDs are namespaced by opening/change/lifecycle store. Confirm buttons
  use the correct existing endpoint, loaded version and independent statement
  month; linked inverses require original-first finance. Confirmed rows are
  read-only. Errors remain visible rather than replacing history with an empty
  successful ledger, and mismatched read versions require explicit reload.
- Action failures retain input and never fetch a new version to retry a mutation.
  Busy dialogs cannot be closed or double-submitted. Existing RWL draft editing
  retains its issuance-date basis and locks insurer/number/start while preserving
  editable expiry/premium/assets.

Targeted component/service tests cover this first UI pass. Browser layout and
action checks use synthetic fixtures with no database writes; they are not
four-PDF browser-to-database certification. The ordered acceptance checklist
above still requires real workflow testing and one-by-one refinement.

### Shared Ontario Auto coverage catalogue: approved target contract

This section records the agreed catalogue design. Quote-editor integration is
described below; issued/change editors and PDF parsers retain their earlier behavior.
The first scope is Ontario personal/private-passenger Auto. Production and
rewrite began from the same definitions, but now own independent implementations
under the isolation boundary above. Commercial products and the carrier coverage
matrix are separate.

Definitions must distinguish coverage identity, effective-dated requirements,
verified option presets, broker defaults, quote selections and PDF aliases.
Carrier availability, branded protections, packages and eligibility reference
these definitions rather than redefine them. A preset does not guarantee that
every carrier offers it.

Common selection and preservation rules:

- Checked means included; unchecked means declined where decline is permitted.
  Do not add a separate physical-damage decline confirmation or signing workflow.
- Fresh-quote defaults must not overwrite saved selections, historical records,
  reviewed/issued snapshots or an explicitly recorded decline.
- Renewal copies recorded selections rather than applying fresh-quote defaults.
- Preserve unfamiliar imported amounts and legacy values for explicit review.
  Missing extraction is not evidence that coverage was declined. Do not silently
  substitute a default for a value that the PDF explicitly provides.
- Re-enabling a coverage in the same unsaved draft restores its prior amount.
- Support pre-July 1, 2026 and July 1, 2026-onward rules. Catalogue version,
  coverage effective date and recorded selections must remain distinguishable;
  transition behavior is not just a comparison with today's date.

**Core and physical-damage selections**

| Coverage | Fresh-quote default | Presets / behavior |
|---|---|---|
| Third-party liability | Included, $2M | $200K, $500K, $1M, $2M, $3M, $4M, $5M; one combined liability limit, not the sum of PDF BI/PD limits |
| Accident Benefits | Included | Mandatory medical/rehabilitation/attendant care plus individual effective-dated selections below |
| DCPD | Included, $0 deductible | $0, $500, $1,000, $1,500, $2,000, $2,500, $5,000; decline records OPCF 49 |
| Uninsured automobile | Included | No editable limit; distinct from Family Protection |
| All Perils | Declined | $1,000 starting deductible |
| Collision | Declined | $1,000 starting deductible |
| Comprehensive | Declined | $1,000 starting deductible |
| Specified Perils | Declined | $1,000 starting deductible |

Physical-damage deductible presets are $0, $500, $1,000, $1,500, $2,000,
$2,500 and $5,000. All Perils clears and disables Collision, Comprehensive and
Specified Perils; unchecking it releases those controls. Comprehensive and
Specified Perils are mutually exclusive and disable one another. Collision
can combine with either. When a switch is permitted, clear incompatible
selections automatically and retain their prior deductibles.

**OPCF 49 dependency correction (confirmed during source verification):**
declining DCPD also unchecks and disables Collision, All Perils and OPCF 20
for that vehicle. Retain the physical-damage deductibles. Re-enabling DCPD
unlocks Collision/All Perils but does not select them automatically. DCPD's
deductible is inapplicable while declined. Comprehensive and Specified Perils
remain separately selectable, subject to carrier availability. No special
operator-confirmation or supporting-document workflow is required in this phase.
Disabling OPCF 20 whenever OPCF 49 applies is the agreed broker rule; it must
not be confused with a claim that all uses of OPCF 20 are prohibited by the form.

**Endorsements and protections**

| Selection | Fresh-quote default | Presets / dependency |
|---|---|---|
| OPCF 20 Loss of Use | Included when eligible, $1,500 | $1K, $1.5K, $2K, $2.5K, $3K, $5K; requires any physical-damage coverage and no OPCF 49 |
| OPCF 27 Non-Owned Automobile | Declined; enabling starts at $50K | $50K, $60K, $75K, $100K; no separate deductible control in the agreed editor |
| OPCF 44R Family Protection | Included; follows liability | Separate verified limit permitted; retain explicit imported limits |
| OPCF 5A Permission to Rent or Lease | Included and locked when leased | Ownership-driven broker rule |
| OPCF 23A Lienholder Protection | Included and locked when financed | Ownership-driven broker rule |
| OPCF 43 Waiver of Depreciation | Declined | Enabling requires 24, 36, 48 or 60 months; carrier eligibility is separate |
| OPCF 28A Excluded Driver | Derived from driver exclusions | Vehicle-specific assignments, not an independent checkbox |
| Accident Forgiveness | Included per vehicle | Manual selection until verified carrier rules exist |
| Conviction Protection | Included per vehicle | Manual selection until verified carrier rules exist |
| OPCF 48 | Declined | Separate endorsement selection |

When physical-damage eligibility disappears, uncheck/disable OPCF 20 and retain
its limit and previous selection. Restore that selection when eligibility
returns, subject to the OPCF 49 restriction. An eligible fresh draft starts
with it included.

Driver-to-vehicle assignments must permit the same driver to be principal on
multiple vehicles. An excluded assignment cannot simultaneously be principal
or occasional on that vehicle. OPCF 28A identifies affected automobiles and
also addresses temporary substitutes and newly acquired automobiles; do not
interpret a per-vehicle application row as the complete legal scope of the form.

**Accident Benefits**

Medical/rehabilitation/attendant care remains included. Both rule periods use
the base $65K non-catastrophic / $1M catastrophic default, with no optional
increase. Keep Base / $130K non-catastrophic / $1M all-injuries controls and a
separate additional-catastrophic checkbox, unchecked by default. Display the
resulting limits only after the applicable upgrade-combination rules have
been verified; "no upgrade" never means declined medical coverage.

Post-July 1, 2026 broker defaults and catalogue selections:

| Benefit | Fresh-quote default | Options / meaning |
|---|---|---|
| Income Replacement | Included, $400/week | $400, $600, $800, $1,000 |
| Non-Earner | Included, $185/week | Included or declined |
| Caregiver | Declined; enabling starts Catastrophic Only | $250 first person + $50 each additional; Catastrophic Only or All Impairments |
| Housekeeping / Home Maintenance | Declined; enabling starts Catastrophic Only | Up to $100/week; Catastrophic Only or All Impairments |
| Dependant Care | Declined | Standard option: $75 first dependant + $25 each additional, up to $150/week, subject to eligibility |
| Death | Included, $25K spouse / $10K each dependant | Increased $50K / $20K; preserve legacy amounts without relabelling them |
| Funeral | Included, $6,000 | Increased $8,000; separate from Death, no automatic coupling |
| Lost Education Expenses | Included | Standard benefit; exact limits require source verification |
| Expenses of Visitors | Included | Standard benefit and applicable conditions |
| Damage to Personal Items | Included | Standard benefit and applicable conditions |
| Indexation | Declined | Included or declined |

These are broker presets, not a universal post-reform carrier offering or a
claims-payment guarantee. Store benefit amounts and conditions without loss,
using controlled verified selections. Newly entered pre-reform drafts use the
applicable statutory baseline without optional increases: $400 Income
Replacement, $185 Non-Earner, catastrophic-only Caregiver/Housekeeping, $25K/$10K
Death and $6K Funeral; Dependant Care/Indexation remain unselected. Retain
applicable standard expense benefits and do not expose decline where the
historical rules require the benefit.

**Source verification (November 5, 2026)**

- [FSRA OPCF 49 form](https://www.fsrao.ca/media/15011/download): expressly
  excludes Collision or Upset and All Perils for the identified vehicles in
  addition to the DCPD election. This supersedes the earlier design statement
  that Collision could remain independently selected with OPCF 49.
- [FSRA OPCF 28A form](https://www.fsrao.ca/media/6261/download): identifies
  excluded drivers and affected automobiles, with additional substitute/newly
  acquired automobile provisions.
- [FSRA OPCF 44R form](https://www.fsrao.ca/media/28621/download), definition
  1.7: uses the stated Family Protection limit, otherwise the applicable
  liability limit. Supports an explicit limit versus following liability.
- [FSRA 2026 reform fact sheet](https://www.fsrao.ca/media/29826/download):
  renewals retain coverage/limits unless changed by written agreement;
  optional-benefit insured-person scope changes July 1 regardless of renewal
  effective date. Do not use fresh-quote defaults to implement renewal.
- [FSRA benefit options](https://www.fsrao.ca/consumers/auto-insurance/purchasing-your-policy/customize-your-liability-and-accident-benefits-coverage)
  and [reform information](https://www.fsrao.ca/industry/auto-insurance/changes-statutory-accident-benefits-coverage-ontario-july-1-2026):
  distinguish mandatory medical benefits from optional selections and broker
  defaults. Exact upgrade combinations, historical transition boundaries,
  expense limits and remaining form dependencies still require verification
  before becoming executable statutory rules.

#### Catalogue foundation implemented

The read-only `GET /api/auto-policy/coverage-catalogue` endpoint now provides
the backend-owned definitions to both frontend workflows. Its query requires
`effective_date=YYYY-MM-DD` and accepts `ownership=owned|leased|financed`
(default `owned`). Authentication is required; invalid/unknown query fields
return the standard failure envelope with HTTP 422.

- Service: `app/services/auto_policy/coverage_catalogue.py`.
- Query validation: `AutoCoverageCatalogueQuerySchema` in `app/api/schemas.py`.
- Typed frontend client and response contract:
  `frontend-primevue/src/services/autoCoverageCatalogueApi.ts`.
- Tests: `tests/test_auto_coverage_catalogue.py` and the adjacent frontend
  service test. The backend tests exercise the service and real child-blueprint
  route without connecting to a database.

The response contains schema version 1, an explicit catalogue version,
coverage effective date, ownership, rule-period boundaries, 18 coverage
definitions, 13 benefit definitions, structured benefit amounts/conditions,
fresh-draft selections, declarative dependency rules, preservation policy,
official source references and outstanding verification items. OPCF 48 is a
separate endorsement, not duplicated in the benefit definitions.

Historical fresh-draft defaults are supported from **June 1, 2016**, when the
$65K non-catastrophic medical structure began. Earlier dates are explicitly
rejected rather than assigned inaccurate modern defaults. The period boundary
is July 1, 2026; it is chosen from the supplied date, never today's date. This
does not implement all claim/insured-person transition rules.

Fresh physical-damage selections are declined, so OPCF 20 initially remains
unchecked; its declared eligible default is included at $1,500. Ownership
requirements affect only generated fresh-draft selections. Family Protection
uses `limit_basis=liability` without copying a stale numeric limit.

The API constructs independent responses, does not accept existing assets to
normalize, performs no database reads/writes, and does not apply defaults to
saved coverage.

#### Quote-editor integration

The rewrite Auto workspace, production New Business form and production
Edit Assets **quote** screen load definitions for the explicit effective date.
Missing dates and load failures block saving/adding fresh vehicles, display an
error and allow retry. Late responses for an earlier date are ignored. Changing
the date changes available definitions, not the operator's recorded selections.
The production Policy Information draft date is exposed to its parent for this
read-only lookup; no save is needed to choose the correct period.

#### Shared Auto PDF preview

Both `POST /api/auto-policy/parse-quote` and account quote preview
`POST /api/accounts/<customer_code>/quotes/import-pdf` use
`app/services/auto_policy/quote_preview.py`. The account response exposes
`auto_preview` and retains its existing `extracted`/mapped asset contract.
Canonical preview schema version **2** includes the selected carrier, explicit
effective date, overall premium, per-vehicle premium/rating/coverage values,
driver history and review warnings. Parsing and previewing do not save policies,
account members or drafts.

The first **detailed** carrier quote is selected, not the comparison table's
first/cheapest carrier. Additional detailed quotes produce a review notice.
Rated carrier amounts take precedence over entered amounts without mismatch
notices; split carrier-table continuation pages remain with their vehicle.
Vehicle number and year/make/model must match before rated values are attached.
An overall premium is never substituted for an absent vehicle premium or
inferred from the first vehicle. Explicit zero values are retained.
Carrier headers may omit the quote reference. Currency-prefixed Echelon tables,
wrapped death-benefit limits, and six-/twelve-month premium terms are supported;
an explicit term determines expiry without annualizing the premium. Entered
vehicle/driver pages following carrier detail cannot override rated selections.
Saving imported state retains vehicle quoted premiums and rating metadata.

The catalogue supplies coverage identities, not imported selections/defaults.
Absent optional coverages and benefit upgrades are not selected; missing required
coverage evidence stays unrecorded. Existing DCPD/OPCF 49 rules are unchanged.
Rated Accident Waiver explicitly marked unsupported is declined even if a
zero-premium row appears. OPCF 20/27 package amounts and source package names,
corrected death-benefit pairs and impairment conditions are previewed.
Daily kilometres mean **one-way commute**. Missing licence class, role and
principal assignment stay blank. A missing claim Charge stays unanswered;
Charge Yes/No means at-fault/not-at-fault. Claim payments retain blank versus
zero values and the source charge/vehicle fields. Fault edits update the charge
flag consistently. Conviction severity and source km/h are retained.

The rewrite workspace and production New Business/Edit Assets quote screens
stage a shared preview with explicit **append**/**replace** actions and discard.
Apply changes only local unsaved state; it does not save or link members.
Append preserves existing policy information, premium and named insureds.
Edit Assets changes assets only, including in replace mode. Production imports
omit unrecorded coverage rows on persistence; rewrite quotes retain `unknown`
states. No imported vehicle is passed through the legacy default normalizer.
Per-vehicle rewrite imports require an explicit source vehicle when more than
one was extracted and no VIN match exists. Issued-policy, change and
substitution coverage grids no longer offer PDF import.

Annual business kilometres are stored on each vehicle, carried through
production and rewrite quote imports, and copied into renewal snapshots.
Missing or null values are treated as zero. Imported drivers must still be
explicitly linked to account members before saving; the importer never
fabricates member IDs.

Deploy migration `auto_business_km_001` after `auto_driver_assignments_001`.
It adds a non-null integer column with a zero default.

#### Driver assignments and licence suspensions

Production and rewrite share vehicle-specific driver roles: principal,
secondary, occasional and excluded. A vehicle allows at most one principal;
one person can be principal on several vehicles. Multiple secondary and
occasional drivers are allowed. A blank pairing means **not recorded**, not
occasional or excluded. A principal is optional even at review and issue.
Age at the policy effective date suggests secondary at 25+ and occasional
under 25 for non-principal roles. Suggestions never select, enforce or change
a saved role when dates or birthdays change.

`AutoDriver.vehicle_assignments` stores `{vehicle_key, role}` entries, using
the production vehicle's stable `vehicle_uuid`; rewrite uses its `vehicle_key`.
An explicit empty array clears assignments. Legacy null values retain
compatibility with an explicit principal-vehicle reference; a global legacy
role is never expanded across all vehicles. A legacy single-principal column
is only a compatibility projection, not the source of truth. Removing or
substituting a vehicle clears its assignments; the replacement starts
unrecorded and must be reviewed. Other-policy history imports copy driver
history, including suspensions, but never copy that policy's vehicle roles.
OPCF 28A is displayed from the excluded drivers on each affected vehicle,
not selected through an independent endorsement checkbox.

`AutoDriver.suspensions` retains description, start date, optional duration
months (including zero), and optional reinstatement date. Suspensions remain
separate from coverage lapses. They produce **no warnings or automatic
role, coverage, policy-status or eligibility effects**. Reinstatement cannot
precede a recorded suspension start. Both JSON fields survive state snapshots,
change history/undo, renewal copying and rewrite review/issue snapshots.

Deploy migration `auto_driver_assignments_001` after `rewrite_quote_ui_001`
before running the updated backend. It adds two nullable JSON columns without
backfilling or inferring old choices. No existing development or production
database is migrated as part of this implementation.

#### Recorded-coverage compatibility

`autoCoverageCompatibility.ts` separates fresh defaults from recorded rows.
Saved quotes are no longer passed through `normalizeCoverages`; custom amounts,
declines, opaque notes and unfamiliar coverage rows are retained. The grid
displays unfamiliar rows for review. Rewrite `unknown` selections remain
`unknown` when unrelated values are edited, rather than becoming declines.
The rewrite API accepts the new standalone `opcf48` code. It still rejects
unknown coverage codes; preserving/displaying a row is not permission to
silently submit an unsupported code.

The shared grid uses catalogue presets and enforces All Perils exclusions,
Comprehensive/Specified Perils exclusivity, OPCF 49 restrictions and OPCF 20
eligibility. Ineligible selections retain their amounts. OPCF 20 records its
eligible inclusion/decline preference in notes, preserving it across saves and
reopening. A legacy explicit decline without that metadata remains declined;
it is not replaced with the fresh-draft eligible default.
OPCF 43 requires a supported duration. Changing ownership explicitly applies
the relevant required endorsement; loading an old ownership/coverage mismatch
does not silently repair it.

Fresh Family Protection selections record their liability-following basis in
notes (`catalogue_limit_basis`); editing their limit makes it fixed. Existing
limits are fixed unless the operator explicitly chooses to follow liability.
Existing notes are preserved when that choice is recorded.

Accident Benefits offers the corrected death-benefit pairs while showing old
recorded pairs as review-only current values. Historical required benefits
cannot be newly declined. Editing one benefit preserves untouched/missing
fields and unknown note keys. Missing detailed benefits require explicit
configuration; defaults are not silently applied on load. Existing nested
`opcf48` notes retain their legacy control when there is no standalone row;
fresh bundles use only the standalone endorsement.

Issued/change/substitution workflows keep their existing metadata/defaults.
Compatibility guards retain catalogue-recorded OPCF 49 declines through the
legacy normalizer and prevent editing their prohibited coverages there.
Additional recorded rows, including standalone OPCF 48, are retained read-only
by legacy editors instead of being dropped on unrelated changes. The issued
summary and change-letter output recognize OPCF 48 and the corrected death
benefit pairs; letters also show an explicit Family Protection limit.
The shared PDF slice above replaces the previous parser/preview behavior
for quote imports. Derived driver-exclusion coverage is read-only here until
the multi-vehicle assignment model is implemented. Carrier availability and
eligibility, including protection eligibility, remain manual.

Medical base amounts are explicit; upgraded non-catastrophic options and the
additional catastrophic selection are retained separately. No calculated
combined upgraded catastrophic limit is returned while combination verification
is outstanding. Standard expense-benefit amounts are likewise not invented.
Do not treat these broker presets as a carrier availability decision or a
claims calculator.

**Rewrite policy lifecycle tables:**

- `policy_rewrite_quotes` — versioned account-scoped quote/issued-policy
  aggregate with line-neutral `contract_data`, policy-information addresses and
  frozen commission basis. `contract_data` is the sole ORM/API contract field.
  Migration `rewrite_contract_data_001` renames the original JSON column without
  rewriting its values; migration history remains intact.
- `policy_rewrite_revisions` — immutable review and issue snapshots keyed to
  the quote version.
- `policy_rewrite_transactions` — isolated NBS financial record, pending until
  both premium and statement month are known.

**Rewrite quote lifecycle endpoints:**

All rewrite quote and lifecycle API routes use `/policy-rewrite/quotes` and
`contract_data`; its shape is selected by the active line's `coverage_type`.
The `auto_contract` request field is rejected, the ORM alias is removed, and
`auto-quotes` API routes are no longer registered. Existing snapshots with only
the removed field are not supported. Auto frontend navigation remains on its
line-specific `auto-quotes` page URLs. Home quotes use the dedicated
`home-quotes` workspace for Homeowner, Condo and Tenant contracts, including
catalogue-driven property/coverage fields and explicit PDF-preview application.
The generic list accepts an optional `coverage_type` filter; the current account
page uses the unfiltered list so quotes and issued policies from every registered
line appear in the shared account tabs.

Changes, renewal copies and cancellation snapshot handling resolve the same
line adapter as quote create/review/issue. Change contracts are validated and
compared through adapter metadata; renewal copies preserve the recorded
selections while clearing line-configured term-specific extraction/rating data.
Cancellation keeps its line-neutral financial rules and rejects unsupported
line snapshots. Home drafts may have incomplete property details, but review
requires every property field marked required in the Home coverage catalogue.
Auto and Home use these shared lifecycle APIs. Frontend quote/snapshot types,
quote actions, issue confirmation, and policy-information snapshot display are
line-neutral. Home issued policies open a Home-specific saved-contract view;
until their line-specific editors are available, Home change and renewal
controls are disabled. The Auto editor and driver/vehicle tabs remain
line-specific.

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/accounts/<code>/policy-rewrite/quotes` | List all rewrite quotes and issued policies |
| `POST` | `/accounts/<code>/policy-rewrite/quotes` | Create any scoped account's supported rewrite quote while global creation is enabled |
| `GET` | `/accounts/<code>/policy-rewrite/quotes/<id>` | Read one rewrite quote and its contract data |
| `GET` | `/accounts/<code>/policy-rewrite/quotes/<id>/revisions` | Read immutable review/issue snapshots and the opening transaction |
| `PUT` | `/accounts/<code>/policy-rewrite/quotes/<id>` | Update an unissued quote with its version and contract data |
| `POST` | `/accounts/<code>/policy-rewrite/quotes/<id>/review` | Validate and snapshot the current line-specific contract |
| `POST` | `/accounts/<code>/policy-rewrite/quotes/<id>/issue` | Issue the reviewed quote through the shared NBS transaction flow |
| `POST` | `/accounts/<code>/policy-rewrite/quotes/<id>/finalize-financials` | Confirm the opening transaction's financials |
| `POST` | `/accounts/<code>/policy-rewrite/quotes/<id>/withdraw` | Archive an unissued quote with its version |

The eligible-agreement options endpoint is line-neutral and requires a
registered `coverage_type`:

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/accounts/<code>/policy-rewrite/quote-options?coverage_type=<type>&start_date=YYYY-MM-DD` | Eligible insurer agreements for the selected registered line and date |

Auto and Home PDF/catalogue reference endpoints remain line-specific.

---

## Backend

**Files:**
- `app/api/policy.py` — policy CRUD + quote import
- `app/api/policy_rewrite.py` — isolated Auto rewrite quote lifecycle endpoints
- `app/api/policy_event.py` — event CRUD

**Services:**
- `app/services/policy/policy_lifecycle_service.py` — status transitions (issue, cancel, reinstate, renew)
- `app/services/policy/rewrite_auto_quote_service.py` — global new-quote pause, shared quote preparation and strict NBS agreement resolution
- `app/services/policy/rewrite_prospect_intake.py` — atomic shared prospect/Member resolution and rewrite Auto/Home draft creation
- `app/services/policy/policy_event_service.py` — event creation logic
- `app/services/policy/policy_event_handler.py` — post-event side-effects (commission recalc)
- `app/services/policy/policy_edit_service.py` — validated quote inputs and issued metadata edits
- `app/services/policy/history_service.py` — history protection, locking, audit, and term cleanup
- `app/services/policy/ledger_service.py` — commission ledger operations

### Policy endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/policies` | List policies (filter by `customer_code`, `active`, `is_prospect`); always returns a bounded `data` page plus pagination metadata |
| `GET` | `/policies/<id>` | Single policy with events and insureds |
| `POST` | `/policies` | Create policy (starts as quote), optionally with named insureds |
| `PUT` | `/policies/<id>` | Explicit quote/metadata inputs; checks `version` when supplied |
| `POST` | `/policies/<id>/issue` | Issue quote → active policy |
| `POST` | `/policies/<id>/actions` | Policy lifecycle action (cancel, reinstate, renew, reactivate) |
| `GET` | `/policies/<id>/insureds` | List named insureds |
| `PUT` | `/policies/<id>/insureds` | Replace named insured list |
| `POST` | `/accounts/<code>/quotes/import-pdf` | Extract quote from PDF |
| `POST` | `/accounts/<code>/quotes/import` | Create policy from extracted quote |
| `POST` | `/prospects/import-auto-quote` | Atomically create a prospect's Auto quote, Member links, and Auto policy state |

### Policy event endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/policy-events` | List events (filter by `policy_id`) |
| `POST` | `/policy-events` | Create event manually |
| `PUT` | `/policy-events/<id>` | Edit event, optionally replacing root-event named insureds |
| `DELETE` | `/policy-events/<id>` | Delete event |

---

## Frontend

Policies have no standalone list page — all UI is within `AccountDetailPage`.
The shared `/policies` endpoint defaults to page 1 and the configured default
page size (currently 50, capped at 100). Responses always include `data` and
`pagination`; request `include=events` or `include=client` only when those
relationships are needed. The PrimeVue `policiesApi.list` helper traverses
pages and preserves its `Policy[]` return type for its existing callers.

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
`NewPolicyDialog` → `POST /policies` (optional `named_insured_ids`) → status is `quote` → appears in Quotes tab
→ `IssueQuoteDialog` → `POST /policies/<id>/issue` → status becomes `active` → moves to Policies tab

When supplied, `named_insured_ids` are validated and linked before the Policy
creation transaction commits; an invalid or missing Member rolls back the quote.
Duplicate active policy numbers return 409. This replaces the former second
insured-replacement request in the creation UI (DR-19).

**Edit event and named insureds:** `EditEventDialog` sends event fields and
optional `member_ids` together to `PUT /policy-events/<id>`. The event update,
financial projection, audit, and named-insured replacement commit or roll back
as one command. A stale `version` returns 409; clients should reload/review
rather than automatically retrying.

**PDF quote import:**  
Upload PDF → `POST /accounts/<code>/quotes/import-pdf` → preview extracted fields  
→ confirm → `POST /accounts/<code>/quotes/import` → creates policy + event

**Policy action (cancel/reinstate/renew):**  
`PolicyActionDialog` → `POST /policies/<id>/actions` with `{ action, effective_date, ... }`  
→ `PolicyLifecycleService` updates status + creates a new event → triggers commission recalc via `PolicyEventHandler`

**Named insureds:**  
Set via `EditEventDialog` → `PUT /policies/<id>/insureds` with `{"member_ids": [1, 2]}`.
Members must already exist in the members table.

### Validated named-insured replacement (2026-11-02)

The actual replacement payload is `{"member_ids": [1, 2]}`. The field is required;
it must contain unique positive JSON integers (not strings/booleans). Every
Member must exist. Invalid shape, duplicate IDs, or any unknown ID returns 422
without changing the original list. An explicit `{"member_ids": []}` clears it.
Successful replacement sets every role to `named_insured`; it does not accept a
per-item secondary-role payload. Existing secondary roles survive rejected writes.

The shared service locks the term and resolved members, validates before deletion,
and records the operator audit in the same transaction. The success response stays
`{"success": true, "count": n, "failed": []}`; there is no partial-success result.
Auto/Home bind use the same service for `named_insured_ids`: omit to preserve,
`[]` to clear, invalid input to reject/roll back the bind. Renewal now uses the
same validated replacement for explicit selection, as documented below.
The standalone insured-replacement endpoint remains available. The create and
root-event edit UI flows now include insured changes in their parent command
(DR-19), so their former cross-request partial-success window is removed.

---

## Commission Integration

Each `PolicyEvent` can generate a `CommissionCalculation` record. The link is:  
`Policy.commission_agreement_id` → `CommissionCompanyAgreement` → rates for the insurer/LOB combination.  
See [commissions module](../COMMISSION_SYSTEM_IMPLEMENTATION.md) for details.

## Schema reconciliation (2026-11-02)

The current model separates the stable `Policy` (`policy`) identity from each
`PolicyTerm` (`policy_term`); legacy API/schema names above still describe term
operations. `PolicyTransaction` (`policy_transactions`) is the canonical event.

Both deployed partial unique indexes are declared on `PolicyTerm`: at most one
active term per identity and at most one active term per policy number globally.
Inactive historical terms remain permitted. The schema reconciliation preserves
these existing rules rather than changing their business scope.

Transaction references from Auto/Home/Commercial change logs, BillingLedger,
and StatementItem use blocking NO ACTION foreign keys. Callers must explicitly
resolve these references before deletion; automatic SET NULL is not the database
policy. Shared history commands now resolve eligible references explicitly.

[schema_index_names_001](../../migrations/versions/schema_index_names_001.py)
renames legacy indexes without rebuilding them or altering data. See the
[verified baseline and tests](../../migrations/baselines/README.md).

## Financial/history command contract

`app/services/policy/history_service.py` centralizes chain-first locks, current-term
checks, financial protection, provenance audit, and term cleanup.

- Unreconciled posted transactions may be edited/deleted. Paid or reconciled
  transactions, statement-linked transactions, reconciled ledger rows, and actual
  cash movements block destructive changes/recalculation (HTTP 400). An unattributed
  cash movement protects the whole term.
- Eligible transaction edits/recalculation replace accruals; deletion removes
  accruals and allocations in the same transaction. Protected references are never
  silently detached. Identity/ownership/type relocation is not an event edit.
- Issue, direct events, actions, and renewal retain writer/branch. Missing writers
  fail instead of receiving an operator/servicer fallback. Transaction processor,
  allocation calculator, and ledger creator record the operator separately.
- Superseded terms reject ordinary metadata, insured, lifecycle, transaction, and
  bound Auto/Home mutations. They remain readable and can receive legitimate
  statement reconciliation/payment records; historical replay never selects them
  as current or refreshes the current identity cache from them.
- Auto/Home event deletion undoes only latest linked coverage changes. Financial-
  only Home logs leave coverage intact. Linked Commercial correction is rejected
  until its undo workflow exists.
- Ordinary/admin/sole-NBS-or-RWL term deletion uses one protected cleanup command.
  It removes ledger impact before transactions, explicitly detaches blocking
  nonfinancial links, and preserves documents, activities, and coverage history.
  Retained standalone coverage becomes a quote. It flushes current-term deletion
  before restoring the immediate chronological predecessor; last-term deletion
  removes the empty identity. Historical-term deletion is rejected even for admins.
- Reversion to quote applies the same financial protection, preserves coverage
  state, audits detached change-log provenance, and clears eligible financial rows.

Payment, statement matching/reconciliation, and reconciliation-checkmark writers
cooperate with these locks. Errors roll back explicitly because the application
also performs request auditing after error responses. See
[PostgreSQL regressions](../../tests/test_financial_history.py).
This does not implement paid-history reversals, global optimistic locking, or
remaining cross-request workflows (DR-19).

## Renewal snapshot contract (DR-07, 2026-11-03)

`PolicyLifecycleService._renew()` and
[`renewal_snapshot_service.py`](../../app/services/policy/renewal_snapshot_service.py)
create an independent snapshot on the new term, within the renewal transaction.
They copy every attached coverage family, not only the LOB's expected family.

| Surface | Carry | Reset / replace |
|---|---|---|
| Term | Account/identity, number, insurer/LOB, writer, servicing agent, branch, billing, mailing/risk flags and overrides | Command dates/premium; new issue timestamp, RWL origin, pending renewal tracking, no prior statement/cancellation state |
| Insureds | Omitted/null selection preserves Member IDs and named/secondary roles | Explicit unique positive integer IDs use validated replacement; `[]` clears; unknown/invalid IDs roll back |
| Commercial | Profile, template ID, specialty configuration, complete deep-copied JSON, all ordered locations, existing draft/confirmed status | New coverage/location IDs, version/timestamps; no change logs |
| Auto shell | Insured/carrier display names, broker metadata, notes | New ID, reciprocal new-term links, new dates/premium, active status, current term owner/insurer/branch |
| Auto assets | Currently non-removed vehicles/drivers; current non-superseded coverage, limits, deductibles, endorsements, driver identity/background and Member links | New row IDs, renewal-inception added dates; no removal/change-log provenance; principal vehicle IDs mapped to the copied vehicles |
| Auto reference data | Vehicle UUID, class/star ratings, quoted vehicle premium (including zero), convictions/claims/lapses | No aging, recalculation, or representation as a fresh carrier quote |
| Home | Shell metadata as for Auto; complete existing detail, mortgagee, coverage, deductibles and deep-copied endorsements | Independent shell/detail IDs and new-term links; no fabricated detail when none existed |

This is the **latest recorded snapshot**, not an as-of reconstruction. Removed
Auto assets and superseded coverages remain only on the source. A principal driver
assignment to a non-current vehicle, ambiguous/shared coverage links, or invalid
insured selection returns a validation error rather than silently dropping data.
Legacy forward-only or reverse-only shell links are supported without relinking
the original shell.

New term financial rows are created only by the RWL financial-confirmation rules.
Prior transactions, allocations, payments, reconciliation, change logs, documents
and generated letters are never copied or rewritten; prior paid history does not
prevent a new renewal.

Renewal shares chain locks with Auto/Home coverage writes. Bound Commercial
coverage creation, relinking, profile/location/specialty edits and change commits
also lock their affected current terms and coverage row, rejecting historical
mutations. Standalone unlinked drafts remain supported. Snapshot failures,
commission failures and audit failures roll back the new term and all children,
including current-term selection. The renewal audit records its source term.

The dialog omits an unchanged insured selection to preserve roles and sends an
explicit empty list after removing every selected insured. It explains that Auto
ratings/quoted premiums are prior-term references.

No schema migration, existing renewal backfill, or historical data repair is
performed. See [renewal regressions](../../tests/test_renewal_snapshots.py).

## Projection and edit contract

The policy view is **latest recorded**, not current-as-of: future-effective
transactions apply as soon as recorded. `PolicyEventHandler.rebuild_policy_state`
uses nondeleted transactions ordered by effective `start_date` (legacy nulls first),
then transaction ID. Processing `transaction_date` does not determine state.
Creation, edit/delete, issue/reversion, renewal, and recalculation use the same
projection and ordered `events_json` cache.

- NBS/RWL/RII/REW replace displayed premium; PCH adds its delta. XLC refund amounts
  affect commission/ledger finances without subtracting from displayed premium.
- XLC cancellation records its effective cancellation date; reinstatement clears it.
  Same-day transactions resolve by ID. Term origin stays NBS/RWL independently of
  restatement/rewrite, and replay never changes `Policy.current_term_id`.
- Generic PUT accepts only `PolicyUpdateSchema` inputs. Derived status, active/
  renewal flags, term origin, latest premium, commission totals, cancellation/
  statement dates, and Account/identity transfers are rejected.
- Quote edits validate branch scope, active writer/branch compatibility, servicing
  brokerage, insurer/LOB/agreement context, and date order. Existing
  quote NBS inputs and projection are synchronized atomically.
  Deselected agreements are explicitly cleared by quote edit/issue dialogs.
  Changing insurer in the information panel clears stale agreement/rate inputs
  with an explanation; select a matching agreement before issue. Issue validates
  the selected agreement against the insurer/LOB before changing quote state.
- Issued PUT allows number, addresses, servicing agent, and renewal tracking, not
  writer/branch, insurer/LOB, dates, or financial inputs. Metadata remains
  editable with reconciled history and leaves posted transaction snapshots intact.
- Event PUT uses `PolicyEventUpdateSchema`: number, dates, premium, statement month,
  agreement, and notes only. Ownership, type, context, commission rate, and actual
  commission cannot be overridden. Existing financial-history protection still
  applies, and rejected edits roll back before request auditing can commit them.

See [projection/command regressions](../../tests/test_policy_projection.py).
Optional version checks do not constitute global optimistic locking.

## Financial confirmation and zero amounts

`confirmation_service.py` supplies the shared confirmation/readiness rule.
Policy lifecycle and transaction financial confirmation are separate:

- A financial transaction is confirmed only when its policy is issued, its premium
  is known (including explicit zero), and it has a valid `YYYY-MM` statement month.
  `statement_date` and insurer reconciliation are not prerequisites.
- Otherwise it remains pending, with no commission allocations, gross/actual
  commission, or accruals. Unknown premium is null, never an invented zero.
  Quotes remain pending even when premium and month are supplied.
- NRW/LAP confirm immediately on issued terms without financial inputs and never
  create allocations/accruals. XLC/REI retain the financial readiness rule.
- Issue and renewal require known premium; $0 is valid. Issue without a statement
  month is allowed but its NBS remains financially pending. No statement month is
  invented; an existing quote NBS month is retained if no replacement is supplied.
- Supplying missing inputs through event PUT confirms and calculates atomically.
  Confirmed financial inputs cannot be cleared; another known value can correct
  eligible unreconciled/unpaid history. Paid/matched/reconciled protections remain.
- Ledger writes replace eligible transaction accruals rather than append duplicates.
  Retrying confirmation does not duplicate allocations/accruals. Failed calculation
  or audit rolls back transaction, status, projection, allocations, and ledger.
  Direct recalculation rejects incomplete/nonfinancial/quote transactions.
- API event DTOs/cache expose confirmation status. Explicit-zero premiums and
  commissions serialize as zero. Account/renewal projections and Home conversion
  do not fall back from $0 to the original premium. Account financial-history
  transaction rows retain null amounts; numeric aggregates sum known amounts.
  Active-book premium remains distinct from transaction-period totals.

See [confirmation regressions](../../tests/test_transaction_confirmation.py).
These rules apply to commands, not a bulk repair of legacy transaction statuses.

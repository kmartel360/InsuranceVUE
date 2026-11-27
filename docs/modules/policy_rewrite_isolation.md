# Auto lifecycle rewrite: isolation and legacy impact review

## Agreed boundary

Develop legacy Auto and the policy lifecycle rewrite as separate implementations.
Copy Auto-specific components and rules when needed; do not make one workflow
import the other's implementation or automatically synchronize their copies.
The Auto lifecycle slice is implemented. Commercial form-backed policies have a
separate Coverage Builder Rewrite adapter in Policy Rewrite; other lines remain
deferred until their own lifecycle contracts are defined and tested.

Accounts, members, insurers, commission agreements, authentication, authorization,
audit, optimistic locking, the database connection, HTTP client, application
navigation and UI libraries remain shared application infrastructure. Shared data
is not duplicated. Changes to these contracts still require compatibility review;
separate lifecycle files do not eliminate shared-data or infrastructure risks.

The November 13 retirement approval moves frontend quote creation and prospect
Auto/Home PDF intake to rewrite only. Per-account enrollment is retired for all
future quotes. Do not dual-write policy records or interpret this as permission
to migrate/delete more legacy data. The global new-quote pause remains.

## Ownership

The prospect pipeline and X-Dates now read only open rewrite drafts, including
dashboard/sidebar consumers. Quote links use rewrite routes with rewrite IDs.
The prospect mail command logs mail-app opening and optionally sets an audited,
version-checked Account follow-up; it never re-dates quotes or writes legacy
policies/terms. Existing prospect creation, shared Account/Member ownership,
PDF parsing/intake and conversion remain shared workflows. Legacy quote/import
APIs remain unchanged; no legacy records are migrated, deleted or dual-written.
Prospect deletion explicitly refuses retained rewrite history. No schema change
or migration is required.

Audited transaction and policy-number corrections operate only on rewrite quotes
and their two financial ledgers. They reuse shared audit, authorization,
optimistic locking and the HTTP client without modifying those mechanisms.
Reversal/cancellation handling recognizes recorded financial corrections and
preserves exact inverse amounts; legacy financial and policy tables are untouched.
New rewrite documents resolve the term's current corrected policy number while
retaining immutable source snapshots and existing files. No schema migration or
legacy document-generation change is required.

The full frontend retirement follow-up removes the account quote component's
legacy branch, enrollment client API/types and legacy policy selectors in
account document actions. Retired route definitions are redirect-only and no
longer import old workspaces; backend legacy write routes remain unchanged.
Shared account document storage/general templates, Members and agreements are
preserved. Filesystem imports without current policy options use general
account storage rather than silently accepting legacy policy suggestions.
The deactivation warning reads current/upcoming rewrite terms. Budget and tax
commission inputs now use rewrite earnings. LOB administration offers current
coded/published forms only; changing an obsolete assignment is explicit.
General template administration is account-only; policy templates use the
rewrite library. Shared account/Member/additional-interest mappings remain,
while old policy sources and workflow settings are removed from those editors.
No policy contracts or commission ledger records are migrated/deleted by these
UI changes.

Home binder helpers and deductible control sizing are rewrite-only. Helpers
project the selected saved location's address, coverage limits, guarantee
selection, water endorsements and mortgagees without changing stored contracts.
No legacy Home UI/resolver, model, migration or lifecycle transition is changed.

Typed PDF rules, strict option conversion, source-bound row-overflow confirmation
and PDF metadata/import controls belong to Rewrite Document Templates only.
Existing string mappings remain valid in the same JSON column. The shared
`TemplateService.fill_pdf_form` gains only an optional `flatten=False` validation
mode; its default legacy behavior remains flattened and its existing option
conversion is unchanged. The standalone PDF normalizer writes separate copies.
New rewrite snapshots freeze broker/account document contacts; old immutable
snapshots are not backfilled from live records. Commercial consent gating is
document-only, and single-answer controls retain existing JSON shapes while
rejecting conflicting new answers. No legacy policy, commission, ledger,
builder-definition or shared account schema changes are made.

Commercial loss payees extend only the coded rewrite contract JSON and the shared
rewrite customer-information component. No legacy policy, builder definition,
shared contact, commission or ledger changes are required. The contractor PDF
mapping uses its existing fields; no PDF or database schema changes are made.

Commercial certificate Auto/Excess insurance records extend only the coded
rewrite Liability JSON/schema/UI and its document catalogue. They are manual,
unlinked information and never create financial or lifecycle records. The
prepared certificate uses the existing general template generator; recipients,
certificate descriptions, cancellation-notice days and unavailable brokerage
details are transient generation inputs. No legacy Commercial/Auto UI, shared
model, contact schema, builder definition or migration is changed. The original
certificate PDF is preserved; the revised master has no preselected coverage or
printed example signature.

Rewrite document Print for settings resolve one stable-key vehicle/location from
the chosen saved source, not a hard-coded asset index. Generation also accepts
saved unissued quotes without issuing, reviewing, saving edits or writing policy
transactions. The additive `rewrite_document_selection_001` migration defaults
existing templates to whole-policy context and preserves their indexed mappings.
Only the existing pure client-side fuzzy scorer is shared with the legacy
template UI; no legacy resolver, field catalogue or live-data lookup is used.
Dedicated liability slips now use a packaged rewrite-owned PDF master, stable
vehicle selection and four-per-Letter-page pagination. Saved quotes and immutable
issued revisions are explicit sources; generation only saves a rewrite-linked
Document and audit entry, never lifecycle or financial records. The existing
liability-slip category setting and shared PDF renderer/storage/auth remain
infrastructure dependencies. General document actions are added to rewrite
detail toolbars and account policy/quote rows; existing legacy actions are
unchanged. No migration or shared model change is required.
Current-saved issued document sources reuse the latest active recorded change
and its asset corrections; explicit historical revisions remain immutable.
This resolution change is confined to rewrite document generation.

The document-first editor and grouped generation questions are rewrite-only.
Choice values, numeric limits and layout metadata use rewrite `input_fields`;
`rewrite_document_inputs_001` adds only a default-empty `blank_fields` JSON
column to rewrite templates. Existing mappings and legacy template editors are
preserved. One-off answers remain transient; no banking values or input answers
are added to audit records, account data or policy snapshots.

Rewrite Auto document helpers derive combined insured names, vehicle descriptions,
and named coverage amounts/statuses from the chosen saved quote or immutable
issue/change/cancellation snapshot. No legacy resolver, policy storage, coverage selection, lifecycle
transition or migration changes are required.

Rewrite document templates now distinguish pinned builder Forms from prebuilt
Commercial, Auto and Home, with shared common-field templates and explicitly
labelled legacy coverage-template sources. The additive
`rewrite_document_sources_001` migration touches only the rewrite document
template table; existing rows/files/mappings are preserved. Form projection reads
published definitions and frozen policy answers, never current account/member
values. Legacy templates, wizard generation, client document lists, financial
calculations and builder definitions are unchanged.

Image-derived Business Interruption and Equipment Breakdown are rewrite-only
non-location coverage components. They extend optional commercial contract JSON,
not the builder definitions or legacy coverages. Existing lifecycle snapshots
carry the answers without a migration, financial recalculation or automatic
document generation. The supplied source images remain unchanged.

Commercial Operations is copied into the coded commercial adapter and rewrite UI,
not rendered through or written back to the builder definition. Its answers use
the existing rewrite contract JSON and shared lifecycle snapshots; no legacy
policy, account/member, premium, commission or ledger data is changed. The shared
rewrite customer repeater adds opt-in indexing and row bounds; existing customer
history repeaters retain their original unbounded, zero-row behavior.

| Surface | Rewrite owner |
|---|---|
| Quote new/edit routes and pages | `frontend-primevue/src/modules/policy-rewrite/` |
| Vehicle, driver, coverage, benefits and preview components | `frontend-primevue/src/modules/policy-rewrite/components/Rewrite*.vue` |
| Policy Information editor | `RewritePolicyInformationPanel.vue`: controlled draft only; cannot save legacy policies |
| Editor data, defaults and normalization | `frontend-primevue/src/modules/policy-rewrite/services/autoEditor.ts` |
| Assignment and coverage rules | Rewrite module's `autoDriverAssignments.ts` and `autoCoverageCompatibility.ts` |
| Catalogue and extraction client contracts | Rewrite module's `autoCoverageCatalogueApi.ts` and `autoReferenceApi.ts` |
| Quote form and command API | `PolicyRewriteAutoQuoteForm.vue` and `services/policyRewriteApi.ts` (rewrite-only files) |
| Marshmallow validation | `app/api/policy_rewrite_schemas.py`; old imports in `schemas.py` are compatibility re-exports only |
| Quote/review/issue API and business rules | `app/api/policy_rewrite.py`, `app/services/policy/rewrite_auto_quote_service.py` |
| Sequential policy changes and reversal | `app/api/policy_rewrite_changes.py`, `app/services/policy/rewrite_change_service.py`, rewrite `PolicyRewriteChangesPage.vue` |
| PDF extractor, preview, catalogue and source-history mapping | `app/services/policy/rewrite_auto/` |
| Persistence | `PolicyRewriteQuote`, `PolicyRewriteChange`, `PolicyRewriteRevision`, `PolicyRewriteTransaction` in root `models.py` |

Copied component filenames are prefixed to avoid Vue auto-registration collisions
with legacy components. Legacy editors, parser services and policy mutation APIs
continue using their original implementations.

### Rewrite-only reference endpoints

All paths below are relative to `/api` and require authentication:

- `GET /policy-rewrite/auto/coverage-catalogue`
- `POST /policy-rewrite/auto/parse-quote`
- `GET /policy-rewrite/auto/members/:memberId/driver-history`

Parsing returns an unsaved preview and deletes its temporary file on success or
failure. Applying that preview changes only the in-memory rewrite draft.

The history endpoint is an intentional **read-only legacy-data bridge**, not a
legacy lifecycle dependency: it reads existing `AutoDriver` records for an
authorized member, using rewrite-owned selection and serialization code. It never
changes those records or imports legacy Auto services. Conflicting histories
remain explicit choices. Legacy table/column changes must review this bridge.
It is not a combined history index of rewrite revisions.

Account linking and explicit member corrections still use common member APIs.
They save independently of a quote and can affect shared member data; issued
rewrite snapshots remain immutable. The existing confirmation/conflict UX stays
in place.

## Required cross-impact review

### Coded commercial Location Information and live coverage (2026-11-12)

- Extracted remote_dev_18 component 3 into rewrite-owned Location Information,
  retaining source layout and controls. The 17 unfinished dropdown lists are
  documented in the module reference and disabled pending the user's choices.
- Added optional stable-ID `locations` to commercial contract JSON. Each building
  owns its address, information and existing coded Location Coverages model.
  The earlier coverage preview is replaced by live per-location editing.
- Shared commercial quote/detail tabs share selection; corrections and change
  views expose the same location editor in editable/read-only contexts. Removal
  is confirmed and targets only that building's information and coverage.
- No shared account address writes, model/migration changes, builder definition
  writes or legacy lifecycle changes. Existing contracts default to no locations.
- Acceptance: two-location editing/navigation, conditional retention, missing
  options, confirmed removal, read-only guards and quote/change submission tests;
  lifecycle tests cover independent coverage, correction, add/remove in changes,
  issue/renewal preservation and invalid location identity/answers.

### Coded commercial Non-Location Coverages and Liability (2026-11-12)

- Extracted remote_dev_18 components 7 (Multi-Peril), 6 (Crime), and 1
  (All-Risks Liability) into rewrite-owned coded components, preserving source
  layouts, tones, row checkboxes, blank rows and non-applicable cells.
- Optional `non_location_coverages` and `liability` objects use the existing
  commercial contract JSON. Explicit coded row keys replace blank source keys.
  No migration, shared model change, builder write or legacy policy change.
- Shared quote/detail/asset/change pages render the added controls only for
  coded commercial contracts. Existing form, Auto and Home paths are unchanged.
  Corrections, policy changes and renewals retain the new answers.
- Location Coverage is a labelled, read-only quote/detail layout preview only.
  It does not create locations or persist policy-wide location coverage answers.
- Acceptance: focused UI/page tests cover editing, preserved unchecked values,
  source layout and read-only views; commercial lifecycle tests cover round-trip
  persistence, correction, changes, renewal and invalid coverage input.

### Coded commercial customer background and history (2026-11-12)

- Added website, experience, current/other policy history, commercial insurance
  history and claims groups to the commercial Customer Information component.
  Repeater layout and nullable Yes/No controls are rewrite-owned components.
- The commercial adapter validates optional `customer_information` JSON with
  independent stable-ID rows and ISO dates. Existing contracts default blank
  without rewriting stored snapshots; no migration or shared model change.
- History rows are manual policy answers, not legacy policy/insurer/broker
  writes. Status flags leave rows available; conditional hiding retains answers.
- Acceptance: component editing/read-only/visibility tests and commercial
  lifecycle tests cover saved history through review, issue, audited correction,
  policy changes and renewal, plus invalid/duplicate row rejection.

### Coded commercial Customer Information formatting (2026-11-12)

- Restored the source Customer Information draft's stacked blue groups, compact
  label/control rows and responsive address/name layouts in the coded components.
  The remote builder definition is unchanged.
- Consent controls all detail visibility, including phone and home address;
  unchecked consent hides rather than clears existing answers. The rule also
  applies to issued/read-only rendering. Policy Information's declaration stays
  separate, and the agreed single date-of-birth control is retained.
- No API, contract schema, database or legacy workflow changes.
- Acceptance: component tests cover complete detail visibility, retained values,
  sourced postal controls and read-only views.

### Standalone coded commercial Location Coverages (2026-11-12)

- Extracted the remote_dev_18 Location Coverages draft into a rewrite-owned,
  controlled Vue component. The builder definition remains unchanged.
- Its per-location answer types are exported by the shared rewrite API module;
  no API calls, backend schema changes, policy persistence or routes were added.
  Location Details and location binding are explicitly deferred.
- Existing coded commercial, form-backed, Auto/Home and legacy workflows are
  unchanged. No policy-wide placeholder or migration was introduced.
- Acceptance: component tests cover source layout, independent answer updates,
  retained unchecked values, laptop inputs, location model switching and
  read-only guards.

### Coverage Builder Rewrite static labels (2026-11-11)

- Added a rewrite-only Label only field type in the component editor, renderer
  and definition schema. It displays escaped text in the existing row grid,
  without an answer, data key or published answer binding.
- Component and form rule sources exclude labels. Shared account/member data,
  policy snapshots and legacy builders are unchanged. Decision: no legacy port
  or database migration.
- Acceptance: component publication, invalid answer settings, output/rule
  exclusion, editor authoring and design/editable/issued rendering tests.

### Coverage Builder Rewrite row layout and sourced controls (2026-11-11)

- Rewrite definition schemas, field-list renderer and component editor now
  support equal-cell lines (1–4 controls), spanning controls, explicit line
  breaks and per-group labels. Sourced fields retain read-only input controls.
- Coverage Builder Rewrite owns these presentation settings. Keys, answer
  storage, source resolution and review/issue snapshots are unchanged.
  Existing published definitions are not migrated or rewritten.
- Legacy builders, Auto/Home editors and shared account/member APIs are
  unchanged. Decision: no legacy port or shared-data migration.
- Acceptance: focused schema/API, definition, renderer and editor tests cover
  persistence, published identity compatibility, hidden-cell stability,
  legacy conversion and sourced controls that cannot override source values.

For every future legacy Auto/lifecycle change, append an entry below **in the same
change**, even when the conclusion is "no rewrite impact." Apply the same review
to rewrite changes affecting shared contracts.

Each entry must record:

1. Changed files and behavior.
2. Relevant rewrite copy, shared service, schema, or historical-data bridge.
3. Whether a change is needed on the other side, and why.
4. An explicit decision: no action, separately ported fix, or deferred work.
5. Tests/acceptance evidence for each affected workflow.

Never automatically port a fix merely to keep copies identical. A deliberate
port must be reviewed and tested against that workflow's own business contract.
Schema migrations touching shared entities or source-history columns require
review even if neither workflow's application files changed.

## Rewrite Renewals Pipeline

The separate `/rewrite-renewals` page reads issued rewrite terms through
`GET /api/policy-rewrite/renewals`. Results are scoped to the authenticated
writing agent and include only expiring terms without an issued rewrite renewal
or an unrestored rewrite cancellation. Month and 30/60/90-day filters mirror the
legacy Renewals page.

Pipeline status is stored on `PolicyRewriteQuote` and changed through the
versioned `PATCH /api/policy-rewrite/renewals/:quoteId/status` command. The
Non-Renew action changes only this rewrite pipeline status; it does not cancel
coverage or create a financial transaction. Renew opens the rewrite renewal
flow, which keeps changes within rewrite quotes and ledgers. The rewrite renewal
dialog supports Auto and Home; Home renewal drafts open in the Home quote editor.
At-risk premium includes confirmed rewrite policy changes effective by today,
and estimated agent commission uses the quote's stored commission basis.

## Impact log

### Certificate brokerage and branch fields

Rewrite documents expose the assigned brokerage name and branch office address.
New snapshots preserve the office details; older snapshots resolve them using
their saved organization assignments. Generation does not rewrite policy
snapshots or organization records. No schema or legacy document changes.

### Auto Application Remarks

Auto Application Remarks extend only the rewrite Auto contract, quote/change
form and saved-snapshot viewer. Optional underwriting and operator information
does not purchase/decline coverage, add policy drivers, impose issue requirements
or write financial records. Vehicle discussions use stable vehicle keys.
Administrators may correct remarks through the existing audited Edit assets
workflow. Every renewal clears all remarks, including approvals and vehicle
discussions, while retaining its unchanged predecessor source.
The dedicated PDF download uses saved quote/current issued details or an exact
recorded revision, paginates all information and leaves signature lines blank.
It retains the supplied PDF's original wording and artwork, expands its native
coverage-answer rows per vehicle and references overflowing answers in numbered
continuations. The packaged layout master requires no administrator setup.
Page-one alternatives are replaced by the selected answer; inapplicable details
remain saved but are not printed. Account Executive defaults to the writing
agent with editable overrides. Vehicle use/percentage come from vehicle data,
and lapse history is reference-only; neither source infers manual confirmations.
It does not store a Document, capture signatures or change legacy Auto.
Shared document context accepts recorded revisions only through an explicit
report-only opt-in; general template generation remains issued-revision-only.
No model, migration, shared member or organization changes are required.

### Independent Coverage Builder Rewrite

- **Change:** additive admin routes/navigation and a separately registered
  coverage-builder API/library. See [Coverage Builder Rewrite](coverage_builder_rewrite.md).
- **Boundary:** no legacy builder renderer/service changes, no Auto/Home/lifecycle
  changes, and no policy coverage attachment or answer writes. Auth, database,
  HTTP client, UI libraries and navigation are shared infrastructure only.
- **Decision:** retain every existing builder and policy path. Policy integration
  and copying legacy form definitions require separate later work.
- **Evidence:** rewrite API/schema/versioning tests and frontend renderer/editor
  tests; existing builder regression tests cover continued compatibility.

### Account merge includes rewrite quotes

- **Change:** `ACCOUNT_REFERENCES` in the legacy-owned `app/services/merge_service.py`
  now lists `PolicyRewriteQuote.client_customer_code` (kind `rewrite_quotes`).
  Merging accounts moves the source account's rewrite quotes to the surviving
  account, shows their count in the preview and records them in the merge audit.
  `MergeClientDialog.vue` labels the new kind. Revisions, changes, cancellations
  and ledger rows reference the quote, so they follow it; generated documents
  already moved through the existing `documents` reference.
- **Why:** the quote FK is `ondelete=RESTRICT` and was not in the merge plan, so
  merging an account that had rewrite quotes failed when the source account was
  deleted. `test_account_merge_plan_covers_every_declared_account_fk` flagged it.
- **Boundary:** no rewrite schema, service or migration change. The enrollment
  flag (`policy_rewrite_enabled`) only gates creating new rewrite quotes, so moved
  quotes stay visible and operable on a surviving account without it; the flag is
  not merged.
- **Open item (legacy):** the customer-code change command in
  `app/api/account.py` still re-points a hard-coded subset of references and does
  not cover rewrite quotes (or several other account references).
- **Decision:** no action on the rewrite side; the rename command is deferred.
- **Evidence:** `tests/test_merge_safety.py` (`test_account_merge_moves_policy_rewrite_quotes`
  and the all-FKs coverage test); `MergeClientDialog` label added.

### Coverage-template line adapter (backend)

- **Change:** lines with an admin-assigned `coverage_template_id` (Commercial,
  Garage, and any later line) use the shared `template` adapter
  (`rewrite_lines/template.py`); an assigned template takes precedence over
  `coverage_type`. Stored contracts are
  `{schema_version, template_version_id, coverage_template_id, specialty_step_ids, values}`
  with `values` keyed by form-component code, matching Commercial Coverage v2.
- **Freezing:** `rewrite_template/structure.py` builds the template structure
  (`section_config` component order is authoritative; specialty steps add their
  linked components) and stores it once per hash in
  `policy_rewrite_template_versions` (migration `rewrite_template_versions_001`).
  Quotes rebind to the live template on each save; changes keep the issued
  version and only add newly attached specialty steps, unless
  `use_current_template` is sent; renewals rebind to the current template.
  Values outside the structure are pruned, so renewals carry over only the
  fields that still exist.
- **Warnings:** required template fields never block; `contract_warnings` on
  each quote lists them, using the same `conditional` / `visible_if` /
  `required_if` rules as `DynamicForm.vue`.
- **Registry:** `LineAdapter` gained optional `bind_line`, `prepare_renewal`,
  `contract_warnings` and `owns_contract` hooks; `prepare_change` now receives
  `line=`. Dispatch checks the stored contract first, so a quote keeps its
  adapter if an admin later reassigns the line. Auto and Home are unaffected.
- **API:** quotes now include `contract_type` and `contract_warnings`;
  `GET /api/policy-rewrite/lines/<id>/template` and
  `GET /api/policy-rewrite/template-versions/<id>` serve live and frozen structures.
- **Quote discovery:** `coverage_type=template` on quote options returns active
  lines with active assigned templates; Auto/Home options and list filters omit
  template-assigned lines, honoring template-adapter precedence. The
  `coverage_type=template` quote-list filter uses the saved `template_version_id`,
  so it finds template contracts independently of the line's display
  `coverage_type`. Unfiltered account quote lists already include all contract
  types.
- **Evidence:** `tests/test_policy_rewrite_template_lines.py` (dispatch, pruning,
  warnings, version de-duplication, endpoints, quote options/listing, and quote
  → issue → change → renewal).

### Shared Policy Information panel for Home

- **Change:** `RewriteHomeQuoteForm.vue` now renders `RewritePolicyInformationPanel.vue`
  (the same panel Auto uses) with the agreement selector, statement month and notes
  in the same layout. The panel gained `hideRiskAddress`; Home sets it because the
  risk location belongs to the Property tab, and the Home payload always sends
  `risk_same_as_mailing: true` with every `risk_*` field null.
- **Data:** forward migration `rewrite_snapshot_contract_key_001` renames the
  legacy `auto_contract` snapshot key to `contract_data` in revisions, changes,
  cancellations and quote renewal-source snapshots, so saved Auto snapshots show
  their Drivers and Vehicles tabs again.
- **Evidence:** type-check passes; the full frontend suite passes 510 tests,
  including the Auto quote form tests after their stale `autoOptions` mock was
  corrected to `quoteOptions`.

### Complete rewrite detail transaction history

- **Change:** policy detail now combines opening NBS/RWL, PCH/PCH_REV and lifecycle
  XLC/XLC_REV/PCH_VOID/PCH_RESTORE/ADJ records instead of representing only issue
  revisions. Account and detail views share `buildTransactionRows` in rewrite
  `policyPresentation.ts`, with namespaced IDs and deterministic ordering.
- **Data boundary:** existing changes/cancellations/revision reads must match
  the loaded aggregate version. Failed/mismatched reads show unavailable history
  with reload, not a partial successful ledger. Snapshot navigation remains for
  opening/PCH rows with recorded issue revisions; other versions remain unknown.
  Drafts/reviews are excluded, zero is preserved and pending amounts stay unknown.
- **Decision:** first ordered UI gap completed; no backend/schema change, legacy
  port, financial recomputation or staging-data mutation. Quote/renewal-draft
  withdrawal remains the next separate item.
- **Evidence:** 97 focused account/detail tests pass, including every ledger kind,
  cross-store ID collisions, draft omission, snapshot immutability, zero/unknown
  values and stale reads. Typed lint, type-check and production build pass. Full
  frontend suite passed 480 tests with one older account Change-URL expectation
  failure outside transaction-history behavior.

### Automatic renewal-date agreements and optional advanced draft

- **Change:** renewal options load automatically and resolve RWL eligibility on
  renewal start, not insurer issuance. The eligible current agreement is preferred,
  followed by a unique equivalent/named successor or sole eligible option. The
  main dialog displays insurer/label/rate; Advanced Renewal Options provides an
  override and Prepare Renewal Draft for varied coverage/terms. Explicit override
  IDs are validated server-side. Stale option responses cannot replace newer data.
- **Rules:** issuance opens 45 days before renewal start; drafts can be prepared
  earlier. The stated 60-day agreement creation lead is an operational premise,
  not a new shared-CRUD timestamp restriction. Required insurer-issued input is
  removed, older supplied timestamps remain supported, and no dates are invented.
- **Schema/shared impact:** `rewrite_renewal_date_basis_001` relaxes only the
  rewrite renewal-context check to allow a nullable insurer-issued timestamp.
  Issued snapshots/rates and legacy renewal/commission commands are not migrated
  or recomputed. Downgrade is blocked when it would require inventing timestamps.
- **Decision:** rewrite-specific structural rule change, requiring deployment
  migration; no live database/schema update performed by this task.
- **Evidence:** 25 focused dialog tests pass; backend renewal/default/override/
  window cases pass. Broader backend suite passed 220 tests with one revision-order
  assertion failure; that assertion passes in isolation. Baseline migration replay
  reaches the new head with zero ORM/schema drift. Typed lint, type-check and build
  pass. Full frontend suite passed 478 tests with one older account Change-URL
  assertion failure outside renewal behavior.

### Atomic one-step renewal dialog

- **Change:** the rewrite renewal dialog uses one Renew Policy action with a
  legacy-style summary. Auto term selection moves into collapsed Advanced
  Renewal Options. It no longer calls draft creation, review and issue separately.
  A new `POST .../renewals/issue` command validates and copies the current issued
  contract, records internal immutable review/issue snapshots and one RWL
  transaction, audits and commits atomically. Required financial choice remains.
- **Ownership:** `RewritePolicyActionDialog.vue`, `renewAutoPolicy` client,
  renewal schemas/route/service and shared rewrite snapshot/issue producers.
  Existing quote issue and draft-renewal endpoints reuse the same producer and
  retain their contracts. Source keys, copying, RWL agreement-date eligibility,
  aggregate versions, duplicate renewal protection and current term remain intact.
- **Decision:** rewrite-only UX/command enhancement; no legacy port, schema
  migration or live database changes. Validation, audit and response-building
  failures cannot leave a persisted renewal draft or partially issued term.
- **Evidence:** 161 quote/renewal backend tests and 22 focused frontend tests
  pass, including current PCH copying, zero/pending/finalized finance, audit
  rollback, invalid financials and duplicate/stale requests. Scoped typed lint,
  type-check and production build pass. All database tests used guarded disposable
  PostgreSQL; no live records were touched.

### Consistent focused new-change entrypoints

- **Change:** the account Policies Change button now sends `action=new`, matching
  the policy-detail Change button. New-mode workspace loads clear prior saved
  change selection and expose the effective-date/time field at the top, without
  a change-history list. Explicit saved-draft links still open that draft.
- **Boundary:** rewrite navigation/view initialization only. No automatic draft
  creation, backend/lifecycle changes, legacy port or saved-data mutation.
- **Decision:** focused new-change entry from all current rewrite Change buttons.
- **Evidence:** account navigation, focused entry/date-field, existing draft link
  and isolated reversal tests pass. Scoped typed lint and frontend type-check
  pass. An initial combined run had a reversal-confirmation test failure; the
  isolated rerun passed without altering reversal behavior.

### Save-to-issue UX and personal Auto calendar terms

- **Change:** account Quotes no longer offers a manual Review action. The rewrite
  issue dialog prepares a missing current snapshot automatically after checking
  the loaded version. Saved changes and renewals similarly prepare their current
  snapshot on Issue; review acknowledgement buttons/checkboxes are removed.
  Financial pending/finalized choices, known-premium and concurrency safeguards
  remain explicit. Backend immutable review/issue contracts remain unchanged.
- **Term rules:** personal Auto renewal UI chooses 6 or 12 calendar months and
  derives expiry from the contiguous renewal start. Backend rewrite create,
  update, issue and renewal creation reject other personal Auto lengths. Existing
  LOB business segment/coverage classification and commercial-vehicle flags
  preserve Home/commercial exceptions. No schema migration or issued-data rewrite.
- **Renewal dates:** actual insurer issuance remains recorded and cannot be in
  the future. It selects the dated RWL insurer agreement; internal branch/agent
  agreements use renewal start, and financial statement month remains separate.
- **Decision:** rewrite-focused UX/rule update; no legacy/Home/commercial
  lifecycle port. Existing audit, locking and saved agreement/snapshot behavior
  is retained.
- **Evidence:** 141 quote/renewal backend tests pass on guarded disposable
  PostgreSQL, including personal Auto month-end/leap-year lengths, exception
  classifications and actual-insurer-date RWL rates. Focused frontend issuance
  tests, type-check, scoped typed lint and production build pass. Full frontend
  suite has 472 passing tests and two PDF-import failures outside the issuance/
  renewal changes; these were not repaired as part of this rule change.

### Contract-detail tabs in the rewrite change workspace

- **Change:** `PolicyRewriteAutoChangesPage.vue` removes its draft/history table
  and shows saved contract details in Policy Information, Drivers, Vehicles &
  Coverages and Changes tabs, with Financials for recorded transactions. Exact
  draft links remain authoritative; direct visits select the latest saved change
  and new-change entry shows the latest contract without creating a draft.
  `RewriteContractDetails.vue` uses the existing vehicle renderer and shared
  `driverPresentation.ts` identity/licence/history/assignment grouping. The
  editing form accepts optional tab slots for Changes; save/review selects it.
- **Identifiers:** `RewriteChangeComparison.vue` and an opt-in snapshot-renderer
  vehicle-name map replace raw keys with readable vehicle labels. Contract-detail
  driver assignments also omit internal-key suffixes. Stored IDs/snapshots and
  stable-key difference matching remain unchanged.
- **Relevant boundary:** rewrite-only presentation; legacy Auto, backend change
  commands, financial rules, Member APIs and immutable revisions are unchanged.
  The new read-only panels do not fetch or normalize against live profiles.
- **Decision:** no legacy port, schema change or persisted-data normalization.
- **Evidence:** 96 focused detail/change tests plus the real editor Changes-tab
  test pass; type-check, scoped typed lint and production build pass. Full suite
  has 465 passing tests and three failures; affected-page tests pass on the focused
  rerun. Browser preview could not finish loading, so visual acceptance remains
  unverified.

### Policy Information-only history and change-draft withdrawal

- **Change:** rewrite contract detail shows Change Drafts above issued-only
  Transaction History only on Policy Information. Review-only rows and verbose
  Type/version labels are omitted; Version is its own rightmost column. Draft
  Open links select the exact draft editor, and Withdraw requires confirmation.
  Frontend and route types support `withdrawn` drafts and explicit draft links.
- **Backend boundary:** the account-scoped change command adds `withdraw`, using
  the existing strict version schema, aggregate lock/check and audit transaction.
  Only unissued drafts without financial transactions can transition. Drafts and
  immutable reviews are retained; coverage and transaction history are unchanged.
  Withdrawn drafts cannot be edited, reviewed or issued. Migration
  `rewrite_change_withdrawal_001` widens the change-status check; downgrade blocks
  when withdrawn records exist instead of reactivating them.
- **Shared impact:** only the rewrite change model constraint changes; no shared
  Member, legacy policy, commission-calculation or navigation contract is altered.
  Legacy Auto is not ported. Draft links have distinct full-path cached views.
- **Decision:** rewrite-only feature with a required deployment migration. No live
  database migration or data cleanup was performed.
- **Evidence:** 95 focused frontend tests, typed lint, type-check and production
  build pass. 91 backend change/cancellation tests and five focused withdrawal/
  authorization checks pass on guarded disposable PostgreSQL. Baseline migration
  replay reaches the new head with zero ORM/schema drift. Full frontend run has
  464 passing tests and two quote/PDF-import failures outside the changed files;
  failures also occur in that isolated test file and were not changed here.

### Changes-only rewrite contract comparison

- **Change:** `PolicyRewriteAutoChangesPage.vue` uses rewrite-only
  `snapshotChanges.ts` to show changed nested fields/items in Before/After panels
  instead of entire changed sections. Vehicles, drivers, coverages and keyed
  lists match saved identifiers; unchanged rows are omitted, additions/removals
  remain explicit and zero/false values are preserved. Structured coverage notes
  are compared field by field; free-text notes remain unchanged in representation.
- **Relevant boundary:** rewrite comparison presentation only. The helper does
  not mutate saved snapshots. Source contracts, edits, backend review/issue rules,
  immutable revisions, shared infrastructure and legacy Auto are unchanged.
- **Decision:** no legacy port, backend change or stored-data normalization.
- **Evidence:** 23 focused change-page/comparison tests, type-check, scoped typed
  lint and production build pass. Full frontend run has 460 passing tests and one
  PDF-import failure outside the changed files; that test passes in isolation.
  Browser preview verification could not complete because the temporary change
  page harness did not finish loading; no visual acceptance is claimed.

### Matching rewrite transaction and change-draft history tables

- **Change:** `PolicyRewriteAutoDetailPage.vue` labels its saved-snapshot list
  Transaction History and uses Effective Date, Type, Premium, Commission and
  Statement Month. Review/issue navigation remains available and clearly labelled.
  `PolicyRewriteAutoChangesPage.vue` uses matching columns/styling for its draft
  and change list, retaining status and selection links. Shared rewrite-only
  `transactionHistory.ts` formats 12-hour wall times without a timezone suffix.
- **Data boundary:** opening and PCH financial values come from recorded
  transactions; reviews and drafts do not receive invented commission/months.
  Detail reads the existing change-list API when needed to match PCH rows; a
  lookup failure warns but keeps saved snapshots usable. No financial calculation,
  timestamp interpretation, command, snapshot, backend or shared contract changes.
- **Decision:** rewrite presentation/read integration only; no legacy port or
  migration. Unknown amounts display `-`; recorded zero remains $0.00.
- **Evidence:** all 457 frontend tests pass, including 86 focused history/detail
  tests for column order, navigation, renewal/PCH matching, draft/zero values,
  failed lookups and midnight/noon formatting. Type-check, scoped typed lint and
  production build pass. Desktop/mobile browser checks confirm the requested
  columns and locally scrolling tables without page overflow. Global `vp check`
  remains blocked by formatting issues in 36 other files, left unchanged.

### Rewrite quote and renewal-draft withdrawal

- **Change:** Account Quotes retains withdrawn rewrite quotes and renewal drafts
  in history, labels them `Withdrawn`, and offers a confirmed, version-checked
  archive action only for active unissued records. The account-scoped backend
  command retains quote/review snapshots and audit history; it rejects issued,
  repeated, stale or financialized withdrawal attempts.
- **Relevant boundary:** `policy_rewrite_quotes.status` adds `withdrawn` through
  `rewrite_quote_withdrawal_001`. Renewal drafts use the same rewrite-owned
  command; their issued predecessor and any existing transactions remain
  unchanged. No legacy policy, shared commission or member behavior is changed.
- **Decision:** rewrite-only archive behavior; no legacy port, hard deletion or
  live database migration. Deployment requires the new migration; downgrade
  refuses when withdrawn records exist rather than reactivating them.
- **Evidence:** quote and renewal withdrawal tests pass (11 focused backend
  checks) on guarded disposable PostgreSQL; frontend Quotes-tab tests pass
  (11 tests) with type-check. Migration replay reaches
  `rewrite_quote_withdrawal_001` with zero ORM/schema drift operations.

### Issue Change from the rewrite change editor

- **Change:** `PolicyRewriteAutoQuoteForm.vue` offers an opt-in Issue Change
  action alongside draft saving. `PolicyRewriteAutoChangesPage.vue` saves the
  current validated edits, reviews using the returned aggregate version, then
  opens the existing financial/issue confirmation. Final issue uses the reviewed
  version and still requires an explicit pending/finalize choice. Save/review
  failures keep edits visible and do not attempt issue or automatically retry.
- **Relevant boundary:** rewrite editor and versioned change commands only.
  Quote/renewal saving remains unchanged when no issue callback is supplied;
  shared Member confirmations still run before persistence. Backend review,
  issue, financials, audit and snapshot contracts remain authoritative and
  unchanged. Legacy Auto editors are not ported or rerouted.
- **Decision:** no legacy port, new backend command or lifecycle-rule bypass.
- **Evidence:** 68 form/change-workflow tests pass, including callback selection,
  save/review failures, returned-version sequencing, busy-state release and
  explicit financial confirmation before issue. Type-check, scoped typed lint
  and production build pass.

### Ordered read-only rewrite vehicle details

- **Change:** `RewriteAutoVehicleDetails.vue` groups its left side into Vehicle
  Details, Ownership, Usage and Quoted Premium. One-way Commute is next to annual
  and business kilometres; missing commute values remain unknown. Recorded
  commercial and lender details remain available. Left-side values no longer
  receive automatic capitalization, preserving `km` and recorded use/ownership.
- **Relevant boundary:** rewrite saved-contract presentation only. Coverage,
  endorsement and Accident Benefits rendering, standard Auto viewers/editors,
  shared data, parsers and immutable contract snapshots are unchanged.
- **Decision:** no legacy port, schema change or persisted-data normalization.
- **Evidence:** 73 vehicle/detail tests pass, including exact group/field order,
  currency and kilometre formatting, zero-versus-missing values and unchanged
  snapshots. Type-check, scoped typed lint and production build pass. Synthetic
  desktop/mobile checks at 1600px/390px confirm aligned labels/values and no
  horizontal overflow; the coverage pane remains on the right at desktop width.

### Ordered read-only rewrite driver details

- **Change:** `PolicyRewriteAutoDetailPage.vue` renders Identity, Licence
  Information, Insurance Information and Vehicle assignments in explicit order
  instead of dumping the driver object. Driver-only missing values use `-` via
  an opt-in `RewriteSnapshotFields.vue` property; saved empty histories remain
  None and false remains No. Names remain adjacent; licence class is retained.
  Missing years licensed are derived from valid G2 and the selected snapshot's
  term start date, while imported values (including zero) take priority.
- **Relevant boundary:** rewrite read-only presentation and its snapshot
  renderer only. Standard Auto viewers/editors, the parser, shared Member data,
  policy commands and immutable revision persistence are unchanged.
- **Decision:** no legacy port, schema change or stored-data normalization.
- **Evidence:** 63 saved-detail tests pass, including ordered labels, nested
  saved identity, missing/false/empty distinctions, G2 anniversary boundaries,
  invalid/future dates and unchanged snapshot values. Type-check and scoped typed
  lint and production build pass. Synthetic browser checks at 1600px and 390px
  confirm side-by-side/stacked panels, no horizontal overflow and no overlapping
  labels/values. The full frontend run has 437 passing tests and three failures
  outside the changed files (GoogleContactSyncDialog, standard DriverCard and
  VehicleCoverageGrid). Global formatting checks report 36 other files; neither
  those failures nor unrelated formatting were changed here.

### Legacy-aligned rewrite policy rows and explicit action dialogs

- **Change:** rewrite account Policies now ports the active legacy table/expansion
  organization, with compact Coverage/Change/Renew/More controls, a lazy recorded
  transaction ledger and explicit renewal/cancellation/withdrawal/financial dialogs.
- **Ownership:** `RewriteAccountPolicies.vue`, `RewritePolicyActionDialog.vue`,
  rewrite presentation helpers and `policyRewriteApi.ts`. Existing rewrite
  quote/detail pages correctly retain and label RWL finance.
- **Shared impact:** the existing shared Account host reload event is reused;
  no shared Axios/auth/audit contract changes. `ClientQuotesTab.vue` only corrects
  the rewrite opening badge from hard-coded NBS to NBS/RWL. Legacy policy rows,
  action implementations and persistence are unchanged. No legacy Auto
  component/service dependency is introduced.
- **Decision:** separately ported presentation only; rewrite business rules stay
  authoritative. Legacy document/lapse/non-renewal controls are not falsely wired
  to rewrite records. Follow-up tracking stays deferred.
- **Evidence:** targeted frontend tests cover layout, ledgers, finance/zero amounts,
  exact-impact commands, same-term withdrawal, renewal draft review/issue,
  retained conflicts and RWL edit eligibility. Synthetic browser checks cover
  layout/actions without database writes; real PDF browser-to-database acceptance
  remains a separate workflow pass.

### Explicit renewal cancellation and same-term withdrawal

- **Change:** renewal-only from-start cancellation, exact opening RWL inverses,
  separate later-change void/restore and date-based withdrawal of the same term.
  No automatic renewal drafts or Not Renewed follow-up/reopen records.
- **Ownership:** existing rewrite cancellation service/API/schema/ledger,
  `rewrite_renewal_cancel_001`, and opening-finalization inverse propagation.
- **Shared impact:** root models add nullable RWL-source linkage and a defaulted
  cancellation discriminator; guarded reset deletes owned source chains in order.
  Shared agreements/auth/audit remain unchanged. No legacy lifecycle/UI imports,
  writes, migrations of legacy records or cross-term synchronization.
- **Evidence:** four-PDF-derived tests cover pending/confirmed/zero finance,
  exact saved commissions, later changes, withdrawal boundaries/expiry, repeated
  cycles, access/version/impact validation, audit rollback and populated reset.
  Source PDFs are quotes, not renewal notices; browser workflow remains unverified.

### Independent renewal terms and natural expiry

- **Change:** rewrite-only same-insurer/same-number contiguous renewal chains,
  actual insurer-issuance-based RWL agreement selection, known premiums,
  explicit stale-source fresh drafts and natural expiry projections.
  Insurer eligibility uses issuance; internal RWL splits use term start.
- **Ownership:** `rewrite_renewal_service.py`, `policy_rewrite_renewals.py`,
  rewrite schemas, renewal metadata on `PolicyRewriteQuote`, and RWL support
  in the existing rewrite opening ledger/review/issue/finalization commands.
  Existing NBS agreement behavior and immutable snapshots are not migrated.
- **Shared impact:** metadata/API registration and guarded reset gain explicit
  renewal-chain FK handling. Common accounts/agreements/locking/audit remain
  shared; no legacy Policy/PolicyTerm/Auto services or UI commands are modified.
- **Decision:** no legacy port or dual-write. Time-derived expiry does not run
  the legacy expiry command or invent cancellation transactions. Browser
  refinement and follow-up are deferred; explicit renewal cancellation is
  covered by the separate entry above.
- **Evidence:** four-PDF-derived renewal tests cover issuance-date predecessor/
  successor rates, strict internal RWL tiers, independent financials, stale
  source drafts, amendment constraints, old/new Toronto expiry boundaries,
  cancelled predecessors, existing renewal-term servicing, audit rollback,
  downgrade refusal and reset. The original PDFs do not contain renewal notices;
  renewal amounts/dates are explicit synthetic acceptance inputs.

### Cancellation, continuous restoration and linked adjustments

- **Change:** added rewrite-only cancellation preview/commit, immediate PCH
  blocking, continuous rescission/reinstatement, exclusion/restoration of later
  issued changes and a linked cancellation financial ledger. Unknown refund at
  restoration becomes explicit pending $0; later statement adjustments are
  independently entered, not automatically balanced.
- **Ownership:** `rewrite_cancellation_service.py`, `policy_rewrite_cancellations.py`,
  strict rewrite schemas and two new `PolicyRewrite*` models/tables. Existing
  quote/change DTOs gain recorded/effective facts and combined financial totals.
  Issuance `status` and original NBS/PCH IDs/contracts remain compatible.
- **Shared impact:** API registration and metadata gain the isolated tables;
  guarded reset must include their ownership/FK ordering. Common account/member,
  agreements, audit, authorization and locking behavior is reused, not replaced.
  Legacy Auto services, parser, policy tables and frontend commands are unchanged.
- **Decision:** no legacy port or dual-write. Cancellation frontend controls
  remain deferred; the module documentation keeps an ordered browser/workflow
  acceptance backlog. API passing results do not certify that backlog.
- **Evidence:** real-PDF backend tests cover pending/confirmed amounts,
  cancellation-effective boundaries, stale/invalidated drafts, original-first
  exact inverses, separate adjustments, repeated cycles, access guards,
  rollback and reset. Captured-baseline upgrade/metadata parity is checked
  against the guarded disposable PostgreSQL service, never a remote database.

### Real-PDF lifecycle acceptance and approved lease label

- **Change:** added disposable HTTP acceptance using the four local text-layer
  Auto quote PDFs, explicit non-Auto/image-only rejection and synthetic identity
  handoff. Sequential changes, saved-basis financials, exact reversals, effective
  projections, immutable evidence and guarded reset/reimport are exercised.
- **Finding/fix:** the leased-vehicle source enters `#5a Rent or Lease` but rates
  `#5 Rent or Lease Inc.`. Following explicit approval, only that exact rated
  label is recognized as `opcf_5a`; unrelated `#5` labels still warn.
- **Decision:** rewrite-owned `quote_preview.py` only. No shared models,
  agreements, reset behavior or legacy parser/lifecycle code changed; no
  migration or historical snapshot rewrite. Legacy alias adoption is deferred,
  not silently synchronized.
- **Evidence:** real-PDF acceptance plus rewrite quote/change/reset/rollout
  regressions; synthetic positive/negative alias cases and existing import
  isolation checks. Tests use the guarded local service, not remote data.

### Vehicle-tab presentation aligned with legacy

- **Change:** rewrite saved vehicle expansions now use the legacy Vehicle
  Details / Commercial Details / Lienholder and Coverages / Endorsements /
  Accident Benefits organization, rather than a generic snapshot field dump.
  Empty lender sections and unrelated excluded lease/lienholder rows are hidden;
  recorded lender details, included/unknown coverage and notes remain visible.
  Unset editor ownership keeps optional lender lookup collapsed.
- **Decision:** separately copied presentation into rewrite-owned
  `RewriteAutoVehicleDetails.vue` and the saved-contract page. Legacy components,
  API contracts, saved data and all lifecycle/financial commands are unchanged.
- **Evidence:** saved-view and vehicle-component tests cover absent, partial,
  financed and leased lender records, retained coverage evidence, zero values
  and snapshot immutability; editor tests cover all ownership states.

### Sequential rewrite Auto policy changes

- **Change:** independent drafts, saved before/after review, atomic issue with
  signed/unknown PCH premium, post-issue finalization and explicit latest-first
  reversal. Toronto effective/binding/entry facts stay distinct. Later changes
  must be explicitly reversed before an earlier change; no automatic merging,
  cross-term rebuilding or silent overwrites.
- **Ownership:** new rewrite-only change service/API/workspace and
  `PolicyRewriteChange`. Existing rewrite revisions gain change ownership/types;
  the isolated transaction table supports PCH and exact PCH_REV alongside its
  still-unique NBS row. Existing NBS read/finalize paths explicitly select NBS.
  No legacy PolicyTerm/Auto/ledger/commission writes or lifecycle calls.
- **Shared impact/decision:** the account Policies section displays aggregate
  rewrite net premium and pending financial count. The rewrite quote form has
  an explicit change-draft save callback, locked term identity, saved-agreement
  mode and effective-date catalogue refresh; ordinary quote behavior remains
  tested separately. The shared fake-account reset explicitly owns the new rows,
  respects constrained nullable FK dependencies and checks external draft member
  references. No legacy UI/financial behavior is ported or changed.
- **Evidence:** backend scenarios cover additional/refund/zero/unknown premiums,
  immutable review/issue copies, saved rates, exact reversal, earlier-date
  blocking, stale drafts/versions, scope, DST, admin backdating, audit/calculation
  rollback, NBS compatibility and fake-account reset. Frontend scenarios cover
  draft save isolation, immutable identity, review/confirmation, pending/zero
  finance, stale inputs and explicit reversal. Migration verified against the
  captured baseline in a disposable database; no remote data migration/writes.

### Issued rewrite policies appear in account Policies

- **Change:** account detail loads one account-scoped rewrite list and partitions
  it by `status`: unissued records go to Quotes, issued records to the
  rewrite-owned `RewriteAccountPolicies.vue` section in Policies. Tab counts
  include the corresponding rewrite records. Issue success reloads the account
  and selects Policies regardless of financial status; issued-contract Back
  returns there. Reactivating the account refreshes the list.
- **Boundary/decision:** no backend storage, migration, legacy policy DTO
  conversion or dual-write. The shared account shell hosts a separate rewrite
  table with rewrite-only view actions; legacy policy actions and filtering
  remain unchanged. The legacy empty-policy message is suppressed when issued
  rewrite policies are present. Financial status is displayed separately and
  never interpreted as an in-force coverage status.
- **Evidence:** account tests cover pending/finalized partitioning and counts,
  issue-triggered tab switch/reload, persisted grouping, load errors and
  rewrite-only navigation. Quote tests verify confirmation emits a Policies
  refresh; saved-contract tests verify issued Back navigation.

### Explicit financial choice when issuing a rewrite Auto policy

- **Change:** the account Quotes tab opens rewrite-owned
  `RewriteAutoIssueDialog.vue` instead of issuing immediately. It loads the
  current saved review, shows the policy/term/premium, and requires an explicit
  pending or finalize choice. Finalize accepts only statement month; contract
  premium and saved commission terms are read-only.
- **Command:** `PolicyRewriteAutoIssueSchema` adds an optional `financials`
  object to the existing version-checked issue endpoint. Explicit `null` leaves
  the transaction pending regardless of the quote month; an object finalizes
  within the same database transaction as issue. Version-only callers preserve
  their prior behavior. Both issue-time and post-issue finalization share saved
  snapshot validation and commission calculations.
- **Boundary/decision:** separately implemented within rewrite ownership.
  The shared account tab delegates only its rewrite action; legacy
  `IssueQuoteDialog`, Auto issuance, financial services, schema and tables are
  unchanged. No migration or remote record changes. Issue snapshots still
  exactly copy the reviewed snapshot; an issue-time month never rewrites them.
- **Evidence:** backend regressions cover explicit pending/finalize, saved-rate
  calculation, zero premium/rounding, strict inputs, audit/financial rollback,
  stale and duplicate commands, and later finalization. UI regressions cover
  explicit choice, cancellation, retained inputs, disabled in-flight controls,
  stale/missing review, account-tab delegation and one-request atomic submission.

### Deliberate compact Auto presentation port

- **Change:** adapted the completed legacy Policy Information, driver and
  vehicle/coverage layouts into `RewritePolicyInformationPanel.vue`,
  `RewriteAutoDriverCard.vue`, `PolicyRewriteAutoQuoteForm.vue`,
  `PolicyRewriteAutoDetailPage.vue` and `RewriteSnapshotFields.vue`. Quote
  vehicles and coverages share one tab; saved views use expandable rows and an
  issued-only Financials tab. Embedded rewrite coverage grids retain per-vehicle
  PDF import controls; `RewriteAutoVehicleCard.vue` uses theme-aware compact
  field colours.
- **Boundary:** rewrite-owned components and API clients remain independent.
  Shared UI libraries and existing account/member services are unchanged.
  No legacy files, backend contracts, schemas or saved data are modified.
- **Decision:** separately port presentation only. Historical values remain
  snapshot-based, including missing/unknown data, benefit codes and saved rate
  units. Review, issue, version checks, member correction confirmations and
  month-only financial finalization retain their existing contracts.
  Added compact panels use semantic theme tokens for readable dark-mode fields;
  this does not change legacy styling.
- **Evidence:** quote-workspace regression tests cover combined tabs, embedded
  PDF import and unchanged save payloads. Rewrite driver tests cover grouping,
  collapse, history editing and preserved source data. Saved-view tests cover
  expandable tables, revision selection, immutable rendering and financial
  finalization; legacy driver regressions check the unchanged workflow.

### Post-issue NBS financial finalization

- **Change:** a rewrite-owned month/version command and issued-contract form
  finalize the existing pending NBS transaction. Calculations use the issued
  premium and saved agreement basis; finalization advances the parent version
  and records a trusted-operator audit atomically. Confirmed rows are read-only.
- **Shared/legacy impact:** existing account authorization, audit, optimistic
  locking and HTTP infrastructure are reused. No shared agreement/profile edits,
  legacy finance writes, schema changes, new revisions or contract changes occur.
  Rollout switches gate new quotes, not servicing existing issued records.
- **Decision:** rewrite-only implementation. Financial corrections,
  reconciliation, payouts and legacy ledger integration remain separate work.
- **Evidence:** PostgreSQL regressions cover snapshot preservation, changed live
  rates, explicit zero, cent rounding, rollback, access scope, strict payloads,
  stale commands and confirmed locking. UI/client tests cover month submission,
  duplicate prevention, retained failures and explicit conflict reload.

### Saved rewrite review presentation

- **Change:** the rewrite contract viewer uses stored nested driver identity
  when top-level identity is absent, translates recorded Accident Benefits codes,
  displays fractional commission rates as percentages, and formats claim payments
  as currency.
- **Legacy/shared impact:** none. No legacy components, shared Member profiles,
  parser outputs, saved revisions, quote dates or financial records are changed.
- **Decision:** rewrite-only presentation fix; do not normalize historical
  snapshots against current editor defaults or fetch current Member identity.
- **Evidence:** contract-viewer regressions cover nested-only and missing names,
  revision switching, snapshot immutability, benefit codes and unknown values,
  rate/share units, and zero claim payments.

### Establishing the isolation boundary

- **Change:** copied the currently integrated Auto editors, defaults, coverage
  and assignment helpers, request validation, catalogue and PDF implementation
  into rewrite-owned files. Moved rewrite pages/routes out of the legacy Auto
  module without changing public URLs.
- **Legacy impact:** legacy editors, endpoints, parser and lifecycle persistence
  remain unchanged. The legacy route registry no longer owns rewrite routes;
  the application registers the separate registry. Existing schema import paths
  remain available through compatibility re-exports.
- **Rewrite impact:** the Policy Information component has no legacy save path.
  Initialization makes one initial agreement/catalogue request rather than
  accidentally retrying a failed request through the date watcher.
- **Shared contracts:** accounts, members, agreements and infrastructure remain
  shared. Historical driver prefill is a read-only source-data bridge.
- **Decision:** independent implementations; no legacy behavior port or prospect
  intake change.
- **Evidence:** import-boundary tests, copied coverage/assignment/component
  tests, routed quote tests, source-history and extraction cleanup tests, and
  existing quote/review/issue/rollout and legacy regression suites.

### Legacy prospect applicant contact import

- **Change:** the legacy extractor and preview in
  `app/services/applied_systems_auto_extractor.py` and
  `app/services/auto_policy/quote_preview.py` now expose applicant contacts.
  `ProspectAutoQuoteIntakePage.vue`, `autoPolicyApi.ts` and `prospectsApi.ts`
  support reviewing/editing them. The intake schema, `app/api/policy.py` and
  `quote_import_service.py` persist new profiles or explicitly approved,
  version-checked, append-only contact additions atomically with the quote.
- **Relevant boundary:** the rewrite-owned extractor, preview, editor types and
  quote form remain independent and unchanged. Common Member commands still
  own validation, audit, locking and linked-Account projections.
- **Shared-data impact:** a legacy intake can add contacts to a shared Member.
  Existing values and primaries are preserved; eligible Account addresses may
  update when the Member previously had none. The rewrite can observe those
  shared profiles, but reviewed/issued snapshots are not changed. No lifecycle
  dual-write, enrollment or migration is introduced.
- **Decision:** no rewrite port. Prospect integration remains a separate future
  milestone; any later port must use the rewrite's own parser/UI contracts.
- **Evidence:** synthetic broker/applicant isolation and contact-shape tests;
  local PDF extraction regressions; new/existing Member persistence, duplicate
  and primary preservation, stale-version and atomic rollback tests; intake UI
  review/consent/conflict-reload tests; rewrite import-boundary tests.

### Rewrite immutable contract detail

- **Change:** read-only contract detail is implemented in
`modules/policy-rewrite/pages/PolicyRewriteAutoDetailPage.vue`, with the scoped
`GET /accounts/<code>/policy-rewrite/auto-quotes/<id>/revisions` API.
- **Evidence:** automated acceptance covers create, review, issue and immutable issued reads,
including changed shared profiles, zero premium, pending/confirmed finance,
scope and disabled rollout controls. Frontend tests cover snapshot rendering,
historical selection, account navigation and explicit error states.
- **Shared impact:** no legacy Auto code, shared Member commands or persistence contracts changed.
The shared account Quotes tab adds rewrite-only View navigation; successful
rewrite review/issue opens the saved revision. Legacy actions are unchanged.
- **Decision:** no legacy port or migration. The viewer reads stored JSON
without consulting current profiles or normalizing against a current catalogue.

### Explicit fake-test-account reset

- **Change:** shared Account infrastructure adds a disabled-by-default,
  admin-only maintenance path in `app/api/test_account_reset.py` and
  `app/services/test_account_reset_service.py`. The Account UI requires an
  explicit fake-test designation, deletion preview and typed Account code.
  Migration `test_account_reset_001` adds the designation and durable file
  cleanup receipts. See [the Account reset contract](accounts.md#full-fake-test-account-reset).
- **Relevant boundary:** this deliberately deletes owned legacy and rewrite
  test records, including issued snapshots and financials, to support repeatable
  tests. It does not import either lifecycle service, mutate surviving contracts,
  enroll Accounts, reroute intake or dual-write lifecycle data.
- **Shared impact:** exclusive Members may be deleted; external/historical links,
  rewrite current/revision JSON references and Google links preserve shared
  Members. External dependencies block deletion rather than cascading into
  shared statements/referrals. Audit, Google contacts, insurers, agreements,
  templates and shared configuration survive. Owned document files use an
  exact, recoverable manifest after database commit.
- **Decision:** intentional cross-store deletion only through this separately
  guarded test maintenance command. Normal deactivation and lifecycle commands
  remain unchanged. No parser/editor rule is ported.
- **Evidence:** full legacy issued chains and rewrite review/issue deletion,
  same-code/same-policy-number repeat tests, external current/historical
  rewrite Member protection, database rollback, stale preview refusal and
  file-cleanup recovery tests; frontend designation/confirmation/recovery tests.

### Rewrite PDF insurer selection independent of agreement selection

- **Change:** `PolicyRewriteAutoQuoteForm.vue` matches the parsed carrier to
  distinct insurer IDs before selecting an agreement. Multiple Auto agreements
  for one insurer retain that company while requiring explicit agreement choice.
  Ineligible agreements are never auto-selected; duplicate insurer names across
  different company IDs remain ambiguous.
- **Relevant boundary:** only the rewrite quote form and its tests change.
  Common insurer/agreement data is read, not modified. The legacy/prospect
  importer, parser, entered dates and saved revisions remain unchanged.
- **Decision:** rewrite-only fix; no legacy port or remote data repair.
- **Evidence:** form tests cover personal/commercial agreement ambiguity,
  ineligible agreement preservation, duplicate-company ambiguity and unique-match
  import/save behavior.

### Legacy driver detail and history layout

- **Change:** standard `DriverCard.vue` adds an opt-in compact details/history
  split, enabled in `AutoPolicyWorkspace.vue` and `AutoPolicyChangePage.vue`.
  `AutoPolicyDetailPage.vue` groups read-only driver details on the left and
  convictions, claims, licence suspensions and lapses on the right. Panes stack
  on narrow screens; history tables scroll locally. Existing update handlers,
  history fields, assignments, member linking and save/bind APIs are unchanged.
- **Relevant boundary:** the rewrite-owned `RewriteDriverCard.vue` and its quote
  form retain their separate implementation. The read-only historical-driver
  bridge and shared Member contracts are unchanged; no schema or data changes.
- **Other-side impact:** none required for this presentation-only legacy change.
  Rewrite layout decisions require their own request and acceptance checks.
- **Decision:** no action on the rewrite side; no automatic port.
- **Evidence:** seven focused `DriverCard.test.ts` cases pass, covering compact
  opt-in/collapse, pane placement, immutable detail/assignment updates and all four
  history add/edit/remove controls. All 327 frontend tests pass; the final focused
  driver rerun, scoped typed lint, type-check and production build also pass.
  Repository-wide `vp check` is blocked by formatting issues in 39 other files;
  those files were not reformatted. Synthetic browser
  checks at 1600px and 390px confirm side-by-side/stacked driver panes and locally
  contained history tables without changing backend records. The existing
  page-header action-row overflow on mobile is outside this layout change.

### Legacy policy information layout and commission agreement selection

- **Change:** the shared `PolicyInformationPanel.vue` adds an explicit agreement
  selector for saved policies, filters choices by insurer, line of business and
  start date, and saves the selected agreement and rate together. Its compact
  layout groups policy fields, insureds and addresses. Standard Auto policy
  detail, Edit Assets and Make a Change use that layout; the latter also enables
  compact driver and vehicle editors. The standard New Quote flow retains its
  existing explicit agreement slot and saves the selected agreement on the Policy.
- **Relevant boundary:** the rewrite-owned `RewritePolicyInformationPanel.vue`
  and rewrite quote form remain unchanged. The shared policy/agreement APIs and
  commission data contracts are unchanged; no schema or data migration.
- **Other-side impact:** none required. This is a legacy/shared-panel presentation
  and saved-policy editing change; the rewrite retains its independent agreement
  selection behavior.
- **Decision:** no rewrite port; no automatic synchronization of copied panels.
- **Evidence:** `PolicyInformationPanel.test.ts` covers selection, saved ID/rate,
  date and insurer changes, stale requests, retry, issued-term locking and compact
  layout. `NewPolicyQuotePage.test.ts` and `DriverCard.test.ts` also pass. Scoped
  lint and frontend type-check pass. The Issue Policy bind request preserves the
  agreement already saved on its linked Policy when no override is sent.

### Lifecycle financial adjustment controls

- **Change:** the rewrite Policies transaction ledger now offers **Adjust** for
  confirmed XLC/XLC_REV transactions. The dialog records a signed incremental
  premium, required reason, and explicit pending/confirm-now financial choice.
  The original transaction remains unchanged; every correction is a separate ADJ.
- **Relevant boundary:** the frontend reuses the existing account-scoped
  `/cancellations/transactions/:id/adjust` command, aggregate version check,
  audit and rollback. Only confirmed lifecycle cancellation/restoration rows are
  actionable; NBS, RWL, PCH, PCH_VOID and ADJ rows remain read-only in this flow.
- **Decision:** rewrite-only UI/API-client wiring; no legacy port, schema change,
  migration or live database mutation.
- **Evidence:** 28 focused Policies/action-dialog tests pass, including eligible
  row gating and pending/confirmed payloads. Sixteen focused backend lifecycle
  adjustment/audit checks pass on guarded disposable PostgreSQL. Type-check,
  scoped lint and production build pass.

### Rewrite Home PDF preview parser foundation

- **Change:** added an isolated Home/Condo/Tenant quote-preview parser that uses
  text and word/table coordinates when available, then OCRs only image-only pages.
  The canonical preview includes normalized policy type, risk/building facts,
  effective/expiry dates when explicitly found, rated coverage rows with source
  pages, premium and uncertainty/OCR warnings. It does not expose extracted page
  text or write data. A rewrite-owned type catalogue controls applicable Home,
  Condo and Tenant fields/endorsements; it does not invent selections or carrier
  eligibility.
- **Relevant boundary:** the parser lives under `policy/rewrite_home`; it does not
  call the legacy Home quote import, `HomePolicy` save/bind routes or Auto parser.
  Authenticated read-only endpoints expose preview and catalogue data; the frontend
  client lives in rewrite services. `pytesseract` and Tesseract are already declared
  in requirements/Dockerfile; no dependency or schema migration was added.
- **Decision:** parser/catalogue/preview API foundation only. A Home editor and
  save flow must wait for the rewrite quote's Auto-specific `auto_contract` field
  to become a line-neutral contract envelope, preserving common lifecycle/finance
  behavior and avoiding legacy writes. No legacy port or dual-write.
- **Evidence:** 14 focused backend parser/catalogue/route tests pass, including
  the text-layer Home PDF, OCR/text-layer routing, and scanned Condo/Tenant PDFs.
  Tesseract 5.3.4 recovered their policy types, annual premiums and type-specific
  coverages. Two frontend API-client tests and type-check pass. No database rows
  were written.

### Line-neutral rewrite contract storage

- **Change:** `PolicyRewriteQuote` now stores its line-specific JSON in the
  `contract_data` column. The old `auto_contract` ORM attribute aliases that same
  column, and Auto API responses and new review snapshots include both keys so
  existing Auto consumers continue to work. Auto changes synchronize the two
  snapshot keys. Test-account reset now scans the generic JSON column.
- **Migration:** `rewrite_contract_data_001` renames the column without copying,
  converting or dropping JSON values; downgrade renames it back. Existing
  Auto quote data therefore remains byte-for-byte unchanged.
- **Decision:** shared lifecycle row, versions, commission resolution, NBS issue
  and opening financial commands are now available through line-neutral quote
  routes. Auto keeps its compatibility API and validation; Home uses its own
  schema/catalogue. Home changes, renewal, cancellation and related servicing
  still require LOB-aware contract adapters. No legacy HomePolicy writes or live
  database migration were performed.
- **Evidence:** 132 Auto quote/change backend tests pass, including compatibility
  alias checks; the Home create/review/issue isolation test passes. Migration
  replay reaches `rewrite_contract_data_001` with zero ORM/schema drift operations.
  Frontend type-check passes.

### Rewrite line registry and adapters

- **Change:** new `app/services/policy/rewrite_lines/` package. Each line is a
  `LineAdapter` (contract loader/validator/snapshot, term policy, list identity
  keys, renewal reset fields, PDF parser, coverage catalogue) registered under
  `LineOfBusiness.coverage_type`. Auto and Home are registered; other lines fail
  closed ("not supported by the policy rewrite yet"). Quote create/update,
  review, issue and renewal term checks, and the commission resolver's
  supported-line check, now go through the registry. Removed
  `rewrite_contract_service.py` and `validate_personal_auto_term`.
- **Behaviour:** personal Auto remains exactly 6 or 12 calendar months; a
  commercial-segment Auto line or any commercial vehicle permits custom dates.
  Home is annual by default with custom dates allowed. Line classification no
  longer guesses from LOB names ("fleet", "garage", "home"); it uses
  `coverage_type`/`business_segment` only. `coverage_type="commercial"` is no
  longer accepted until a Commercial adapter exists (there is no real data).
- **Next:** changes, renewal copies and cancellation snapshot validation are
  generalized through adapters in step 3.
- **No migration, no live data touched.**

### Canonical rewrite API (generalization step 2)

- **Change:** removed the `auto_contract` ORM/API/snapshot alias and the
  `/policy-rewrite/auto-quotes` API routes. Quote, change, cancellation, restoration,
  renewal, withdrawal, adjustment and financial commands now use the generic
  `/policy-rewrite/quotes` paths. All current snapshot producers and consumers use
  only `contract_data`; pre-canonical snapshots are deliberately not translated.
- **Validation:** one shared quote request schema delegates contract loading to
  the line adapter before applying term rules. Change requests use a generic
  contract-data field; the line adapter owns shape-specific validation.
- **Frontend boundary:** Auto editors, revision views, comparisons and typed
  payloads use `contract_data`. Auto lists explicitly filter the generic list by
  `coverage_type=auto`, preserving the current Auto-only workspace. Line-specific
  browser page URLs and service/component names remain until the frontend split.
- **Decision:** no legacy port, migration-history rewrite, remote database reset,
  live-data mutation or ledger/commission rule change. The existing forward
  column-rename migration is retained. Step 3 is adapter-driven change, renewal
  and cancellation handling, not more compatibility code.
- **Evidence:** 373 affected backend tests pass, followed by 16 focused canonical
  field, removed-route, malformed-contract and line-filter checks. All 213 tests
  in the six affected rewrite frontend suites pass; the wider account suite has
  one unchanged navigation expectation failure reproduced on `HEAD`. Frontend
  type-check and targeted lint pass. Python compilation passes (Pylance syntax
  checks timed out). Migration replay reaches `rewrite_contract_data_001` with
  zero ORM/schema drift.

### Adapter-driven lifecycle (generalization step 3)

- **Changes:** the shared change API accepts line-neutral `contract_data`.
  The selected adapter loads, validates and snapshots edits; Auto's driver
  assignment normalization and historical member-snapshot preservation live in
  the Auto adapter. Review/issue validation and no-op comparison resolve the
  adapter by the quote's explicit line type. Declared list identities now make
  set-like line data order-independent for no-op comparisons.
- **Renewals:** the shared service resolves the adapter, copies the canonical
  latest issued contract and applies its configured term-specific resets.
  Home resets coverage premium to unknown and source pages to empty while
  preserving selections and limits; Auto resets quoted vehicle premiums to
  unknown. The immutable
  renewal source snapshot remains unchanged for stale-draft detection.
- **Cancellation:** cancellation/restoration keep their shape-agnostic signed
  financial and transaction rules. Before carrying a contract snapshot, they
  resolve its line adapter and require the canonical object, failing closed if
  the line or snapshot is unsupported.
- **Home evidence:** the disposable-database lifecycle integration test now
  creates/issues a Home quote, edits/reviews/issues a property change, prepares
  a renewal with cleared term-specific metadata, and previews/records a
  cancellation from the generic endpoints.
- **Decision:** no new migration, legacy workflow change, live data/database
  access, commission calculation change or ledger change. The shared frontend
  shell remains step 5; these APIs are now line-neutral.
- **Validation:** 345 focused backend rewrite tests pass, including registry,
  Home lifecycle, changes, renewals, cancellations, Auto quotes and PDF
  lifecycle coverage. All 213 tests in the six affected frontend suites pass;
  frontend type-check, Python compilation and `git diff --check` pass.

### Home line adapter (generalization step 4)

- **Validation:** Home drafts may retain incomplete risk-property details, but
  review now enforces the required property fields declared in the Home coverage
  catalogue, alongside the named-insured check. Blank values are treated as
  incomplete; review failure creates no revision and leaves the draft editable.
- **Decision:** line-specific review validation only; no migration, legacy Home
  workflow change, or frontend shell change.
- **Evidence:** 19 Home contract, adapter-registry, and lifecycle tests plus
  four tracked Home review-validation cases pass. Together they cover missing
  and blank required details, draft recovery, and no review-revision write on
  failure. Python compilation and scoped `git diff --check` pass.

### Shared frontend shell and Home quote workspace (steps 5–6)

- **Shared surfaces:** quote and snapshot types, quote listing, issue and
  withdrawal actions, and the issue-confirmation dialog are line-neutral. The
  policy-information snapshot is shared by the issued-policy view and Auto
  change review; it reads only common snapshot fields. Auto driver and vehicle
  tabs and the Auto editor remain line-specific.
- **Account integration:** the account Quotes and Policies tabs now load all
  rewrite lines. Home quote create/edit and saved-contract routes are separate
  from Auto. Home change and renewal controls use the shared lifecycle workspace
  and route Home drafts to the Home editor.
- **Home workspace:** Homeowner, Condo and Tenant quotes use catalogue-driven
  property, coverage and endorsement fields. Drafts may be incomplete until
  review; PDF extraction stays in a preview until explicitly applied and never
  chooses an insurer agreement or saves automatically.
- **Eligible agreements:** the account-scoped
  `/policy-rewrite/quote-options` endpoint requires a registered
  `coverage_type` and returns active line-of-business agreements for the
  requested start date. Auto and Home forms call this shared endpoint.
- **Validation:** 78 Home workspace, account-integration, API and policy-action
  tests pass across seven focused frontend suites. The earlier shared-shell
  baseline also passed 170 tests across six suites; the quote serializer test
  confirms that generic lifecycle responses include `coverage_type`.

### Home policy changes and renewals

- **Changes:** the former Auto change page is now the shared
  `PolicyRewriteChangesPage.vue`. It uses the generic change endpoints and
  chooses the Auto or Home editor and saved-snapshot presentation from the
  explicit `coverage_type`. Home changes retain the saved term, insurer and
  commission basis; review, issue, reversal, version checks and financial
  finalization remain the shared lifecycle flow.
- **Renewals:** the shared action dialog calls the generic renewal endpoints.
  Home starts with a one-calendar-year expiry default while keeping the end date
  editable; preparing a draft opens the Home quote editor. Home wording describes
  property, coverages and addresses rather than Auto assets. Other non-Auto lines
  continue to require an explicit expiry date.
- **Boundary:** Home uses the existing adapter-backed APIs; no model, migration,
  legacy Home workflow, transaction rule or commission behavior changed.
- **Validation:** frontend type-check passes, and 77 focused Home change,
  renewal, quote-form, detail and account-integration tests pass.

### Rewrite document-generation foundation

- **Snapshot source:** document data is assembled from an immutable issued
  `PolicyRewriteRevision`, never from the mutable quote or current account data.
  Shared policy, insured, mailing-address and commission fields are combined
  with contract data exposed by the registered Auto, Home or coverage-template
  adapter.
- **Field picker:** the context builder returns a path/label/type catalogue for
  the values available to a document template. Internal identifiers and
  banking-related fields are excluded. Home risk addresses remain line-specific
  under each Home location rather than being exposed as a shared risk address.
- **Decisions:** no documents besides the change letter will be generated
  automatically for now. Certificate-holder and additional-insured pickers will
  use the existing contacts and allow adding a contact in the dialog; the
  certificate supports one additional insured. Typed one-off inputs are never
  persisted, while the generated files may be saved.
- **Boundary:** this adds only the snapshot-backed context and field catalogue.
  It does not yet add templates, rendering, document storage, automatic
  generation, contact creation or frontend UI.

### Rewrite document backend (Step 2)

- **Ownership:** separate rewrite template model, request schemas, blueprint and
  generation service. No legacy template data is migrated and no legacy policy
  or line-specific generator is used to resolve policy data. Common Word/PDF
  conversion, client storage, contacts, authentication and audit remain shared.
- **Persistence:** the unified `Document` gains nullable links to the rewrite
  quote, issued revision/cancellation and rewrite template. Source records are
  scoped before generation; saved files and downloads use configured storage.
  Failures roll back the document record and remove partial output.
- **Privacy:** template-defined one-off inputs are validated and used only in
  memory. Generation audit stores identifiers/contact IDs only. Errors do not
  log renderer exception text or tracebacks that could contain input values.
- **Shared impact:** legacy document lists exclude rewrite output, and common
  metadata/view/download/delete routes enforce its account scope. Legacy
  reassignment and merge routes cannot detach/merge generated rewrite output.
  Existing shared contact search/create supports future inline contact pickers.
- **Migration compatibility:** with user approval, the snapshot-key migration
  widens Alembic's version column before recording its longer existing ID.
  No revision was renamed and no development/production database was reset.
- **Not included:** built-in template assets, frontend management/dialogs, and
  lifecycle triggers. No additional automatic generation was enabled.
- **Reference:** `docs/modules/templates.md` documents the endpoint and input
  contracts, field mappings, storage and deployment requirements.

### Rewrite document line catalogue (Step 3a)

- **Ownership:** each line adapter can describe the document fields of its
  contract before a policy exists (`LineAdapter.line_field_definitions`); Auto
  and Home derive them from their contract schemas and coverage-template lines
  from the line's live template. `adapter_by_key` resolves an adapter from an
  explicit contract type. The shared context builder owns only the shared
  policy/insured/address/company/line fields and the change/cancellation scopes.
- **Endpoint:** admin-only `GET /api/policy-rewrite/document-field-catalogue`.
  No model, migration, commission, transaction or legacy template behavior
  changed.
- **Privacy:** internal identifiers, commission data and banking-related fields
  are excluded; no policy data is read.
- **Fix:** Word templates now render empty optional values as blank rather than
  the text "None".

### Rewrite document frontend service and Documents panel (Steps 3b–3c)

- **Ownership:** `policyRewriteDocumentsApi.ts` is the single frontend surface
  for rewrite templates, the line field catalogue and generated policy
  documents. It, the Documents panel, the generate dialog and their helpers
  live in the rewrite module, and the isolation test covers the service and bans
  legacy Auto imports. The legacy client Documents screens are untouched and
  still exclude rewrite output.
- **Shared reuse:** the contact selector (search plus inline add), the native
  view/download helpers and the shared Axios client are reused as-is. Adding a
  contact from the dialog is an explicit, persistent contact operation.
- **Shared impact:** the Auto detail page gains a Documents tab for issued
  policies, and the Home detail page now uses tabs (Policy Information,
  Property & Coverages, Documents). No lifecycle, ledger, commission or
  transaction behavior changed.
- **Privacy:** values typed into the generate dialog (banking details,
  certificate fields) live only in the open dialog, are cleared on close and
  after generation, and are never saved to the database, Pinia, browser storage
  or logs.
- **Behavior:** a change letter needs an issued policy change and a cancellation
  letter needs a cancellation still in effect; certificates and pink cards are
  not blocked on cancelled policies. The template list no longer shows a
  built-in beside the active branded replacement that supersedes it.

### Rewrite document template administration (Step 3d)

- **Ownership:** admin-only screens at `/admin/policy-rewrite/document-templates`
  (list and upload) and `/admin/policy-rewrite/document-templates/:templateId`
  (settings, field mappings, one-off inputs), linked from the Admin page. They use
  only the rewrite template API and the line field catalogue. The legacy
  template admin and field-mapping dialogs are not used, and no legacy template
  is shown or migrated.
- **Server rules:** `change.*` mappings are accepted only on change letter
  templates, `cancellation.*` only on cancellation letter templates, and `input.*`
  only for declared one-off inputs (an entity input exposes only its contact
  parts). Mappings that could never resolve are rejected when saved rather than
  failing at generation time. The namespace check runs on every update; the
  declared-input check runs when an update changes mappings or inputs.
- **Shared impact:** none outside rewrite documents. Legacy templates,
  documents, commissions, transactions and the Auto/Home lifecycle are unchanged,
  and no model or migration was added. A template whose category was later
  deactivated cannot be saved, activated or deactivated until its category is
  changed, because every update re-validates it.
- **Not included:** built-in templates are not seeded. Change-letter generation
  was added in Step 4 below.
- **Validation:** frontend type-check passes; the 26 rewrite-module and
  documents-service test files (510 tests, including the isolation test) pass;
  475 backend `test_policy_rewrite_*` tests pass, with the fillable-PDF
  integration test skipped where `pdftk` is not installed.

### Automatic change letters (Step 4)

- **Ownership:** rewrite-only. A new `rewrite_documents/auto_generation.py`
  selects and generates the letters, the issue route in
  `policy_rewrite_changes.py` calls it, and the changes page and
  `policyRewriteApi.ts` carry the opt-out and show the outcome. Legacy
  documents, templates and generators are not involved, and no model or
  migration was added.
- **Shared impact:** none outside rewrite. The rewrite `generate_document`
  service gained an optional `automatic` marker that adds `automatic: true` to
  the audit entry; manual generation is unchanged. Commissions, transactions,
  versioning and the issue/reverse semantics are unchanged.
- **Behavior:** issuing a change generates every active change letter at the most
  specific matching scope (line, then contract type, then all policies). The
  issue dialog's "Generate change letter" checkbox is on by default and sends
  `generate_change_letter`; only the issue command accepts it. Generation is
  non-blocking: the change is committed first, a failing or skipped letter is
  reported in the response's `documents` block, and staff can still generate it
  from the policy's Documents. A template with a required one-off input is
  skipped without falling back to a broader template, and no letter starts after
  a 45 second budget. Generation is synchronous inside the issue request. No
  built-in template is seeded, so nothing generates until an admin activates a
  change letter template. Other automatic generation remains off.
- **Privacy:** automatic letters carry no typed inputs. Failures log identifiers
  and the exception type only, and the response never includes exception text
  other than controlled business messages.
- **Validation:** frontend type-check passes; the 26 rewrite-module and
  documents-service test files (525 tests, including the isolation test) pass;
  the rewrite backend suite (`tests/test_policy_rewrite_*.py` and
  `tests/test_rewrite_*.py`, 540 tests including 23 new change-letter tests)
  passes, with the fillable-PDF integration test skipped where `pdftk` is not
  installed. Mutating the selection, skip, budget, rollback, schema-default and
  route conditions and the page's payload, reset and notice handling each made a
  test fail.

### Rewrite template files stored by category

- **Ownership:** rewrite-only, in `rewrite_documents/service.py`. Uploaded
  template files go to `policy_rewrite/<category>/<file name>_<8 hex>.<ext>`
  under the configured template storage, keeping the uploaded name. The rewrite
  service has its own category-folder helper and does not import the legacy
  template service.
- **Shared impact:** none. The legacy template layout, client documents and
  generated output are unchanged, and no model, migration or frontend change was
  needed; downloads still use the original file name.
- **Behavior:** names are reserved by exclusive file creation and checked against
  every stored template, so an upload never overwrites a file. A category change
  copies the file into the new folder and removes the old one only after the
  change is committed, never outside the template storage; it fails with `404`
  when the template file is missing. Templates uploaded before this change keep
  their existing file until their category changes, and renaming a category does
  not move files.
- **Validation:** the rewrite backend suite (`tests/test_policy_rewrite_*.py` and
  `tests/test_rewrite_*.py`, 556 tests including 16 new storage tests in
  `tests/test_policy_rewrite_documents.py`) passes, with the fillable-PDF
  integration test skipped where `pdftk` is not installed. Removing the category
  folder, the exclusive create, the database
  name check, the retry, the move, the post-commit delete, the cleanup of a failed
  move, the storage guard, the missing-file check or the name and folder
  sanitizing each made a test fail.

## Next acceptance milestones

The Auto and Home lifecycle slices are implemented in rewrite-owned files.
Operator acceptance should cover Home quote, issue, property change, renewal
draft editing and the issued snapshot before enabling the flow for production
accounts. Commercial Coverage Builder Rewrite forms now have a form-backed
adapter and policy editor; this is separate from the legacy commercial path and
the older coverage-template adapter.

### Coverage Builder Rewrite form-backed policies

- **Ownership:** the published Coverage Builder Rewrite form is selected on the
  line of business. Policy Rewrite pins the form version in each contract and
  persists policy-wide answers separately from location answers. Location IDs
  remain stable across snapshots; one Canadian address represents one building.
- **Lifecycle:** form-backed quotes, effective-dated changes, review/issue,
  renewal copying, and admin asset corrections use the shared Policy Rewrite
  lifecycle. Locked account/member values are frozen at review/issue, including
  fields in repeating groups. Blank answers do not block issue.
- **Asset corrections:** administrators can correct issued form-backed assets
  without creating a policy change or financial transaction. The correction
  appends an `asset_baseline` or `asset_edit` revision and is audited. Auto,
  Home, legacy commercial and other commercial-template behavior is not
  implicitly changed by the form editor.
- **Evidence:** `tests/test_policy_rewrite_form_lines.py` covers account/member
  and repeating-group freezing; `tests/test_policy_rewrite_form_lifecycle.py`
  covers review/issue snapshots, admin authorization, stale versions and
  financial/transaction invariance during correction. Frontend lifecycle and
  renderer tests are maintained beside their components.

Additional lines remain deferred until each has an explicit adapter, contract
editor, review/issue validation and end-to-end lifecycle coverage.

### Coded commercial core

- **Ownership:** the rewrite-only `commercial` adapter and coded customer and
  broker-declaration components start a separate commercial quote path. The
  account's New Commercial Quote action uses it; saved form-backed quotes keep
  their pinned forms, original routes and answer contracts.
- **Shared impact:** quote schema/adapter dispatch accepts an explicit commercial
  contract on creation, even when the commercial line keeps its existing form or
  template assignment. Auto/Home remain on their own adapters. Account/member,
  commission agreements, policy-information scaffolds, lifecycle commands and
  transaction handling remain shared. Assigned broker name/phone are read from
  shared user profiles, never copied from the acting operator.
- **Persistence:** only existing rewrite contract JSON and lifecycle revisions
  are written. No migration, automatic policy conversion, legacy policy writes,
  or changes to the source builder component occur.
- **Evidence:** commercial lifecycle tests cover review/issue, changes, renewal
  copying, admin-only corrections, wrong-line rejection and same-line coexistence
  with builder-form quotes. Focused frontend tests cover named-insured customer
  names, declaration/consent persistence, read-only guards and builder-independent
  commercial quote/detail/change rendering.

### One-way legacy policy import

- **Change:** the `policy-rewrite import-legacy` CLI imports issued legacy policy
  chains into rewrite quotes with provenance, copied financials, stubs for prior
  changes, and per-chain audit records. Dry-run is the default; commit is
  transactional and checks the global rollout switch for each chain.
- **Shared impact:** existing Accounts and Members remain shared. An Account is
  enrolled only when its first chain imports successfully. Legacy policies remain
  visible and editable; drift is reported rather than silently synchronized.
- **Boundary:** imported records are distinct rewrite snapshots. `Document` rows
  are relinked into the rewrite Documents panel. Legacy `ClientDocument` rows are
  ignored and remain linked to legacy terms; they do not block policy import and
  are not displayed in the rewrite for now. The importer does not write
  commission calculations or change legacy policy records.
- **Form-backed imports (2026-11-13):** the importer also binds empty contracts
  through the assigned published Coverage Builder Rewrite form, preserving its
  version pin and marking assets unrecorded. Unpublished forms block the chain
  without saving it. No legacy model, adapter, lifecycle or schema changes.
  All 22 focused importer/form tests pass on disposable PostgreSQL 18; the
  Remote_dev_18 dry run found 380 ready chains, 0 blocked and 11 skipped. The
  approved test import then committed 380 chains, 660 legacy terms and 20 stubs.
  Independent checks matched all 872 source financial transactions; drift found
  no differences and a repeat commit changed no rows in 14 checked tables.
  Legacy policy data and pre-existing rewrite records are unchanged. UI
  acceptance remains pending; this does not authorize production migration.
- **Evidence:** root-RWL, dry-run/commit, reconciliation, idempotency, CLI report,
  migration round-trip, historical-stub, unrecorded-opening, rollback,
  disabled-switch, drift, and legacy-document-ignore tests pass on disposable
  PostgreSQL 16. The captured-baseline migration check needs PostgreSQL 18, and
  a restored-copy dry run remains outstanding; implementation alone does not
  authorize live import.

### Imported Home rendering and Auto/Home asset corrections

- **Change:** rewrite Home reads both the earlier unversioned empty import
  contract and the versioned empty representation, showing an unrecorded state.
  Future Home imports include schema version 2. Auto/Home administrators can
  enter assets through a shared rewrite editor and their existing rewrite forms.
- **Persistence:** only an explicit correction updates rewrite contract JSON,
  clears the imported unrecorded flag when assets are supplied, and appends an
  audit revision. Original issued snapshots, policy changes, financial ledgers,
  term dates and commission basis remain unchanged. Current detail views select
  corrections for the corresponding issued baseline.
- **Legacy/shared impact:** no legacy models, routes, forms or records change.
  Existing shared account/member reads, authentication, admin authorization,
  optimistic locking and the API client are reused. No new migration or remote
  data repair is required.
- **Evidence:** focused frontend tests cover both real line forms, empty Home
  rendering, corrected detail selection and admin/version/line editor guards.
  Disposable PostgreSQL regressions cover imported Auto/Home corrections,
  immutable history, both financial ledgers and stale-version rejection.

### Approved imported Commercial coded-form replacement

- **Authorization:** the user approved discarding imported Commercial assets
  and moving the Commercial line's policies to the coded form. This is a narrow
  test-import exception to normal asset-snapshot immutability.
- **Change:** an explicit dry-run/commit maintenance command replaces only
  unrecorded form/template contracts on issued legacy imports for a selected
  coded Commercial line. It updates quote contracts and the contract section of
  their saved revisions, changes, cancellations and renewal source snapshots.
  Already-coded contracts, including manually entered data, are skipped.
- **Shared/legacy impact:** no legacy records, LOB assignments, builder
  definitions, accounts, named insureds, commissions or transaction ledgers
  change. Non-contract snapshot fields stay byte-equivalent at the JSON-value
  level. Each converted quote is versioned and audited.
- **Manual entry:** the existing coded Commercial editor remains the admin
  correction workflow. Saves clear the imported unrecorded flag without policy
  transactions; tab reactivation reloads and mismatched loading versions block
  editing. Other lines retain their own adapters and forms.
- **Target verification (2026-11-13):** Remote_dev_18 converted 125 imported
  Commercial terms and 191 saved asset sources. Protected-content fingerprints
  matched before/after, all target contracts/sources resolved as coded, and a
  repeat commit changed no stored rows. Future imports support the coded adapter.
- **Tests:** 72 focused importer/Commercial/form backend tests and 10 focused
  Commercial frontend tests passed, with type-check and targeted lint passing.

### Commercial Edit assets tab parity

- **Change:** the coded Commercial asset editor keeps the quote/detail section
  tabs, including separate Location Information and Location Coverage panels
  with shared building selection. The Policy Information tab shows the saved
  policy snapshot read-only beside the existing editable broker declaration.
- **Boundary:** this is a rewrite-only presentation change. The same contract
  draft survives tab switches, and the existing audited assets endpoint saves
  it unchanged in shape. Builder forms, legacy pages, models, financials and
  lifecycle transitions are unaffected.
- **Evidence:** editor regressions cover active-panel isolation, shared location
  selection, retained unsaved answers and existing save/conflict behavior.

### Rewrite dashboard, earnings adjustments and reconciliation

- **Change:** the dashboard reads rewrite analytics and rewrite renewals.
  Rewrite Earnings gains payment-month adjustments and a per-transaction
  Reconciled checkmark on both rewrite ledgers (migration
  `rewrite_reconciliation_001`).
- **Shared/legacy impact:** `earnings_adjustment` and its endpoints are shared
  unchanged, so an adjustment appears on both legacy and rewrite Earnings.
  Legacy `/dashboard/*` and `/analytics/*` endpoints and legacy reconciliation
  flags are untouched; `/dashboard/card-stats` still supplies client and
  activity counts.
- **Scope:** dashboard financial figures are now per writing user, like Rewrite
  Earnings and Book (legacy figures were brokerage-wide).
- **Tests:** backend analytics tests (adjustment merge, writer-scoped two-ledger
  reconcile, dashboard stats/trend/counts) and frontend dashboard, adjustment
  dialog and reconcile-toggle tests pass.

### Frontend legacy policy retirement

- **Change:** daily navigation and account Policies/Quotes expose rewrite only.
  Old reporting URLs redirect to their rewrite counterparts, while legacy
  workspace URLs go to the rewrite book without reusing legacy IDs. Legacy
  account financial displays, prospect legacy quote intake, Statements and
  legacy builder entry points are hidden.
- **Shared impact:** accounts, members, contacts, documents/general templates,
  the Component Library and Short Rate Calculator remain available. Existing
  global new-quote pause and ordinary authorization remain in force; per-account
  enrollment was subsequently retired.
- **Boundary:** frontend-only hide; no backend guards, migration, data deletion
  or archive implementation. Legacy sources remain for the later cleanup step.
- **Evidence:** routing regressions cover retired bookmarked URLs and preserved
  report filters; account tests verify legacy rows are not counted or rendered,
  and quote tests retain rewrite creation choices without legacy controls.

### Rewrite-only prospect Auto/Home PDF intake and default availability

- **Change:** Prospects Import PDF retains account search/create, named-insured
  and Auto driver Member resolution, reviewed contact editing and explicit
  versioned contact-merge consent. It now supports both rewrite Auto and Home
  parsers and saves a rewrite draft through an atomic intake endpoint.
- **Shared impact:** the shared Member schemas/services, contact-append helper,
  Account ownership resolution and audit infrastructure are reused. Quote
  preparation is shared with ordinary rewrite create/update; the prospect flow
  cannot create PolicyTerm, AutoPolicy or HomePolicy rows.
- **Default:** per-account enrollment no longer gates rewrite availability or
  quote creation. The account toggle is removed. Historical flags/endpoints
  remain for later cleanup; the global setting can still pause new quotes.
- **Home:** parsed property/coverage data stays in a Home location contract.
  Applicant identity must currently be entered/selected because the Home parser
  does not extract it. Success opens the matching rewrite quote editor.
- **Evidence:** atomic Auto/Home creation, rollback on invalid agreements,
  retained Member-version conflicts, no legacy policy writes, and frontend
  parser/endpoint/navigation regressions cover the new workflow.

## Phase 4 Legacy Policy Code Removal (2026-11-26)

- Removed retired legacy policy Flask routes (`policy.py`, `policy_event.py`, `auto_coverage.py`, `auto_policy/`, `home_policy/`, `commercial_coverage_v2/`, `commissions.py`, `commission_structures.py`, `commission_calculations.py`, `statements.py`, `renewals.py`, `migration.py`, `analytics.py`, `dashboard.py`, `data_integrity.py`, `document_templates.py`, `commercial_app/sections.py`, `commercial_app/coverage_templates.py`), dead legacy backend services (`policy_lifecycle_service`, `policy_event_handler`, `policy_event_service`, `policy_edit_service`, `policy_insured_service`, `history_service`, `confirmation_service`, `ledger_service`, `renewal_snapshot_service`, `commission_calculator`, `statement_service`, `home_policy/*`, `commercial_coverage_v2/{state_service,change_doc_service}`, `auto_policy/{applied_quote_parser,change_doc_service,coverage_catalogue,legacy_migration_service,quote_preview,state_service}`, `applied_systems_*_extractor`, `app/services/documents/*`, `app/utils/business/*`), and 38 retired Marshmallow schemas from `app/api/schemas.py`.
- Switched `AutoCarrierOfferingMatrixPanel.vue` from `/auto-policy/coverage-catalogue` to FastAPI `/policy-rewrite/auto/coverage-catalogue`, decoupled `GenerateDocumentDialog.vue`, `prospectsApi.ts`, `accountsApi.ts`, `clientsApi.ts`, and `commissionsApi.ts`, and removed unreachable legacy frontend workspaces (`modules/auto-policy/*`, `modules/home-policy/*`, `modules/commercial-coverage-v2/*`, retired `commercial-app` builders), legacy pages/dialogs, dead API clients, and legacy-only tests while keeping bookmark redirect routes.
- Preserved all legacy DB models/tables, `app/services/auto_policy/driver_contract.py` (shared with `rewrite_auto_quote_service.py`), `app/services/policy/rewrite_auto/driver_history.py`, General Document Templates (`app/api/template.py`), and the shared Component Library (`app/api/commercial_app/form_components.py`).

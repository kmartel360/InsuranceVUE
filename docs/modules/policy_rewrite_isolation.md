# Auto lifecycle rewrite: isolation and legacy impact review

## Agreed boundary

Develop legacy Auto and the policy lifecycle rewrite as separate implementations.
Copy Auto-specific components and rules when needed; do not make one workflow
import the other's implementation or automatically synchronize their copies.
Complete the Auto lifecycle before extending the rewrite to other lines of business.

Accounts, members, insurers, commission agreements, authentication, authorization,
audit, optimistic locking, the database connection, HTTP client, application
navigation and UI libraries remain shared application infrastructure. Shared data
is not duplicated. Changes to these contracts still require compatibility review;
separate lifecycle files do not eliminate shared-data or infrastructure risks.

Prospect PDF intake and standard quote creation remain on the legacy path. Do not
silently enroll accounts, reroute legacy controls, migrate existing policies, or
dual-write between the two policy stores.

## Ownership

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
| Sequential policy changes and reversal | `app/api/policy_rewrite_changes.py`, `app/services/policy/rewrite_change_service.py`, rewrite `PolicyRewriteAutoChangesPage.vue` |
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

## Impact log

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

## Next acceptance milestones

Isolation is a foundation, not a completed lifecycle rewrite. Continue only
inside rewrite-owned implementation files, except explicit shared integration:

1. Operator acceptance of the quote, review, issue and issued-view flow.
2. Effective-dated change drafts, before/after review and atomic binding,
   starting with add vehicle; unknown premium remains financially pending.
3. Remaining Auto endorsements, cancellation/rescission/reinstatement, renewal,
   corrections, reporting and migration acceptance.

Prospect intake integration and additional LOBs remain deferred.

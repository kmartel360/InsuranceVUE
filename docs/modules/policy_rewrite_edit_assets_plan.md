# Policy Rewrite: admin Edit assets

Status: implemented for Coverage Builder Rewrite form-backed policies, coded
Commercial, Auto and Home.

## Behavior

Administrators can correct issued assets without creating a policy change or
changing financial records. The correction validates through the line adapter
and appends an immutable audit revision. Form-backed corrections retain the
pinned form version, policy/location answer scope and stable location IDs, and
re-freeze locked account/member values:

- The first correction creates an `asset_baseline` revision.
- Later corrections against the same issued change create `asset_edit`
  revisions.
- The issued snapshot resolver uses the latest correction for that baseline.
- Corrections do not change term dates, premium, commission basis, or the
  transaction ledger. Unanswered form fields remain allowed.

The endpoint locks the quote and checks its optimistic version. A stale
correction returns HTTP 409. It also checks the user's administrator role and
account scope, and records the operator in the audit log.

For imported Auto/Home policies, saving recorded vehicles/drivers or Home
locations clears `assets_unrecorded` and audits that flag change. A successful
coded Commercial correction also clears that flag; Commercial answers remain
optional and may include policy-wide information without a location. Empty imported
Home contracts, including the earlier `{"locations":[]}` shape, display an
explicit unrecorded state. Opening Edit assets creates only an unsaved blank
Home location; the administrator must choose its policy type. No property type
or coverage is inferred, and historical snapshots are not rewritten.

## Interfaces

- Policy Rewrite detail exposes **Edit assets** to administrators for form-backed,
  coded Commercial, Auto and Home policies. Auto/Home details display the newest correction for
  their current issued baseline; Auto's explicit historical selection is preserved.
- UI routes: `/accounts/:customerCode/policy-rewrite/{form|commercial|auto|home}-quotes/:quoteId/assets`
- Coded Commercial uses its dedicated customer, operations, location and coverage
  components, not Coverage Builder definitions. Its editor reloads on tab
  reactivation and rejects quote/current-snapshot version mismatches before editing.
  Edit assets retains the Commercial tabs: Policy Information, Customer Information,
  Operations, Location Information, Location Coverage, Non-Location Coverages and
  Liability. Policy details are read-only; the broker declaration and asset answers
  remain editable. Both location tabs share the selected building, and unsaved
  answers persist when switching tabs. Save correction applies the entire draft.
- Auto/Home share `PolicyRewritePersonalAssetsPage.vue`, which loads the current
  issued snapshot and reuses their line-specific forms. Writes contain only the
  loaded version and `contract_data`; identity and financial fields are not submitted.
  Auto also includes Application Remarks. Its optional answers are corrected in
  the same audited save, without buying/declining coverages, linking other
  operators as drivers or creating a financial transaction.
- API: `PUT /api/accounts/:customer_code/policy-rewrite/quotes/:quote_id/assets`
- Service and model ownership: `app/api/policy_rewrite.py`,
  `app/api/policy_rewrite_schemas.py`, `app/services/policy/rewrite_lines/form.py`,
  `PolicyRewriteRevision` in `models.py`.
- Migration: `coverage_builder_rewrite_004` adds the line-of-business form
  assignment and permits the two asset revision types.

The correction API dispatches through the line adapter registry. These editors
do not alter legacy policy workflows or the separate commercial coverage-template path.

## Verification

`tests/test_policy_rewrite_form_lifecycle.py` verifies review/issue snapshots,
administrator-only access, optimistic version conflicts, and that correction
does not create policy changes or modify transaction financials.
`tests/test_policy_rewrite_form_lines.py` verifies that source-backed values,
including repeating-group member values, are frozen into the contract
snapshot.
`tests/test_policy_rewrite_legacy_import.py` covers imported Auto/Home/Commercial corrections,
clearing the unrecorded flag, current snapshot resolution, unchanged original
snapshots and both financial ledgers, and stale-version rejection.
Frontend regressions cover empty Home contracts, Home/Auto correction forms,
admin-only editor access, stale/wrong-line loads and correction-aware detail views.
Commercial editor tests cover manual saves, retained inputs on version conflict
and loading-version checks. Conversion tests cover dry-run rollback, audited
asset-only replacement, recorded-asset guards, manual editing and safe repeat runs.

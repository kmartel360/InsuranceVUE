# Policy Rewrite: admin Edit assets

Status: implemented for Coverage Builder Rewrite form-backed policies.

## Behavior

Administrators can correct an issued form-backed contract without creating a
policy change or changing financial records. The correction validates against
the contract's pinned form version, preserves policy/location answer scope and
stable location IDs, re-freezes locked account/member values, and appends an
immutable audit revision:

- The first correction creates an `asset_baseline` revision.
- Later corrections against the same issued change create `asset_edit`
  revisions.
- The issued snapshot resolver uses the latest correction for that baseline.
- Corrections do not change term dates, premium, commission basis, or the
  transaction ledger. Unanswered form fields remain allowed.

The endpoint locks the quote and checks its optimistic version. A stale
correction returns HTTP 409. It also checks the user's administrator role and
account scope, and records the operator in the audit log.

## Interfaces

- Policy Rewrite detail exposes **Edit assets** for a form-backed policy.
- UI route: `/accounts/:customerCode/policy-rewrite/form-quotes/:quoteId/assets`
- API: `PUT /api/accounts/:customer_code/policy-rewrite/quotes/:quote_id/assets`
- Service and model ownership: `app/api/policy_rewrite.py`,
  `app/api/policy_rewrite_schemas.py`, `app/services/policy/rewrite_lines/form.py`,
  `PolicyRewriteRevision` in `models.py`.
- Migration: `coverage_builder_rewrite_004` adds the line-of-business form
  assignment and permits the two asset revision types.

The correction API dispatches through the line adapter registry, while this
milestone's editor is specifically for Coverage Builder Rewrite forms. It does
not alter legacy policy workflows or the separate commercial coverage-template
path.

## Verification

`tests/test_policy_rewrite_form_lifecycle.py` verifies review/issue snapshots,
administrator-only access, optimistic version conflicts, and that correction
does not create policy changes or modify transaction financials.
`tests/test_policy_rewrite_form_lines.py` verifies that source-backed values,
including repeating-group member values, are frozen into the contract
snapshot.

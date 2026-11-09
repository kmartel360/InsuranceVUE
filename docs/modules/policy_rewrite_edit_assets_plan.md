# Policy Rewrite: admin "Edit assets" (planned, not implemented)

Status: approved plan, deferred. Implement after Home work resumes the migration track.

## Problem

Legacy policies carried into the rewrite hold only financial data (terms, premiums,
transactions). Almost none have Auto vehicles/drivers, Home locations, or
template coverage data. Admins need to backfill that data without creating
lifecycle or financial events.

## Decisions (from review)

| Question | Answer |
|---|---|
| Scope | Rewrite records populated by legacy migration |
| Lines | All rewrite lines (Auto, Home, coverage-template) |
| Edits | Ongoing admin edits allowed, not a one-time baseline |
| Events | Baseline snapshot only: no issue/change event, no financial transaction |
| Missing data | Allow unrecorded values; keep "unknown" distinct from "excluded" |
| Eligibility | All issued rewrite policies |

## Plan

1. **Button**: admin-only **Edit assets** action on issued rewrite detail pages
   (`PolicyRewriteAutoDetailPage.vue`, `PolicyRewriteHomeDetailPage.vue`, template
   detail). Hide with `useAuthStore().isAdmin`; enforce admin on the backend.
2. **Editor**: reuse the line-specific editors and catalogues, prefilled from the
   current `contract_data`. Relax review-level validation so unrecorded values save.
3. **Endpoint**: dedicated admin route, e.g. `PUT /api/policy-rewrite/quotes/<id>/assets`.
   The existing `PUT` update route rejects non-`quote` status and must stay that way.
   Marshmallow validation, account scoping, optimistic locking (409 on version
   mismatch), operator audit via `get_operator()`.
4. **Persistence**: update the quote's current `contract_data` and append an immutable
   `PolicyRewriteRevision`. Requires a migration extending
   `ck_policy_rewrite_revisions_type` (currently `review`, `issue`, `change_review`,
   `change_issue`) with e.g. `asset_baseline` / `asset_edit`.
5. **Invariants**: never change term dates, premium, commission basis, or the
   transaction ledger; never create issue/change/cancellation events.
6. **Display**: detail pages currently pick the issued snapshot from `change_issue` /
   `issue` revisions; they must also consider the latest asset revision.
   Change/renewal/cancellation services that diff against the issued snapshot must
   treat the asset revision as the new baseline.
7. **Tests**: role enforcement, every contract type, revision history, 409 conflicts,
   and financial invariance (no transaction rows created or altered). Log the change
   in `policy_rewrite_isolation.md`.

# New & Deferred Items

Items identified during the Bind/Save-as-draft premium-confirmation rework (Auto Policy,
Home Policy) that are out of scope for that fix but worth tracking.

## 1. `start_date` / `effective_date` naming review

`Policy.start_date` / `Policy.expiry_date` represent the term bounds of the policy, while
`PolicyEvent.start_date` represents the effective date of a single transaction (issue,
renewal, cancellation, policy change, etc.). The same field name is used for two different
concepts at two different model levels, which is a recurring source of confusion when
wiring up new UI (e.g. accidentally sending `effective_date` instead of `start_date` in the
`/policies/<id>/actions` payload).

This needs a full review of the policy lifecycle (`PolicyLifecycleService`, all action
dialogs, all module Change pages) to decide whether to rename `PolicyEvent.start_date` to
something clearer (e.g. `transaction_date` / `effective_date`) — not done now because
`PolicyActionDialog.vue` and other working call sites already correctly depend on the
current name, and a rename touches schema, service, and every frontend call site at once.

## 2. Unused `PREMIUM_TYPES` enum

`PREMIUM_TYPES` (`endorsement` / `renewal` / `new_business` / `discount` / `surcharge` /
`correction`), defined in `frontend-primevue/src/services/autoApi.ts`, is not wired into any
UI today. Consider surfacing it in the Bind flow (Auto/Home change pages, detail-page bind
dialog) to categorize premium changes for reporting purposes.

## 3. New "Policy Details" page (Auto/Home modules) — DONE

Implemented as the "Policy Information" tab (`PolicyInformationPanel.vue`, shared component)
added to `AutoPolicyDetailPage.vue`, `AutoPolicyAssetsPage.vue`, `AutoPolicyChangePage.vue`,
`HomePolicyDetailPage.vue`, `HomePolicyCoverageEditPage.vue`, and `HomePolicyChangePage.vue`.
Holds Named Insureds, Mailing Address (+ "same as account"), Risk Address (+ "same as
mailing"), Policy Number, Billing Type, Insurance Company, Start/Expiry Date, Premium.
Insurance Company / Start Date / Expiry Date / Premium are locked once `Policy.issued_at`
is set (enforced both in `update_policy()`'s `locked_fields` set and by disabling the
corresponding inputs in `PolicyInformationPanel.vue`).

## 4. Dedicated "awaiting premium" reconciliation view

A future view listing all `PolicyEvent` rows across all statement months where
`premium IS NULL`, to help staff find and reconcile pending-premium transactions in bulk.
No schema changes are required — `PolicyEvent.premium IS NULL` is already a sufficient
native query; this is purely a new UI/query to build.

## 5. Billing type retired

The unused billing configuration has been removed from policy terms, rewrite
quotes, UI, API payloads, and renewals. Commission tracking remains; automatic
premium receivable/remittance generation is retired. Existing ledger entries
and reviewed/audit snapshots are preserved. Any future billing feature should
be designed from actual requirements, not resurrect this unused field.

## 6. Home policy risk-address duplication (Policy vs. HomePolicyDetail)

`Policy` now has its own `risk_address1/2`, `risk_city`, `risk_province`, `risk_postal_code`
columns (added for the shared Policy Information tab, used by both Auto and Home). For Home
policies, `HomePolicyDetail` already has its own, separate `risk_address` / `risk_city` /
`risk_province` / `risk_postal_code` fields (used by the Property tab on
`HomePolicyDetailPage.vue` / `HomePolicyCoverageEditPage.vue` / `HomePolicyChangePage.vue`).
These two sets of fields are currently NOT kept in sync — accepted temporary duplication.
A future cleanup should either: (a) have the Home Property tab read/write the `Policy`-level
risk_* fields instead of `HomePolicyDetail`'s own, or (b) keep `HomePolicyDetail` as the
single source of truth and have the Policy Information tab defer to it for Home policies
specifically. Not resolved now to avoid touching the working Property-tab save flow.

## 7. `AutoPolicyNewBusinessPage.vue` Policy-first inconsistency

The legacy 5-step new-business wizard creates an `AutoPolicy` row with no linked `Policy`
until bind time (`bind_quote()` creates the `Policy` then). This means the new Policy
Information tab has nothing to attach to until the quote is bound — `PolicyInformationPanel.vue`
already handles `policy: null` gracefully (shows a message: "Issue or bind the policy to
enable Policy Information editing"). Not fixed because `AutoPolicyNewBusinessPage.vue` is
out of scope for this change — most policies reaching the Detail/Assets/Change pages already
have a linked Policy via `NewPolicyDialog`/PDF import, so this is a narrow edge case.

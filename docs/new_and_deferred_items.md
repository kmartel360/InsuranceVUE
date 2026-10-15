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

## 3. New "Policy Details" page (Auto/Home modules)

Add a top-level "Policy Details" page/tab alongside Vehicles/Drivers/Coverages to hold
policy-level fields that don't belong to any of those sub-entities — e.g. distinguishing the
account's mailing address from the policy's risk address, and other top-level attributes
worth surfacing separately.

## 4. Dedicated "awaiting premium" reconciliation view

A future view listing all `PolicyEvent` rows across all statement months where
`premium IS NULL`, to help staff find and reconcile pending-premium transactions in bulk.
No schema changes are required — `PolicyEvent.premium IS NULL` is already a sufficient
native query; this is purely a new UI/query to build.

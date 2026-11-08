# Policy Rewrite Analytics

The rewrite reports are separate from the existing legacy Earnings and Book of
Business pages. They use rewrite-owned records only and are scoped to the
authenticated writing agent.

## Endpoints

- `GET /api/policy-rewrite/analytics/earnings?fiscal_year=YYYY`
- `GET /api/policy-rewrite/analytics/earnings/month-details?month=YYYY-MM`
- `GET /api/policy-rewrite/analytics/book-of-business?active_only=true|false`

All endpoints require authentication. The earnings fiscal year follows the
existing December-through-November statement-month convention, with each
statement month assigned to the following payment month. Only confirmed
rewrite financial transactions are included. Pending transactions, legacy
earnings adjustments, and legacy reconciliation fields are not included.

Earnings combines `PolicyRewriteTransaction` and
`PolicyRewriteLifecycleTransaction`, and uses the recorded agent commission
amount. New-business and renewal categories come from the rewrite term and
transaction type. This includes confirmed policy changes, reversals,
cancellations, restorations, and linked adjustments in the month they are
recorded for payment.

Book of Business selects issued rewrite terms belonging to the signed-in
writing agent. The default view includes terms in force today, excludes terms
with an effective, unrestored cancellation, and selects an issued renewal once
its term has started. The optional inactive view covers terms ending within the
prior 12 months. Premium is the issued term premium plus confirmed policy-change
and change-reversal amounts effective by today; commission is the net confirmed
agent share recorded for that term.

## Frontend

The separate reporting pages live in `frontend-primevue/src/pages/analytics/`
and use `frontend-primevue/src/services/policyRewriteAnalyticsApi.ts`. Their
visuals follow the legacy analytics pages, but they do not call legacy reporting
or mutation endpoints.

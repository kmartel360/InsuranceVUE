# Legacy Policy System Retirement Plan

Status: **Phase 4 code cleanup complete (2026-11-26)**. Legacy policy Flask routes, dead backend services, unreachable legacy frontend workspaces, and legacy-only tests have been removed. Legacy database tables/models, the read-only driver-history bridge, General Document Templates (`app/api/template.py`), and the shared Component Library (`app/api/commercial_app/form_components.py`) are preserved.

Retire the legacy policy system (legacy Policies/Quotes tabs, legacy Auto, Home,
Commercial App and Commercial Coverage V2 workspaces, legacy renewals and
analytics) after the production legacy → rewrite import. Accounts, members,
agreements, documents and shared infrastructure stay shared
([isolation log](./policy_rewrite_isolation.md)).

## Decisions (2026-11-13)

| # | Decision |
|---|---|
| 1 | **End state: archive.** Legacy leaves daily use. Admins keep a read-only legacy archive; legacy tables are kept, not dropped. |
| 2 | **Freeze legacy writes in the production import maintenance window**, immediately after import reconciliation passes. |
| 3 | **Dashboard, search, renewals and reports read rewrite data only.** All legacy history is imported, so legacy and rewrite are never combined. |
| 4 | **Insurer statements are hidden, not ported.** Remote_dev_18 has 0 `insurer_statements` and 0 `statement_items`. |
| 5 | **Earnings reconciliation moves to the rewrite Earnings pages** before cutover (see Phase 1). |

## Findings (Remote_dev_18, read-only, 2026-11-13)

- Statements: 0 statements, 0 items. Unused.
- Legacy transaction **Reconciled** checkmark: 0 of 890 `policy_transactions` are
  marked reconciled. Only the feature must be ported; no flags need copying.
- `earnings_adjustment`: 3 rows. They are keyed by payment month (`YYYY-MM`), not
  by policy, so the rewrite Earnings page reuses the same table (done in Phase 1).
- Documents: 394 total; 299 linked to rewrite policies; **2** still linked only to
  a legacy term (`documents.policy_id`, no `policy_rewrite_quote_id`).
- Imported rewrite records keep `legacy_policy_term_id`, `import_source` and
  `legacy_transaction_id` (`models.py`), so archive ↔ rewrite links are possible.
- Rollout controls: `policy_rewrite.enabled` (global) and
  `account.policy_rewrite_enabled` (per account) only turn the rewrite **on**
  (`app/services/policy/rewrite_rollout.py`). Nothing makes legacy read-only.

## Legacy surface still in use

| Area | Legacy today | Rewrite equivalent |
|---|---|---|
| Account Policies/Quotes tabs | `ClientPoliciesTab`, `ClientQuotesTab`, **New Policy** action (`AccountDetailPage.vue`) | `RewriteAccountPolicies`, rewrite quote pages |
| Workspaces | `modules/auto-policy`, `home-policy`, `commercial-app`, `commercial-coverage-v2`; `app/api/policy.py`, `policy_event.py`, `auto_policy/*`, `home_policy/*` | `modules/policy-rewrite`, `app/api/policy_rewrite.py` |
| Renewals | `RenewalsPage.vue`, `app/api/renewals.py` (`PolicyTerm`) | `RewriteRenewalsPage.vue` |
| Earnings / Book of Business | `EarningsPage.vue`, `EarningsMonthDetailPage.vue`, `BookOfBusinessPage.vue`, `app/api/analytics.py` | `RewriteEarningsPage.vue`, `RewriteEarningsMonthDetailPage.vue`, `RewriteBookOfBusinessPage.vue` |
| Dashboard | `app/api/dashboard.py` (legacy terms/transactions), link to legacy renewals | `/policy-rewrite/analytics/dashboard/*`, `/commission-trend`, rewrite renewals (Phase 1 items 1–3 done) |
| Global search | `app/api/search.py` (`PolicyTerm`) | none — must be ported |
| Tax summary / user performance | legacy analytics paths | to be confirmed in Phase 1 |
| Commissions engine | `commission_calculator.py` reads legacy transactions | rewrite allocations on rewrite transactions |
| Statements | `app/api/statements.py`, `statement_service.py` | hidden (decision 4) |

## Phase 0 — Prerequisites

1. UI acceptance of the Remote_dev_18 import (open item 1 of the
   [import plan](./policy_rewrite_legacy_import_plan.md)): Auto, Home and
   Commercial policies, renewal history, cancellations, corrections, documents.
2. Import plan open item 3: FR-08 rounding / branch-residual regression tests.

## Phase 1 — Rewrite parity (before cutover)

Each item ships behind tests and is usable while legacy is still live.

1. **Earnings monthly adjustment — done.** `RewriteEarningsPage.vue` shows an
   Adjustment column, chart series and edit dialog backed by the existing
   `/earnings-adjustments` endpoints. Rewrite earnings merge adjustments by
   payment month (adjustment-only months included); insurer/LOB breakdowns
   stay transaction-only. The month detail lists the month's adjustments.
2. **Transaction Reconciled checkmark — done.** Migration
   `rewrite_reconciliation_001` adds `reconciled`, `reconciled_at`,
   `reconciled_by` to both rewrite ledgers.
   `PATCH /api/policy-rewrite/analytics/earnings/transactions/<policy|lifecycle>/<id>/reconcile`
   toggles confirmed rows of the signed-in writer and is audited.
   `RewriteEarningsMonthDetailPage.vue` shows the column and the x / y count.
   **The migration must be applied before deploying this code.**
3. **Dashboard — done.** Month/YTD stats, commission trend (by statement
   month), policy counts and the active book come from
   `/api/policy-rewrite/analytics`; upcoming renewals and the pipeline come
   from rewrite renewals, and links open rewrite pages. Like Rewrite Earnings
   and Book, these figures are scoped to the signed-in writing user. Client and
   activity counts still use `/dashboard/card-stats`.
4. **Global search** finds rewrite policies/quotes (policy number, insured,
   account) and opens rewrite pages.
5. **Tax summary and user performance**: confirm their data source; port any
   that read legacy policy tables.
6. **Commissions**: confirm no live screen still depends on legacy
   `commission_calculator` output; rewrite allocations are the source.
7. **Documents**: decide the 2 legacy-only documents (relink to the matching
   rewrite term, or leave them visible in the account's general Documents tab).
8. **Account rewrite gate — done:** per-account enrollment is retired.
   Existing and future accounts can create rewrite quotes without enrollment,
   subject to scope/validation and the global new-quote pause switch.

Exit: every daily task (quote, issue, change, cancel, renew, earnings,
reconciliation, dashboard, search) can be done without opening a legacy page.

## Phase 2 — Cutover window (with production import)

1. Backup, write pause, target identity check (import plan open item 2).
2. Dry-run, approval, `--commit`, reconciliation, drift report (0 differences),
   idempotent repeat.
3. **Freeze legacy**: turn on a new `policy_legacy.read_only` system setting.
   A server-side guard on every mutating legacy route (`policy.py`,
   `policy_event.py`, `auto_policy/*`, `home_policy/*`, commercial builder
   writes, legacy reconciliation/adjustment toggles) returns
   `409 {'success': False, 'error': 'Legacy read-only', ...}`. Reads still work.
4. Turn on `policy_rewrite.enabled`; confirm all accounts can quote.

Rollback within the window: turn the read-only setting off. Imported rewrite
rows are left in place (the importer is idempotent; drift report shows changes).

## Phase 3 — Hide

Frontend hide implemented ahead of the backend cutover, by approval:

- Sidebar Earnings, Book of Business and Renewals now open rewrite pages,
  without duplicate "Rewrite" entries. Old reporting URLs redirect and keep
  month/filter query parameters.
- Accounts show only rewrite policies and draft/withdrawn quotes, with
  rewrite-only tab counts. Actions → New Policy opens the Quotes tab's Auto,
  Home and Commercial choices. Per-account enrollment is now retired; the
  global new-quote pause and normal authorization still apply.
- Legacy Auto/Home/Commercial coverage workspaces redirect to the rewrite
  book (legacy IDs are never treated as rewrite IDs). The old account quote
  creation URL redirects to that account's Quotes tab.
- Legacy account financial summary/tab remain hidden pending replacement.
  Prospects Import PDF now preserves the reviewed account/Member workflow for
  Auto and Home, creating rewrite drafts atomically without legacy policy rows.
  Short Rate Calculator, account/contact tools,
  document storage/general templates and the shared Component Library remain.
- Unused Statements and legacy Step/Template Builder links are hidden; their
  builder URLs redirect to Coverage Builder Rewrite.
- Follow-up removal makes the account Quotes component rewrite-only rather
  than keeping a hidden legacy mode. Frontend enrollment fields/commands are
  removed; creation screens check only the global new-quote switch.
- Account document actions no longer receive legacy policies or offer legacy
  assignments; general account templates/documents remain available. Policy
  document generation stays in the corresponding quote/policy workspace.
  Account deactivation warnings use current/upcoming rewrite terms.
- Sidebar removes the obsolete Report entry. Admin no longer links to legacy
  policy cleanup, data migration or commission reports; old URLs redirect safely.
  Retired Auto/Home/commercial/builders have redirect-only route definitions:
  no old workspace component imports are retained in the production route graph.
- LOB configuration offers coded forms and published Coverage Builder forms,
  not legacy admin-built templates or default commission-rate controls.
  Editing an obsolete template assignment requires choosing a current form;
  no bulk reassignment or automatic data conversion is performed.
- General template administration/upload/mapping is account-only. Legacy policy
  requirements, template/purpose/coverage selectors, policy field suggestions,
  policy test generation and old repeater references are removed from that UI.
  Policy templates are managed in the rewrite template library; old policy
  template mapping bookmarks redirect there without reusing IDs.
- Budget commission income and Tax Estimator revenue now read rewrite Earnings,
  including payment-month adjustments, with explicit refresh-error messages.
  Reporting headings use the normal names (Earnings, Book of Business, Renewals),
  without pilot/side-by-side workflow wording.
- **Not included:** backend write freeze, database changes, code deletion or
  the admin read-only archive. Frontend redirects are not a server-side write
  restriction.

1. Account page shows rewrite Policies/Quotes only; **New Policy** opens the
   rewrite quote flow.
2. Remove legacy entries from navigation, dashboard and Admin (Statements,
   legacy Renewals, legacy Earnings/Book of Business). Legacy routes redirect
   to their rewrite equivalents.
3. **Legacy archive (admin only):** a read-only account-level view of legacy
   terms, transactions and documents. Each imported term links to its rewrite
   policy through `legacy_policy_term_id`.

Exit: a soak period with no legacy page visits or blocked legacy writes
outside the archive.

## Phase 4 — Code cleanup (after soak)

1. Delete legacy write routes, services and unreferenced frontend workspace source
   (`auto-policy`, `home-policy`, `commercial-app`, `commercial-coverage-v2`
   workspaces, legacy renewals/analytics pages, statements UI/API) and their
   tests. Keep anything still shared (accounts, members, agreements,
   documents, templates, coverage builder rewrite).
2. Keep legacy models and tables plus the read-only archive endpoints.
3. Keep the read-only driver-history bridge until Auto history no longer needs
   legacy `AutoDriver` rows.
4. Record each removal in the [isolation log](./policy_rewrite_isolation.md).

Legacy tables are **not dropped** (decision 1).

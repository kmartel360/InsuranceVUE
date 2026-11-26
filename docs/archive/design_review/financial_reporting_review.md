# Active financial reporting review - 2026-11-03

## FR-04 and FR-07 corrected locally (approximately 16:48)

Following user approval, Earnings YTD and YoY chart now share one explicit
payment-month calendar: January through the current month for the current year,
all twelve months for historical years. Each year is independently zero-filled;
prior-only months and adjustment-only months no longer disappear when the
current year has no corresponding transactions, including an empty current year.
Both comparisons exclude next month's payments. Monthly earnings/table data still
show the selected year's available entries, including future expectations.

December defaults to the current payment year rather than automatically selecting
next year; the next statement-based FY remains selectable. Historical comparisons
are labeled Full Year, and the subtitle identifies payment dates versus statement
dates. Future payment years have no elapsed-payment comparison.

Month detail now displays fractional rates correctly (0.10 = **10.00%**,
0.125 = **12.50%**) and labels the column **Insurer Rate**, not agent share.
Zero displays 0.00%; absent rates display a dash. Previously fixed monetary cents
remain intact. No stored financial amounts or backend contracts were changed.

Validation: full frontend **83 passed**, type-check and focused lint passed.
Regressions cover prior-only months, empty current data, adjustment-only data,
matching chart/card totals and cutoffs, January/December boundaries, historical
full-year selection, December default year, and fractional/zero/absent rates.

### Current outstanding list

- **FR-05:** define and separate confirmed Account agent earnings from pending
  estimates and gross fallback.
- **FR-06:** retain real premium/count behavior for zero-agent transactions.
- **FR-08:** decide future allocation residual handling without rewriting history.
- Release/deployed smoke verification; older customer-code rename safety;
  approved protected-history correction workflow; source-backed renewal shell
  review; production performance measurements; unexplained frontend interaction
  test intermittency. Ledger adoption remains a separate deferred decision.

FR-01/02/03/04/07 are addressed locally; deployment is not certified.

## Payment YTD window corrected locally (approximately 16:41)

Following user approval, FR-03 is now addressed. Dashboard YTD covers January
through the current **expected payment month**, not through next month's payment.
Current and prior comparison years request exactly the same calendar-month window:

| Viewed in | Statement months for current YTD | Expected payments |
|---|---|---|
| January 2026 | December 2025 only | January 2026 |
| November 2026 | December 2025-October 2026 | January-November 2026 |
| December 2026 | December 2025-November 2026 | January-December 2026 |

The current statement month's adjusted earnings appear separately as **Next
expected payment**, with month/year and adjustment subtotal, excluded from YTD.
December's next expectation is January of the following year. This does not
change transaction amounts, the statement-to-payment convention, or imply actual
receipt. The Earnings page's sparse comparison issue (FR-04) remains separate.

Validation: **75 frontend tests passed**, type-check and focused lint passed.
Regressions assert exact request months for all twelve calendar months, matching
prior-year windows, signed adjustments kept inside/outside the correct totals,
January/December rollover, and rendered YTD/next-payment explanatory copy.
No backend or production data changes were needed; deployment is still pending.

## Approved fixes implemented locally (approximately 16:22-16:36)

The user approved matching the dashboard book to their full Book of Business:
issued/in-force policies and **recorded net agent commission**, not an annual
forecast. The dashboard now reuses the server-side aggregate and consumes its
complete policy counts, premium, commission, insurer and LOB data. Both views
include unassigned insurers by default. Allocation totals exclude deleted,
pending and nonfinancial transactions and require the current agent recipient.

The user also approved a separate manual-adjustments bridge. Earnings chart now
includes signed adjustments; detail exposes adjustment rows and exact transaction
subtotal + adjustment = adjusted commission, with cents. Dashboard YTD includes
adjustments separately from NBS/RWL; dashboard monthly production remains
transaction-only. Adjustment-only months and multiple adjustments in one month
are supported. Summary/detail metadata do not assign adjustments to policies,
insurers or LOBs.

Newly granted SELECT confirmed:

| Payment month | Adjustment |
|---|---:|
| 2026-04 | $0.00 |
| 2026-05 | -$248.00 |
| 2026-07 | -$1,626.00 |
| Total | **-$1,874.00** |

Against the previously verified 2026 expected-payment transaction total
$114,161.75, these adjustments yield **$112,287.75**. This is a read-only
reconstruction, not verification of deployed HTTP output.

FR-01 and FR-02 are addressed locally; the cents portion of FR-07 is addressed
in month detail. **FR-03 (13 months), FR-04 (comparison calendar), rate formatting,
Account gross fallback, zero-agent premium eligibility, and split rounding remain
unchanged.** Nothing here deploys the fixes or changes production financial data.

Validation:

- Full backend: **700 passed** on disposable localhost PostgreSQL.
- Backend review checks + new reporting regressions: **15 passed**.
- Full frontend: **62 passed**, including **10 reporting checks**; type-check and
  focused lint passed.
- Mocked browser check verified the full aggregate (305 synthetic policies and
  nonzero agent commission), separate negative adjustment detail with cents,
  and no page-level horizontal overflow at 390px. Browser data was synthetic;
  no production authentication or API mutation was used.

The sections below preserve the original review evidence and pre-fix behavior.

## Conclusion

The current financial transactions and their persisted agent allocations agree.
The larger problems are reporting contracts, incomplete dashboard aggregation,
and presentation, not evidence that the active earnings totals require a ledger
backfill.

This review did not change application behavior, production records, allocations,
or ledger entries. Characterization checks record current behavior, including
defects; passing those checks does not mean the discrepancies are approved.

## Scope and evidence

Traced the active PrimeVue Account Financials, dashboard performance/YTD/book/
commission-trend cards, Earnings page and month drill-down, and Book of Business
API. Read the canonical transaction/allocation models and calculation writer.
Executed synthetic HTTP checks on disposable localhost PostgreSQL and frontend
checks against the actual components/services.

Fresh remote SELECT queries used the existing database profile after fetching
its current table definitions. Remote date: 2026-11-03. No remote writes were
performed; the connection was closed after inspection.

Limitations:

- Deployed source parity and authenticated production HTTP responses were not
  checked. Production figures below reconstruct the inspected workspace queries.
- Initial SELECT on `earnings_adjustment` was denied; access was subsequently
  granted and the three adjustment totals above were verified.
- This establishes internal reporting consistency, not agreement with external
  insurer statements, bank receipts, payroll, or contractual commission rates.
- Other analytics modules, tax reports, and unfinished accounting reports are
  outside this review.

## What each screen actually measures

| Surface | Commission source | Period | Premium meaning / eligibility |
|---|---|---|---|
| Account Financials | Transaction agent amount, falling back to insurer gross when agent amount is NULL | Action date; effective/start date fallback; calendar year | All nondeleted Account transactions, including unissued/pending amounts; sums signed premiums |
| Dashboard monthly | Transaction agent amount; skips NULL/zero commission | Statement month | Issued terms, nondeleted financial types; premium only for NBS/RWL inception rows |
| Dashboard YTD | Sum of dashboard monthly responses | Prior December statements through current statement month | Same eligibility; no manual earnings adjustments |
| Earnings monthly/yearly | Transaction agent amount, plus manual adjustments in total | Statement month + one month = expected payment month | Issued terms, nondeleted, excludes NRW/LAP; zero commission skipped in monthly buckets |
| Earnings month detail | Transaction agent amount, no adjustments | Payment month maps back to prior statement month | Includes zero/unknown agent commission rows; premium is all signed transaction premiums |
| Book of Business page | Agent allocations summed per selected term | Issued, active, effective terms; expiry/window rules; current term writer | Current/latest term premium; personal writer scope, not the global historical earnings population |
| Dashboard book card | Commission is explicitly zero | Active-flag policy list, first page only | Different population from Book of Business page; sums current/latest premium |
| Dashboard commission trend | Transaction agent amount | Action date, no start-date fallback | Nondeleted transactions, no issued/type/status eligibility join |

Primary sources:
[Account Financials](../app/api/account.py#L1001),
[dashboard stats](../app/api/dashboard.py#L15),
[earnings](../app/api/analytics.py#L236),
[month detail](../app/api/analytics.py#L497),
[book of business](../app/api/analytics.py#L14),
[commission trend](../app/api/analytics.py#L1094),
[dashboard service](../frontend-primevue/src/services/dashboardApi.ts),
[dashboard book aggregation](../frontend-primevue/src/pages/dashboard/DashboardPage.vue#L758).

### Expected differences, not automatic defects

- November 2026 statements appear in dashboard November and Earnings **December
  2026**. That is the implemented one-month expected-payment convention, not
  proof of actual receipt.
- Account Annual Summary is action-calendar-year history, not earnings payment
  year. Comparing identical year labels without aligning dates is invalid.
- Dashboard premium is inception production, not net written premium. An
  endorsement/cancellation changes Account/detail premium without changing the
  dashboard inception premium.
- Historical/inactive issued terms must remain in historical earnings.
  Filtering earnings to active/current terms would incorrectly erase history.
- Book of Business is personal/current-stock reporting; earnings is historical
  transaction reporting and is not scoped to the currently logged-in writer.
- Generic “Commission” labels do not mean insurer gross: the normal source is
  the **agent's share**. Gross equals premium times the insurer rate; it is not
  the agent's payable amount.
- Summary `policy_count` and monthly counters are transaction counts, not
  distinct policy identities. The active table labels them Transactions.

## Production arithmetic verified

For issued, nondeleted financial transactions, excluding NRW/LAP:

| Check | Result |
|---|---:|
| Financial transactions | 882 |
| Agent commission | $230,925.08 |
| Insurer gross commission | $355,269.96 |
| Missing agent allocations | 0 |
| Agent allocation versus transaction agent amount mismatches | 0 |
| Transactions without all three allocation recipients | 0 |
| Unknown agent amounts | 0 |
| Missing premium or statement month | 0 |
| Transactions requiring Account gross fallback | 0 |
| Zero-agent financial transactions | 0 |

Six LAP and eleven NRW rows are nonfinancial and have no financial amounts or
allocations, as expected.

The same signed agent amounts partition differently by period:

| Year | Account action/start year | Expected-payment year, before manual adjustments |
|---|---:|---:|
| 2024 | $19,627.08 | $13,725.49 |
| 2025 | $103,455.75 | $103,037.84 |
| 2026 | $107,842.25 | $114,161.75 |
| Total | $230,925.08 | $230,925.08 |

These are whole-dataset totals, not a single Account's Annual Summary.
November 2026 statements contribute **$5,548.75** agent commission to expected
December 2026 earnings.

All three transactions missing action dates have a start date, so Account
history has a fallback; the action-date-only trend does not. No Account/policy-
number group currently combines multiple policy identities or insurer IDs.

## Confirmed findings and priority

### FR-01 - Dashboard Book of Business is not a complete financial aggregate

**Priority: high. Current source defect; actual deployed display not inspected.**

[DashboardPage](../frontend-primevue/src/pages/dashboard/DashboardPage.vue#L758)
sets `totalActiveCommission: 0` after a successful load. The card displays this
as **Annual Commission**, so zero is not calculated evidence.

[getActivePoliciesSummary](../frontend-primevue/src/services/dashboardApi.ts#L192)
requests one page with `per_page: 500` and discards pagination metadata.
The backend caps page sizes through runtime settings (default maximum 100).
If the eligible population exceeds the cap, counts, premiums, LOB and insurer
breakdowns are incomplete without warning. The synthetic check proves a request
for 500 still returns only two rows when the maximum is two.

Production has **305 active-flag terms**, totaling **$1,185,403.82** latest/original
premium, versus **284 issued/effective/nonexpired terms**, totaling
**$1,145,277.82**. The active-flag set includes ten unissued, three expired, and
ten future terms; these categories can overlap. Production page-size settings
were not read, so the exact truncated dashboard amount is not claimed.

Recommendation: one server-side aggregate with an explicit scope and in-force
definition, shared with the full book page where appropriate. Define whether
“Annual Commission” means net term agent earnings or a forward annual estimate;
do not silently substitute one for the other.

### FR-02 - Adjusted earnings cannot be reconciled from drill-down/chart

**Priority: medium. Reproduced; current production adjustment impact unknown.**

Earnings adds adjustments to monthly/yearly totals but dashboard and month detail
do not include them. The monthly stacked chart also plots only NBS/RWL amounts.
A synthetic $60 transaction plus $25 adjustment produces:

- Earnings table/total: **$85**.
- Dashboard and drill-down commission: **$60**.
- Chart: **$60**, without an adjustment series.

Keep transaction earnings distinct from adjustments, but expose a clear bridge:
transaction subtotal + manual adjustment = adjusted total. Surface adjustments
in drill-down and chart, or label their exclusion explicitly. Do not invent
transaction/Account attribution for global manual adjustments.

### FR-03 - Dashboard December YTD includes thirteen months

**Priority: medium. Reproduced December boundary defect.**

The service includes December of the previous year plus January through December
of the current year, then labels it `Jan–Jan`. That spans thirteen statement
months / thirteen expected-payment months across two years.

November produces the intended twelve-month window; December does not. Define
one explicit YTD/statement cutoff contract and use it in both screens, including
the default selected payment year when December statements belong to next year.

### FR-04 - Earnings comparisons omit prior-year-only months

**Priority: medium. Reproduced in the rendered component.**

The YTD/YoY calculations iterate only months present in the current-year
response. A current year with February $100 and a prior year with January $200
plus February $50 compares against **$50**, not **$250**, while presenting a YTD
comparison. Empty current months incorrectly erase prior-year earnings from the
comparison.

Use an explicit complete comparison calendar and zero-fill missing current
months. Apply the same cutoff to both years. The YoY chart also uses a different
cutoff from the YTD card (current payment month versus next payment month).

### FR-05 - Account Financials can mix gross estimates and agent earnings

**Priority: medium, latent on the inspected production population.**

Account Financials has no issued/readiness/type filter and falls back from an
unknown agent amount to insurer gross. A pending/unissued transaction with
premium $1,000, gross $100 and unknown agent share reports lifetime commission
**$100**, while dashboard/earnings correctly report **$0** for that quote.

No current production row exercises this fallback, so this is not evidence that
today's Account total is overstated.

Decide whether this screen is confirmed financial history or a broader pipeline
view. Either exclude estimates from earned totals, or display them separately
with their status and monetary basis. Never label a mixture as agent earnings.

### FR-06 - Valid zero-agent transactions suppress real dashboard premium

**Priority: medium, latent on the inspected production population.**

Dashboard skips the whole transaction when agent commission is zero. A valid
$1,000 NBS transaction with zero agent share contributes **$0 premium** to the
dashboard, while detail correctly retains $1,000. Zero is not synonymous with
uncalculated: zero-rate agreements and no-chargeback behavior can be valid.

Separate premium eligibility from commission amount. Also align summary/detail
transaction-count rules: a zero-agent row contributes to earnings summary count
and detail, but creates no monthly earnings row.

### FR-07 - Earnings detail misformats commission rates and hides cents

**Priority: medium. Reproduced in the actual component.**

The backend returns fractional insurer rates (0.1 means 10%). The detail cell
appends `%` directly, displaying **0.1%** instead of **10%**. The rate is insurer
gross rate, not the agent's effective share of premium.

Earnings currency formatting uses zero decimal places: $12.34 displays as $12,
and $1,234.56 as $1,235, including transaction table cells. Dollar-rounded charts
can be appropriate, but financial drill-down should expose cents.

Use an explicit fractional-rate formatter and retain cents in reconciliation
tables/KPIs. These are display issues, not changes to stored amounts.

### FR-08 - Independent split rounding leaves one-cent residuals

**Priority: low for active agent reports; accounting design decision pending.**

Production has 252 transactions whose three allocation amounts do not sum exactly
to stored gross: **125 at -$0.01 and 127 at +$0.01**, a net **+$0.02**.
Every agent allocation still matches its transaction agent amount.

The calculator multiplies each percentage independently; Numeric columns round
each persisted result separately. Synthetic gross $0.05 split 10%/30%/60% persists
as $0.01 + $0.02 + $0.03 = $0.06.

Choose a deterministic residual recipient for future calculations if exact
gross conservation is required. Do not bulk-recalculate protected historical
allocations or alter agent history merely to distribute cents.

## Reproducible validation

- [Backend characterization checks](financial_reporting_checks.py): **9 passed**.
- Those checks plus existing Account, financial-history and confirmation tests:
  **165 passed**.
- [Frontend characterization checks](../frontend-primevue/src/services/financialReporting.review.test.ts)
  cover statement/YTD windows, sparse prior-year comparison, adjustments omitted
  from the chart, and actual rate/currency rendering: **4 passed**.
- Full frontend suite: **56 passed** across 15 files. Frontend type-check passed.

Backend command, with the established disposable `TEST_DATABASE_URL`:

```sh
.venv/bin/python -m pytest -p tests.conftest \
  design_review/financial_reporting_checks.py \
  tests/test_accounts.py tests/test_financial_history.py \
  tests/test_transaction_confirmation.py -q --disable-warnings --tb=short
```

```sh
pnpm --dir frontend-primevue test
pnpm --dir frontend-primevue run type-check
```

## Recommended implementation sequence

1. Agree on report definitions: agent versus gross, confirmed versus pipeline,
   expected-payment versus actual receipt, in-force scope, and adjustments.
2. Replace dashboard book placeholders/first-page aggregation with a complete
   server aggregate and honest labels.
3. Share reporting calendar/classification rules; fix December and sparse
   comparisons; retain signed history and explicit zero amounts.
4. Make adjustment subtotals reconcile across overview/detail/chart; correct
   rate display and preserve cents.
5. Address allocation residual handling separately, without retroactive financial
   mutation. Ledger adoption remains a separate accounting decision.

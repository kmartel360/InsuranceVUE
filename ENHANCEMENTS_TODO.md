# Enhancement TODO List

Track implementation progress across the four planned improvement areas.
Check boxes are marked `[x]` when complete.

---

## Area 1 — Renewals Pipeline

### Backend

- [x] Add `renewal_status` column to `Policy` model (`pending` / `contacted` / `quoted` / `renewed` / `lost` / `non_renewed`, default `pending`)
- [x] Generate and apply migration for `renewal_status`
- [x] Update `GET /api/renewals` to accept a `window` param (30 / 60 / 90 / month) instead of only `month`
- [x] Add `PATCH /api/renewals/<policy_id>/status` endpoint to update `renewal_status`
- [x] Update the renewals query to return `renewal_status` on each row

### Frontend

- [x] Replace single-month picker with quick-filter toolbar: "This Month" / "30 Days" / "60 Days" / "90 Days" + manual month picker toggle
- [x] Add `renewal_status` column to the renewals DataTable with an inline `Select` dropdown for updating status
- [x] Wire inline status change to `PATCH /api/renewals/<id>/status` with optimistic update + toast
- [x] Add KPI summary row above the table: Expiring count, Premium at Risk, Actioned count, Renewed count
- [x] Add dynamic filter chips for Insurer and Line of Business (appear based on loaded data)
- [x] Update the Dashboard "Upcoming Renewals" card link to navigate to the Renewals page with the 60-day filter pre-selected

---

## Area 4 — Client Financial Summary Tab

### Backend

- [x] Create `GET /api/clients/<customer_code>/financials` endpoint
  - Year-by-year aggregation of commission (new biz vs renewal) from `PolicyEvent`
  - Per-policy lifetime commission summary (all policies, not just active)
  - Annual total premium per year
  - Full transaction list (all policy events for this client)

### Frontend

- [x] Add "Financials" tab to `ClientDetailPage.vue` (between Documents and Commercial Apps)
- [x] Add `getFinancials` function + types in `clientsApi.ts`
- [x] Financials tab — 4 KPI cards (lifetime commission, lifetime premium, policy count, transaction count)
- [x] Financials tab — Year-by-year earnings table (New Biz commission / Renewal commission / Total per year)
- [x] Financials tab — Per-policy lifetime commission breakdown table (all policies)
- [x] Financials tab — Full transaction history DataTable (paginated, shows event type / date / premium / commission)
- [x] Lazy-load financials data only when the tab is first activated

---

## Area 5 — Global Search Expansion ✅ COMPLETE

### Backend

- [x] Create `GET /api/search` multi-entity endpoint
  - Clients (by name, customer code, phone, email) — up to 4 results
  - Policies (by policy number) — up to 3 results, returns client context
  - Activities (by title) — up to 2 results, returns client context
- [x] Ensure each result group includes a `type` field (`client` / `policy` / `activity`) and a `navigate_to` hint

### Frontend

- [x] Update `GlobalSearch.vue` to call `/api/search` instead of `/api/clients/search`
- [x] Render grouped results in the dropdown with section headers (Clients / Policies / Activities) and group-specific icons
- [x] Navigate to the correct destination per result type:
  - Client → client detail page
  - Policy → client detail page with `?tab=policies` (and expand that policy row)
  - Activity → client detail page with `?tab=activities`
- [x] Add global `Ctrl+K` / `Cmd+K` keyboard shortcut to focus the search bar
- [x] Add "recent clients" pre-search dropdown (show last 5 visited, stored in `localStorage`, populated on each client detail navigation)

---

## Area 7 — Dashboard New Widgets ✅ COMPLETE

### Backend

- [x] Create `GET /api/analytics/renewal-pipeline-summary` endpoint — returns current-month renewal status counts (`pending`, `contacted`, `quoted`, `renewed`, `lost`) and total premium at risk _(depends on Area 1 renewal_status field)_
- [x] Create `GET /api/analytics/statements-pending` endpoint — returns count of unreconciled statement items and total dollar value
- [x] Create `GET /api/analytics/commission-trend` endpoint — returns 6-month monthly commission totals for sparkline

### Frontend

- [x] Add "Renewal Pipeline" dashboard card (`renewal-pipeline` card ID)
  - Shows current-month status breakdown as a small count list
  - Links to Renewals page
- [x] Add "Statements Pending" dashboard card (`statements-pending` card ID)
  - Shows unreconciled count and dollar value
  - Links to Statements page
- [x] Enhance "YTD Earnings" card with a 6-month mini sparkline (ApexCharts line, no axes, sparkline mode)
- [x] Register new card IDs in the dashboard `allCardDefs` registry and add to the Customize picker

---

## Cross-Cutting

- [x] Run `npm run build` after all frontend changes to confirm clean TypeScript compile (passed after Area 7)
- [ ] Run `flask db upgrade` on production after deploying migrations for Area 1

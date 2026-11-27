---
name: InsureManager
version: "2.0"
description: Complete operational design language for InsureManager — calm, compact, architectural brokerage software built on PrimeVue 4 and Tailwind CSS v4.
colors:
  primary-ink-navy: "#1b2430"
  primary-ink-navy-hover: "#2c3747"
  primary-ink-navy-press: "#111720"
  shell-navy: "#1b2430"
  shell-navy-mid: "#2c3747"
  shell-navy-hover: "#232d3b"
  shell-navy-soft: "#6d8099"
  neutral-ink: "#111827"
  neutral-body: "#374151"
  neutral-muted: "#6b7280"
  neutral-subtle: "#9ca3af"
  neutral-bg: "#f6f7f9"
  neutral-panel: "#ffffff"
  neutral-header-band: "#fafbfc"
  neutral-border: "#d8dee6"
  neutral-border-soft: "#eef1f5"
  status-emerald: "#059669"
  status-emerald-ink: "#047857"
  status-amber: "#f59e0b"
  status-amber-ink: "#92400e"
  status-red: "#dc2626"
typography:
  fontFamily: "Inter, system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"
  pageTitle:
    fontSize: "1.25rem"
    fontWeight: 600
    lineHeight: 1.25
    letterSpacing: "-0.015em"
  sectionTitle:
    fontSize: "0.875rem"
    fontWeight: 600
    lineHeight: 1.3
  kpiValue:
    fontSize: "1.375rem"
    fontWeight: 700
    lineHeight: 1.15
    letterSpacing: "-0.02em"
  body:
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.45
  dense:
    fontSize: "0.8125rem"
    fontWeight: 400
    lineHeight: 1.4
  label:
    fontSize: "0.6875rem"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "0.06em"
    textTransform: "uppercase"
geometry:
  panelRadius: "2px"
  controlRadius: "4px"
  badgeRadius: "2px"
  avatarRadius: "2px"
  indicatorRadius: "0px"
  overlayRadius: "4px"
spacing:
  pageCanvasPadding: "20px"
  sectionGap: "16px"
  panelPadding: "16px"
  compactPadding: "12px"
  tableCellPadding: "10px 14px"
---

# InsureManager Design Language v2.0

## 1. Philosophy — "The Trusted Brokerage Desk"

InsureManager is daily operational software for insurance brokers, CSRs, and agency administrators — not a consumer app or marketing site. Every screen should feel like a calm, precise financial ledger:

- **Architectural & Crisp:** Tight `2px` panel corners, `4px` interactive controls, `1px` hairline grids, and flat white surfaces on a cool light-mist ground. No bubbly `12px`–`16px` consumer cards or pill bloat.
- **Calm & Neutral-First:** White and neutral surfaces carry 95% of the screen. Dark Brokerage Navy anchors navigation; Action Slate drives primary actions; semantic colors (emerald, amber, red) appear **only** when communicating real state or data meaning.
- **Compact Operational Density:** Built for high-throughput desk work and rapid scanning. Single-line table rows, inline metadata strips, tight padding, and zero duplicate cards.
- **Predictable Across Every Route:** Every screen maps to one of **four canonical page archetypes**, and every page shares the exact same typography scale, header control budget, badge language, and dark-mode token contract.

---

## 2. Color System & Dark-Mode Contract

**Implementation:** PrimeVue 4 (`src/plugins/theme.ts`) + Tailwind CSS v4 (`src/assets/main.css`), with automatic `.app-dark` remapping on `surface-*` tokens.

### Surface & Ink Tokens (Always Use Semantic `surface-*` Utilities)

| Role | Light Value | Tailwind Utility | Dark Mode (`.app-dark`) | Rule |
|---|---|---|---|---|
| **App Ground** | `#f6f7f9` | `bg-surface-ground` | Auto-flips to `surface-950` | Canvas behind panels |
| **Panel Surface** | `#ffffff` | `bg-surface-0` | Auto-flips to `surface-950` | **Never** use `bg-white` on panels |
| **Header Band / Sub-surface** | `#fafbfc` / `#f9fafb` | `bg-surface-50` | Auto-flips to `surface-900` | Panel header bars, table `<thead>`, subtle hover |
| **Muted Control Fill** | `#f3f4f6` | `bg-surface-100` | Auto-flips to `surface-800` | Segmented toggle tracks, neutral count boxes |
| **Primary Border** | `#d8dee6` / `#e5e7eb` | `border-surface-200` | Auto-flips to `surface-700` | All panel frames, dividers, hairline grids |
| **Soft Row Divider** | `#eef1f5` / `#f3f4f6` | `border-surface-100` | Auto-flips to `surface-800` | Table rows and list item separators |
| **Ledger Ink (Primary)** | `#111827` | `text-surface-900` | Auto-flips to `surface-0` | Titles, KPI numbers, primary table values. **Never** use `text-navy-900` for data text |
| **Body Ink (Secondary)** | `#374151` | `text-surface-700` | Auto-flips to `surface-200` | Table secondary text, notes, action links |
| **Muted Metadata** | `#6b7280` | `text-surface-500` | Auto-flips to `surface-400` | Uppercase field labels, subtitles, helper copy |
| **Subtle Placeholder** | `#9ca3af` | `text-surface-400` | Auto-flips to `surface-500` | Icons, empty-state placeholders, separators |

### Brand & Semantic Accents ("The One Accent Rule")

| Role | Token / Hex | Usage | Forbidden Usage |
|---|---|---|---|
| **Primary Ink Navy (Primary)** | `primary` (`#1b2430`, hover `#2c3747`, press `#111720`) | Primary CTA buttons, active focus rings, active tab underlines, primary links | Decorative backgrounds or badges |
| **Brokerage Navy (Shell & Data)** | `navy-900` (`#1b2430`), `navy-700` (`#2c3747`), `navy-400` (`#6d8099`) | Left sidebar shell, active tab underline, primary chart/bar series (Personal / Renewals) | Body text or KPI numbers (breaks `.app-dark`) |
| **Emerald (Positive / Active)** | `emerald-600` / `emerald-700` (`#059669` / `#047857`), fill `emerald-50`, border `emerald-200` | Active/Issued status, positive YoY deltas, New Business / Commercial series, reconciled counts | Decorative icons |
| **Admin Amber (Caution / Pending)** | `amber-500` / `amber-800` (`#f59e0b` / `#92400e`), fill `amber-50`, border `amber-200` | Finance pending, expiring soon, high priority, manual adjustments, action banners, admin mode | Marketing callouts |
| **Red (Danger / Negative)** | `red-600` (`#dc2626`), fill `red-50`, border `red-200` | Destructive actions, negative deltas, overdue/urgent alerts, validation errors | Generic warnings |

**Explicitly Disallowed Colors:** No `violet-*`, `purple-*`, `indigo-*`, `sky-*`, `cyan-*`, `pink-*`, `rose-*`, or raw Tailwind grays (`slate-*`, `gray-*`, `zinc-*`) in product pages.

---

## 3. Typography System

**Single Family Rule:** **Inter** (`var(--font-sans)`) across 100% of the UI — headings, body, tables, charts, codes, and policy numbers. **Never use `font-mono`.** Always apply `tabular-nums` to currency, counts, percentages, dates, phone numbers, policy numbers, and customer codes so columns align cleanly.

| Level | Size / Weight | Tracking / Leading | Tailwind Class Recipe | Usage |
|---|---|---|---|---|
| **Page Title (`<h2>`)** | `1.25rem` (20px) / `600` | `tracking-tight`, `leading-tight` | `m-0 text-xl font-semibold tracking-tight text-surface-900` | Top heading on every page (list, detail, analytics) |
| **Dossier Title (`<h2>`)** | `1.125rem` (18px) / `600` | `tracking-tight`, `leading-snug` | `m-0 text-lg font-semibold leading-snug tracking-tight text-surface-900` | Pinned left dossier client/member name |
| **KPI Hero Value** | `1.375rem`–`1.5rem` / `700` | `tracking-tight`, `tabular-nums` | `text-2xl font-bold tabular-nums tracking-tight text-surface-900` | Analytics & overview KPI cells (`text-sm font-bold` in compact 2×2 dossier grid) |
| **Section / Card Title (`<h3>`)** | `0.875rem` (14px) / `600` | `leading-snug` | `m-0 text-sm font-semibold text-surface-900` | Sub-panel headings, modal section headings |
| **Body / Table Primary** | `0.875rem` (14px) / `400`–`600` | `leading-normal` | `text-sm text-surface-900` (or `font-semibold`) | Main table cells, form inputs, dialog prose |
| **Dense Operational Copy** | `0.75rem`–`0.8125rem` (12–13px) | `leading-snug` | `text-xs text-surface-700` / `text-surface-500` | Subtitles, metadata rows, notes, secondary table lines |
| **Micro-Label (Header / KPI)** | `0.6875rem` (11px) / `600` | `uppercase tracking-wider` | `text-[11px] font-semibold uppercase tracking-wider text-surface-500` | Panel header bars, KPI labels, table `<th>`, form field labels |

---

## 4. Geometry, Borders & Elevation

To balance architectural ledger crispness with modern PrimeVue ergonomics across standard office displays:

| Element | Border Radius | Border & Shadow |
|---|---|---|
| **Cards, Panels, Tables, Banners** | **`2px`** (`rounded-[2px]`) | `1px solid border-surface-200`, subtle tactile shadow (`--im-panel-shadow`: `0 1px 3px rgb(15 23 42 / 0.08)`) |
| **Buttons, Inputs, Selects, Segmented Toggles** | **`4px`** (`rounded`) | `1px solid border-surface-300` (inputs) / `border-surface-200` (secondary buttons) |
| **Status Badges, Count Chips, Avatars** | **`2px`** (`rounded-[2px]`) | `1px solid` semantic border (never `rounded-full` pill bloat on status tags) |
| **Status Indicators (Micro-Marks)** | **`0px`** (`rounded-none`, `6px × 6px`) | Solid semantic fill (`bg-emerald-600`, `bg-amber-500`, `bg-red-600`) |
| **Popovers, Menus, Dialogs, Drawers** | **`4px`** (`rounded`) | `1px solid border-surface-200` + subtle lift (`0 4px 12px rgba(0, 0, 0, 0.08)`) |

### Flat-By-Default & Hairline Grid Rules
- **No decorative drop shadows on resting panels.** Hierarchy comes from surface contrast (`bg-surface-0` on `bg-surface-ground`), `1px` borders, `#fafbfc` (`bg-surface-50`) panel header bands, and typography weight.
- **Joined Hairline KPI Strips:** Instead of 4 floating boxes with gaps, KPI strips use a single framed container with `1px` internal hairlines (`grid gap-px border border-surface-200 bg-surface-200` where each cell has `bg-surface-0`).
- **No double page padding:** `AppLayout.vue` owns the `p-5` canvas padding. Individual pages **must not** add outer `p-4` / `p-5` wrappers.

---

## 5. Action & Control Hierarchy ("The 3-Control Header Rule")

Every page header is strictly capped at **at most 3 top-level controls**:

1. **1 Primary Action (Solid Action Slate):** The single most frequent creation or workflow action (e.g., `+ New Quote ▾`, `Policy Change`, `Add Insurance Company`).
2. **At most 1–2 Secondary Outlined Controls:** Grouped dropdowns or high-frequency utilities (e.g., `Documents ▾`, `Download PDF`, `Log Activity`).
3. **1 Overflow Menu (`⋯`):** Everything secondary, infrequent, or admin-gated (`Renew Policy`, `Cancel / Manage Lifecycle`, `Edit Policy Number`, `Edit Transactions`, `Edit Assets`, `Merge Client`, `Deactivate`). Grouped with uppercase section headers (`Policy Lifecycle`, `Corrections & Servicing`, `Admin Maintenance`).

**Button Height Rhythm:**
- Standard header & toolbar actions: `h-8`–`h-9` (`size="small"` in PrimeVue)
- Inline row / panel actions: `h-7` (`size="small"`, compact) or quiet text links (`text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline`)

---

## 6. Canonical Component Patterns

### Panel with Header Band
```html
<section class="rounded-[2px] border border-surface-200 bg-surface-0">
  <div class="flex items-center justify-between border-b border-surface-200 bg-surface-50 px-4 py-2.5">
    <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
      Section Title
    </h3>
    <button type="button" class="cursor-pointer border-none bg-transparent p-0 text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline">
      Action
    </button>
  </div>
  <div class="p-4">...</div>
</section>
```

### Joined 4-Column Hairline KPI Strip
```html
<section class="grid grid-cols-2 gap-px border border-surface-200 bg-surface-200 lg:grid-cols-4 rounded-[2px] overflow-hidden">
  <div class="bg-surface-0 px-4 py-3">
    <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">Metric Label</div>
    <div class="mt-1 text-2xl font-bold tabular-nums tracking-tight text-surface-900">$142,850</div>
    <div class="mt-0.5 text-xs text-surface-500">Supporting context</div>
  </div>
</section>
```

### Full-Width Conditional Action Banner
Only rendered when real actionable items exist; sits full-width at the top of the page above columns so panels stay flush.
```html
<div class="flex flex-wrap items-center justify-between gap-2.5 rounded-[2px] border border-amber-200 border-l-[3px] border-l-amber-500 bg-amber-50 px-3.5 py-2 text-xs text-amber-800">
  <div class="flex items-center gap-2 min-w-0">
    <span class="h-1.5 w-1.5 shrink-0 bg-amber-500" />
    <span class="truncate"><strong class="font-semibold">Action needed:</strong> ...</span>
  </div>
  <div class="flex items-center gap-3 shrink-0">
    <button type="button" class="cursor-pointer border-none bg-transparent p-0 text-xs font-semibold text-amber-800 hover:underline">
      Review &rarr;
    </button>
  </div>
</div>
```

### Square Status Badge
```html
<span class="inline-flex items-center gap-1.5 rounded-[2px] border border-emerald-200 bg-emerald-50 px-1.5 py-0.5 text-[11px] font-semibold text-emerald-700">
  <span class="h-1.5 w-1.5 shrink-0 bg-emerald-600" />
  Active
</span>
```

### Data Table / Ledger
- Header row: `bg-surface-50 border-b border-surface-200 text-[11px] font-semibold uppercase tracking-wider text-surface-500`
- Body rows: `border-b border-surface-100 last:border-b-0 hover:bg-surface-50 transition-colors`
- Right-aligned numeric columns: `text-right tabular-nums`
- Compact cell padding: `px-3.5 py-2.5`

---

## 7. Four Canonical Page Archetypes (Dossier + Full-Width Hybrid)

Every screen in InsureManager follows one of these four layouts:

### Archetype 1 — People & Account Dossier (`AccountDetail`, `MemberDetail`)
- **Full-width conditional alert banner** at top (only when pending financials / unrecorded opening premium / open follow-ups exist).
- **2-Column Dossier Grid** (`xl:grid-cols-[316px_minmax(0,1fr)] gap-4 items-start`):
  - **Left Sticky Dossier (`316px`):** Identity + Quick Actions → Hairline 2×2 Snapshot Grid (`In-Force Prem.`, `Total Comm.`, `Active Policies`, `Attention`) → Single-source Contact Info (Phone, Email, Mailing Address with 1-click Copy) → Household / Linked Accounts → Inline Notes.
  - **Right Wide Workspace:** Full-height tabbed panel (`Policies`, `Quotes`, `Activities`, `Documents`) with inline tab-bar utility action (`+ Log Activity`), plus `Upcoming Follow-Ups` underneath when on non-activity tabs.

### Archetype 2 — Contract & Entity Detail (`Auto Policy`, `Home Policy`, `Commercial Policy`, `Insurer Detail`)
- **Unified Top Header Card:** Back arrow, Title + Status Tag + clickable alert chip (e.g., `Finance pending →`), 1-line subtitle, **≤ 3 controls** (`Primary`, `Documents ▾`, `⋯`), and a **hairline-divided 4-column inline metadata strip** (`Policy Term`, `Term Premium`, `Financial Status`, `Snapshot Revision`).
- **Full-Width Tabbed Workspace:** Clean horizontal tabs where every tab panel gets 100% width for dense tables, vehicle/driver/property disclosures, remarks, and documents.

### Archetype 3 — Operational List & Work Queue (`Accounts`, `Renewals`, `Insurers`, `Activities`, `Admin Tables`)
- **Compact Header:** Page Title + 1-line summary on left; ≤ 2 controls on right (segmented view toggle + primary action).
- **Single-Row Filter Toolbar:** Search input, compact status/segment filters, active count, and `Clear` link inside a flat `2px` panel bar.
- **Full-Width Ledger Table (or Structured Desk Cards):** Crisp hairline rows, right-aligned numeric columns, compact row actions (direct click to open, 1 overflow menu for secondary actions).

### Archetype 4 — Analytics & Reporting (`Book of Business`, `Earnings`, `Earnings Month Detail`, `Dashboard`)
- **Compact Header:** Page Title + scope/period badge on left; period selector + PDF export button on right.
- **Joined 4-Cell Hairline KPI Bar:** Top-level metrics in a single framed horizontal ledger strip.
- **12-Column Analytical Row:** Balanced 7/5 or 8/4 split for breakdowns/charts using the restrained brokerage palette (Navy `#273f57` / `#687a8f`, Emerald `#059669`, Amber `#d97706`).
- **Full-Width Expandable Ledger Table:** Sortable, searchable breakdown with expandable detail sub-rows.

---

## 8. Global Enforcement Plan (Code Architecture)

To guarantee every existing and future page inherits this design language automatically without ad-hoc Tailwind drift:

1. **Theme Preset (`frontend-primevue/src/plugins/theme.ts`):** Configure PrimeVue Aura semantic radius tokens (`borderRadius.none = 0px`, `xs = 2px`, `sm = 2px`, `md = 4px`, `lg = 4px`) so `Button`, `InputText`, `Select`, `Tag`, `Menu`, `Dialog`, `Card`, `DataTable`, and `Tabs` automatically render with crisp `2px`/`4px` geometry app-wide.
2. **Global Utility Tokens (`frontend-primevue/src/assets/main.css`):** Define semantic surface/ground (`#f6f7f9`) and crisp border (`#d8dee6`) variables plus shared utility classes (`.im-panel`, `.im-panel-header`, `.im-kpi-strip`, `.im-badge`, `.im-alert-bar`, `.im-ledger-table`) that flip automatically under `.app-dark`.
3. **Standardize Pages Incrementally:** Retire the A/B toggle once approved, apply the shared tokens across Dashboard, Accounts, Policies, Renewals, Analytics, Insurers, and Admin screens, and preserve `DESIGN.md` as the single source of truth for all future work.

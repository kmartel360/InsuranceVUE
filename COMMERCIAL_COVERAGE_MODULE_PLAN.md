# Commercial Coverage Module (v2) — Implementation Plan

Standalone commercial coverage module, built parallel to the existing `CommercialCoverage` /
`CommercialApplication` systems. **Zero risk to existing functionality during build** — new
tables, new blueprint, new frontend module, not linked into any existing page or nav item until
fully built and tested. Once validated against real templates, a final **Cutover phase** swaps the
existing entry points over and retires the old shape.

**Stack:** Flask 3 + SQLAlchemy + PostgreSQL (backend) · Vue 3 + PrimeVue 4 + Tailwind v4 + TypeScript (frontend)

## Why this exists

Two problems with the current state:

1. **`CommercialCoverage` (legacy flat page) is too shallow** — property is 4 fields
   (`building_limit`, `building_deductible`, `business_personal_property`, `bpp_deductible`), no
   business-profile detail, no multi-location support, and only liability/auto-liability/property
   categories exist (no multi-peril, business interruption, equipment breakdown, crime, cyber, legal).
2. **`CommercialApplication`'s wizard answers are not the same thing as bound coverage.** The
   application is an underwriting submission — carriers bundle coverages (e.g. personal &
   advertising injury liability, pollution liability, non-owned/hired automobile) that are never
   explicitly asked about on the application, so copying `form_data` 1:1 into "coverage" would
   silently omit real coverage the policy actually has. Application answers can inform coverage,
   but a human has to confirm the final bound terms — ideally at bind/issue time.

This module is the single, richer "what does this policy actually have" record — always present
from quote stage onward, usable whether or not a `CommercialApplication` was ever filled out, and
the one thing the template system (certs, dec pages, etc.) resolves against going forward.

---

## Progress

- [x] **Phase 1** — Data Models & Migration
- [x] **Phase 2** — Backend API & Services
- [x] **Phase 3** — Coverage Entry Frontend (standalone)
- [x] **Phase 4** — Policy Change Workflow Frontend
- [x] **Phase 5** — Change Letter Document Generator
- [x] **Phase 6** — Pull-from-Application Mapping
- [ ] **Future** — Template Bridge, Data Migration & Cutover

---

## Phase 1 — Data Models & Migration

**Files:**
- `models.py` — 3 new model classes
- `migrations/versions/add_commercial_coverage_v2.py`

### Models

#### `CommercialPolicyCoverage` — table `commercial_policy_coverage`

One row per commercial policy (or standalone/unlinked during this build, like `AutoPolicy`'s
`linked_policy_id` stub pattern).

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER PK | |
| `policy_id` | INTEGER FK → policy.id, nullable, unique | nullable stub until Future/Integration phase |
| `client_customer_code` | VARCHAR(6) | nullable stub |
| `commercial_application_id` | INTEGER FK → commercial_applications.id, nullable | set when pulled from an application |
| `status` | VARCHAR(20) | `draft` \| `confirmed`; default `draft` |
| **Business profile** | | |
| `description_of_operations` | VARCHAR(512) | carried over from legacy model |
| `construction_type` | VARCHAR(100) | |
| `year_built` | INTEGER | |
| `square_footage` | INTEGER | |
| `number_of_employees` | INTEGER | |
| `occupancy_type` | VARCHAR(100) | |
| `sprinklered` | BOOLEAN | |
| **Liability (CGL)** | JSON | `liability_data` — same shape as legacy, plus explicit bundled-item flags: `personal_advertising_injury_included`, `pollution_liability_included`, `non_owned_automobile_included`, `hired_automobile_included` (default true, staff can uncheck) |
| **Automobile liability** | JSON | `automobile_liability_data` — unchanged shape from legacy |
| **Multi-Peril** | JSON | `multi_peril_data` — field list TBD in Phase 1 implementation, extracted from `CoverageStep.vue`'s multi-peril section |
| **Business Interruption** | JSON | `business_interruption_data` — field list TBD, from `CoverageStep.vue` |
| **Equipment Breakdown** | JSON | `equipment_breakdown_data` — field list TBD, from `CoverageStep.vue` |
| **Crime** | JSON | `crime_data` — field list TBD, from `CoverageStep.vue` |
| **Cyber** | JSON | `cyber_data` — field list TBD, from `CoverageStep.vue` |
| **Legal** | JSON | `legal_data` — field list TBD, from `CoverageStep.vue` |
| **Additional / custom** | JSON | `additional_coverages`, `custom_coverages` — unchanged shape from legacy |
| `insurance_company_id` | INTEGER FK → insurance_company.id, nullable | |
| `created_at` / `updated_at` | DATE | |

> Property is **not** a JSON blob here — it lives entirely in `CommercialPolicyCoverageLocation`
> below, so multi-location support doesn't require a later migration.

#### `CommercialPolicyCoverageLocation` — table `commercial_policy_coverage_location`

One row per property location. Numbered slots for template resolution, mirroring the proven
`auto_vehicle_1..8` pseudo-table pattern in `field_resolver.py`.

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER PK | |
| `coverage_id` | INTEGER FK → commercial_policy_coverage.id CASCADE | NOT NULL, indexed |
| `order_position` | INTEGER | 0-based slot index (→ `commercial_coverage_location_1..N`) |
| `address_line1` / `city` / `province` / `postal_code` | VARCHAR | |
| `building_coverage` | BOOLEAN | |
| `building_limit` / `building_deductible` | NUMERIC(12,2) | |
| `building_coinsurance` | VARCHAR(10) | e.g. `'80%'` |
| `contents_coverage` | BOOLEAN | business personal property |
| `contents_limit` / `contents_deductible` | NUMERIC(12,2) | |
| `form_type` | VARCHAR(30) | `broad_form_all_risk` \| `named_perils` \| `actual_cash_value` \| `replacement_cost` |
| `flood` / `earthquake` / `sewer_backup` | BOOLEAN | |
| `blanket_coverage` / `stated_amount_waiver` / `bylaws` / `extension_endorsement` | BOOLEAN | |
| `created_at` / `updated_at` | DATETIME | |

#### `CommercialCoverageChangeLog` — table `commercial_coverage_change_log`

Mirrors `AutoChangeLog` exactly.

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER PK | |
| `coverage_id` | INTEGER FK → commercial_policy_coverage.id CASCADE | NOT NULL, indexed |
| `effective_date` | DATE | NOT NULL |
| `change_types` | JSON | e.g. `["location_add", "liability_change"]` |
| `before_state` | JSON | full snapshot (all category data + locations) |
| `after_state` | JSON | full snapshot after change |
| `change_summary` | JSON | `[{"section":"Location 1","field":"Building Limit","before":"$500,000","after":"$750,000"}]` |
| `notes` | TEXT | |
| `requested_by` | VARCHAR(255) | |
| `change_document_id` | INTEGER FK → documents.id, SET NULL | nullable — generated change letter |
| `linked_policy_event_id` | INTEGER FK → policy_event.id, SET NULL | nullable |
| `created_at` | DATETIME | NOT NULL |

### Checklist
- [x] Add `CommercialPolicyCoverage` model to `models.py`
- [x] Add `CommercialPolicyCoverageLocation` model to `models.py`
- [x] Add `CommercialCoverageChangeLog` model to `models.py`
- [x] Extract exact field schemas for the 6 new JSON categories from `CoverageStep.vue`'s `defaultData`
- [x] Write migration `migrations/versions/add_commercial_coverage_v2.py`
- [x] Run migration — confirm tables created
- [x] Syntax check: `python -m py_compile models.py`

---

## Phase 2 — Backend API & Services

**Files:**
- `app/api/commercial_coverage_v2/` — new package (blueprint, prefix `/commercial-coverage-v2`)
  - `__init__.py`
  - `coverage.py` — CommercialPolicyCoverage CRUD
  - `locations.py` — CommercialPolicyCoverageLocation CRUD + reorder
  - `changes.py` — change workflow endpoints
  - `mapping.py` — pull-from-application endpoint (Phase 6)
- `app/services/commercial_coverage_v2/`
  - `state_service.py` — `CommercialCoverageStateService`
  - `change_doc_service.py` — `CommercialCoverageChangeDocumentService`
  - `application_mapping_service.py` — `CommercialApplicationMappingService` (Phase 6)
- `app/api/__init__.py` — register `commercial_coverage_v2_bp`

### API Routes

| Method | Route | Description |
|---|---|---|
| GET | `/commercial-coverage-v2/<id>` | Get coverage record with locations |
| POST | `/commercial-coverage-v2/` | Create new coverage record |
| PUT | `/commercial-coverage-v2/<id>` | Update category JSON fields / business profile |
| GET | `/commercial-coverage-v2/<id>/locations` | List locations, ordered |
| POST | `/commercial-coverage-v2/<id>/locations` | Add location |
| PUT | `/commercial-coverage-v2/<id>/locations/<lid>` | Update location |
| DELETE | `/commercial-coverage-v2/<id>/locations/<lid>` | Remove location |
| POST | `/commercial-coverage-v2/<id>/changes/start` | Capture + return before_state snapshot |
| POST | `/commercial-coverage-v2/<id>/changes/commit` | Apply after_state, diff, create change log + document |
| GET | `/commercial-coverage-v2/<id>/changes` | List change logs |
| GET | `/commercial-coverage-v2/<id>/changes/<cid>` | Get single change log with full snapshots |

### Services

#### `CommercialCoverageStateService`
- `snapshot(coverage_id) -> dict` — all category JSON + ordered locations
- `diff(before: dict, after: dict) -> list[dict]` — structured change_summary
- `apply_state(coverage_id, after_state: dict)` — writes back atomically
- `commit_change(coverage_id, after_state, effective_date, notes, requested_by) -> CommercialCoverageChangeLog`

### Checklist
- [x] Create `app/api/commercial_coverage_v2/__init__.py`
- [x] Create `app/api/commercial_coverage_v2/coverage.py`
- [x] Create `app/api/commercial_coverage_v2/locations.py`
- [x] Create `app/api/commercial_coverage_v2/changes.py`
- [x] Create `app/services/commercial_coverage_v2/state_service.py`
- [x] Register `commercial_coverage_v2_bp` in `app/api/__init__.py`
- [x] Test all routes with curl/Postman

---

## Phase 3 — Coverage Entry Frontend (standalone)

**Files:**
- `frontend-primevue/src/modules/commercial-coverage-v2/` — new module, **not wired into any nav
  item or existing page yet** — accessed only via direct URL during build/test
  - `pages/CommercialCoverageV2Page.vue` — the rich coverage entry page
  - `components/PropertyLocationCard.vue` — one card per location, "Add Location" button
  - `components/LiabilityCoverageSection.vue`
  - `components/MultiPerilSection.vue` / `BusinessInterruptionSection.vue` /
    `EquipmentBreakdownSection.vue` / `CrimeSection.vue` / `CyberSection.vue` / `LegalSection.vue`
- `frontend-primevue/src/services/commercialCoverageV2Api.ts`
- `frontend-primevue/src/router/index.ts` — add routes (standalone, no sidebar entry yet)

### Checklist
- [x] Create `commercialCoverageV2Api.ts` service
- [x] Create `CommercialCoverageV2Page.vue` — business profile section
- [x] Create `PropertyLocationCard.vue` + multi-location add/remove
- [x] Create `LiabilityCoverageSection.vue` (incl. bundled-item toggles; merges legacy core
  limits with the full CGL field set)
- [x] Create automobile liability section (reuse legacy page's fields/layout) —
  `AutomobileLiabilitySection.vue`
- [x] Create sections for the 6 new categories — `MultiPerilSection.vue`,
  `BusinessInterruptionSection.vue`, `EquipmentBreakdownSection.vue`, `CrimeSection.vue`,
  `CyberSection.vue`, `LegalSection.vue`
- [x] Create additional/custom coverages section (reuse legacy page's fields/layout) —
  `CustomCoveragesSection.vue`
- [x] Add standalone test route to `router/index.ts` — `/commercial-coverage-v2/new` and
  `/commercial-coverage-v2/:id`

**Notes:**
- All category section components share a `useCategorySync` composable (local/props sync
  watch pattern copied from `CoverageStep.vue`) instead of duplicating the watch logic in
  every file.
- `pnpm run type-check` passes with these files in place.

---

## Phase 4 — Policy Change Workflow Frontend

**Files:**
- `frontend-primevue/src/modules/commercial-coverage-v2/pages/CommercialCoverageV2ChangePage.vue`
- `frontend-primevue/src/modules/commercial-coverage-v2/components/ChangeSessionPanel.vue`

Mirrors `AutoPolicyChangePage.vue`: `/changes/start` → editable current-state view → every edit
tracked → effective date + notes → `/changes/commit` → change log + letter.

### Checklist
- [x] Create `CommercialCoverageV2ChangePage.vue` — current state display + inline editing
- [x] Create `ChangeSessionPanel.vue` — pending changes tracker
- [x] Commit flow + effective date + success screen with letter download

### Notes
- Added `utils/diffSnapshot.ts` (`diffSnapshots(before, after)`) — client-side mirror of the backend's
  diff logic, used to drive the live "pending changes" list in `ChangeSessionPanel.vue`.
- Extracted `components/BusinessProfileFields.vue` from the main edit page so both
  `CommercialCoverageV2Page.vue` and `CommercialCoverageV2ChangePage.vue` share the identical
  business-profile form; wired via a `businessProfile` computed proxy on the main page.
- Unlike `AutoPolicyChangePage.vue`, there is no "Save as Draft" / "Bind Changes" dual-dialog —
  Commercial Coverage V2 has no financial/premium transaction integration yet, so the commit flow
  is a single dialog (effective date, notes, generate-document toggle) followed by a success
  dialog listing the diff and a "View Letter" button (`window.open('/api/documents/{id}/download')`)
  when `change_document_id` is present.
- Location add/remove during a change session is purely local-state (push/splice on
  `afterState.locations`); the backend's commit endpoint applies location create/update/delete
  server-side from the full `after_state` snapshot in one transaction.
- Added route `commercial-coverage-v2/:id/change` (`commercial-coverage-v2-change`) to `router.ts`.
- `pnpm run type-check` passes with these files in place.

---

## Phase 5 — Change Letter Document Generator

**Files:**
- `app/services/commercial_coverage_v2/change_doc_service.py`

Reuses the same shared `policy_change_letter` `DocumentTemplate` purpose/category that
`AutoChangeDocumentService` already uses — no new template needed, just a new "changes body"
builder for commercial coverage sections (locations, liability, etc.) instead of vehicles/drivers.

### Checklist
- [x] Implement `CommercialCoverageChangeDocumentService.generate()`
- [x] Handle location changes section (added/removed/limit changes)
- [x] Handle liability/auto-liability/other-category change sections
- [x] Save as `Document` record, link to `CommercialCoverageChangeLog.change_document_id`
- [x] Test with: 1 location limit change + 1 location added + 1 liability limit change

### Notes
- `app/services/commercial_coverage_v2/change_doc_service.py` mirrors `AutoChangeDocumentService`
  exactly: reuses the same shared `policy_change_letter` `DocumentTemplate` (no new template or
  category needed), resolves letterhead scalars (insurer/broker/branch/named insured/policy number)
  via `coverage.policy_id → Policy → Branch → Brokerage` and `coverage.client_customer_code →
  Account`, and builds a docxtpl subdoc grouping the flat `change_summary` diff list into
  LOCATIONS ADDED / LOCATIONS REMOVED / LOCATION CHANGES / BUSINESS PROFILE CHANGES / COVERAGE
  CHANGES sections.
- `state_service.py`'s `commit_change()` already called this service in a try/except (written in
  Phase 2 ahead of time) — confirmed it degrades gracefully (change log still created, warning
  logged, `change_document_id` stays `None`) when no `policy_change_letter` template is uploaded
  yet in a given environment, same as Auto.
- Verified end-to-end in a scratch app-context script: a coverage with 1 location + liability data,
  committing a change with (1) a location `building_limit` increase, (2) a new location added, and
  (3) a `liability_data.general_aggregate` increase — `change_summary` correctly captured all
  three as distinct entries and `change_types` was `['coverage_change', 'liability_change',
  'location_add']`. No template was configured in this dev DB, so document generation itself
  couldn't be exercised past the graceful-failure path — that requires an admin to upload a
  `policy_change_letter`-purpose template first (shared with Auto, not Commercial-specific).
- `python -m py_compile` passes for the new service file plus the touched Phase 2 files.

---

## Phase 6 — Pull-from-Application Mapping

Manual, re-runnable action — **never automatic/silent** — since application answers under-report
real bound coverage (see "Why this exists" above).

**Files:**
- `app/services/commercial_coverage_v2/application_mapping_service.py`
- `app/api/commercial_coverage_v2/mapping.py` (`POST /commercial-coverage-v2/<id>/pull-from-application`)
- `frontend-primevue/src/services/commercialCoverageV2Api.ts` (`pullFromApplication`)
- `frontend-primevue/src/modules/commercial-coverage-v2/pages/CommercialCoverageV2Page.vue`

### Behavior
- Reads linked `CommercialApplication.form_data`
- Maps known fields (business profile + the `commercial_coverage_schedule` hardcoded-coverage
  section's answers) into `CommercialPolicyCoverage` + `CommercialPolicyCoverageLocation` rows
- Leaves bundled/presumed fields (personal & advertising injury, pollution, non-owned/hired auto)
  at their defaults for staff to confirm — does not infer them as "not included" just because the
  application never asked
- Returns a summary of what was mapped vs. left as default, shown to staff before they save

### Checklist
- [x] Define field map: application `form_data` keys → `CommercialPolicyCoverage` fields
- [x] Implement `pull_from_application(coverage_id, application_id)`
- [x] "Pull from Application" button + mapped/defaulted summary dialog on `CommercialCoverageV2Page.vue`

### Notes
- **Real `form_data` shape**: despite `commercial_application.md` describing a nested
  `section_code.field_name` structure, real DB rows are predominantly **flat** at the root
  (e.g. `building_limit`, `cgl_limit`, `crime_section1_deductible` are direct top-level keys).
  The nested blob keys (`business_info`, `premises`, etc.) exist but are typically empty — this
  matches `document_generator.py`'s own fallback logic (falls back to the flat dict when the
  nested section is empty). The mapping service reads flat keys directly.
- **Mostly 1:1 name matches**: Location, Multi Peril, Business Interruption, Equipment Breakdown,
  and Cyber category fields match the Phase 3 Vue component field names exactly — no renaming
  needed, verified via `grep` across all 8 category components.
- **Crime renames (positional, documented)**: the application only asks for generic
  `crime_sectionN_deductible` / `crime_sectionN_limit` pairs, while the Phase 3 schema uses
  semantically-named limit fields. Mapped by the standard Canadian commercial crime form section
  order: 1=Employee Dishonesty, 2=Loss Inside Premises, 3=Loss Outside Premises, 4=Money Orders &
  Counterfeit Currency, 5=Depositors' Forgery. Deductibles map 1:1 after an underscore
  normalization (`crime_section1_deductible` → `crime_section_1_deductible`).
- **Legal renames**: `legal_advice`/`legal_expense` → `legal_legal_advice`/`legal_legal_expense`
  (component field names have a doubled `legal_` prefix); `legal_requirements` matches as-is.
- **Intentionally never mapped**: `construction_type` (no 1:1 source — the application only has
  granular construction-material answers, not a single classification), and the 4 Liability
  "Core Limits"/bundled-item toggle+amount pairs (`general_aggregate`, `each_occurrence`,
  `personal_advertising_injury_included`, `pollution_liability_included`,
  `non_owned_automobile_included`, `hired_automobile_included`) — these carrier-bundled items are
  never asked about in the application and must stay at their confirmed DB defaults for staff
  review, per this phase's explicit design goal.
- **Primary location**: the application only ever describes one physical location, so the mapper
  updates the coverage's first (`order_position=0`) location row, creating one if none exists yet.
  Address resolved from the first of several legacy candidate keys
  (`premise_address`/`location_address`/`mailing_address`, etc.).
- **Idempotent/re-runnable**: only overwrites the specific fields that have a mapped source value
  on each run — existing values for everything else on the coverage are left untouched, so staff
  can safely re-run after updating the source application.
- **End-to-end tested** against real application id 4's `form_data` in the dev DB: 91 fields
  mapped (Liability/Multi-Peril/Business Interruption/Equipment Breakdown/Crime category blobs +
  location address + several location direct fields), 11 left as default (this application's
  `business_info` blob was empty, so all 7 Business Profile fields correctly left at default; plus
  the 4 Liability bundled-item notes). Confirmed via a scratch script (coverage created, mapping
  applied, results inspected, then cleaned up — no test data left in DB).
- **UI scope decision**: the "Pull from Application" button is only shown when
  `coverage.commercial_application_id` is already set (i.e. the coverage was created from/linked to
  an application). Building an application-search picker for unlinked coverage records was treated
  as out-of-scope extra work for this phase.

---

## Future — Template Bridge, Data Migration & Cutover

*Do not start until Phases 1–6 are built and validated against real templates/documents in a test environment.*

### Checklist
- [ ] Update `field_resolver.py`'s `commercial_coverage` bridge to resolve `CommercialPolicyCoverage`
- [ ] Add `commercial_coverage_location_1..N` pseudo-tables to `field_resolver.py` (mirrors `auto_vehicle_1..8`)
- [ ] Data migration script: existing `CommercialCoverage` rows → `CommercialPolicyCoverage` +
      1 `CommercialPolicyCoverageLocation` row built from the old flat property fields
- [ ] Side-by-side test: generate the same cert/template from old and new bridges, diff output
- [ ] Wire `CommercialCoverageChangeLog.linked_policy_event_id` → create `PolicyEvent` via
      `policies/<id>/actions` with `action: "policy_change"` (mirrors Auto's bind flow)
- [ ] Point `ClientPoliciesTab.vue` / `ClientQuotesTab.vue` `onCoverage()` and the wizard's "Use
      basic coverage instead" escape hatch at `CommercialCoverageV2Page.vue`
- [ ] Add sidebar/nav wiring once routes are promoted from test-only
- [ ] Retire `CommercialCoveragePage.vue` + legacy `CommercialCoverage` model after a deprecation window
- [ ] Update `docs/modules/commercial_application.md` to describe the new coverage bridge

---

## Key Technical Decisions

| Decision | Choice |
|---|---|
| Property storage | Normalized `CommercialPolicyCoverageLocation` rows (not JSON) — multi-location from day one, cheap now vs. expensive to retrofit |
| Other 7 categories | JSON columns on `CommercialPolicyCoverage` — reuses legacy shape where it already exists, adds new categories matching `CoverageStep.vue` |
| Application → coverage | One-way, manual, re-runnable "Pull from Application" — never silent/automatic, since bundled coverages aren't explicitly asked on the application |
| Change transaction | All changes committed in one transaction per change session (not one event per field), mirrors `AutoChangeLog` |
| Change letter | Reuses the existing shared `policy_change_letter` template purpose/category — no new template |
| Build strategy | Fully standalone/decoupled module first (like `AutoPolicy`'s original build) — zero risk to the current system until Cutover phase |
| Scope | All 8 coverage categories from day one (property, multi-peril, business interruption, equipment breakdown, crime, liability, cyber, legal) |

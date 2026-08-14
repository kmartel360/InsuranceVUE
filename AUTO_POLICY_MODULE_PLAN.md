# Auto Policy Module — Implementation Plan

Standalone Ontario OAP-1 auto insurance module. No integration with existing Policy/Account system yet — integration is a separate future phase. Zero risk to existing functionality during build.

**Stack:** Flask 3 + SQLAlchemy + PostgreSQL (backend) · Vue 3 + PrimeVue 4 + Tailwind v4 + TypeScript (frontend)

---

## Progress

- [x] **Phase 1** — Data Models & Migration ✅
- [x] **Phase 2** — Backend API & Services ✅
- [x] **Phase 3** — New Business Frontend Wizard ✅
- [x] **Phase 4** — Policy Change Workflow Frontend ✅
- [x] **Phase 5** — Change Letter Document Generator ✅
- [ ] **Phase 6** — Coverage Setup Flow (legacy policy migration)
- [ ] **Future** — Integration with existing Policy/Account/Member system

---

## Phase 1 — Data Models & Migration

**Files:**
- `models.py` — 5 new model classes
- `migrations/versions/add_auto_policy_module.py`

### Models

#### `AutoPolicy` — table `auto_policy`
| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER PK | |
| `policy_number` | VARCHAR(64) | NOT NULL, indexed |
| `insured_name` | VARCHAR(255) | plain text for now; FK to Account on integration |
| `insurer_name` | VARCHAR(255) | plain text for now; FK to InsuranceCompany on integration |
| `broker_name` | VARCHAR(255) | plain text |
| `broker_branch` | VARCHAR(100) | plain text |
| `start_date` | DATE | NOT NULL |
| `expiry_date` | DATE | |
| `premium` | NUMERIC(12,2) | current annual premium |
| `policy_status` | VARCHAR(20) | active \| cancelled \| expired; default active |
| `notes` | TEXT | |
| `linked_policy_id` | INTEGER FK → policy.id | nullable — for future integration |
| `client_customer_code` | VARCHAR(6) | nullable — for future integration |
| `created_at` | DATETIME | NOT NULL |
| `updated_at` | DATETIME | NOT NULL |

#### `AutoVehicle` — table `auto_vehicle`
| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER PK | |
| `auto_policy_id` | INTEGER FK → auto_policy.id CASCADE | NOT NULL, indexed |
| `vehicle_uuid` | VARCHAR(36) | UUID — stable ID across changes |
| `year` | INTEGER | NOT NULL |
| `make` | VARCHAR(100) | NOT NULL |
| `model` | VARCHAR(100) | NOT NULL |
| `trim` | VARCHAR(100) | |
| `vin` | VARCHAR(17) | |
| `plate` | VARCHAR(15) | |
| `use_code` | VARCHAR(20) | pleasure \| commute \| business \| farm |
| `annual_km` | INTEGER | |
| `purchase_price` | NUMERIC(12,2) | |
| `lienholder_name` | VARCHAR(255) | |
| `lienholder_address` | VARCHAR(255) | |
| `lienholder_postal` | VARCHAR(10) | |
| `added_date` | DATE | NOT NULL |
| `removed_date` | DATE | null = still active on policy |
| `created_at` | DATETIME | NOT NULL |
| `updated_at` | DATETIME | NOT NULL |

Index on `(auto_policy_id, removed_date)` — fast "current vehicles" query.

#### `AutoVehicleCoverage` — table `auto_vehicle_coverage`
One row per OAP-1 coverage type per vehicle.

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER PK | |
| `auto_vehicle_id` | INTEGER FK → auto_vehicle.id CASCADE | NOT NULL |
| `coverage_code` | VARCHAR(30) | see codes below |
| `limit_amount` | NUMERIC(12,2) | e.g. 2000000 for $2M TPL |
| `deductible` | NUMERIC(10,2) | |
| `is_waived` | BOOLEAN | default False |
| `endorsements` | JSON | `[{"code":"OPCF43","label":"Waiver of Depreciation"}, {"code":"OPCF39","holder":"TD Bank"}]` |
| `notes` | VARCHAR(255) | |

**Coverage codes:** `tpl` · `accident_benefits` · `dcpd` · `uninsured` · `collision` · `comprehensive` · `all_perils` · `specified_perils` · `loss_of_use` · `opcf27`

Unique constraint on `(auto_vehicle_id, coverage_code)`.

#### `AutoDriver` — table `auto_driver`
| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER PK | |
| `auto_policy_id` | INTEGER FK → auto_policy.id CASCADE | NOT NULL, indexed |
| `first_name` | VARCHAR(100) | NOT NULL |
| `last_name` | VARCHAR(100) | NOT NULL |
| `date_of_birth` | DATE | |
| `gender` | VARCHAR(16) | |
| `marital_status` | VARCHAR(20) | |
| `licence_number` | VARCHAR(20) | |
| `licence_province` | VARCHAR(5) | default ON |
| `licence_class` | VARCHAR(10) | G \| G2 \| G1 \| M |
| `g1_date` | DATE | |
| `g2_date` | DATE | |
| `g_date` | DATE | |
| `drivers_training` | BOOLEAN | default False |
| `years_licensed` | INTEGER | |
| `role` | VARCHAR(20) | principal \| occasional \| excluded |
| `principal_vehicle_id` | INTEGER FK → auto_vehicle.id SET NULL | nullable |
| `added_date` | DATE | NOT NULL |
| `removed_date` | DATE | null = still on policy |
| `linked_member_id` | INTEGER FK → account_members.id SET NULL | nullable — for future integration |
| `created_at` | DATETIME | NOT NULL |
| `updated_at` | DATETIME | NOT NULL |

#### `AutoChangeLog` — table `auto_change_log`
Full before/after snapshot per policy change transaction.

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER PK | |
| `auto_policy_id` | INTEGER FK → auto_policy.id CASCADE | NOT NULL, indexed |
| `effective_date` | DATE | NOT NULL |
| `change_types` | JSON | list of strings: `["vehicle_add", "coverage_change"]` |
| `before_state` | JSON | full snapshot: vehicles + coverages + drivers |
| `after_state` | JSON | full snapshot after change |
| `change_summary` | JSON | `[{"section":"2022 Honda Civic","field":"tpl_limit","before":"$1,000,000","after":"$2,000,000"}]` |
| `notes` | TEXT | broker notes |
| `requested_by` | VARCHAR(255) | broker name (plain text for now) |
| `change_document_id` | INTEGER FK → document.id SET NULL | nullable — generated change letter |
| `linked_policy_event_id` | INTEGER FK → policy_event.id SET NULL | nullable — for future integration |
| `created_at` | DATETIME | NOT NULL |

### Checklist
- [x] Add `AutoPolicy` model to `models.py`
- [x] Add `AutoVehicle` model to `models.py`
- [x] Add `AutoVehicleCoverage` model to `models.py`
- [x] Add `AutoDriver` model to `models.py`
- [x] Add `AutoChangeLog` model to `models.py`
- [x] Write migration `migrations/versions/add_auto_policy_module.py`
- [x] Run migration — confirm tables created
- [x] Syntax check: `python -m py_compile models.py`

---

## Phase 2 — Backend API & Services

**Files:**
- `app/api/auto_policy/` — new package (blueprint)
  - `__init__.py` — registers `auto_policy_bp` with prefix `/auto-policy`
  - `policies.py` — AutoPolicy CRUD
  - `vehicles.py` — AutoVehicle + AutoVehicleCoverage CRUD
  - `drivers.py` — AutoDriver CRUD
  - `changes.py` — change workflow endpoints
- `app/services/auto_policy/` — new package
  - `state_service.py` — `AutoPolicyStateService`
  - `change_doc_service.py` — `AutoChangeDocumentService`
- `app/api/__init__.py` — register `auto_policy_bp`

### API Routes

#### Policies
| Method | Route | Description |
|---|---|---|
| GET | `/auto-policy/` | List all auto policies (paginated, filterable) |
| POST | `/auto-policy/` | Create new auto policy |
| GET | `/auto-policy/<id>` | Get policy with vehicles, drivers, coverages |
| PUT | `/auto-policy/<id>` | Update policy metadata |
| DELETE | `/auto-policy/<id>` | Soft delete (set status=cancelled) |

#### Vehicles & Coverages
| Method | Route | Description |
|---|---|---|
| GET | `/auto-policy/<id>/vehicles` | List active vehicles + their coverages |
| POST | `/auto-policy/<id>/vehicles` | Add vehicle |
| PUT | `/auto-policy/<id>/vehicles/<vid>` | Update vehicle details |
| DELETE | `/auto-policy/<id>/vehicles/<vid>` | Remove (sets removed_date) |
| PUT | `/auto-policy/<id>/vehicles/<vid>/coverages` | Replace full coverage set for vehicle |

#### Drivers
| Method | Route | Description |
|---|---|---|
| GET | `/auto-policy/<id>/drivers` | List active drivers |
| POST | `/auto-policy/<id>/drivers` | Add driver |
| PUT | `/auto-policy/<id>/drivers/<did>` | Update driver |
| DELETE | `/auto-policy/<id>/drivers/<did>` | Remove (sets removed_date) |

#### Change Workflow
| Method | Route | Description |
|---|---|---|
| POST | `/auto-policy/<id>/changes/start` | Capture + return before_state snapshot |
| POST | `/auto-policy/<id>/changes/commit` | Apply after_state, generate diff, create AutoChangeLog + document |
| GET | `/auto-policy/<id>/changes` | List all change logs for policy |
| GET | `/auto-policy/<id>/changes/<cid>` | Get single change log with full snapshots |

### Services

#### `AutoPolicyStateService`
- `snapshot(policy_id) -> dict` — returns full JSON state (all active vehicles + coverages + drivers)
- `diff(before: dict, after: dict) -> list[dict]` — returns structured change_summary list
- `apply_state(policy_id, after_state: dict)` — writes after_state back to DB rows atomically
- `commit_change(policy_id, after_state, effective_date, notes, requested_by) -> AutoChangeLog`

#### `AutoChangeDocumentService`
- `generate(change_log_id) -> str` — generates change letter as PDF, saves as Document record, updates `change_log.change_document_id`
- Letter is auto-generated using `python-docx` (dynamic structure, no template file needed)

### Checklist
- [x] Create `app/api/auto_policy/__init__.py`
- [x] Create `app/api/auto_policy/policies.py`
- [x] Create `app/api/auto_policy/vehicles.py`
- [x] Create `app/api/auto_policy/drivers.py`
- [x] Create `app/api/auto_policy/changes.py`
- [x] Create `app/services/auto_policy/__init__.py`
- [x] Create `app/services/auto_policy/state_service.py`
- [x] Create `app/services/auto_policy/change_doc_service.py`
- [x] Register `auto_policy_bp` in `app/api/__init__.py`
- [ ] Test all routes with curl/Postman

---

## Phase 3 — New Business Frontend Wizard

**Files:**
- `frontend-primevue/src/modules/auto-policy/` — new module
  - `pages/AutoPolicyListPage.vue`
  - `pages/AutoPolicyNewBusinessPage.vue` — 5-step wizard
  - `pages/AutoPolicyDetailPage.vue`
  - `components/VehicleCard.vue`
  - `components/VehicleCoverageGrid.vue`
  - `components/DriverCard.vue`
  - `components/OpcfSelector.vue` — OPCF endorsement multi-select
- `frontend-primevue/src/services/autoApi.ts`
- `frontend-primevue/src/router/index.ts` — add routes
- `frontend-primevue/src/AppLayout.vue` (or sidebar) — add nav item

### New Business Wizard Steps
1. **Policy Details** — policy number, insured name, insurer, start/expiry dates, premium, broker name/branch, notes
2. **Vehicles** — dynamic list; each card: year/make/model/trim, VIN, plate, use code, annual km, purchase price, lienholder fields. Add/remove cards.
3. **Drivers** — dynamic list; each card: name, DOB, gender, marital status, licence #/province/class, G1/G2/G dates, training, years licensed, role, principal vehicle assignment. Add/remove cards.
4. **Coverages** — per-vehicle grid. Each vehicle shows all OAP-1 coverage rows (TPL, collision, comp, etc.) with limit and deductible inputs + OPCF endorsement selector.
5. **Review & Submit** — summary of all entered data. Submit → creates AutoPolicy + AutoVehicle + AutoVehicleCoverage + AutoDriver records. Creates initial AutoChangeLog with change_type `new_business`.

### Checklist
- [ ] Create `autoApi.ts` service
- [ ] Create `AutoPolicyListPage.vue`
- [ ] Create `AutoPolicyNewBusinessPage.vue` — Step 1: Policy Details
- [ ] Create `AutoPolicyNewBusinessPage.vue` — Step 2: Vehicles
- [ ] Create `VehicleCard.vue` component
- [ ] Create `AutoPolicyNewBusinessPage.vue` — Step 3: Drivers
- [ ] Create `DriverCard.vue` component
- [ ] Create `AutoPolicyNewBusinessPage.vue` — Step 4: Coverages
- [ ] Create `VehicleCoverageGrid.vue` component
- [ ] Create `OpcfSelector.vue` component
- [ ] Create `AutoPolicyNewBusinessPage.vue` — Step 5: Review & Submit
- [ ] Create `AutoPolicyDetailPage.vue`
- [ ] Add routes to `router/index.ts`
- [ ] Add sidebar nav item

---

## Phase 4 — Policy Change Workflow Frontend

**Files:**
- `frontend-primevue/src/modules/auto-policy/pages/AutoPolicyChangePage.vue`
- `frontend-primevue/src/modules/auto-policy/pages/AutoPolicyCoverageSetupPage.vue` — for legacy/empty policies
- `frontend-primevue/src/modules/auto-policy/components/ChangeSessionPanel.vue` — pending changes sidebar
- `frontend-primevue/src/modules/auto-policy/components/VehicleSubstitutionDialog.vue`

### Change Workflow UX
1. Broker opens "Make a Change" for a policy
2. If no vehicle records exist → redirect to `AutoPolicyCoverageSetupPage` first (enter current state as baseline)
3. System calls `/changes/start` → captures before_state snapshot
4. Broker sees current policy state (editable):
   - Vehicle list: inline edit any vehicle's details or coverages; click "Substitute" to swap; click "Remove"
   - "Add Vehicle" button → opens add form
   - Driver list: inline edit roles; click "Remove"; "Add Driver" → opens add form
5. Every edit adds an entry to the **Pending Changes** panel (right sidebar or bottom drawer)
6. Broker sets **Effective Date** + optional **Notes**
7. **"Commit All Changes"** → sends full after_state to `/changes/commit` → generates change log + letter
8. Success screen shows change summary + download button for generated letter

### Checklist
- [ ] Create `AutoPolicyCoverageSetupPage.vue`
- [ ] Create `AutoPolicyChangePage.vue` — current state display
- [ ] Create `AutoPolicyChangePage.vue` — inline vehicle editing
- [ ] Create `AutoPolicyChangePage.vue` — inline driver editing
- [ ] Create `VehicleSubstitutionDialog.vue`
- [ ] Create `ChangeSessionPanel.vue` — pending changes tracker
- [ ] Create `AutoPolicyChangePage.vue` — commit flow + effective date
- [ ] Post-commit success screen with letter download
- [ ] Wire guard: redirect to setup page if no vehicle records

---

## Phase 5 — Change Letter Document Generator

**Files:**
- `app/services/auto_policy/change_doc_service.py` (expands Phase 2 stub)

### Letter Structure (auto-generated via python-docx)
```
[Brokerage name + date]

TO:   [Insurer Name]
RE:   Policy Change Request
      Policy #: [policy_number]
      Insured: [insured_name]
      Effective Date of Change: [effective_date]

Please process the following changes to the above policy:

COVERAGE CHANGES:
  Vehicle 1: [Year Make Model] — VIN: [VIN]
    - Third Party Liability: $1,000,000 → $2,000,000
    - Collision Deductible: $500 → $1,000
    - OPCF 43 (Waiver of Depreciation): Added

VEHICLES ADDED:
  Vehicle 2: [Year Make Model] — VIN: [VIN]  Plate: [plate]
  Use: Pleasure  Annual KM: 15,000
  Lienholder: TD Bank
    Coverages:
    - Third Party Liability: $2,000,000
    - Collision: $500 deductible
    - Comprehensive: $500 deductible
    - OPCF 43 (Waiver of Depreciation)

VEHICLES REMOVED:
  Removed: [Year Make Model] — VIN: [VIN]

DRIVERS ADDED:
  [Full Name]  DOB: [date]  Licence: [#] (G)
  Role: Principal on [Vehicle description]

DRIVERS REMOVED:
  Removed: [Full Name]

[Broker signature line]
[Branch info]
```

### Checklist
- [ ] Implement `AutoChangeDocumentService.generate()`
- [ ] Handle `vehicle_changes` section (coverage diffs per vehicle)
- [ ] Handle `vehicles_added` section (full detail)
- [ ] Handle `vehicles_removed` section
- [ ] Handle `drivers_added` section
- [ ] Handle `drivers_removed` section
- [ ] Handle `general_changes` section (policy-level changes)
- [ ] LibreOffice → PDF conversion after docx generation
- [ ] Save as `Document` record, link to `AutoChangeLog.change_document_id`
- [ ] Test with: 2 vehicle changes + 1 vehicle add + 1 driver add

---

## Phase 6 — Coverage Setup Flow (Legacy Policies)

For existing auto policies that have no `AutoVehicle` records.

**Files:**
- `frontend-primevue/src/modules/auto-policy/pages/AutoPolicyCoverageSetupPage.vue`

### Flow
1. Guard check in `AutoPolicyDetailPage` and `AutoPolicyChangePage` — if `vehicle_count === 0`, show banner with "Set Up Coverage Records" button
2. Setup page loads legacy `AutoCoverage.vehicles` JSON if it exists (pre-fills the form)
3. Broker reviews/completes vehicle + driver + coverage data
4. Save creates `AutoVehicle` + `AutoVehicleCoverage` + `AutoDriver` records
5. Creates `AutoChangeLog` entry with `change_type = "initial_entry"`, `before_state = {}`, `after_state = {current state}`
6. Redirects to normal policy detail or change flow

### Checklist
- [ ] Backend endpoint: `GET /auto-policy/<id>/legacy-coverage` — returns raw `AutoCoverage.vehicles` JSON if linked_policy_id is set
- [ ] `AutoPolicyCoverageSetupPage.vue` — pre-filled form from legacy data
- [ ] Save creates all records + initial change log entry
- [ ] Guard banners in Detail and Change pages
- [ ] Test: legacy policy with JSON data pre-fills correctly
- [ ] Test: empty policy shows blank form

---

## Future — Integration Phase

*Do not start until all 6 phases are complete and tested.*

### Checklist
- [ ] Add `linked_policy_id` → `policy.id` FK population script
- [ ] Add `client_customer_code` → `account.customer_code` population script
- [ ] Add `linked_member_id` → `account_members.id` population script (match by name/DOB)
- [ ] Replace plain text insured/insurer/broker fields with resolved data from existing tables in API responses
- [ ] Wire `AutoChangeLog.linked_policy_event_id` → create `PolicyEvent(PCH)` on commit
- [ ] Show auto policy card on Account detail page
- [ ] Show auto policy changes in Account activity feed
- [ ] Commission calculation integration (wire premium to `PolicyEvent`)
- [ ] PDF import update — import quote from PDF populates `AutoVehicle` rows

---

## Key Technical Decisions

| Decision | Choice |
|---|---|
| Vehicle storage | Normalized `AutoVehicle` rows for current state + JSON snapshots in `AutoChangeLog` for history |
| Change transaction | All changes committed in one PCH transaction (not one event per change) |
| Change letter | Auto-generated via python-docx → LibreOffice PDF (no admin template required) |
| Province scope | Ontario OAP-1 only for Phase 1 |
| Integration | Fully decoupled — integration FKs are nullable stubs until Future phase |
| Existing data | Legacy policies handled on-demand via setup flow (no bulk migration) |

---

## Coverage Code Reference (Ontario OAP-1)

| Code | Label | Mandatory |
|---|---|---|
| `tpl` | Third Party Liability | Yes |
| `accident_benefits` | Accident Benefits | Yes |
| `dcpd` | Direct Compensation – Property Damage | Yes |
| `uninsured` | Uninsured Automobile | Yes |
| `collision` | Collision | Optional |
| `comprehensive` | Comprehensive | Optional |
| `all_perils` | All Perils | Optional |
| `specified_perils` | Specified Perils | Optional |
| `loss_of_use` | Loss of Use (OPCF 20) | Optional |
| `opcf27` | Liability for Damage to Non-Owned Autos | Optional |

## Common OPCF Endorsements

| Code | Label |
|---|---|
| OPCF 20 | Loss of Use |
| OPCF 27 | Liability for Damage to Non-Owned Automobiles |
| OPCF 28A | Named Driver Exclusion |
| OPCF 39 | Lienholder (Loss Payable) |
| OPCF 43 | Waiver of Depreciation |
| OPCF 44R | Family Protection Coverage |
| OPCF 16 | Permission to Rent or Lease |
| OPCF 17 | Farm Use |

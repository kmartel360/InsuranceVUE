# Commercial Applications Migration: frontend-new → frontend-primevue

**Goal:** Full conversion of the commercial applications wizard, dynamic form engine, and admin builder pages from Vuetify 3 (frontend-new) to PrimeVue 4 + Tailwind CSS v4 (frontend-primevue).

**Decisions locked in:**

- [x] Port the dynamic form engine (DynamicForm + DynamicRepeater + DynamicStep) — no static steps
- [x] Replace both admin pages (VisualBuilder + ApplicationBuilder) with full parity
- [x] Full port of Step 7 Coverage Schedule (150+ fields, 6 sections)
- [x] Typography follows `copilot-instructions.md` PrimeVue standard throughout

---

## Phase 1 — API Service Layer ✅

> No dependencies. Start here.

- [x] **1.1** Create `frontend-primevue/src/services/commercialApplicationsApi.ts`
  - [x] Interfaces: `CommercialApp`, `CommercialAppDetail`, `ApplicationType`, `WizardStep`
  - [x] `list(clientCode: string)` → `GET /api/clients/{code}/commercial-applications`
  - [x] `get(id, includeDoc?)` → `GET /api/commercial-applications/{id}`
  - [x] `create(payload)` → `POST /api/commercial-applications`
  - [x] `update(id, payload)` → `PUT /api/commercial-applications/{id}`
  - [x] `del(id)` → `DELETE /api/commercial-applications/{id}`
  - [x] `generate(id)` → `POST /api/commercial-applications/{id}/generate`
  - [x] `download(id)` → `GET /api/commercial-applications/{id}/download` (blob)
  - [x] `duplicate(id)` → `POST /api/commercial-applications/{id}/duplicate`

- [x] **1.2** Audit `frontend-primevue/src/services/templateManagementApi.ts`
  - [x] Verify `getApplicationTypes()` exists — was already there
  - [x] Added `FormComponent`, `FormField`, `DocumentTemplate` interfaces
  - [x] Added `getSectionLibraryList()` — GET `/template-management/section-library`
  - [x] Added `getSectionLibraryItem(id)` — GET `/template-management/section-library/{id}`
  - [x] Added `createSectionLibraryItem()`, `updateSectionLibraryItem()`, `deleteSectionLibraryItem()`
  - [x] Added `getComponents()` alias (for dashboard stats)
  - [x] Added `getTemplates()`, `getTemplate(id)` (for dashboard stats)
  - [x] Added `linkComponent(stepId, sectionId, config)` — POST `/template-management/components/{stepId}/sections/{sectionId}`
  - [x] Added `unlinkComponent(stepId, sectionId)` — DELETE same
  - [x] Added `createSection()`, `deleteSection()` for WizardStep CRUD
  - [x] Fixed `updateSection()` type to `Partial<RawStep>`
  - [x] Added `LibraryComponent` and `FieldDef` type aliases (consumed by admin stub pages)

---

## Phase 2 — Dynamic Form Engine Components

> Depends on Phase 1. All four can be built in parallel.

- [ ] **2.1** Create `frontend-primevue/src/components/wizard/DynamicForm.vue`
  - [ ] Props: `schema: { type, fields[] }`, `modelValue: Record<string, any>`
  - [ ] Field types: `text`, `number`, `email`, `date`, `tel`, `currency`, `checkbox`, `checkbox_group`, `radio`, `textarea`, `select`, `label`
  - [ ] PrimeVue components: InputText, InputNumber, DatePicker, Checkbox, RadioButton, Textarea, Select, ToggleSwitch
  - [ ] Conditional visibility logic (`visible_if` field config)
  - [ ] Tailwind grid layout (`col-span-{n}` from field `width` config)
  - [ ] Source: `frontend-new/src/components/DynamicForm.vue`

- [ ] **2.2** Create `frontend-primevue/src/components/wizard/DynamicRepeater.vue`
  - [ ] Props: `schema: { fields, min_rows, max_rows, add_button_text }`, `modelValue: Array`
  - [ ] PrimeVue DataTable for row rendering with inline inputs per cell
  - [ ] Add row / remove row buttons
  - [ ] Source: `frontend-new/src/components/DynamicRepeater.vue`

- [ ] **2.3** Create `frontend-primevue/src/components/wizard/DynamicStep.vue`
  - [ ] Props: `modelValue`, `stepConfig`, `initialSections?`, `enabledCoverages?`
  - [ ] Loads section schemas from `GET /api/template-management/section-library/{id}`
  - [ ] Renders `DynamicForm` for form sections, `DynamicRepeater` for repeater sections
  - [ ] Client mode only (no builder mode in wizard)
  - [ ] Source: `frontend-new/src/views/commercial-applications/steps/DynamicStep.vue`

- [ ] **2.4** Create `frontend-primevue/src/components/wizard/CoverageStep.vue`
  - [ ] Props: `modelValue: Object`, `enabledCoverages: string[] | null`
  - [ ] PrimeVue Accordion with 6 panels
  - [ ] **Section 1 — Property:** all sub-fields (building, contents, stock, etc.)
  - [ ] **Section 2 — Multi-Peril:** all sub-fields
  - [ ] **Section 3 — Business Interruption:** all sub-fields
  - [ ] **Section 4 — Equipment Breakdown:** all sub-fields
  - [ ] **Section 5 — Crime:** all sub-fields
  - [ ] **Section 6 — Liability:** all sub-fields
  - [ ] 150+ total Checkbox / InputNumber fields ported
  - [ ] Source: `frontend-new/src/views/commercial-applications/steps/Step7Coverage.vue`

---

## Phase 3 — Commercial Application Wizard Page

> Depends on Phases 1 and 2.

- [ ] **3.1** Create `frontend-primevue/src/pages/commercial-applications/CommercialApplicationWizardPage.vue`
  - [ ] Route params consumed: `clientCode`, `id` (`'new'` or numeric)
  - [ ] On `id === 'new'`: fetch available application types, let user select, then `create()`
  - [ ] On existing `id`: `get(id)` and hydrate `formData` from `form_data` JSON
  - [ ] PrimeVue `Stepper` (linear) for step navigation
  - [ ] `stepConfigs` loaded from application type definition
  - [ ] Step 7 hard-coded to render `CoverageStep.vue` regardless of schema
  - [ ] All other steps render `DynamicStep.vue`
  - [ ] Auto-save (`update()`) triggered on every step change
  - [ ] "Generate Document" button on final step → `generate(id)` → shows success + download link
  - [ ] Redirect to `/clients/{clientCode}` after successful generate
  - [ ] Back button with unsaved-changes guard (`onBeforeRouteLeave`)
  - [ ] Typography follows mandatory copilot-instructions.md standard
  - [ ] Source: `frontend-new/src/views/commercial-applications/ApplicationWizard.vue`

---

## Phase 4 — Router Integration

> Depends on Phase 3.

- [ ] **4.1** Add route to `frontend-primevue/src/router/index.ts`
  ```ts
  {
    path: '/clients/:clientCode/commercial-applications/:id',
    name: 'commercial-application-wizard',
    component: () => import('@/pages/commercial-applications/CommercialApplicationWizardPage.vue'),
  }
  ```
  - [ ] Verify `ClientDetailPage.vue` already uses `{ name: 'commercial-application-wizard' }` ✅ (3 nav calls exist, currently dead links)

---

## Phase 5 — Admin Visual Builder Page (Full Replace)

> Depends on Phase 1. Can run in parallel with Phase 3.

- [ ] **5.1** Replace `frontend-primevue/src/pages/admin/VisualBuilderPage.vue`
  - [ ] PrimeVue `Tabs` — one tab per wizard step
  - [ ] `Panel` drop zones per step showing current components in order
  - [ ] `Drawer` (right sidebar) — component library with search and drag handles
  - [ ] Drag-and-drop reordering via `vue-draggable-plus`
    - [ ] Confirm `vue-draggable-plus` is installed in frontend-primevue (`package.json` check)
  - [ ] Create/edit component `Dialog` with field table
  - [ ] Inline field configurator (type, label, width, required, options)
  - [ ] Delete with confirmation `Dialog`
  - [ ] All API calls through `templateManagementApi`
  - [ ] Typography standard applied
  - [ ] Source: `frontend-new/src/views/admin/template-management/VisualBuilder.vue`

---

## Phase 6 — Admin Application Builder Page (Full Replace)

> Depends on Phase 1. Can run in parallel with Phase 3.

- [ ] **6.1** Replace `frontend-primevue/src/pages/admin/ApplicationBuilderPage.vue`
  - [ ] `DataTable` listing all application types (name, step count, status)
  - [ ] Row click or edit button opens detail `Drawer`
  - [ ] Inside drawer:
    - [ ] Step selection: `ToggleSwitch` per available step to include/exclude
    - [ ] Component reordering per step: `vue-draggable-plus`
    - [ ] Coverage section checkboxes: which of the 6 sections to show
    - [ ] Preview mode: renders `DynamicStep` inline
  - [ ] Save → `PUT /api/template-management/application-types/{id}`
  - [ ] Create new application type `Dialog`
  - [ ] All API calls through `templateManagementApi`
  - [ ] Source: `frontend-new/src/views/admin/template-management/ApplicationBuilder.vue`

---

## Phase 7 — ClientDetailPage Commercial Tab Enhancement

> Depends on Phases 1 and 4. Minor changes only.

- [x] **7.1** Modify `frontend-primevue/src/pages/clients/ClientDetailPage.vue`
  - [x] Verify status badge colors match backend enum values (`draft`, `submitted`, `generated`)
  - [x] Verify application type labels display correctly from API response
  - [x] Add **Download** action button — enabled only when `generated_document_id` is set → calls `commercialApplicationsApi.download(id)`
  - [x] Add **Duplicate** action button → calls `commercialApplicationsApi.duplicate(id)` → refreshes list

---

## Pre-Flight Checks (do before starting any phase)

- [ ] Confirm `vue-draggable-plus` is in `frontend-primevue/package.json`
- [ ] Confirm `frontend-primevue/src/services/templateManagementApi.ts` exists and its exports
- [ ] Confirm the existing `VisualBuilderPage.vue` and `ApplicationBuilderPage.vue` are safe to fully replace (they are stubs)
- [ ] Confirm `ClientDetailPage.vue` navigation calls use `{ name: 'commercial-application-wizard', params: { clientCode, id } }` pattern

---

## Final Verification Checklist

- [ ] `pnpm build` in `frontend-primevue/` passes with zero errors
- [ ] Create new commercial application from client detail page → wizard opens
- [ ] Step navigation, per-step auto-save, and final generate all work end-to-end
- [ ] Coverage step (Step 7) renders all 6 accordion sections and saves correctly
- [ ] Admin: Visual builder drag/drop saves component ordering to a step
- [ ] Admin: Application builder toggles steps and saves configuration
- [ ] Download generated document from client detail tab
- [ ] Duplicate application creates a new draft copy and appears in list

---

## File Map

| File                                                                                      | Action       | Phase |
| ----------------------------------------------------------------------------------------- | ------------ | ----- |
| `frontend-primevue/src/services/commercialApplicationsApi.ts`                             | CREATE       | 1.1   |
| `frontend-primevue/src/services/templateManagementApi.ts`                                 | VERIFY/PATCH | 1.2   |
| `frontend-primevue/src/components/wizard/DynamicForm.vue`                                 | CREATE       | 2.1   |
| `frontend-primevue/src/components/wizard/DynamicRepeater.vue`                             | CREATE       | 2.2   |
| `frontend-primevue/src/components/wizard/DynamicStep.vue`                                 | CREATE       | 2.3   |
| `frontend-primevue/src/components/wizard/CoverageStep.vue`                                | CREATE       | 2.4   |
| `frontend-primevue/src/pages/commercial-applications/CommercialApplicationWizardPage.vue` | CREATE       | 3.1   |
| `frontend-primevue/src/router/index.ts`                                                   | MODIFY       | 4.1   |
| `frontend-primevue/src/pages/admin/VisualBuilderPage.vue`                                 | REPLACE      | 5.1   |
| `frontend-primevue/src/pages/admin/ApplicationBuilderPage.vue`                            | REPLACE      | 6.1   |
| `frontend-primevue/src/pages/clients/ClientDetailPage.vue`                                | MINOR MODIFY | 7.1   |

---

## Source Reference Files (read-only)

| Source File                                                               | Used By                    |
| ------------------------------------------------------------------------- | -------------------------- |
| `frontend-new/src/views/commercial-applications/ApplicationWizard.vue`    | Phase 3                    |
| `frontend-new/src/views/commercial-applications/steps/DynamicStep.vue`    | Phase 2.3                  |
| `frontend-new/src/views/commercial-applications/steps/Step7Coverage.vue`  | Phase 2.4                  |
| `frontend-new/src/components/DynamicForm.vue`                             | Phase 2.1                  |
| `frontend-new/src/components/DynamicRepeater.vue`                         | Phase 2.2                  |
| `frontend-new/src/views/admin/template-management/VisualBuilder.vue`      | Phase 5                    |
| `frontend-new/src/views/admin/template-management/ApplicationBuilder.vue` | Phase 6                    |
| `app/api/commercial_application.py`                                       | All phases (API reference) |
| `app/api/template_management.py`                                          | Phases 1.2, 2.3, 5, 6      |

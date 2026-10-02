# Commercial Application Module

## Overview

Two-tier system:
1. **Admin Builder** — Admins compose `ApplicationType` configurations (steps → sections → fields) and upload document templates.
2. **User Wizard** — Brokers fill in a dynamic multi-step form per client; the backend merges answers into a Word or PDF template on submit.

**Commercial quote integration (2026-10-02):** `CommercialApplication` now has an optional `policy_id` (1:1 with `Policy`), making the wizard the commercial-quote creation flow — mirrors Auto/Home's "quote = a real Policy row from the start" pattern. A brand-new commercial-LOB `Policy` created via `NewPolicyDialog` routes straight to `/commercial-application/policy/:policyId`, which shows the ApplicationType picker if nothing is linked yet, or loads the existing linked application. `POST /policies/<id>/commercial-application/bind` converts the quote into an active issued policy (mirrors Auto's `/bind`, Home's `/bind`) — the detailed wizard `form_data` carries over automatically, no re-entry. The legacy flat `CommercialCoverage` model/page (`CommercialCoveragePage.vue`) is unchanged and still used as a fallback for pre-existing policies that have `CommercialCoverage` data but no linked `CommercialApplication`.

---

## Data Model

### Relationship Map

```
ApplicationType ──── CommAppDocumentTemplate  (template_id FK)
     │
     │ wizard_config.steps[]
     │   └── step_id → WizardStep ─── StepComponents ─── FormComponent
     │                  (junction: order_position, is_required)
     │
     └── enabled_components[]  (flat array of FormComponent IDs in saved order)

CommercialApplication → ApplicationType  (application_type_id FK)
                      → CommAppDocumentTemplate  (template_id FK, nullable)
                      → Account  (client_customer_code FK)
                      → Policy  (policy_id FK, nullable, 1:1 — new 2026-10-02)
                      → Document  (generated_document_id FK, nullable)
```

### `commapp_document_templates` — `CommAppDocumentTemplate`

| Column | Type | Notes |
|---|---|---|
| `id` | Integer PK | |
| `name` | String(200) | |
| `description` | Text | |
| `category` | String(100) | `'commercial_application'`, `'certificate'`, `'letter'` |
| `file_path` | String(500) | Full OS path to uploaded file |
| `file_size` | Integer | Bytes |
| `mime_type` | String(100) | |
| `template_type` | String(20) | `'docx'` (default) or `'pdf_form'` |
| `version` | Integer | Default 1 |
| `is_active` | Boolean | Soft-delete flag |
| `parent_template_id` | Integer FK → self | Version chain |
| `placeholder_count` | Integer | Auto-detected on upload |
| `placeholders` | JSON | `["{{field_name}}", ...]` for DOCX; AcroForm field names for PDF |
| `uploaded_by` | String(100) | |
| `uploaded_at` / `updated_at` | DateTime | |

### `commapp_form_components` — `FormComponent`

Leaf-level building blocks. Each record defines one collapsible section's field schema.

| Column | Type | Notes |
|---|---|---|
| `id` | Integer PK | |
| `code` | String(100) unique | e.g. `'broker_info'`, `'commercial_revenue_breakdown_table'` |
| `name` | String(200) | |
| `description` | Text | |
| `section_type` | String(50) | `'form'`, `'table'`, `'repeater'`, `'conditional'`, `'hardcoded_coverage'`, `'form_group'`, `'checkbox_group'` |
| `field_schema` | JSON | See structure below |
| `placeholder_map` | JSON | |
| `usage_count` | Integer | |
| `is_active` | Boolean | |

**`field_schema` structure:**
```json
{
  "type": "form",
  "version": 1,
  "fields": [
    {
      "name": "broker_name",       // backend uses this key
      "key": "broker_name",        // TypeScript type uses this
      "label": "Broker Name",
      "type": "text",              // see DynamicForm types below
      "required": false,
      "md": 6,                     // grid column span (1–12)
      "options": [{"label": "...", "value": "..."}],
      "conditional": {"field": "other_field", "operator": "equals", "value": "yes"},
      "prefix": "$",
      "suffix": "%",
      "default": "{{current_date}}"
    }
  ],
  "min_rows": 1,         // repeater only
  "max_rows": 10,        // repeater only
  "add_button_text": "Add Row",
  "columns": []          // table columns
}
```

**Available field `type` values:** `text`, `number`, `currency`, `date`, `email`, `tel`, `checkbox`, `switch`, `select`, `radio`, `textarea`, `label`, `password`

**Available `section_type` values:** `form`, `form_group`, `table`, `checkbox_group`, `repeater`, `hardcoded_coverage`

### `commapp_wizard_steps` — `WizardStep`

Groups of `FormComponent`s. Corresponds to one tab in the wizard.

| Column | Type | Notes |
|---|---|---|
| `id` | Integer PK | |
| `code` | String(100) unique | e.g. `'general_info'`, `'commercial_coverage_schedule'` |
| `name` | String(200) | |
| `description` | Text | |
| `category` | String(100) | `'core'`, `'coverage'`, `'exposure'` |
| `order_priority` | Integer | Default 100; lower = earlier in wizard |
| `is_active` | Boolean | |

### `commapp_step_components` — `StepComponents` (junction)

| Column | Type | Notes |
|---|---|---|
| `id` | Integer PK | |
| `wizard_step_id` | Integer FK → `commapp_wizard_steps` | CASCADE delete |
| `form_component_id` | Integer FK → `commapp_form_components` | |
| `order_position` | Integer | Default 0 — controls section order within step |
| `is_required` | Boolean | Default False |
| `conditional_logic` | JSON | Show section only if condition met |

Unique: `(wizard_step_id, form_component_id)`.

### `commapp_application_types` — `ApplicationType`

The "recipe" that defines one type of commercial application.

| Column | Type | Notes |
|---|---|---|
| `id` | Integer PK | |
| `code` | String(100) unique | e.g. `'contractors_liability'` |
| `name` / `description` | String/Text | |
| `template_id` | Integer FK → `commapp_document_templates` | Nullable |
| `enabled_components` | JSON | **FormComponent IDs** in enabled order (see bug #3 below) |
| `required_components` | JSON | WizardStep IDs that must be completed |
| `optional_components` | JSON | WizardStep IDs that can be skipped |
| `available_coverages` | JSON | `["property", "liability", "cyber", ...]` |
| `default_coverages` | JSON | Pre-selected coverage codes |
| `wizard_config` | JSON | `{steps: [{step_id, name, description, components: [FormComponent IDs]}]}` |
| `is_active` | Boolean | |

### `commercial_applications` — `CommercialApplication`

| Column | Type | Notes |
|---|---|---|
| `id` | Integer PK | |
| `client_customer_code` | String(6) FK → `account.customer_code` | |
| `policy_id` | Integer FK → `policy.id`, nullable, unique | **New 2026-10-02** — 1:1 link making this application a quote. `ondelete='CASCADE'`. |
| `application_type` | String(50) | **Legacy** string — kept for backward compat, set from `ApplicationType.code` on create |
| `application_type_id` | Integer FK → `commapp_application_types` | New modular field |
| `template_id` | Integer FK → `commapp_document_templates` | Nullable |
| `enabled_components` / `enabled_coverages` | JSON | Both computed identically on every `PUT` — the list of top-level `form_data` keys with non-empty values. No distinct "coverage" concept exists since `CoverageStep` was superseded by regular FormComponent sections. |
| `status` | String(20) | `'draft'`, `'completed'`, `'submitted'`, `'bound'` — set to `'bound'` automatically by `PolicyLifecycleService.issue()` when the linked Policy is issued |
| `form_data` | JSON | All wizard answers as a flat/nested dict, keyed by `FormComponent.code` at the top level |
| `generated_document_id` | Integer FK → `documents` | Nullable |
| `created_by` | String(100) | |
| `created_at` / `updated_at` / `submitted_at` | DateTime | |

### `commapp_coverage_types` — `CoverageType`

⚠ **Structurally disconnected, status unresolved** — records exist, CRUD endpoints exist, but nothing reads this table at runtime. The 8 coverage sections are hardcoded in `CoverageStep.vue`. User initially reported this concept fully superseded by regular FormComponent-based coverage sections, but a live DB check found all current `ApplicationType` rows still reference the hardcoded `section_type='hardcoded_coverage'` FormComponent (id 351, `commercial_coverage_schedule`) — so **do not delete `CoverageStep.vue`/`CoverageType` yet**; pending confirmation against production data.

---

## Backend Routes

### Blueprint: `template_mgmt_bp` — prefix `/api/template-management/`

Registered directly on `app` in `app/__init__.py`. **No auth on any route** (see bug #2).

#### Document Templates
| Method | URL | What it does |
|---|---|---|
| GET | `/templates` | List all. Query: `category`, `is_active`, `page`, `limit` |
| GET | `/templates/<id>` | Get single |
| POST | `/templates` | Upload `.docx` or `.pdf`. Multipart: `file`, `name`, `description`, `category`. Auto-extracts placeholders / AcroForm fields. Sets `template_type`. |
| PUT | `/templates/<id>` | Update metadata |
| POST | `/templates/<id>/placeholders` | Re-extract placeholders from file |
| DELETE | `/templates/<id>` | Soft delete (`is_active=False`) |

#### FormComponent (Section Library) CRUD
| Method | URL | What it does |
|---|---|---|
| GET | `/section-library` | List all |
| GET | `/section-library/<id>` | Get single |
| POST | `/section-library` | Create |
| PUT | `/section-library/<id>` | Update |
| DELETE | `/section-library/<id>` | Soft delete |
| GET | `/section-library/<id>/usage` | Which WizardSteps use this component |

#### WizardStep CRUD
| Method | URL | What it does |
|---|---|---|
| GET | `/components` | List all WizardSteps |
| GET | `/components/<id>` | Get single |
| GET | `/components/<id>/components` | Get linked FormComponents (ordered by `order_position`) with link metadata |
| POST | `/components` | Create WizardStep |
| PUT | `/components/<id>` | Update |
| DELETE | `/components/<id>` | Soft delete |
| POST | `/components/<step_id>/sections/<section_id>` | Link a FormComponent to a WizardStep. Upsert: updates `order_position`/`is_required` if already linked. |
| DELETE | `/components/<step_id>/sections/<section_id>` | Unlink |

#### ApplicationType CRUD
| Method | URL | What it does |
|---|---|---|
| GET | `/application-types` | List all |
| GET | `/application-types/<id>` | Get single |
| GET | `/application-types/code/<code>` | Get by code (active only) |
| POST | `/application-types` | Create. Supports multipart (with template file) or JSON. Multipart creates both `ApplicationType` and `CommAppDocumentTemplate` in one call. |
| PUT | `/application-types/<id>` | Update |
| DELETE | `/application-types/<id>` | Soft delete |
| GET | `/application-types/<id>/placeholder-reference` | Download `.docx` listing all `{{placeholders}}` grouped by section |

#### Validation & Schema
| Method | URL | What it does |
|---|---|---|
| POST | `/validate/section/<section_code>` | Validate body against a section's schema |
| POST | `/validate/application/<application_type_id>` | Validate full `form_data` against all sections |
| GET | `/section-schema/<section_code>` | Get full field schema for a section |

#### Full Config (batched, fixes bug #11)
| Method | URL | What it does |
|---|---|---|
| GET | `/application-types/<id>/full-config` | Returns every wizard step's components in one response, keyed by step id. Replaces N calls to `/components/<id>/components` with one. |

#### Coverage Types CRUD
`GET/POST/PUT/DELETE /coverages` and `GET /coverages/<id>` — standard CRUD. Records are not consumed at runtime (see above).

---

### Blueprint: `api_bp` — `app/api/commercial_application.py`

| Method | URL | What it does |
|---|---|---|
| GET | `/api/commercial-applications` | List all. Query: `client_code`, `status`, `application_type`, `limit`, `offset` |
| GET | `/api/commercial-applications/<id>` | Get single + `form_data`. `?include_document=true` embeds Document metadata. |
| POST | `/api/commercial-applications` | Create. Required: `client_customer_code`, `application_type_id`. Sets legacy `application_type` string. |
| PUT | `/api/commercial-applications/<id>` | Update. `form_data` is **deep-merged** (no wholesale replace). Status `'submitted'` auto-sets `submitted_at`. |
| DELETE | `/api/commercial-applications/<id>` | Hard delete. Only allowed when `status='draft'`. |
| POST | `/api/commercial-applications/<id>/duplicate` | Copy to new draft |
| POST | `/api/commercial-applications/<id>/generate` | Run document generator. Body: `{uploaded_by}`. |
| GET | `/api/commercial-applications/<id>/download` | Stream generated document as binary |
| GET | `/api/accounts/<customer_code>/commercial-applications` | List apps for a specific client |

#### Policy integration (new 2026-10-02)
| Method | URL | What it does |
|---|---|---|
| GET | `/api/policies/<policy_id>/commercial-application` | Get the application linked to a quote Policy (1:1), or `null` if none exists yet |
| POST | `/api/policies/<policy_id>/commercial-application/bind` | Convert the quote into an active issued policy. Optional body overrides (`insurance_company_id`, `line_of_business_id`, `billing_type`, `premium`, dates, `named_insured_ids`) — mirrors Auto's `/bind` and Home's `/bind`. Runs `PolicyLifecycleService.issue()`, which also syncs `CommercialApplication.status → 'bound'`. |

---

## Frontend Architecture

### Routes
```
/admin/template-management   → TemplateManagementDashboardPage.vue  (requiresAdmin)
/admin/visual-builder        → VisualBuilderPage.vue                 (requiresAdmin)
/admin/application-builder   → ApplicationBuilderPage.vue            (requiresAdmin)

/accounts/:clientCode/commercial-applications/:id  → CommercialApplicationWizardPage.vue
  (id = 'new' for new applications)

/commercial-application/policy/:policyId  → CommercialApplicationWizardPage.vue
  (policy-linked entry — new 2026-10-02; shows the ApplicationType picker if no
  application is linked yet, else loads the existing one. Used by the commercial
  quote-creation flow via ClientPoliciesTab/ClientQuotesTab's onCoverage().)
```

### Component Hierarchy
```
Admin
  ApplicationBuilderPage.vue          ← CRUD for ApplicationType
    VueDraggable                       ← reorder steps / FormComponents
    DynamicStep.vue (preview mode)

  VisualBuilderPage.vue               ← CRUD for WizardStep + FormComponent
    DynamicStep.vue (preview)

User wizard
  CommercialApplicationWizardPage.vue
    PrimeVue Stepper (one panel per WizardConfigStep)
      DynamicStep.vue
        DynamicForm.vue               ← form / form_group / textarea / checkbox_group
        DynamicRepeater.vue           ← repeater / table
        CoverageStep.vue              ← hardcoded_coverage

Support
  commercialWizardApi.ts              ← all template-management endpoints
  ClientCommercialAppsTab.vue         ← embedded in AccountDetailPage
```

### ApplicationBuilderPage.vue

**Purpose:** CRUD for `ApplicationType`. Configures which steps/components/coverages are included.

**Create flow:**
- Dialog: `name`, `code` (auto-generated), `description`, required `.docx`/`.pdf` template file
- Sends as `multipart/form-data` → backend creates `ApplicationType` + `CommAppDocumentTemplate` atomically
- After creation immediately opens the edit wizard for the new type

**Edit flow:**
1. Restores `included`/`enabled` state from `app.enabled_components` and `app.available_coverages`
2. Restores `FormComponent` order from `app.wizard_config.steps[].components`
3. Opens a PrimeVue `Stepper` — one step of the builder per `WizardStep`

**Per-step editing:**
- Toggle entire step on/off (propagates to all child components)
- Per-`FormComponent` toggle + VueDraggable reorder
- Steps with code `'commercial_coverage_schedule'` show hardcoded 8-checkbox coverage picker instead
- Live preview renders real `DynamicStep`

**Save (`saveConfiguration()`):** `PUT /application-types/<id>`:
```json
{
  "enabled_components": [<FormComponent IDs in enabled order>],
  "wizard_config": {
    "steps": [{"step_id": N, "name": "...", "components": [<FormComponent IDs>]}]
  },
  "available_coverages": ["property", "multi_peril", ...]
}
```

**Step reorder:** VueDraggable on step list → saves `order_priority = (index+1) * 10` per step via `PUT /components/<id>`.

### VisualBuilderPage.vue

**Purpose:** Low-level editor for the `WizardStep` and `FormComponent` building blocks.

**Layout:** Each `WizardStep` is a tab. Active tab shows linked `FormComponent`s in a drop zone.

**Drag-and-drop:** HTML5 native. Library sidebar → drop zone → `POST /components/<stepId>/sections/<componentId>`.

**Step CRUD:** Dialog: `name`, `description`, `code`, `order_priority`. New steps default to `second-last priority - 5`.

**FormComponent CRUD:**
- Full field editor: field key, label, type, required, md span, options, conditional, prefix/suffix
- Options for select/radio: comma-separated string in UI → `[{label, value}]` on save
- Conditional visibility: `{field, operator, value}` — operators: `equals`, `not_equals`, `truthy`, `falsy`
- Auto-generates `code = 'commercial_' + lowercase_name` if blank

### CommercialApplicationWizardPage.vue

**New application:**
1. Load all active `ApplicationType`s — user picks one
2. `loadWizardConfiguration(appTypeId)` fetches full `ApplicationType.wizard_config.steps`
3. Renders PrimeVue `Stepper` — one `StepPanel` per step, each renders `<DynamicStep :only-component-ids="step.components">`
4. First save: `POST /commercial-applications` → URL updated to real ID without remount

**Existing application:** Fetches `CommercialApplication` to restore `form_data`, then fetches `ApplicationType` for structure.

**State:** Single flat `formData` object. All sections write directly into it. Repeater sections live at `formData[section.code]` as arrays.

**Save draft:** `PUT /commercial-applications/<id>` with `{form_data}` — deep-merged server side.

**Submit:** `PUT` with `{status: 'submitted'}` then `POST .../generate`. If generation fails, user gets a toast but navigation proceeds.

### DynamicStep.vue

**Props:** `modelValue`, `stepConfig: {id, name?, description?}`, `enabledCoverages?`, `onlyComponentIds?`

**On mount:** `GET /components/<stepConfig.id>/components`. If `onlyComponentIds` provided, filters and reorders to match.

**Dispatch by `section_type`:**
| `section_type` | Rendered as |
|---|---|
| `hardcoded_coverage` | `CoverageStep` |
| `form`, `form_group`, `textarea`, `checkbox_group` | `DynamicForm` |
| `repeater`, `table` | `DynamicRepeater` bound to `modelValue[section.code]` |

### DynamicForm.vue

- **Column spans:** `field.md ?? field.width ?? field.cols ?? 12`. Static Tailwind class map (no dynamic interpolation — required for Tailwind v4 JIT).
- **Field key:** `field.key ?? field.name` — DB stores as `name`, TypeScript type uses `key`.
- **Conditional:** evaluates `field.conditional` (alias: `field.visible_if`). Dot-path traversal supported: `'parent.child'` → `modelValue.parent.child`.
- **Default values:** `field.default`. Token `{{current_date}}` resolves to today's date and is immediately persisted.

### DynamicRepeater.vue

Renders a `DataTable` with editable cells. Columns from `schema.columns ?? schema.fields`. Respects `min_rows` (can't remove below) and `max_rows` (can't add above). All column types match `DynamicForm` types.

### CoverageStep.vue

Fully hardcoded. 8 `AccordionPanel`s controlled by `isCoverageEnabled(code)`:

| Code | Label |
|---|---|
| `property` | Property Coverage |
| `multi_peril` | Multi-Peril Coverage |
| `business_interruption` | Business Interruption |
| `equipment_breakdown` | Equipment Breakdown |
| `crime` | Crime Coverage |
| `liability` | Liability Coverage |
| `cyber` | Cyber / Privacy Breach |
| `legal` | Legal Advice & Legal Expense |

All field keys are hardcoded. Coverage codes are enabled via `ApplicationType.available_coverages`.

---

## Document Generation Flow

```
User clicks Submit
  → CommercialApplicationWizardPage.submitApplication()
  → POST /api/commercial-applications/<id>/generate
  → CommercialApplicationGenerator.generate(application, uploaded_by)
      1. Fetch ApplicationType → get CommAppDocumentTemplate
      2. Resolve template file path
      3. _build_replacements_from_database(app_type_id, form_data)
      4a. DOCX: open with python-docx, _replace_placeholders_in_document(), save .docx
      4b. PDF: strip {{...}} from keys → TemplateService.fill_pdf_form() → flat .pdf
      5. Save to docs/clientdocuments/{Name}_{code}/general/{filename}
      6. Create Document record (category = "Commercial Application", category_id 25)
      7. Create ClientActivity record (activity_type = 'document_generated')
      8. Set application.generated_document_id = document.id
  → Return {success, document_path, document, message}
```

### `_build_replacements_from_database()` — Mapping Logic

1. Loads `ApplicationType.wizard_config.steps` → all FormComponent IDs
2. Bulk-fetches those `FormComponent` records
3. Per section: `section_data = form_data.get(section.code, {})`
4. Per field (skips `label` type):
   - Strips dot-prefix: `'location.city'` → key `city`
   - Lookup priority: `section_data[field_name]` → `section_data[clean_name]` → `form_data[field_name]` (flat fallback)
5. After sections, second pass adds remaining top-level `form_data` keys not yet covered

### Placeholder Naming Conventions

| Field type | DOCX placeholder | Value |
|---|---|---|
| text / number / date / textarea / select / email | `{{field_name}}` | String |
| checkbox | `{{chk_field_name}}` | `☒` or `☐` |
| switch | `{{field_name}}` | `Yes` or `No` |
| switch (checkbox variant) | `{{chk_field_name_yes}}` + `{{chk_field_name_no}}` | `☒`/`☐` |
| radio | `{{field_name}}` | Selected option text |
| radio (checkbox variant) | `{{chk_fieldname_option_normalized}}` per option | `☒`/`☐` |
| select named `*_yes_no` | `{{chk_base_yes}}` + `{{chk_base_no}}` | `☒`/`☐` |
| repeater row N, field F | `{{F_N}}` (N = 1..10) | String |

**Dot-prefix stripping:** field named `location.city` → placeholder `{{city}}`

### PDF Template Filling

When `template.template_type == 'pdf_form'`:
- The `{{...}}` wrappers are stripped from all replacement keys → bare AcroForm field names
- `TemplateService.fill_pdf_form()` is called (uses `fdfgen` + `pdftk flatten`)
- Output is `.pdf` with MIME `application/pdf`
- AcroForm field names in the PDF **must exactly match** the wizard's output keys

### Document Storage Path
```
docs/clientdocuments/{SanitizedClientName}_{client_code}/general/
  CommercialApp_{SanitizedName}_{code}_{YYYYMMDD_HHMMSS}_{uuid8}.docx|.pdf
```

---

## Known Issues & Gaps

### Bugs — ALL FIXED except #10/#13 (2026-10-02)

| # | File | Issue | Status |
|---|---|---|---|
| 1 | `app/api/commercial_app/wizard_steps.py` | Dead unreachable code in `unlink_section_from_component` — second `return` after the first was never reached | ✅ Fixed — removed |
| 2 | `app/api/commercial_app/__init__.py`, `app/api/commercial_application.py` | No auth on any route | ✅ Fixed — blanket `before_request` auth hook on `commercial_app_bp`; `require_auth()` added to every route in `commercial_application.py` |
| 3 | `models.py` `ApplicationType.enabled_components` | Wrong doc comment — said "WizardStep IDs", actually FormComponent IDs | ✅ Fixed — comment corrected |
| 4 | `app/api/commercial_application.py` | Legacy `application_type` string validation against a hardcoded list | ✅ Fixed — the dead, unused `CommercialApplicationSchema` (with the hardcoded `OneOf`) was deleted entirely; the live code path already validates against real `ApplicationType.code` values |
| 5 | `app/services/documents/document_generator.py` | Dead method `_fill_contractor_with_location_template()` | ✅ Already removed in an earlier pass — doc was stale |

### Missing Features / Gaps

| # | Area | Gap | Status |
|---|---|---|---|
| 6 | Wizard | No client-side validation on Next/Submit — backend `/validate/section/`, `/validate/application/` existed but were never called | ✅ Fixed — but required a **deeper fix than expected**: `ApplicationProcessor` was passing FormComponent IDs into a lookup expecting WizardStep code strings (crashed immediately), and field-level required checks weren't sliced to the right `form_data` nesting level. Rewrote `ApplicationProcessor`/`SectionProcessor` validation to match the real `form_data` structure (keyed by `FormComponent.code`). Wired `/validate/application/<id>` into the wizard's Submit button. |
| 7 | Wizard | No auto-save | ✅ Fixed — debounced (3s) silent auto-save on any `form_data` change |
| 8 | `CommercialApplication` model | `enabled_components`/`enabled_coverages` never written | ✅ Fixed — computed on every `PUT` from non-empty `form_data` keys |
| 9 | `wizard_config` | Null on freshly created `ApplicationType` | ✅ Fixed — `POST /application-types` now initializes `{"steps": []}` |
| 10 | `CoverageType` model | Completely disconnected from `CoverageStep.vue`'s hardcoded 8 sections | ⚠️ **Open, paused** — contradicts an initial claim that this was superseded; live DB check shows all current `ApplicationType`s still depend on it. Awaiting production confirmation before touching. |
| 11 | `DynamicStep` | N+1 API calls — one `GET /components/<id>/components` per step per page load | ✅ Fixed — new batched `GET /application-types/<id>/full-config`; `DynamicStep` accepts a `preloadedComponents` prop |
| 12 | Generator | Repeater cap hardcoded at 10 regardless of `field_schema.max_rows` | ✅ Fixed — reads `max_rows` from the schema, falls back to 10 only if unset |
| 13 | `CoverageStep` | Field keys disconnected from `field_schema` | ⚠️ **Open, paused** — same status as #10, same component |
| 14 | `form_data` | No wholesale replace, PUT always deep-merges | ✅ Fixed — `form_data_mode: 'replace'` option added |

---

## Frontend Service Modules

- **`commercialWizardApi.ts`** — wraps all `/api/template-management/*` endpoints (ApplicationType, FormComponent, WizardStep, CoverageType, templates, validation)
- **`commercialApplicationsApi.ts`** (if exists) or calls via `api` directly in the wizard page — wraps `/api/commercial-applications/*`
- **`ClientCommercialAppsTab.vue`** — embedded in `AccountDetailPage`; lists applications for the current client, links to `CommercialApplicationWizardPage`

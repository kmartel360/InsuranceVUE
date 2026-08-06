# Commercial Applications Feature — Complete Technical Reference

> **Purpose**: Full specification for the Commercial Application wizard feature. Covers every file, every data model, every API route, and every UI component. Enough to rebuild the entire feature from scratch or extend it with new capabilities.

---

## Table of Contents

1. [Feature Overview](#1-feature-overview)
2. [Architecture Summary](#2-architecture-summary)
3. [Database Models](#3-database-models)
4. [Backend API Routes](#4-backend-api-routes)
5. [Document Generator Service](#5-document-generator-service)
6. [Frontend — Router](#6-frontend--router)
7. [Frontend — API Service](#7-frontend--api-service)
8. [Frontend — Wizard Page](#8-frontend--wizard-page)
9. [Frontend — Wizard Components](#9-frontend--wizard-components)
10. [Template Management (Admin)](#10-template-management-admin)
11. [Complete Data Flow](#11-complete-data-flow)
12. [File Inventory](#12-file-inventory)
13. [Status Workflow](#13-status-workflow)
14. [form_data JSON Structure](#14-form_data-json-structure)
15. [Word Document Placeholder System](#15-word-document-placeholder-system)
16. [Rebuild Checklist](#16-rebuild-checklist)

---

## 1. Feature Overview

The Commercial Applications feature is a **database-driven, multi-step wizard** that allows insurance brokers to fill out commercial insurance application forms and generate a pre-filled Word document (`.docx`) ready for submission to insurers.

### Key capabilities

- Brokers select an **application type** (e.g. "Contractor – No Business Location")
- The wizard presents **configurable steps** defined in the database (not hardcoded)
- Each step contains **dynamic form sections** (text fields, checkboxes, switches, radio buttons, tables, repeaters)
- All form data is **auto-saved to the database** as the broker navigates between steps
- On final submission, a **Word `.docx` template** is fetched from disk, all `{{placeholder}}` tokens are replaced with the form data values, and the result is saved as a client document
- Generated documents appear in the client's **Document Management** section automatically

### Application types (seeded in DB)

The system ships with at least one pre-configured type:

- **Contractor – No Business Location** — template: `docs/commercialapplication/APPLICATION - Contractors (No Business Location).docx`

New types can be added through the admin **Application Builder** page without any code changes.

---

## 2. Architecture Summary

```
┌────────────────────────────────────────────────────────────────────┐
│                    Frontend (Vue 3 + PrimeVue 4)                   │
│                                                                    │
│  CommercialApplicationWizardPage.vue                               │
│    ├── Type Selector (new apps)                                    │
│    ├── PrimeVue <Stepper> (one panel per wizard step)              │
│    │     └── <DynamicStep> (loads form components from API)        │
│    │           ├── <DynamicForm>     (text, select, checkbox…)     │
│    │           ├── <DynamicRepeater> (table rows)                  │
│    │           └── <CoverageStep>    (hardcoded_coverage type)     │
│    └── Navigation: Save Draft / Prev / Next / Submit               │
└──────────────────┬─────────────────────────────────────────────────┘
                   │  REST API calls (Axios)
                   ▼
┌────────────────────────────────────────────────────────────────────┐
│               Backend (Flask 3 + SQLAlchemy + PostgreSQL)          │
│                                                                    │
│  app/api/commercial_application.py   (9 routes)                   │
│  app/services/document_generator.py (CommercialApplicationGenerator)│
│                                                                    │
│  Database tables:                                                  │
│    commercial_applications     ← application records + form_data  │
│    commapp_application_types   ← wizard config per type           │
│    commapp_document_templates  ← uploaded .docx template paths    │
│    commapp_form_components     ← reusable field schemas           │
│    commapp_wizard_steps        ← step ↔ component mapping         │
│    commapp_step_components     ← junction: step ↔ components      │
│    documents                   ← generated file metadata          │
└────────────────────────────────────────────────────────────────────┘
```

---

## 3. Database Models

All models defined in [`models.py`](../models.py).

### 3.1 `CommercialApplication` — table `commercial_applications`

The primary record for each application a broker fills out.

| Column                  | Type                                         | Notes                                                                                                                                       |
| ----------------------- | -------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| `id`                    | Integer PK                                   | Auto-increment                                                                                                                              |
| `client_customer_code`  | String(6) FK → `client.customer_code`        | Required, indexed                                                                                                                           |
| `application_type`      | String(50)                                   | **Legacy** string code. Values: `contractor_no_location`, `contractor_with_location`, `business_services`. Kept for backward compatibility. |
| `application_type_id`   | Integer FK → `commapp_application_types.id`  | **Primary reference** for new records                                                                                                       |
| `template_id`           | Integer FK → `commapp_document_templates.id` | Optional direct template override                                                                                                           |
| `enabled_components`    | JSON                                         | List of component codes the user actually completed                                                                                         |
| `enabled_coverages`     | JSON                                         | List of coverage codes the user selected                                                                                                    |
| `status`                | String(20)                                   | `draft` (default) → `submitted` → `completed` / `bound`                                                                                     |
| `form_data`             | JSON                                         | **All form field values**, nested by section code. 150–200 fields typical.                                                                  |
| `generated_document_id` | Integer FK → `documents.id`                  | Set after document generation                                                                                                               |
| `created_by`            | String(100)                                  | Username of the broker                                                                                                                      |
| `created_at`            | DateTime                                     | Auto-set                                                                                                                                    |
| `updated_at`            | DateTime                                     | Auto-updated on every save                                                                                                                  |
| `submitted_at`          | DateTime                                     | Set when status transitions to `submitted`                                                                                                  |

**Relationships**:

- `client` → `Client` (backref: `commercial_applications`)
- `document` → `Document` (via `generated_document_id`)
- `app_type` → `ApplicationType` (via `application_type_id`)
- `template` → `CommAppDocumentTemplate` (via `template_id`)

**Key method**: `to_dict(include_form_data=True, include_document=False)` — serializes to dict for API responses.

---

### 3.2 `ApplicationType` — table `commapp_application_types`

Defines a named wizard configuration (the "template" for what steps/fields a given application type shows).

| Column                      | Type                                         | Notes                                                                                                                                                    |
| --------------------------- | -------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `id`                        | Integer PK                                   |                                                                                                                                                          |
| `code`                      | String(100) UNIQUE                           | Machine-readable identifier, e.g. `contractor_no_location`                                                                                               |
| `name`                      | String(200)                                  | Display name, e.g. `"Contractor – No Business Location"`                                                                                                 |
| `description`               | Text                                         | Shown in type selection grid                                                                                                                             |
| `template_id`               | Integer FK → `commapp_document_templates.id` | The `.docx` template used for generation                                                                                                                 |
| `enabled_components`        | JSON                                         | Ordered list of `WizardStep.id` values to include                                                                                                        |
| `required_components`       | JSON                                         | Which step IDs must be completed                                                                                                                         |
| `optional_components`       | JSON                                         | Step IDs that can be skipped                                                                                                                             |
| `available_coverages`       | JSON                                         | List of coverage codes visible in this type                                                                                                              |
| `default_coverages`         | JSON                                         | Pre-selected coverage codes                                                                                                                              |
| `step_order`                | JSON                                         | Custom ordering override for step IDs                                                                                                                    |
| `wizard_config`             | JSON                                         | **Primary config used by frontend.** Structure: `{ "steps": [ { "step_id": 1, "name": "Step Name", "description": "...", "components": [4, 7, 12] } ] }` |
| `is_active`                 | Boolean default=True                         | Inactive types don't appear in wizard                                                                                                                    |
| `created_at` / `updated_at` | DateTime                                     | Audit                                                                                                                                                    |

**Relationships**:

- `template` → `CommAppDocumentTemplate`
- backref `applications` → list of `CommercialApplication`

**Critical**: `wizard_config.steps[].components` is a list of **`FormComponent.id`** values (not codes). The frontend passes these to `DynamicStep` via `:only-component-ids`.

---

### 3.3 `CommAppDocumentTemplate` — table `commapp_document_templates`

Stores metadata for uploaded `.docx` template files.

| Column                       | Type              | Notes                                                                            |
| ---------------------------- | ----------------- | -------------------------------------------------------------------------------- |
| `id`                         | Integer PK        |                                                                                  |
| `name`                       | String(200)       | Human name, e.g. `"Contractor Template v2"`                                      |
| `description`                | Text              |                                                                                  |
| `category`                   | String(100)       | e.g. `commercial_application`                                                    |
| `file_path`                  | String(500)       | **Filesystem path** to the `.docx` file                                          |
| `file_size`                  | Integer           | Bytes                                                                            |
| `mime_type`                  | String(100)       | Always `application/vnd.openxmlformats-officedocument.wordprocessingml.document` |
| `version`                    | Integer default=1 | Version counter                                                                  |
| `is_active`                  | Boolean           |                                                                                  |
| `parent_template_id`         | FK self           | For versioning: links to previous version                                        |
| `placeholder_count`          | Integer           | Auto-detected count of `{{...}}` placeholders in the template                    |
| `placeholders`               | JSON              | List of all placeholder strings found in the template                            |
| `uploaded_by`                | String(100)       |                                                                                  |
| `uploaded_at` / `updated_at` | DateTime          |                                                                                  |

**Relationships**:

- `parent` → self (for versioning chain)
- `versions` → list of child template versions (backref)
- `application_types` → list of `ApplicationType` records (backref from `ApplicationType.template`)

---

### 3.4 `FormComponent` — table `commapp_form_components`

A reusable form section with a JSON field schema. This is the atomic unit of the wizard — each step is composed of one or more `FormComponent` records.

| Column                      | Type               | Notes                                                                                         |
| --------------------------- | ------------------ | --------------------------------------------------------------------------------------------- |
| `id`                        | Integer PK         |                                                                                               |
| `code`                      | String(100) UNIQUE | Machine-readable key used as the `section_code` in `form_data`                                |
| `name`                      | String(200)        | Display name in the UI                                                                        |
| `description`               | Text               | Shown as a subtitle under the section heading                                                 |
| `section_type`              | String(50)         | `form`, `form_group`, `textarea`, `checkbox_group`, `repeater`, `table`, `hardcoded_coverage` |
| `vue_component_name`        | String(200)        | Optional override Vue component name                                                          |
| `field_schema`              | JSON               | **Defines all fields in this section.** Two valid formats (see below)                         |
| `placeholder_map`           | JSON               | Optional explicit `{field_name: template_placeholder}` mappings                               |
| `usage_count`               | Integer            | Tracks how many wizard steps use this component                                               |
| `used_in_components`        | JSON               | List of component codes using this                                                            |
| `icon`                      | String(50)         | PrimeIcons class name                                                                         |
| `default_props`             | JSON               | Default prop values                                                                           |
| `is_active`                 | Boolean            |                                                                                               |
| `created_at` / `updated_at` | DateTime           |                                                                                               |

**`field_schema` formats**:

Format A — Dict with `fields` key (preferred):

```json
{
  "type": "form_group",
  "version": "1.0",
  "fields": [
    { "name": "broker_name", "type": "text", "label": "Broker Name", "required": true, "cols": 6 },
    { "name": "broker_email", "type": "email", "label": "Email", "cols": 6 }
  ]
}
```

Format B — List directly (legacy):

```json
[{ "name": "broker_name", "type": "text", "label": "Broker Name" }]
```

**Repeater format** (`section_type = 'repeater'`):

```json
{
  "type": "repeater",
  "fields": [
    { "name": "operation", "label": "Operation", "type": "text" },
    { "name": "revenue", "label": "Revenue", "type": "currency" }
  ]
}
```

**Field descriptor keys**:

| Key           | Values                                                                                                                               | Notes                                            |
| ------------- | ------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------ |
| `name`        | string                                                                                                                               | The key used in `form_data` and Word placeholder |
| `type`        | `text`, `email`, `tel`, `number`, `currency`, `textarea`, `select`, `radio`, `checkbox`, `checkbox_group`, `switch`, `label`, `date` |                                                  |
| `label`       | string                                                                                                                               | Displayed to the user                            |
| `required`    | boolean                                                                                                                              | Shows red asterisk                               |
| `cols`        | 1–12                                                                                                                                 | Grid columns (12-column grid)                    |
| `options`     | `string[]` or `{label, value}[]`                                                                                                     | For `select`, `radio`, `checkbox_group`          |
| `placeholder` | string                                                                                                                               | Input placeholder text                           |
| `hint`        | string                                                                                                                               | Helper text below the field                      |
| `prefix`      | string                                                                                                                               | For `currency` fields (default `$`)              |
| `suffix`      | string                                                                                                                               | Text after the input                             |
| `conditional` | `{field: string, value: any}`                                                                                                        | Show this field only when `field` equals `value` |

---

### 3.5 `WizardStep` — table `commapp_wizard_steps`

High-level step container. Groups multiple `FormComponent` records into a single wizard screen.

| Column                  | Type                | Notes                                       |
| ----------------------- | ------------------- | ------------------------------------------- |
| `id`                    | Integer PK          |                                             |
| `code`                  | String(100) UNIQUE  |                                             |
| `name`                  | String(200)         | Shown in the stepper tab                    |
| `description`           | Text                |                                             |
| `category`              | String(100)         | `core`, `coverage`, `exposure`              |
| `placeholder_map`       | JSON                | Aggregate of all sections' placeholders     |
| `depends_on_components` | JSON                | Component codes that must precede this step |
| `icon`                  | String(50)          |                                             |
| `order_priority`        | Integer default=100 | Lower = show earlier                        |
| `is_active`             | Boolean             |                                             |

**Relationships**:

- `form_components` → many-to-many `FormComponent` via `commapp_step_components`
- `step_links` → one-to-many `StepComponents` (with ordering and required flags)

---

### 3.6 `StepComponents` — table `commapp_step_components`

Junction table linking `WizardStep` to `FormComponent`.

| Column              | Type                                   | Notes                              |
| ------------------- | -------------------------------------- | ---------------------------------- |
| `id`                | Integer PK                             |                                    |
| `wizard_step_id`    | FK → `commapp_wizard_steps.id` CASCADE |                                    |
| `form_component_id` | FK → `commapp_form_components.id`      |                                    |
| `order_position`    | Integer default=0                      | Sort order within the step         |
| `is_required`       | Boolean default=False                  |                                    |
| `conditional_logic` | JSON                                   | Show section only if condition met |

Unique constraint: `(wizard_step_id, form_component_id)`.

---

### 3.7 Supporting Models

**`CoverageType`** — table `commapp_coverage_types`
Defines available coverage sections composed of FormComponents. Used when `section_type = 'hardcoded_coverage'`.

**`Document`** — table `documents`
Stores generated file metadata. A `CommercialApplication` links to a `Document` record via `generated_document_id`. Category: `"Commercial Application"` (category_type `client_document`).

---

## 4. Backend API Routes

**Blueprint**: `api_bp` in [`app/api/__init__.py`](../app/api/__init__.py)
**File**: [`app/api/commercial_application.py`](../app/api/commercial_application.py)
**URL prefix**: `/api`

All responses are JSON. Error format: `{"error": "message"}`.

---

### `GET /api/commercial-applications`

List all commercial applications with pagination and filtering.

**Query parameters**:

| Param              | Type             | Description                                       |
| ------------------ | ---------------- | ------------------------------------------------- |
| `client_code`      | string           | Filter by client customer code                    |
| `status`           | string           | Filter by `draft`/`submitted`/`completed`/`bound` |
| `application_type` | string           | Filter by legacy type string                      |
| `limit`            | int (default 50) | Pagination page size                              |
| `offset`           | int (default 0)  | Pagination offset                                 |

**Response 200**:

```json
{
  "data": [/* CommercialApplication.to_dict(include_form_data=False) */],
  "total": 42,
  "limit": 50,
  "offset": 0
}
```

---

### `GET /api/commercial-applications/<id>`

Fetch a single application with full `form_data`.

**Query parameters**:

| Param              | Type           | Description                       |
| ------------------ | -------------- | --------------------------------- |
| `include_document` | `true`/`false` | Embed generated document metadata |

**Response 200**: `CommercialApplication.to_dict(include_form_data=True, include_document=True/False)`

---

### `POST /api/commercial-applications`

Create a new application (typically `status=draft`).

**Request body**:

```json
{
  "client_customer_code": "ABC123",
  "application_type_id": 1,
  "form_data": { "status": "draft" },
  "created_by": "broker@example.com",
  "status": "draft"
}
```

`application_type_id` and `client_customer_code` are required.

**Response 201**: Full application dict with `form_data`.

---

### `PUT /api/commercial-applications/<id>`

Update form data and/or status. `form_data` is **deep-merged** (existing keys not in the payload are preserved).

**Request body**:

```json
{
  "form_data": { "broker_info": { "name": "Updated Name" } },
  "status": "submitted"
}
```

On `status = "submitted"`, sets `submitted_at = datetime.utcnow()`.

**Response 200**: Updated full application dict.

---

### `DELETE /api/commercial-applications/<id>`

Delete an application. **Only allows deletion when `status = 'draft'`**. Returns 400 for non-draft records.

**Response 200**: `{"message": "Application deleted successfully"}`

---

### `POST /api/commercial-applications/<id>/duplicate`

Copy an application to a new draft.

**Request body** (optional):

```json
{ "created_by": "broker@example.com" }
```

**Response 201**: New draft application dict. `form_data` is copied, `status` reset to `draft`, `submitted_at` cleared.

---

### `POST /api/commercial-applications/<id>/generate`

Generate a filled Word document from the current `form_data`. Calls `CommercialApplicationGenerator.generate()`.

**Request body** (optional):

```json
{ "uploaded_by": "broker@example.com" }
```

**Response 200**:

```json
{
  "success": true,
  "document": {
    "id": 15,
    "filename": "CommercialApp_ABC_Inc_ABC123_20260320_143500_a1b2c3d4.docx",
    "file_path": "docs/clientdocuments/ABC123/general/CommercialApp_...",
    "mime_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
  },
  "document_path": "/absolute/path/to/file.docx",
  "message": "Document generated successfully"
}
```

**Errors**:

- `404` if `application_type_id` not found
- `404` if `ApplicationType` has no template configured
- `404` if template file missing from disk
- `500` on unexpected generation failure

---

### `GET /api/commercial-applications/<id>/download`

Stream the generated Word document as a binary file download.

**Response**: Binary `application/vnd.openxmlformats...` with `Content-Disposition: attachment; filename="..."`

---

### `GET /api/clients/<customer_code>/commercial-applications`

List all applications for a specific client (no pagination).

**Response 200**:

```json
{
  "data": [/* CommercialApplication.to_dict(include_form_data=False) */],
  "total": 5
}
```

---

## 5. Document Generator Service

**File**: [`app/services/document_generator.py`](../app/services/document_generator.py)
**Class**: `CommercialApplicationGenerator`
**Library**: `python-docx`

---

### 5.1 Entry Point — `generate(application, uploaded_by='system')`

```python
generator = CommercialApplicationGenerator()
output_path, document = generator.generate(application, uploaded_by='broker@example.com')
```

**Process**:

1. Load `ApplicationType` from `application.application_type_id`
2. Validate template exists on `app_type.template`
3. Resolve template file path (supports both absolute and relative-to-project paths)
4. Open the `.docx` file via `DocxDocument(template_path)`
5. Call `_build_replacements_from_database(app_type_id, form_data)` → `{placeholder: value}` dict
6. Call `_replace_placeholders_in_document(doc, replacements)` → mutates doc in-place
7. Build output filename: `CommercialApp_{sanitized_client_name}_{client_code}_{timestamp}_{uuid8}.docx`
8. Determine output directory via `DocumentService.build_client_directory_path(client_code, client_name, policy_number=None)` — commercial apps go in the `general/` folder
9. Save mutated doc to filesystem
10. Create `Document` DB record (category = "Commercial Application")
11. Create `ClientActivity` audit record (type `document_generated`)
12. Set `application.generated_document_id = document.id` and commit
13. Return `(str(output_path), document)`

---

### 5.2 `_build_replacements_from_database(application_type_id, form_data)`

Builds the `{placeholder_string: value_string}` dictionary that drives template substitution.

**Process**:

1. Load `ApplicationType`, extract `wizard_config.steps`
2. Collect all `FormComponent.id` values from all steps' `components` lists
3. Load all `FormComponent` records from DB
4. For each component:
   a. Get `section_code = component.code`
   b. Extract `fields` from `field_schema` (handles both dict-with-`fields` and bare-list formats)
   c. Get `section_data = form_data.get(section_code, {})` — falls back to root `form_data` if empty

5. **Repeater sections** (`section_type='repeater'`):
   - `section_data` is expected to be a list of row dicts
   - Generates numbered placeholders `{{field_1}}` through `{{field_10}}` (always 10 rows; empty rows get empty string)
   - Example: `{{operation_1}}` = `"Plumbing"`, `{{operation_2}}` = `"Gas Fitting"`, `{{operation_3}}` = `""`

6. **Normal fields** (per field type in the section):

   | Field type                                                               | Placeholder(s) generated                                                        | Value                                  |
   | ------------------------------------------------------------------------ | ------------------------------------------------------------------------------- | -------------------------------------- |
   | `text`, `email`, `tel`, `number`, `date`, `textarea`, `select` (default) | `{{field_name}}`                                                                | String value                           |
   | `checkbox`                                                               | `{{chk_field_name}}`                                                            | `☑` or `☐`                             |
   | `switch`                                                                 | `{{field_name}}` + `{{chk_field_name_yes}}` + `{{chk_field_name_no}}`           | `"Yes"`/`"No"` + checkbox symbols      |
   | `radio`                                                                  | `{{field_name}}` + `{{chk_basename_option1}}` + `{{chk_basename_option2}}` etc. | Selected value + per-option checkboxes |
   | `select` (name ends with `_yes_no`)                                      | `{{chk_basename_yes}}` + `{{chk_basename_no}}`                                  | Checkbox symbols for Yes/No            |
   | `label`                                                                  | (skipped — display-only)                                                        | —                                      |

7. **Fallback reverse mapping**: Any top-level `form_data` key that isn't a nested object or reserved key gets a `{{key}}` placeholder added if not already present.

**Field name resolution**: Field names with dots (e.g. `location.city`) are stripped to just the last part (`city`) for the placeholder.

**Returns**: Dict of 100–500+ `{placeholder_string: value_string}` pairs.

---

### 5.3 `_replace_placeholders_in_document(doc, replacements)`

Walks every text location in the Word document and replaces `{{key}}` tokens.

**Locations searched** (in order):

1. `doc.paragraphs` — main body text
2. `doc.tables` → rows → cells → paragraphs
3. `section.header.paragraphs` (all document sections)
4. `section.header.tables` → cells → paragraphs
5. `section.footer.paragraphs`
6. `section.footer.tables` → cells → paragraphs
7. Text boxes — uses XML traversal: `doc.element.body.findall('.//{w_ns}txbxContent')` where `w_ns = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'`

**Run-level replacement** (`_replace_text_in_paragraph`): Word splits text across multiple XML `<w:r>` runs. The replacement logic reconstructs the full paragraph text to find the placeholder, then distributes the replacement value back across the runs.

**Returns**: Integer count of replacements made.

---

### 5.4 `_format_checkbox(value)`

Converts any truthy/falsy value to Unicode checkbox character:

- `☑` (U+2612) for `True`, `"true"`, `"yes"`, `"1"`
- `☐` (U+2610) for everything else

---

### 5.5 Class Constants

```python
FIELD_NAME_MAPPING = {
    'applicant_name': 'applicant_name_position',
    'applicant_title': 'applicant_name_position',
    'broker_name': 'broker_name',
    'broker_phone': 'broker_phone',
    'broker_branch': 'broker_branch',
    'broker_email': 'broker_email',
}
```

This is not currently used in `_build_replacements_from_database()` — it was an earlier approach. The current approach derives placeholders directly from `field_schema.name`.

---

### 5.6 File Paths

| Path                                                         | Description                                     |
| ------------------------------------------------------------ | ----------------------------------------------- |
| `docs/commercialapplication/`                                | Where `.docx` template files are stored on disk |
| `docs/clientdocuments/{customer_code}/general/`              | Where generated documents are saved             |
| Template path comes from `CommAppDocumentTemplate.file_path` | Can be absolute or relative to project root     |

---

## 6. Frontend — Router

**File**: [`frontend-primevue/src/router/index.ts`](../frontend-primevue/src/router/index.ts) — line ~201

```typescript
{
  path: 'clients/:clientCode/commercial-applications/:id',
  name: 'commercial-application-wizard',
  component: () => import('@/pages/commercial-applications/CommercialApplicationWizardPage.vue'),
  meta: { title: 'Commercial Application' }
}
```

This route is nested under the main authenticated layout.

**URL patterns**:

| Action            | URL                                           |
| ----------------- | --------------------------------------------- |
| New application   | `/clients/ABC123/commercial-applications/new` |
| Edit/resume draft | `/clients/ABC123/commercial-applications/5`   |

The wizard detects `new` vs. numeric ID via `isNew = computed(() => applicationId.value === 'new')`.

**Navigation to wizard** (from `ClientDetailPage.vue`):

```typescript
router.push(`/clients/${clientCode}/commercial-applications/new`);
// or
router.push(`/clients/${clientCode}/commercial-applications/${app.id}`);
```

---

## 7. Frontend — API Service

**File**: [`frontend-primevue/src/services/commercialApplicationsApi.ts`](../frontend-primevue/src/services/commercialApplicationsApi.ts)

All functions use the shared Axios instance from `@/services/api` (auto-attaches `Authorization: Bearer <token>` and `X-Operator` headers).

### TypeScript interfaces

```typescript
interface CommercialApp {
  id: number;
  client_customer_code: string;
  application_type: string; // legacy string code
  application_type_id: number | null;
  template_id: number | null;
  enabled_components: string[] | null;
  enabled_coverages: string[] | null;
  status: "draft" | "completed" | "submitted" | "bound";
  generated_document_id: number | null;
  created_by: string | null;
  created_at: string; // ISO datetime
  updated_at: string;
  submitted_at: string | null;
}

interface CommercialAppDetail extends CommercialApp {
  form_data: Record<string, any>; // included on GET single / POST / PUT
  document?: GeneratedDocument; // included when include_document=true
}

interface GeneratedDocument {
  id: number;
  filename: string;
  file_path: string;
  mime_type: string;
}

interface CreateCommercialAppPayload {
  client_customer_code: string; // required
  application_type_id: number; // required
  form_data?: Record<string, any>;
  created_by?: string;
  status?: "draft";
}

interface UpdateCommercialAppPayload {
  form_data?: Record<string, any>; // deep-merged server-side
  status?: "draft" | "completed" | "submitted" | "bound";
  application_type_id?: number;
}
```

### API function reference

```typescript
commercialApplicationsApi.list(params?)         // GET /commercial-applications
commercialApplicationsApi.listByClient(code)    // GET /clients/{code}/commercial-applications
commercialApplicationsApi.get(id, includeDoc?)  // GET /commercial-applications/{id}
commercialApplicationsApi.create(payload)       // POST /commercial-applications → 201
commercialApplicationsApi.update(id, payload)   // PUT /commercial-applications/{id}
commercialApplicationsApi.del(id)               // DELETE /commercial-applications/{id}
commercialApplicationsApi.duplicate(id, by?)    // POST /commercial-applications/{id}/duplicate
commercialApplicationsApi.generate(id, by?)     // POST /commercial-applications/{id}/generate
commercialApplicationsApi.download(id)          // GET /commercial-applications/{id}/download → Blob
```

Return type of all functions: `Promise<AxiosResponse<T>>` (destructure as `const { data } = await ...`).

---

## 8. Frontend — Wizard Page

**File**: [`frontend-primevue/src/pages/commercial-applications/CommercialApplicationWizardPage.vue`](../frontend-primevue/src/pages/commercial-applications/CommercialApplicationWizardPage.vue)

### Reactive state

```typescript
const loading = ref(false); // initial page load
const configLoading = ref(false); // loading wizard config after type selection
const saving = ref(false); // any save/submit in progress

const applicationTypes = ref<ApplicationType[]>([]); // all active types
const selectedTypeId = ref<number | null>(null); // type selection radio
const selectedApplicationType = ref<ApplicationType | null>(null); // full type record
const wizardSteps = ref<WizardConfigStep[]>([]); // steps from wizard_config

const currentStep = ref("0"); // string for PrimeVue Stepper :value
const formData = ref<Record<string, any>>({ status: "draft" }); // all form field values
```

### Computed values

```typescript
const clientCode = computed(() => route.params.clientCode as string);
const applicationId = computed(() => route.params.id as string);
const isNew = computed(() => applicationId.value === "new");

const currentStepIndex = computed(() => parseInt(currentStep.value, 10));
const isLastStep = computed(
  () => wizardSteps.value.length > 0 && currentStepIndex.value === wizardSteps.value.length - 1,
);

// Build {id, name, description} objects for DynamicStep :stepConfig prop
const stepConfigs = computed(() =>
  wizardSteps.value.map((step) => ({
    id: step.step_id,
    name: step.name,
    ...(step.description ? { description: step.description } : {}),
  })),
);

const statusSeverity = computed(() => {
  // Maps status string to PrimeVue severity: draft→secondary, submitted→info, completed/bound→success
});
```

### UI states (v-if/else-if chain)

1. `v-if="loading"` — Full-page `ProgressSpinner` while loading existing app
2. `v-else-if="isNew && !selectedApplicationType"` — Type selection grid
3. `v-else-if="selectedApplicationType"` — The actual wizard with `<Stepper>`
4. `v-else` — Error fallback with "Back to client" button

### Lifecycle functions

#### `loadApplicationTypes()`

Calls `templateManagementApi.getApplicationTypes({ is_active: true })`. Populates `applicationTypes`.

#### `confirmTypeSelection()`

Triggered by "Continue" button in type selection grid. Sets `selectedApplicationType` and calls `loadWizardConfiguration(id)`.

#### `loadWizardConfiguration(appTypeId)`

Calls `templateManagementApi.getApplicationType(appTypeId)` to get full type record including `wizard_config`. Extracts `wizard_config.steps` into `wizardSteps`. Resets `currentStep = '0'`.

#### `loadExistingApplication()`

For non-new routes. Calls `commercialApplicationsApi.get(id)`, populates `formData`, loads application types, finds matching type, calls `loadWizardConfiguration`.

#### `saveAsDraft()`

- If `isNew`: calls `create()`, then updates URL via `router.replace()` to the real ID (no remount)
- If existing: calls `update(id, { form_data, status: 'draft' })`
- Flips `saving` flag, shows success/error toast

#### `goNext()`

Calls `saveAsDraft()` then increments `currentStep`. Step advancement only happens after a successful save.

#### `goPrev()`

Simply decrements `currentStep` (no save).

#### `submitApplication()`

1. Create or update with `status: 'submitted'`
2. Call `generate(submittedId, username)` to produce the Word doc
3. On generation failure, shows appropriate error toast (with special message for missing template)
4. Navigates back to client page: `router.push('/clients/{clientCode}')`

### Stepper structure

```html
<Stepper v-model:value="currentStep" linear>
  <StepList>
    <Step v-for="(step, idx) in wizardSteps" :value="String(idx)">
      {{ step.name }}
    </Step>
  </StepList>
  <StepPanels>
    <StepPanel v-for="(step, idx) in wizardSteps" :value="String(idx)">
      <DynamicStep
        :stepConfig="stepConfigs[idx]"         <!-- { id, name, description } -->
        :modelValue="formData"
        :enabled-coverages="selectedApplicationType.available_coverages"
        :only-component-ids="step.components"  <!-- [4, 7, 12] etc. -->
        @update:modelValue="formData = $event"
      />
    </StepPanel>
  </StepPanels>
</Stepper>
```

`formData` is passed by full object reference and mutated via `update:modelValue` events. Deep merge happens server-side on save.

---

## 9. Frontend — Wizard Components

### 9.1 `DynamicStep.vue`

**File**: [`frontend-primevue/src/components/wizard/DynamicStep.vue`](../frontend-primevue/src/components/wizard/DynamicStep.vue)

Orchestrates a single wizard step. Fetches `FormComponent` records for the step and renders the appropriate sub-component for each.

**Props**:

```typescript
{
  modelValue: Record<string, any>           // the full formData object
  stepConfig: { id: number; name?: string; description?: string }
  enabledCoverages?: string[] | null
  onlyComponentIds?: number[]               // filter/order components to show
}
```

**Emits**: `'update:modelValue': [value: Record<string, any>]`

**Load logic** (`loadSections()`):

1. Call `templateManagementApi.getSectionComponents(stepConfig.id)` → `{ data: { components: [...] } }`
2. Parse `field_schema` strings to JSON if needed
3. If `onlyComponentIds` provided: filter and reorder components to match that list
4. Store in `sections` ref

**Renders per-section** (based on `section.section_type`):

| `section_type`                                     | Child component     | Notes                         |
| -------------------------------------------------- | ------------------- | ----------------------------- |
| `hardcoded_coverage`                               | `<CoverageStep>`    | Special coverage selection UI |
| `form`, `form_group`, `textarea`, `checkbox_group` | `<DynamicForm>`     | Generic field renderer        |
| `repeater`, `table`                                | `<DynamicRepeater>` | Row-based table editor        |
| anything else                                      | `<Message>` warning | Unsupported type fallback     |

**modelValue passthrough**:

- `DynamicForm` receives the full `modelValue` (root `formData`)
- `DynamicRepeater` receives `modelValue[section.code]` (the array for that repeater); on update, merges back: `{ ...modelValue, [section.code]: val }`

---

### 9.2 `DynamicForm.vue`

**File**: [`frontend-primevue/src/components/wizard/DynamicForm.vue`](../frontend-primevue/src/components/wizard/DynamicForm.vue)

Renders individual form fields from a `field_schema`. Uses a 12-column CSS grid.

**Props**:

```typescript
{
  schema: object | object[]                 // field_schema (dict or list format)
  modelValue: Record<string, any>           // full formData
}
```

**Emits**: `'update:modelValue': [value: Record<string, any>]`

**Field rendering** (`visibleFields` computed — applies `conditional` logic):

| Field type             | PrimeVue component used      |
| ---------------------- | ---------------------------- |
| `label`                | `<p>` static text only       |
| `switch`               | `<ToggleSwitch>`             |
| `checkbox`             | `<Checkbox binary>`          |
| `checkbox_group`       | Multiple `<Checkbox binary>` |
| `radio`                | `<RadioButton>` per option   |
| `select`               | `<Select>` (dropdown)        |
| `textarea`             | `<Textarea>`                 |
| `number`, `currency`   | `<InputNumber>`              |
| `date`                 | `<DatePicker>`               |
| `text`, `email`, `tel` | `<InputText>`                |

**`getFieldValue(field)` / `setFieldValue(field, value)`**: Read/write from the nested `section.fieldname` path in `modelValue`. The path is determined by the `section_code` prefix if the field name includes it, otherwise fields are written to the root `formData`.

> **Important implementation detail**: `DynamicForm` writes field values to the root `modelValue` flat or nested depending on how the schema names the field. The document generator reads from `form_data[section_code][field_name]` with fallback to root `form_data`. Keep field names globally unique across all sections to avoid collisions.

---

### 9.3 `DynamicRepeater.vue`

**File**: [`frontend-primevue/src/components/wizard/DynamicRepeater.vue`](../frontend-primevue/src/components/wizard/DynamicRepeater.vue)

Editable table for repeater sections. Rows can be added and removed.

**Props**:

```typescript
{
  schema: object | object[]
  modelValue: any[]                          // array of row objects for this section
}
```

**Emits**: `'update:modelValue': [value: any[]]`

**Features**:

- Renders a `<DataTable>` with one column per field in the schema
- Supports: `checkbox`, `select`, `number`/`currency`, default `text` input per column
- "Add row" button appends an empty row object
- "Remove row" button (×) removes a row; disabled when at `minRows` (default 1)
- Emits the full updated array on each cell change

Data format emitted:

```json
[
  { "operation": "Plumbing", "revenue": 600000 },
  { "operation": "Gas Fitting", "revenue": 400000 }
]
```

This array is stored in `form_data[section.code]` and generates Word placeholders `{{operation_1}}`, `{{revenue_1}}`, `{{operation_2}}`, `{{revenue_2}}`, etc. up to row 10.

---

### 9.4 `CoverageStep.vue`

**File**: `frontend-primevue/src/components/wizard/CoverageStep.vue` (referenced by DynamicStep but not read in full)

Specialized component for `section_type = 'hardcoded_coverage'`.

**Props**:

```typescript
{
  modelValue: Record<string, any>
  enabledCoverages: string[] | null
}
```

Renders coverage-specific UI (checkboxes/toggles for each coverage type). Coverage codes available are determined by `ApplicationType.available_coverages`.

---

## 10. Template Management (Admin)

The admin section allows configuring all of the above entities without code changes.

**Admin pages** (frontend-primevue):

| Page                     | Path                                             | Purpose                                                                                               |
| ------------------------ | ------------------------------------------------ | ----------------------------------------------------------------------------------------------------- |
| Template Management home | `/admin/template-management`                     | Stats overview + quick nav                                                                            |
| Visual Builder           | `/admin/template-management/builder`             | Create/edit `FormComponent` records with visual field editor                                          |
| Application Builder      | `/admin/template-management/application-builder` | Create/edit `ApplicationType` records; assign `WizardStep` → `FormComponent`; upload `.docx` template |

**Backend routes** (partial list):

| Endpoint                                                       | Purpose                                                         |
| -------------------------------------------------------------- | --------------------------------------------------------------- |
| `GET /api/template-management/application-types`               | List all `ApplicationType` records                              |
| `GET /api/template-management/application-types/<id>`          | Get single with full `wizard_config`                            |
| `GET /api/template-management/components/<step_id>/components` | Get `FormComponent` records linked to a `WizardStep`            |
| `GET /api/template-management/sections`                        | List `FormComponent` records                                    |
| `POST /api/template-management/templates/upload`               | Upload a `.docx` template; auto-detects `{{placeholder}}` count |

**File**: `app/api/template_management.py`

---

## 11. Complete Data Flow

### New application flow

```
1. User navigates to /clients/ABC123/commercial-applications/new
2. WizardPage mounts → loadApplicationTypes() → GET /api/template-management/application-types
3. User clicks an application type card
4. confirmTypeSelection() → loadWizardConfiguration(id)
   → GET /api/template-management/application-types/{id}
   → wizard_config.steps extracted → wizardSteps populated
5. Stepper renders. Step 0 shown.
   → DynamicStep mounts → loadSections()
   → GET /api/template-management/components/{step_id}/components
   → sections loaded → DynamicForm/DynamicRepeater rendered
6. User fills fields → formData updated reactively (no API call yet)
7. User clicks "Next":
   → saveAsDraft() → POST /api/commercial-applications
     { client_customer_code, application_type_id, form_data, status:'draft' }
   → Response: { id: 42, ... }
   → router.replace() updates URL to /clients/ABC123/commercial-applications/42
   → currentStep advances to 1
8. Steps 1-N: same fill → auto-save on Next
   → PUT /api/commercial-applications/42 { form_data: { ...accumulated... } }
9. On last step, user clicks "Submit Application":
   → PUT /api/commercial-applications/42 { form_data, status:'submitted' }
   → submitted_at set on server
   → POST /api/commercial-applications/42/generate { uploaded_by: 'broker@...' }
     → CommercialApplicationGenerator.generate() runs:
        a. Load ApplicationType.template → file_path
        b. _build_replacements_from_database() → {placeholder: value} dict
        c. Open .docx template
        d. Replace all {{tokens}} in paragraphs, tables, headers, footers, textboxes
        e. Save to docs/clientdocuments/ABC123/general/CommercialApp_...docx
        f. Create Document record in DB (category: Commercial Application)
        g. Create ClientActivity audit record
        h. Return document metadata
   → Response: { success: true, document: { id, filename, ... } }
10. router.push('/clients/ABC123') → user sees client page
    → Generated doc visible in Documents tab
```

### Resume draft flow

```
1. User navigates to /clients/ABC123/commercial-applications/42
2. WizardPage mounts → loadExistingApplication()
   → GET /api/commercial-applications/42
   → formData = app.form_data
   → loadApplicationTypes() → find matching type
   → loadWizardConfiguration(app.application_type_id)
3. Wizard renders with existing form data pre-filled
4. User continues from any step (no validation of previous steps on resume)
```

---

## 12. File Inventory

### Backend

| File                                                                          | Role                                                                                                                     |
| ----------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| [`app/api/commercial_application.py`](../app/api/commercial_application.py)   | All 9 API routes                                                                                                         |
| [`app/services/document_generator.py`](../app/services/document_generator.py) | Word document generation (CommercialApplicationGenerator)                                                                |
| [`app/api/template_management.py`](../app/api/template_management.py)         | Admin CRUD for ApplicationType, FormComponent, WizardStep, templates                                                     |
| [`models.py`](../models.py) lines ~1838–2082                                  | CommAppDocumentTemplate, FormComponent, WizardStep, StepComponents, CoverageType, ApplicationType, CommercialApplication |
| `migrations/versions/11d0ba1bb6e5_*.py`                                       | Initial commercial_applications table                                                                                    |
| `migrations/versions/b1b7f0612cf0_*.py`                                       | Add modular system columns (application_type_id, template_id, etc.)                                                      |

### Frontend (primary — frontend-primevue)

| File                                                                                                                                                                                    | Role                                                                     |
| --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------ |
| [`frontend-primevue/src/pages/commercial-applications/CommercialApplicationWizardPage.vue`](../frontend-primevue/src/pages/commercial-applications/CommercialApplicationWizardPage.vue) | Main wizard orchestrator                                                 |
| [`frontend-primevue/src/components/wizard/DynamicStep.vue`](../frontend-primevue/src/components/wizard/DynamicStep.vue)                                                                 | Loads + renders form sections for a step                                 |
| [`frontend-primevue/src/components/wizard/DynamicForm.vue`](../frontend-primevue/src/components/wizard/DynamicForm.vue)                                                                 | Renders individual form fields from field_schema                         |
| [`frontend-primevue/src/components/wizard/DynamicRepeater.vue`](../frontend-primevue/src/components/wizard/DynamicRepeater.vue)                                                         | Editable table for repeater sections                                     |
| `frontend-primevue/src/components/wizard/CoverageStep.vue`                                                                                                                              | Coverage selection UI (hardcoded_coverage type)                          |
| [`frontend-primevue/src/services/commercialApplicationsApi.ts`](../frontend-primevue/src/services/commercialApplicationsApi.ts)                                                         | Typed Axios wrappers for all 9 endpoints                                 |
| [`frontend-primevue/src/router/index.ts`](../frontend-primevue/src/router/index.ts) line ~201                                                                                           | Route: `clients/:clientCode/commercial-applications/:id`                 |
| `frontend-primevue/src/services/templateManagementApi.ts`                                                                                                                               | API wrappers for ApplicationType, FormComponent endpoints used by wizard |
| `frontend-primevue/src/pages/admin/VisualBuilderPage.vue`                                                                                                                               | FormComponent editor                                                     |
| `frontend-primevue/src/pages/admin/ApplicationBuilderPage.vue`                                                                                                                          | ApplicationType configuration                                            |
| `frontend-primevue/src/pages/clients/ClientDetailPage.vue`                                                                                                                              | Shows list of client's applications + link to open wizard                |

### Static assets

| File                                | Role                                                  |
| ----------------------------------- | ----------------------------------------------------- |
| `docs/commercialapplication/*.docx` | Word document templates with `{{placeholder}}` tokens |

---

## 13. Status Workflow

```
                    ┌─────────┐
            CREATE  │  draft  │  "Save Draft" at any step
            ───────►│         │◄─────────────────────────
                    └────┬────┘
                         │
                 Submit Application
                 (final step)
                         │
                    ┌────▼────────┐
                    │  submitted  │  Document generated here
                    └────┬────────┘
                         │
             (manual status update
              via PUT or admin)
                         │
              ┌──────────┼──────────┐
              ▼          ▼          ▼
         completed     bound    (stays submitted)
```

**Transitions**:

- `draft` → `submitted`: triggered by `submitApplication()` in the wizard frontend
- `submitted` → `completed` / `bound`: manual via `PUT /api/commercial-applications/{id}` (used by admin)
- `any` → `draft`: can be reset via PUT (for corrections)
- Only `draft` records can be deleted

---

## 14. form_data JSON Structure

`form_data` is a flat-or-nested JSON object keyed by `FormComponent.code`. Each section's data lives under its code. Fields that don't belong to a specific section are at the root level.

```json
{
  "status": "submitted",

  "broker_info": {
    "broker_name": "ABC Insurance Brokers",
    "broker_branch": "All Risks",
    "broker_phone": "(416) 555-1234",
    "broker_email": "broker@abc.com",
    "reviewed_website": "Yes",
    "new_to_office": "No",
    "known_since_month": "6",
    "known_since_year": "2020"
  },

  "insured_info": {
    "insured_name": "XYZ Corp",
    "insured_address": "123 Main Street",
    "insured_city": "Toronto",
    "insured_province": "ON",
    "insured_postal_code": "M1A 1A1",
    "insured_phone": "(416) 555-5678",
    "insured_email": "info@xyz.com"
  },

  "business_info": {
    "years_in_business": "15",
    "number_of_employees": "50",
    "description_of_operations": "Plumbing and gas fitting",
    "annual_gross_revenue": 1000000
  },

  "insurance_history": {
    "current_insurer": "Aviva",
    "policy_expiry": "2026-03-31",
    "has_had_cancellation": false,
    "cancellation_details": ""
  },

  "claims_info": {
    "has_prior_claims": "No",
    "claim_details": []
  },

  "commercial_revenue_breakdown_table": [
    { "operation": "Plumbing", "percentage": 60, "revenue": 600000 },
    { "operation": "Gas Fitting", "percentage": 40, "revenue": 400000 }
  ],

  "coverage_info": {
    "general_aggregate": 5000000,
    "each_occurrence": 2000000,
    "products_completed_ops": 2000000,
    "personal_injury": 2000000,
    "deductible": 10000
  },

  "premises": {
    "has_premises": false
  },

  "protection": {
    "fire_alarm": true,
    "sprinkler_system": false,
    "security_system": true,
    "security_monitoring": "ADT"
  },

  "additional_interests": {
    "additional_insured": ["Landlord Corp"],
    "loss_payees": []
  }
}
```

> The actual keys depend entirely on the `FormComponent.field_schema` definitions in the database for the active `ApplicationType`. The above is illustrative for the Contractor type.

---

## 15. Word Document Placeholder System

### Placeholder naming conventions

All placeholders in the `.docx` template use double curly brace syntax: `{{placeholder_name}}`.

| Pattern                                            | Meaning                              | Example                              |
| -------------------------------------------------- | ------------------------------------ | ------------------------------------ |
| `{{field_name}}`                                   | Plain text field value               | `{{broker_name}}` → `"ABC Brokers"`  |
| `{{chk_field_name}}`                               | Checkbox field as Unicode symbol     | `{{chk_has_sprinkler}}` → `☑`        |
| `{{chk_field_name_yes}}` / `{{chk_field_name_no}}` | Switch field — one-of-two checkboxes | `{{chk_reviewed_website_yes}}` → `☑` |
| `{{chk_basename_option_value}}`                    | Radio button — per-option checkbox   | `{{chk_billing_type_annual}}` → `☑`  |
| `{{field_name_1}}` … `{{field_name_10}}`           | Repeater row values (always 10 rows) | `{{operation_1}}` → `"Plumbing"`     |

### How placeholders are written in Word templates

1. Open the `.docx` template in Microsoft Word
2. Place `{{field_name}}` exactly where the form value should appear
3. The replacement is character-exact — spacing and capitalization in `{{...}}` must match the `field_schema.name` exactly
4. Checkboxes should use `{{chk_field_name}}` — the symbol `☑` or `☐` will be filled in
5. For repeater tables, add 10 rows in the Word table and use `{{operation_1}}` through `{{operation_10}}`

### Template upload and placeholder detection

When a template is uploaded via the admin UI (`POST /api/template-management/templates/upload`):

1. The backend scans all paragraphs, tables, headers, and footers for `{{...}}` patterns
2. Extracts the list and stores it in `CommAppDocumentTemplate.placeholders`
3. Sets `CommAppDocumentTemplate.placeholder_count`

This lets admins verify which fields the template expects vs. what the `FormComponent` schemas provide.

---

## 16. Rebuild Checklist

### Database (PostgreSQL)

- [ ] Create `commapp_document_templates` table
- [ ] Create `commapp_form_components` table
- [ ] Create `commapp_wizard_steps` table
- [ ] Create `commapp_step_components` junction table (unique: `wizard_step_id + form_component_id`)
- [ ] Create `commapp_coverage_types` table
- [ ] Create `commapp_application_types` table
- [ ] Create `commercial_applications` table
- [ ] Add FK from `commercial_applications.client_customer_code` → `client.customer_code`
- [ ] Add FK from `commercial_applications.generated_document_id` → `documents.id`
- [ ] Seed at minimum one `ApplicationType` with `wizard_config.steps`, linked `CommAppDocumentTemplate`, and linked `FormComponent` records
- [ ] Upload at least one `.docx` template file to `docs/commercialapplication/`

### Backend Python

- [ ] Implement `CommercialApplicationGenerator` in `app/services/document_generator.py`
  - [ ] `generate()` entry point
  - [ ] `_build_replacements_from_database()` with repeater, checkbox, switch, radio, select handling
  - [ ] `_replace_placeholders_in_document()` covering paragraphs, tables, headers, footers, textboxes
  - [ ] `_format_checkbox()` helper
- [ ] Implement all 9 routes in `app/api/commercial_application.py`
  - [ ] GET list with filters/pagination
  - [ ] GET single with optional `include_document`
  - [ ] POST create
  - [ ] PUT update with deep-merge of `form_data`, `submitted_at` on submit
  - [ ] DELETE (draft only)
  - [ ] POST duplicate
  - [ ] POST generate → calls `CommercialApplicationGenerator`
  - [ ] GET download → streams binary `.docx`
  - [ ] GET by client
- [ ] Register blueprint / ensure routes are in `api_bp`
- [ ] Install `python-docx` (`pip install python-docx`)

### Frontend

- [ ] Add route `clients/:clientCode/commercial-applications/:id` pointing to wizard page
- [ ] Create `commercialApplicationsApi.ts` with all typed functions and interfaces
- [ ] Create `CommercialApplicationWizardPage.vue`:
  - [ ] Type selection grid (new app)
  - [ ] PrimeVue `<Stepper>` with dynamic step count
  - [ ] `DynamicStep` per step panel
  - [ ] Footer nav: Save Draft / Prev / Next / Submit
  - [ ] `saveAsDraft()` with `create` (new) vs. `update` (existing) + `router.replace()` URL fix
  - [ ] `submitApplication()` with generate call + error handling for missing template
  - [ ] `loadExistingApplication()` for resume-draft flow
- [ ] Create `DynamicStep.vue`:
  - [ ] Fetch `FormComponent` records via `getSectionComponents(stepConfig.id)`
  - [ ] Apply `onlyComponentIds` filter/ordering
  - [ ] Route to `DynamicForm`, `DynamicRepeater`, or `CoverageStep` by `section_type`
- [ ] Create `DynamicForm.vue`:
  - [ ] Parse `field_schema` dict or list format
  - [ ] Render all field types with PrimeVue components
  - [ ] `conditional` field show/hide logic
  - [ ] `getFieldValue` / `setFieldValue` with full `modelValue` passthrough
- [ ] Create `DynamicRepeater.vue`:
  - [ ] `<DataTable>` with per-column type rendering
  - [ ] Add/remove row logic
  - [ ] Emit full updated array
- [ ] Create `CoverageStep.vue` (or equivalent coverage UI)
- [ ] Wire `ClientDetailPage.vue` to show applications list and "New Application" button
- [ ] Install `primevue` Stepper components if not already present: `Stepper`, `StepList`, `Step`, `StepPanels`, `StepPanel`

### Infrastructure

- [ ] Ensure `docs/commercialapplication/` directory exists and is mounted in Docker
- [ ] Ensure `docs/clientdocuments/` directory exists with write permissions
- [ ] Verify `python-docx` is in `requirements.txt`

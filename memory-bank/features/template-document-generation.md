# Template and Document Generation System

**Status**: Operational | Production-Ready  
**Last Updated**: January 19, 2026

---

## Overview

A comprehensive document generation system that allows users to upload Word (.docx) templates with Jinja2 variables, map those variables to database fields or custom inputs, and generate personalized documents. Supports automated field extraction, dynamic wizard-based generation, typed custom fields (including checkboxes), and complete audit logging.

### Key Capabilities

- **Template Management**: Upload, configure, and manage .docx templates
- **Dynamic Field Mapping**: Map template variables to database fields or define custom inputs
- **Smart Document Generation**: Multi-step wizard with client/policy pre-selection
- **Custom Field Types**: Text, date, and checkbox inputs with auto-detection
- **Intelligent Storage**: Organize documents by client → policy → files
- **Meaningful Filenames**: Human-readable names with template, client, policy, timestamp
- **Audit Trail**: Complete logging of all generation attempts
- **Category Integration**: DB-driven document categories

---

## System Architecture

### Components

```
┌─────────────────────────────────────────────────────────────┐
│  Frontend (Vue 3 + Vuetify)                                 │
│  ├─ TemplateUploadDialog.vue      (Upload + Category)      │
│  ├─ FieldMappingDialog.vue        (Configure Mappings)     │
│  ├─ GenerateDocumentDialog.vue    (Generation Wizard)      │
│  ├─ DocumentsTab.vue               (View + Generate)        │
│  └─ admin/templates.vue            (Admin Management)       │
└─────────────────────────────────────────────────────────────┘
                            ↓ HTTP (JWT)
┌─────────────────────────────────────────────────────────────┐
│  Backend (Flask)                                            │
│  ├─ app/api/template.py            (11 endpoints)          │
│  ├─ app/utils/template_service.py  (Core logic)            │
│  └─ app/utils/field_resolver.py    (DB field resolution)   │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│  Database (SQLAlchemy)                                      │
│  ├─ document_templates              (Template metadata)    │
│  ├─ document_generation_log         (Audit trail)          │
│  ├─ documents                       (Generated files)       │
│  └─ document_categories             (Categories)           │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│  File System                                                │
│  ├─ instance/document_templates/    (Template .docx files) │
│  └─ docs/clientdocuments/           (Generated documents)  │
│      └─ {customer_code}/                                    │
│          ├─ general/                (No policy)             │
│          └─ {policy_number}/        (Policy-specific)       │
└─────────────────────────────────────────────────────────────┘
```

---

## Template System

### Template Upload

**Entry Point**: Admin Templates Page → Upload button → `TemplateUploadDialog.vue`

**Process**:

1. User selects .docx file (max 10MB)
2. Enters name, description, category
3. Sets `requires_policy` flag
4. Frontend uploads via `POST /api/document-templates/upload`
5. Backend:
   - Validates file (extension, size, content)
   - Saves to `instance/document_templates/{UUID}.docx`
   - Extracts Jinja2 variables using `docxtpl`
   - Creates `DocumentTemplate` record
   - Returns extracted variables to frontend

**Template File Requirements**:

- Format: `.docx` only (Microsoft Word 2007+)
- Size: Maximum 10MB
- Variables: Jinja2 syntax `{{variable_name}}`
- Supported: Simple variables, nested JSON paths, conditionals, loops

**Example Template**:

```
Certificate of Insurance

Insured: {{client_name}}
Policy Number: {{policy_number}}
Effective Date: {{effective_date}}
Certificate Holder: {{certificate_holder}}

Broker Consent: {{chk_broker_consent}}
```

### Field Mapping

**Entry Point**: Admin Templates Page → Configure button → `FieldMappingDialog.vue`

**Types of Fields**:

1. **Database Fields** - Auto-populated from database
   - Map template variable → table → field
   - Example: `client_name` → `client` → `name`
   - Resolved at generation time using `FieldResolver`

2. **Custom Fields** - User input at generation time
   - Text, date, or checkbox
   - Can have default values
   - Can be marked required

**Field Mapping UI**:

```
Database Fields Tab:
┌─────────────────────────────────────────────────┐
│ Variable Name: policy_number                    │
│ Source Table:  [Policy ▼]                       │
│ Source Field:  [policy_number ▼]                │
│ [Add Mapping]                                    │
└─────────────────────────────────────────────────┘

Custom Fields Tab:
┌─────────────────────────────────────────────────┐
│ Field Name:    certificate_holder                │
│ Field Type:    [Text ▼]                          │
│ Default Value: _________________________________│
│ [Add Field]                                      │
│                                                  │
│ Field Name:    chk_broker_consent                │
│ Field Type:    [Checkbox ▼]                      │
│ Default Value: □ Checked by default              │
│ [Add Field]                                      │
└─────────────────────────────────────────────────┘
```

**Checkbox Naming Convention**:

- Prefix custom field names with `chk_` for auto-detection
- Example: `chk_broker_consent`, `chk_additional_insured`
- Frontend detects prefix and offers checkbox option
- Backend converts `true` → `"X"` and `false` → `""` for Word

**Supported Database Tables**:

- `client` - Client information (name, address, email, etc.)
- `policy` - Policy details (number, dates, premium, etc.)
- `contact` - Contact information
- `insurance_company` - Insurer details
- `commercial_coverage` - Commercial coverage specifics
- `policy_type` - Line of business

**Field Resolution**:

- Simple fields: `name`, `policy_number`
- Nested JSON: `liability_data.general_aggregate`
- Related tables: Follows relationships automatically
  - Example: `insurance_company` via `policy.insurance_company_id`

### Template Configuration

**Settings**:

- `name` - Unique template identifier
- `description` - Purpose and usage notes
- `category` - Document category (links to `document_categories`)
- `is_active` - Enable/disable template
- `requires_policy` - Whether generation requires a policy
- `version` - Auto-incremented on changes

**Metadata Stored**:

```json
{
  "field_mappings": {
    "database_fields": [...],
    "custom_fields": [...],
    "extracted_variables": [...]
  },
  "custom_fields": {
    "fields": [...]
  }
}
```

---

## Document Generation

### Generation Wizard

**Entry Points**:

1. **Client Documents Tab**: Generate button (client pre-selected)
2. **Admin Templates Page**: Generate button (choose template first)

**Wizard Steps** (dynamic based on template):

**Step 1: Template Selection** (if not pre-selected)

```
┌─────────────────────────────────────────────────┐
│ Select Category:  [CERTIFICATE ▼]               │
│ Select Template:  [Auto Certificate ▼]          │
│                                                  │
│ Description: Standard certificate for auto...   │
│ Requires Policy: Yes                             │
└─────────────────────────────────────────────────┘
```

**Step 2: Client Selection** (if not pre-selected)

```
┌─────────────────────────────────────────────────┐
│ Search Client: ___________________________      │
│                                                  │
│ ○ John Doe (123456)                              │
│ ○ Jane Smith (654321)                            │
│ ○ ACME Corp (789012)                             │
└─────────────────────────────────────────────────┘
```

**Step 3: Policy Selection** (if template requires policy)

```
┌─────────────────────────────────────────────────┐
│ Select Policy:                                   │
│                                                  │
│ ○ POL-12345 - Auto Insurance                    │
│   Effective: 2026-01-01 to 2027-01-01           │
│                                                  │
│ ○ POL-67890 - Home Insurance                    │
│   Effective: 2025-12-01 to 2026-12-01           │
└─────────────────────────────────────────────────┘
```

**Step 4: Custom Fields** (if template has custom fields)

```
┌─────────────────────────────────────────────────┐
│ Certificate Holder: ________________________    │
│                                                  │
│ Additional Notes: _________________________     │
│                  _________________________     │
│                                                  │
│ ☑ Broker Consent                                 │
│ ☐ Additional Insured                             │
└─────────────────────────────────────────────────┘
```

**Step 5: Review & Generate**

```
┌─────────────────────────────────────────────────┐
│ Template:  Auto Certificate of Insurance         │
│ Client:    John Doe (123456)                     │
│ Policy:    POL-12345                             │
│                                                  │
│ Database Fields:                                 │
│   • client_name: John Doe                        │
│   • policy_number: POL-12345                     │
│   • effective_date: 2026-01-01                   │
│                                                  │
│ Custom Fields:                                   │
│   • certificate_holder: ABC Leasing              │
│   • chk_broker_consent: ✓                        │
│                                                  │
│ [◄ Back]                   [Generate Document ►] │
└─────────────────────────────────────────────────┘
```

### Generation Process

**Backend Flow** (`TemplateService.generate_document()`):

1. **Validate Template**
   - Check template exists and is active
   - Verify `requires_policy` satisfied

2. **Build Context**
   - Resolve database fields via `FieldResolver`
   - Add custom field values from request
   - Apply default values for missing fields
   - Convert checkboxes: `true` → `"X"`, `false` → `""`
   - Add system variables: `current_date`, `current_year`, etc.

3. **Render Template**
   - Load .docx template with `docxtpl`
   - Render Jinja2 variables with context
   - Handle loops, conditionals, formatting

4. **Build Filename**

   ```
   Format: {TemplateName}_{ClientName}_{PolicyNumber}_{Timestamp}.docx
   Example: Auto_Certificate_John_Doe_POL12345_20260119_143000.docx
   ```
   - Spaces → underscores
   - Remove special characters
   - Include timestamp for uniqueness

5. **Determine Storage Path**

   ```
   Client + Policy: docs/clientdocuments/{customer_code}/{policy_number}/
   Client only:     docs/clientdocuments/{customer_code}/general/
   No client:       docs/templates/{template_name}/
   ```

6. **Save Document**
   - Generate UUID for stored filename: `{UUID}.docx`
   - Save to determined path
   - Create `Document` record with:
     - Display filename (meaningful)
     - Stored filename (UUID)
     - Category (from template or fallback)
     - Client/policy links
     - Template metadata

7. **Create Audit Log**
   - `DocumentGenerationLog` with success/failure
   - Snapshot of field values
   - Error message if failed

8. **Return Document**
   - Document ID and download URL
   - Or error with details

### Context Building

**Variable Resolution Order**:

1. Database fields → resolved via `FieldResolver.resolve()`
2. Custom values → from user input in wizard
3. Default values → from custom field definitions
4. System variables → injected automatically
5. Missing → empty string `""`

**System-Provided Variables**:

```python
{
    'current_date': '2026-01-19',
    'current_datetime': '2026-01-19 14:30:00',
    'current_year': 2026,
    'today': '2026-01-19'  # Alias for current_date
}
```

**Example Complete Context**:

```json
{
  "client_name": "John Doe",
  "client_email": "john@example.com",
  "policy_number": "POL-12345",
  "effective_date": "2026-01-01",
  "expiry_date": "2027-01-01",
  "premium_amount": 1500.0,
  "insurance_company_name": "ABC Insurance",
  "certificate_holder": "XYZ Leasing Company",
  "chk_broker_consent": "X",
  "chk_additional_insured": "",
  "current_date": "2026-01-19",
  "current_year": 2026
}
```

---

## Storage & Organization

### File System Structure

```
docs/
└── clientdocuments/
    ├── 123456/                         (customer_code)
    │   ├── general/                    (No policy)
    │   │   ├── a1b2c3d4-uuid.docx
    │   │   └── b2c3d4e5-uuid.pdf
    │   ├── POL12345/                   (policy_number)
    │   │   ├── c3d4e5f6-uuid.docx
    │   │   └── d4e5f6g7-uuid.docx
    │   └── POL67890/
    │       └── e5f6g7h8-uuid.docx
    └── 654321/
        └── general/
            └── f6g7h8i9-uuid.docx
```

### Naming Strategy

**Two Filenames**:

1. **Display Filename** (`filename`) - Human-readable

   ```
   Auto_Certificate_John_Doe_POL12345_20260119_143000.docx
   ```
   - Used in UI
   - Downloadable with meaningful name
   - Includes context for identification

2. **Stored Filename** (`stored_filename`) - Collision-proof
   ```
   a1b2c3d4-5678-90ab-cdef-1234567890ab.docx
   ```
   - UUID v4
   - No collisions
   - Safe for filesystem

### Path Determination Logic

```python
if client_code:
    if policy_number:
        # Client + Policy
        path = f"docs/clientdocuments/{client_code}/{policy_number}/"
    else:
        # Client only (general)
        path = f"docs/clientdocuments/{client_code}/general/"
else:
    # No client (template testing, admin docs)
    path = f"docs/templates/{template_name[:50]}/"
```

**Note**: `policy_number` used (not `policy_id`) for human-friendly folders

---

## Frontend Integration

### Components

**TemplateUploadDialog.vue**

- Purpose: Upload new templates
- Features:
  - File picker (.docx only)
  - Name, description inputs
  - Category selector (loads from DB)
  - Requires policy checkbox
  - Upload progress
  - Extracted variables display
- API: `POST /api/document-templates/upload`

**FieldMappingDialog.vue**

- Purpose: Configure field mappings
- Features:
  - Two tabs: Database Fields, Custom Fields
  - Database field mapping UI (table → field)
  - Custom field type selector (text/date/checkbox)
  - Auto-detect checkboxes via `chk_` prefix
  - Default value inputs
  - Field list with edit/delete
- API: `POST /api/document-templates/{id}/field-mappings`

**GenerateDocumentDialog.vue**

- Purpose: Multi-step generation wizard
- Features:
  - Dynamic steps based on template requirements
  - Category → Template selection
  - Client autocomplete search
  - Policy selection (with date ranges)
  - Custom field inputs (typed)
  - Review summary
  - Authenticated download (blob)
- Props:
  - `preSelectedClient` - Pre-fill client (from client page)
  - `preSelectedTemplate` - Pre-fill template (from admin page)
- APIs:
  - `GET /api/document-categories` - Load categories
  - `GET /api/document-templates` - Load templates by category
  - `GET /api/document-templates/{id}` - Load full template
  - `GET /api/clients/{code}` - Load client
  - `GET /api/clients/{code}/policies` - Load policies
  - `POST /api/document-templates/{id}/generate` - Generate
  - `GET /api/documents/{id}/download` - Download (blob)

**DocumentsTab.vue** (Client Detail Page)

- Purpose: View and manage client documents
- Features:
  - **Generate** button (opens wizard with client pre-selected)
  - Document list with filters
  - Upload, download, delete actions
  - Search and pagination
- Integration:
  - Opens `GenerateDocumentDialog` with `:pre-selected-client="customerCode"`
  - Client auto-loads policies for selection
  - Generated document appears in list immediately

**admin/templates.vue** (Admin Page)

- Purpose: Manage templates
- Features:
  - Template list with search/filters
  - Upload, edit, delete, generate actions
  - Field count and generation stats
  - Configure mappings button
  - Active/inactive toggle
- Integration:
  - Opens `TemplateUploadDialog` for new templates
  - Opens `FieldMappingDialog` for configuration
  - Opens `GenerateDocumentDialog` for testing

### API Service

**frontend-new/src/services/templateApi.js**

```javascript
// Template management
getTemplates(params);
uploadTemplate(formData);
getTemplate(templateId);
updateTemplate(templateId, data);
deleteTemplate(templateId);

// Field mapping
updateFieldMappings(templateId, mappings);
getAvailableTables();
getTableFields(tableName);

// Document generation
generateDocument(templateId, data);
getGenerationHistory(templateId, params);
```

---

## Database Schema

### document_templates

| Column                   | Type         | Constraints      | Notes                  |
| ------------------------ | ------------ | ---------------- | ---------------------- |
| id                       | INTEGER      | PK               |                        |
| name                     | VARCHAR(200) | UNIQUE, NOT NULL | Indexed                |
| description              | TEXT         |                  |                        |
| category                 | VARCHAR(100) |                  | Indexed                |
| template_filename        | VARCHAR(255) | NOT NULL         | Original filename      |
| template_path            | TEXT         | NOT NULL         | Physical path          |
| file_size                | INTEGER      |                  | Bytes                  |
| uploaded_at              | DATETIME     | NOT NULL         | Default: now           |
| uploaded_by              | VARCHAR(128) |                  | Email                  |
| field_mappings           | TEXT         | NOT NULL         | JSON                   |
| custom_fields            | TEXT         |                  | JSON                   |
| is_active                | BOOLEAN      | NOT NULL         | Default: true, Indexed |
| requires_policy          | BOOLEAN      | NOT NULL         | Default: false         |
| default_filename_pattern | VARCHAR(255) |                  |                        |
| created_at               | DATETIME     | NOT NULL         | Default: now           |
| updated_at               | DATETIME     | NOT NULL         | Auto-update            |
| version                  | INTEGER      | NOT NULL         | Default: 1             |

**Relationships**:

- `documents` → Document (many)
- `generation_logs` → DocumentGenerationLog (many, cascade delete)

### document_generation_log

| Column                | Type         | Constraints  | Notes                 |
| --------------------- | ------------ | ------------ | --------------------- |
| id                    | INTEGER      | PK           |                       |
| template_id           | INTEGER      | FK, NOT NULL | Indexed               |
| document_id           | INTEGER      | FK, NULL     | SET NULL on delete    |
| client_customer_code  | VARCHAR(6)   |              |                       |
| policy_id             | INTEGER      |              |                       |
| generated_by          | VARCHAR(128) |              | Email                 |
| generated_at          | DATETIME     | NOT NULL     | Default: now, Indexed |
| field_values_snapshot | TEXT         |              | JSON                  |
| success               | BOOLEAN      | NOT NULL     |                       |
| error_message         | TEXT         |              | Only if failed        |

**Relationships**:

- `template` → DocumentTemplate
- `document` → Document

### documents (template columns)

| Column        | Type    | Constraints | Notes                       |
| ------------- | ------- | ----------- | --------------------------- |
| template_id   | INTEGER | FK, NULL    | SET NULL on delete, Indexed |
| metadata_json | TEXT    |             | Includes template info      |

**metadata_json Structure**:

```json
{
  "generated_from_template": "Auto Certificate",
  "template_version": 2,
  "generation_timestamp": "2026-01-19T14:30:00.123456"
}
```

---

## API Endpoints Summary

| Method | Endpoint                                      | Purpose              |
| ------ | --------------------------------------------- | -------------------- |
| GET    | `/api/document-templates`                     | List templates       |
| POST   | `/api/document-templates/upload`              | Upload template      |
| GET    | `/api/document-templates/{id}`                | Get template details |
| PUT    | `/api/document-templates/{id}`                | Update metadata      |
| DELETE | `/api/document-templates/{id}`                | Delete template      |
| POST   | `/api/document-templates/{id}/field-mappings` | Update mappings      |
| GET    | `/api/template-fields/available-tables`       | List tables          |
| GET    | `/api/template-fields/table/{name}/fields`    | List table fields    |
| POST   | `/api/document-templates/{id}/generate`       | Generate document    |
| GET    | `/api/document-templates/{id}/generations`    | Generation history   |

**All endpoints require JWT authentication.**

See: [memory-bank/api/templates.md](../api/templates.md)

---

## Features & Capabilities

### ✅ Implemented

**Template Management**:

- Upload .docx templates (max 10MB)
- Auto-extract Jinja2 variables
- Configure database field mappings
- Define custom fields with types
- Category assignment (DB-driven)
- Active/inactive toggle
- Version tracking
- Hard delete with file cleanup

**Field System**:

- Database field resolution (6 tables)
- Custom fields (text, date, checkbox)
- Checkbox auto-detection (`chk_` prefix)
- Default values
- Required field validation
- Nested JSON path support
- System-provided variables

**Document Generation**:

- Multi-step wizard
- Client pre-selection (from client page)
- Policy selection (from client)
- Custom field input forms
- Checkbox rendering (`true` → `"X"`)
- Meaningful filenames
- Intelligent storage paths
- Category auto-assignment
- Authenticated downloads

**Audit & Tracking**:

- Complete generation log
- Success/failure tracking
- Field value snapshots
- Generation statistics
- Last generation timestamp

**UI/UX**:

- Responsive dialogs
- Dynamic wizard steps
- Progress indicators
- Error handling
- Validation feedback
- Search and filters

### 🚧 Not Yet Implemented

- Preview before generation
- Bulk document generation
- Template versioning (multi-version support)
- Template duplication
- PDF output format
- Image embedding in templates
- Advanced Jinja2 features (macros, includes)
- Template library/marketplace
- Scheduled generation
- Email delivery integration
- Digital signatures
- Template approval workflow

---

## Usage Examples

### Example 1: Upload Certificate Template

**Steps**:

1. Admin → Templates → Upload
2. Select `auto_certificate.docx`
3. Name: "Auto Certificate of Insurance"
4. Category: "CERTIFICATE"
5. Check "Requires Policy"
6. Upload

**Template Content**:

```
CERTIFICATE OF INSURANCE

Date Issued: {{current_date}}

PRODUCER:
Broker Name
broker@example.com

INSURED:
{{client_name}}
{{client_address}}

POLICY NUMBER: {{policy_number}}
EFFECTIVE DATE: {{effective_date}}
EXPIRY DATE: {{expiry_date}}

CERTIFICATE HOLDER:
{{certificate_holder}}

☐ Broker Consent: {{chk_broker_consent}}
```

### Example 2: Configure Field Mappings

**Steps**:

1. Admin → Templates → Configure (Auto Certificate)
2. Database Fields Tab:
   - Add: `client_name` → client → name
   - Add: `client_address` → client → address
   - Add: `policy_number` → policy → policy_number
   - Add: `effective_date` → policy → effective_date
   - Add: `expiry_date` → policy → renewal_date
3. Custom Fields Tab:
   - Add: `certificate_holder` / Text / required
   - Add: `chk_broker_consent` / Checkbox
4. Save

### Example 3: Generate Document from Client Page

**Steps**:

1. Navigate to Client Details (John Doe, 123456)
2. Click Documents Tab
3. Click **Generate** button
4. Wizard opens:
   - Category: CERTIFICATE
   - Template: Auto Certificate of Insurance
   - Client: John Doe (pre-selected)
   - Policy: POL-12345 (select)
   - Certificate Holder: "ABC Leasing Company" (enter)
   - ☑ Broker Consent (check)
5. Review → Generate
6. Document created and downloaded
7. Appears in documents list immediately

**Result**:

- Filename: `Auto_Certificate_John_Doe_POL12345_20260119_143000.docx`
- Path: `docs/clientdocuments/123456/POL12345/uuid.docx`
- Category: CERTIFICATE
- Template link: ID 1
- Download available immediately

### Example 4: Generate Template-Only Document

**Steps**:

1. Admin → Templates → Generate (Quote Template)
2. Template has no client/policy requirements
3. Wizard shows only Custom Fields step:
   - Quote Date: 2026-01-20
   - Quote Amount: $1,500
4. Generate
5. Stored in: `docs/templates/Quote_Template/uuid.docx`

---

## Error Handling

### Upload Errors

| Error                      | Cause           | Solution                   |
| -------------------------- | --------------- | -------------------------- |
| File too large             | > 10MB          | Compress or split template |
| Invalid file type          | Not .docx       | Convert to .docx           |
| Template name exists       | Duplicate name  | Choose unique name         |
| Variable extraction failed | Corrupted .docx | Check file integrity       |

### Generation Errors

| Error                   | Cause                 | Solution                |
| ----------------------- | --------------------- | ----------------------- |
| Template not found      | Invalid ID            | Verify template exists  |
| Template inactive       | `is_active=false`     | Activate template       |
| Policy required         | Missing policy_id     | Select policy in wizard |
| Field resolution failed | Invalid mapping       | Check field mappings    |
| Rendering failed        | Template syntax error | Fix Jinja2 syntax       |
| File system error       | Permission/disk space | Check server filesystem |

### Validation Errors

| Error               | Cause                      | Solution                  |
| ------------------- | -------------------------- | ------------------------- |
| Unknown table       | Invalid source_table       | Use available tables only |
| Unknown field       | Invalid source_field       | Check table fields list   |
| Missing client_code | Required for client fields | Provide client            |
| Missing policy_id   | Required for policy fields | Provide policy            |

---

## Best Practices

### Template Design

**DO**:

- Use clear, descriptive variable names
- Include comments in template for future editors
- Test with sample data before production use
- Use consistent formatting and styles
- Leverage Word's styles for consistency

**DON'T**:

- Use complex Jinja2 logic (keep simple)
- Hard-code values that should be variables
- Create circular references
- Mix fonts/sizes without reason
- Forget to document custom fields

### Field Mapping

**DO**:

- Map as many fields as possible to database
- Use custom fields for one-off inputs only
- Provide default values when sensible
- Mark required fields explicitly
- Use checkbox prefix convention (`chk_`)

**DON'T**:

- Over-map to create too many custom fields
- Forget to validate mappings after changes
- Map to optional fields without defaults
- Use ambiguous field names

### Document Generation

**DO**:

- Pre-select client/policy when context known
- Validate inputs before generating
- Use categories consistently
- Download immediately after generation
- Check generated document quality

**DON'T**:

- Generate without reviewing context
- Ignore validation errors
- Modify templates without updating mappings
- Delete templates with active usage

---

## Performance Considerations

### Template Upload

- Variable extraction: ~100-500ms for typical template
- File storage: Negligible (local filesystem)
- Database insert: ~10-50ms

### Field Mapping

- Validation: ~50-100ms per field
- No runtime performance impact

### Document Generation

- Context building: ~100-300ms (depends on field count)
- Template rendering: ~200-500ms (depends on complexity)
- File I/O: ~50-100ms
- Database operations: ~100-200ms
- **Total**: ~500-1100ms per document

**Optimization Opportunities**:

- Cache field resolver queries
- Pre-load related data
- Use async generation for bulk
- Implement generation queue
- Add Redis for template caching

---

## Security Considerations

### File Upload

- **Extension validation**: Only .docx allowed
- **Size limit**: 10MB enforced
- **Content type check**: Validates MIME type
- **Filename sanitization**: UUID prevents path traversal

### File Storage

- **Isolated directory**: Templates in `instance/`, documents in `docs/`
- **UUID filenames**: No user-controlled paths
- **Permission checks**: Server-side validation before save

### Authentication

- **All endpoints protected**: JWT required
- **User tracking**: `uploaded_by`, `generated_by` logged
- **Audit trail**: All actions logged in `generation_log`

### Data Access

- **Client-scoped**: Users can only access own clients (future RBAC)
- **Policy validation**: Ensures policy belongs to client
- **Template permissions**: Active templates only for non-admins

### Template Rendering

- **No code execution**: Jinja2 sandboxed environment
- **XSS prevention**: All values escaped in templates
- **SQL injection**: Parameterized queries only
- **Path traversal**: No user-controlled file paths

---

## Troubleshooting

### Template not generating

**Check**:

1. Template `is_active = true`
2. Required policy provided if `requires_policy = true`
3. Field mappings valid (test with available tables API)
4. Client/policy exist in database
5. Check `document_generation_log` for error message

### Variables showing as blank in generated document

**Check**:

1. Field mapping exists for variable
2. Source table/field spelled correctly
3. Required IDs (client_code/policy_id) provided
4. Data exists in database for that client/policy
5. Field path correct (e.g., `liability_data.general_aggregate`)

### Checkbox not displaying properly

**Check**:

1. Field name starts with `chk_` prefix
2. Field type set to `checkbox` in mappings
3. Value passed as boolean (not string)
4. Template uses `{{chk_field_name}}` (not conditional)

### Download fails or opens blank

**Check**:

1. Document ID valid
2. File exists on filesystem (`stored_filename` path)
3. Permissions correct on docs folder
4. Using authenticated download (blob) not direct URL
5. MIME type set correctly in Document record

---

## Related Documentation

- **API Reference**: [memory-bank/api/templates.md](../api/templates.md)
- **Models**: [memory-bank/models/template-system.md](../models/template-system.md)
- **Document System**: [memory-bank/features/document-management-system.md](document-management-system.md)
- **System Patterns**: [memory-bank/systemPatterns.md](../systemPatterns.md)
- **Integration Notes**: [memory-bank/integrations/README.md](../integrations/README.md)

---

## Future Enhancements

### Priority 1 (High Value)

- **Preview Generation**: Show preview before committing
- **Bulk Generation**: Generate multiple documents at once
- **PDF Output**: Convert to PDF during generation
- **Email Delivery**: Send generated documents via email
- **Template Marketplace**: Share templates between users

### Priority 2 (Medium Value)

- **Template Versioning**: Support multiple versions of same template
- **Advanced Jinja2**: Macros, includes, custom filters
- **Image Embedding**: Insert logos, signatures, photos
- **Digital Signatures**: E-signature integration
- **Approval Workflow**: Review before generation

### Priority 3 (Nice to Have)

- **Template Editor**: In-app Word-like editor
- **Scheduled Generation**: Cron-based auto-generation
- **Generation Queue**: Background job processing
- **Template Analytics**: Usage statistics and insights
- **Version Comparison**: Diff between template versions

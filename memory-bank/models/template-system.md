# Template System Models

The template system consists of three main database models that work together to support document generation from Word templates.

---

## DocumentTemplate

**Table**: `document_templates`  
**Purpose**: Store document templates (.docx files) with field mapping configuration

**Model Location**: [models.py](../../models.py)  
**API**: [app/api/template.py](../../app/api/template.py)

### Fields

| Field                      | Type        | Description             | Notes                                  |
| -------------------------- | ----------- | ----------------------- | -------------------------------------- |
| `id`                       | Integer     | Primary key             | Auto-increment                         |
| `name`                     | String(200) | Template name           | **Unique**, **Required**, Indexed      |
| `description`              | Text        | Template description    | Optional                               |
| `category`                 | String(100) | Category name           | Indexed (e.g., "CERTIFICATE", "QUOTE") |
| `template_filename`        | String(255) | Original filename       | **Required**                           |
| `template_path`            | Text        | Physical file path      | **Required**                           |
| `file_size`                | Integer     | File size in bytes      |                                        |
| `uploaded_at`              | DateTime    | Upload timestamp        | Default: `utcnow()`                    |
| `uploaded_by`              | String(128) | Uploader email/username |                                        |
| `field_mappings`           | Text        | JSON configuration      | **Required** (see structure below)     |
| `custom_fields`            | Text        | JSON custom field defs  | Optional (see structure below)         |
| `is_active`                | Boolean     | Active status           | Default: `true`, Indexed               |
| `requires_policy`          | Boolean     | Requires policy_id      | Default: `false`                       |
| `default_filename_pattern` | String(255) | Filename pattern        | Optional                               |
| `created_at`               | DateTime    | Creation timestamp      | Default: `utcnow()`                    |
| `updated_at`               | DateTime    | Last update             | Auto-updated                           |
| `version`                  | Integer     | Version number          | Default: 1, increments on updates      |

### Relationships

```python
documents = db.relationship('Document', back_populates='template')
generation_logs = db.relationship('DocumentGenerationLog', back_populates='template', cascade='all, delete-orphan')
```

### field_mappings JSON Structure

```json
{
  "database_fields": [
    {
      "variable_name": "client_name",
      "source_table": "client",
      "source_field": "name"
    },
    {
      "variable_name": "policy_number",
      "source_table": "policy",
      "source_field": "policy_number"
    }
  ],
  "custom_fields": [
    {
      "name": "certificate_holder",
      "field_type": "text",
      "default_value": "",
      "label": "Certificate Holder",
      "required": true
    },
    {
      "name": "chk_broker_consent",
      "field_type": "checkbox",
      "default_value": false
    }
  ],
  "extracted_variables": [
    "client_name",
    "policy_number",
    "certificate_holder",
    "chk_broker_consent"
  ]
}
```

### custom_fields JSON Structure

```json
{
  "fields": [
    {
      "name": "certificate_holder",
      "field_type": "text",
      "default_value": "",
      "label": "Certificate Holder",
      "required": true
    },
    {
      "name": "chk_additional_insured",
      "field_type": "checkbox",
      "default_value": false,
      "label": "Additional Insured"
    }
  ]
}
```

**Field Types**:

- `text` - Text input
- `date` - Date picker
- `checkbox` - Boolean (prefix name with `chk_` for auto-detection)

### Business Rules

1. **Name Uniqueness**: Template names must be unique across all templates
2. **File Storage**: Physical files stored in `instance/document_templates/` with UUID filenames
3. **File Type**: Only .docx files are allowed (max 10MB)
4. **Variable Extraction**: System automatically extracts Jinja2 variables from template on upload
5. **Soft Delete**: No soft delete; DELETE removes record and physical file
6. **Version Control**: `version` increments on metadata or field mapping updates
7. **Cascading Delete**: Deleting template deletes all `generation_logs` but sets `document.template_id` to NULL

### Indexes

- `name` (unique)
- `category`
- `is_active`

---

## DocumentGenerationLog

**Table**: `document_generation_log`  
**Purpose**: Audit trail of all document generation attempts (success and failure)

**Model Location**: [models.py](../../models.py)

### Fields

| Field                   | Type        | Description              | Notes                                      |
| ----------------------- | ----------- | ------------------------ | ------------------------------------------ |
| `id`                    | Integer     | Primary key              | Auto-increment                             |
| `template_id`           | Integer     | Foreign key to template  | **Required**, Indexed                      |
| `document_id`           | Integer     | Foreign key to document  | Nullable, SET NULL on delete               |
| `client_customer_code`  | String(6)   | Client code used         | Optional                                   |
| `policy_id`             | Integer     | Policy ID used           | Optional                                   |
| `generated_by`          | String(128) | Generator email/username |                                            |
| `generated_at`          | DateTime    | Generation timestamp     | **Required**, Default: `utcnow()`, Indexed |
| `field_values_snapshot` | Text        | JSON snapshot of values  | Context used for generation                |
| `success`               | Boolean     | Success flag             | **Required**                               |
| `error_message`         | Text        | Error details            | Only if `success=false`                    |

### Relationships

```python
template = db.relationship('DocumentTemplate', back_populates='generation_logs')
document = db.relationship('Document', foreign_keys=[document_id])
```

### field_values_snapshot Structure

Stores the complete rendering context used for generation:

```json
{
  "client_name": "John Doe",
  "policy_number": "POL-12345",
  "effective_date": "2026-01-01",
  "certificate_holder": "ABC Leasing",
  "chk_broker_consent": "X",
  "current_date": "2026-01-19",
  "current_year": 2026
}
```

### Business Rules

1. **Immutable**: Log entries are never updated or deleted (except cascade from template)
2. **Success Tracking**: `success=true` means document generated and saved
3. **Failure Tracking**: `success=false` means generation failed, `error_message` contains details
4. **Snapshot**: `field_values_snapshot` preserves exact context for debugging/auditing
5. **Document Link**: `document_id` links to generated document (if successful)

### Indexes

- `template_id`
- `generated_at`

### Usage

Query generation history:

```python
# Get successful generations for a template
logs = DocumentGenerationLog.query.filter_by(
    template_id=1,
    success=True
).order_by(DocumentGenerationLog.generated_at.desc()).all()

# Get failed generations
failures = DocumentGenerationLog.query.filter_by(
    success=False
).all()
```

---

## Document (Template Integration)

**Table**: `documents`  
**Purpose**: Unified document storage for all document types

**Note**: See [memory-bank/models/document-system.md](document-system.md) for full Document model documentation. This section covers template-specific fields only.

### Template-Related Fields

| Field           | Type    | Description             | Notes                                          |
| --------------- | ------- | ----------------------- | ---------------------------------------------- |
| `template_id`   | Integer | Foreign key to template | Nullable, SET NULL on template delete, Indexed |
| `metadata_json` | Text    | JSON metadata           | Includes template info for generated docs      |

### Template Relationship

```python
template = db.relationship('DocumentTemplate', back_populates='documents')
```

### metadata_json for Generated Documents

When a document is generated from a template:

```json
{
  "generated_from_template": "Auto Certificate of Insurance",
  "template_version": 2,
  "generation_timestamp": "2026-01-19T09:15:00.123456"
}
```

### Generated Document Storage Paths

Documents are stored based on available context:

**With client + policy**:

```
docs/clientdocuments/{customer_code}/{policy_number}/
Example: docs/clientdocuments/123456/POL12345/a1b2c3d4-uuid.docx
```

**With client only**:

```
docs/clientdocuments/{customer_code}/general/
Example: docs/clientdocuments/123456/general/a1b2c3d4-uuid.docx
```

**No client** (template-only):

```
docs/templates/{template_name}/
Example: docs/templates/Auto_Certificate/a1b2c3d4-uuid.docx
```

### Document Naming Convention

**Display filename** (meaningful):

```
{TemplateName}_{ClientName}_{PolicyNumber}_{Timestamp}.docx
Example: Auto_Certificate_John_Doe_POL12345_20260119_091500.docx
```

**Stored filename** (collision-proof):

```
{UUID}.docx
Example: a1b2c3d4-5678-90ab-cdef-1234567890ab.docx
```

### Business Rules

1. **Optional Template Link**: `template_id` is nullable; documents can exist without templates
2. **Template Deletion**: Deleting template sets `template_id` to NULL, document remains
3. **Category Assignment**: Generated documents use template's category or fallback to CERTIFICATE
4. **Version Tracking**: `metadata_json` preserves template version for auditing

---

## Service Layer

### TemplateService

**Location**: [app/utils/template_service.py](../../app/utils/template_service.py)

**Key Methods**:

```python
class TemplateService:
    # Configuration
    TEMPLATE_STORAGE_PATH = "instance/document_templates"
    ALLOWED_EXTENSIONS = {'docx'}
    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB

    @staticmethod
    def extract_variables(docx_path: str) -> List[str]
        """Extract Jinja2 variables from .docx template"""

    @staticmethod
    def validate_file(file: FileStorage) -> tuple[bool, Optional[str]]
        """Validate uploaded template file"""

    @staticmethod
    def save_template(file: FileStorage, metadata: Dict) -> DocumentTemplate
        """Save template to disk and database"""

    @staticmethod
    def build_context(template, client_code, policy_id, custom_values) -> Dict
        """Build rendering context from all sources"""

    @staticmethod
    def generate_document(template_id, client_code, policy_id, custom_values, generated_by) -> Document
        """Generate document from template"""
```

**Variable Extraction**:
Uses `docxtpl.DocxTemplate.get_undeclared_template_variables()` to find all Jinja2 variables in template.

**Context Building**:
Resolves variables in order:

1. Database fields (via FieldResolver)
2. Custom values (from user input)
3. Custom field defaults
4. System variables (current_date, etc.)

**Document Generation**:

1. Validate template and requirements
2. Build context
3. Render template with docxtpl
4. Build meaningful filename
5. Determine storage path
6. Save to filesystem
7. Create Document record
8. Create generation log
9. Commit or rollback

---

## FieldResolver

**Location**: [app/utils/field_resolver.py](../../app/utils/field_resolver.py)

**Purpose**: Dynamically resolve database field values for template rendering

**Supported Tables**:

- `client` - Client information
- `policy` - Policy details
- `contact` - Contact information
- `insurance_company` - Insurer details
- `commercial_coverage` - Commercial coverage data
- `policy_type` - Line of business / policy type

**Key Methods**:

```python
class FieldResolver:
    TABLE_MODEL_MAP = {
        'client': Client,
        'policy': Policy,
        'contact': Contact,
        'insurance_company': InsuranceCompany,
        'commercial_coverage': CommercialCoverage,
        'policy_type': Policy_Type,
        'user': User,
    }

    @staticmethod
    def resolve(table_name, field_path, client_code, policy_id) -> Any
        """Resolve database field value"""

    @staticmethod
    def get_available_tables() -> List[Dict]
        """Get list of available tables for mapping"""

    @staticmethod
    def get_table_fields(table_name) -> List[Dict]
        """Get fields for specific table"""

    @staticmethod
    def validate_mapping(table_name, field_path) -> tuple[bool, str]
        """Validate field mapping"""
```

**Field Path Support**:

- Simple fields: `"name"`, `"policy_number"`
- Nested JSON: `"liability_data.general_aggregate"`

**Resolution Logic**:

1. Validate table exists
2. Query appropriate model with provided IDs
3. Handle relationships (e.g., policy → insurance_company)
4. Extract value from object (supports nested JSON)
5. Return formatted value or empty string

---

## Migrations

### Creating DocumentTemplate and DocumentGenerationLog

**Migration**: `versions/XXXX_create_document_templates.py`

**Key Changes**:

1. Create `document_templates` table
2. Create `document_generation_log` table
3. Add `template_id` to `documents` table
4. Create indexes on `template_id`, `is_active`, `generated_at`

**Rollback**: Drops tables and removes `template_id` column

---

## Integration Notes

### Frontend Components

- **TemplateUploadDialog.vue**: Upload new templates, select category
- **FieldMappingDialog.vue**: Configure database and custom field mappings
- **GenerateDocumentDialog.vue**: Multi-step wizard for document generation
- **DocumentsTab.vue**: View generated documents, trigger generation

See: [memory-bank/features/template-document-generation.md](../features/template-document-generation.md)

### API Contract

See: [memory-bank/api/templates.md](../api/templates.md)

### Security Considerations

1. **File Upload**: Validate extension, size, and content type
2. **File Storage**: Use UUIDs to prevent path traversal
3. **Authentication**: All endpoints require JWT
4. **Audit Trail**: All generation attempts logged
5. **Error Handling**: Sensitive paths not exposed in errors

### Performance Considerations

1. **Variable Extraction**: Cached in `field_mappings` after upload
2. **Template Loading**: Templates loaded from disk on generation (not cached)
3. **Field Resolution**: Direct database queries (no caching)
4. **File Storage**: Local filesystem (not object storage)

### Known Limitations

1. Only .docx format supported (no .doc, .pdf, etc.)
2. Field resolver limited to predefined tables
3. No template versioning (overwrites not supported)
4. No preview without generation
5. No bulk document generation

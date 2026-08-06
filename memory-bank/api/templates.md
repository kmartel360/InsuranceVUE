# Document Templates API

Base path: `/api/document-templates`

Frontend usage is defined in [frontend-new/src/services/templateApi.js](../../frontend-new/src/services/templateApi.js).

Implementation notes: [app/api/template.py](../../app/api/template.py)

## Auth

- Requires JWT-loaded user.
- Required request headers (frontend always sends these): see [memory-bank/integrations/headers-and-version-conflicts.md](../integrations/headers-and-version-conflicts.md)

Example error (401):

```json
{
  "error": "Authentication required",
  "message": "Please provide a valid authentication token"
}
```

---

## GET /api/document-templates

List all document templates with optional filtering and pagination.

**Query Parameters**:

- `category` - Filter by category (optional)
- `is_active` - Filter by active status: true/false (optional)
- `search` - Search in name/description (optional)
- `page` - Page number (default: 1)
- `per_page` - Items per page (default: 25)

**Response** (200):

```json
{
  "data": [
    {
      "id": 1,
      "name": "Auto Certificate of Insurance",
      "description": "Standard certificate for auto policies",
      "category": "CERTIFICATE",
      "template_filename": "auto_certificate_template.docx",
      "file_size": 45678,
      "uploaded_at": "2026-01-18T10:30:00",
      "uploaded_by": "admin@example.com",
      "is_active": true,
      "requires_policy": true,
      "version": 1,
      "field_count": 8,
      "extracted_variables": ["client_name", "policy_number", "effective_date"],
      "generation_count": 42,
      "last_generated_at": "2026-01-19T08:15:00",
      "created_at": "2026-01-15T09:00:00",
      "updated_at": "2026-01-18T10:30:00"
    }
  ],
  "total": 15,
  "page": 1,
  "per_page": 25,
  "pages": 1
}
```

---

## POST /api/document-templates/upload

Upload a new document template (.docx file with Jinja2 variables).

**Request**: multipart/form-data

- `file` - .docx template file (required, max 10MB)
- `name` - Template name (required)
- `description` - Template description (optional)
- `category` - Category name (optional, default: "general")
- `requires_policy` - Boolean as string "true"/"false" (optional)

**Response** (201):

```json
{
  "message": "Template uploaded successfully",
  "template": {
    "id": 2,
    "name": "Home Certificate",
    "description": "Certificate for home insurance policies",
    "category": "CERTIFICATE",
    "template_filename": "home_cert.docx",
    "file_size": 52341,
    "extracted_variables": ["certificate_holder", "policy_number", "address"],
    "is_active": true,
    "requires_policy": true,
    "version": 1,
    "uploaded_at": "2026-01-19T09:45:00",
    "uploaded_by": "admin@example.com"
  }
}
```

**Errors**:

- 400 - No file provided, invalid file type, file too large, or template name already exists
- 413 - File too large (exceeds 10MB)

---

## GET /api/document-templates/{template_id}

Get detailed information about a specific template including field mappings and custom fields.

**Response** (200):

```json
{
  "id": 1,
  "name": "Auto Certificate of Insurance",
  "description": "Standard certificate for auto policies",
  "category": "CERTIFICATE",
  "template_filename": "auto_certificate_template.docx",
  "template_path": "instance/document_templates/a1b2c3d4-uuid.docx",
  "file_size": 45678,
  "uploaded_at": "2026-01-18T10:30:00",
  "uploaded_by": "admin@example.com",
  "field_mappings": {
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
        "default_value": false,
        "label": "Broker Consent",
        "required": false
      }
    ],
    "extracted_variables": [
      "client_name",
      "policy_number",
      "certificate_holder",
      "chk_broker_consent"
    ]
  },
  "custom_fields": {
    "fields": [
      {
        "name": "certificate_holder",
        "field_type": "text",
        "default_value": "",
        "label": "Certificate Holder",
        "required": true
      }
    ]
  },
  "is_active": true,
  "requires_policy": true,
  "default_filename_pattern": null,
  "version": 1,
  "created_at": "2026-01-15T09:00:00",
  "updated_at": "2026-01-18T10:30:00"
}
```

**Errors**:

- 404 - Template not found

---

## PUT /api/document-templates/{template_id}

Update template metadata (not the template file itself).

**Request Body** (JSON):

```json
{
  "name": "Updated Template Name",
  "description": "Updated description",
  "category": "CERTIFICATE",
  "is_active": false,
  "requires_policy": true,
  "default_filename_pattern": "{template}_{client}_{date}"
}
```

All fields are optional. Only provided fields will be updated.

**Response** (200):

```json
{
  "message": "Template updated successfully",
  "template": {
    "id": 1,
    "name": "Updated Template Name",
    "description": "Updated description",
    "category": "CERTIFICATE",
    "is_active": false,
    "requires_policy": true,
    "version": 2
  }
}
```

**Errors**:

- 400 - Template name already exists
- 404 - Template not found

---

## DELETE /api/document-templates/{template_id}

Permanently delete a template and its physical file.

**Response** (200):

```json
{
  "message": "Template deleted successfully"
}
```

**Errors**:

- 404 - Template not found

**Note**: This is a hard delete. The physical .docx file is also removed from the filesystem.

---

## POST /api/document-templates/{template_id}/field-mappings

Update field mappings and custom fields for a template.

**Request Body** (JSON):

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
  ]
}
```

**Custom Field Types**:

- `text` - Text input
- `date` - Date picker
- `checkbox` - Boolean checkbox (naming convention: prefix with `chk_`)

**Response** (200):

```json
{
  "message": "Field mappings updated successfully",
  "version": 2
}
```

**Errors**:

- 400 - Invalid field mapping (unknown table/field)
- 404 - Template not found

---

## GET /api/template-fields/available-tables

Get list of database tables available for field mapping.

**Response** (200):

```json
{
  "tables": [
    {
      "name": "client",
      "label": "Client",
      "description": "Client information (name, address, contact details)",
      "requires": ["client_code"]
    },
    {
      "name": "policy",
      "label": "Policy",
      "description": "Policy details (number, dates, premium)",
      "requires": ["policy_id"]
    },
    {
      "name": "contact",
      "label": "Contact",
      "description": "Primary contact information",
      "requires": ["policy_id"]
    },
    {
      "name": "insurance_company",
      "label": "Insurance Company",
      "description": "Insurer details",
      "requires": ["policy_id"]
    },
    {
      "name": "commercial_coverage",
      "label": "Commercial Coverage",
      "description": "Commercial insurance coverage details",
      "requires": ["policy_id"]
    },
    {
      "name": "policy_type",
      "label": "Policy Type / Line of Business",
      "description": "Type of insurance policy",
      "requires": ["policy_id"]
    }
  ]
}
```

---

## GET /api/template-fields/table/{table_name}/fields

Get list of fields available for a specific table.

**Path Parameters**:

- `table_name` - Name of the table (e.g., "client", "policy")

**Response** (200):

```json
{
  "fields": [
    {
      "name": "customer_code",
      "label": "Customer Code",
      "type": "VARCHAR(6)",
      "nullable": false,
      "is_json": false
    },
    {
      "name": "name",
      "label": "Name",
      "type": "VARCHAR(255)",
      "nullable": false,
      "is_json": false
    },
    {
      "name": "email",
      "label": "Email",
      "type": "VARCHAR(255)",
      "nullable": true,
      "is_json": false
    }
  ]
}
```

**Errors**:

- 404 - Table not found

---

## POST /api/document-templates/{template_id}/generate

Generate a document from a template with provided context.

**Request Body** (JSON):

```json
{
  "client_code": "123456",
  "policy_id": 789,
  "custom_values": {
    "certificate_holder": "ABC Leasing Company",
    "chk_broker_consent": true
  }
}
```

**Fields**:

- `client_code` - Client customer code (optional, required for client-related fields)
- `policy_id` - Policy ID (optional, required for policy-related fields)
- `custom_values` - Object with custom field values (optional)

**Response** (201):

```json
{
  "message": "Document generated successfully",
  "document": {
    "id": 456,
    "filename": "Auto_Certificate_John_Doe_POL12345_20260119_091500.docx",
    "file_path": "docs/clientdocuments/123456/POL12345/a1b2c3d4-uuid.docx",
    "file_size": 48920,
    "download_url": "/api/documents/456/download",
    "client_customer_code": "123456",
    "policy_id": 789,
    "uploaded_at": "2026-01-19"
  }
}
```

**Document Storage**:

- With client + policy: `docs/clientdocuments/{customer_code}/{policy_number}/`
- With client only: `docs/clientdocuments/{customer_code}/general/`
- No client: `docs/templates/{template_name}/`

**Document Naming**:
Format: `{TemplateName}_{ClientName}_{PolicyNumber}_{Timestamp}.docx`

- Stored filename uses UUID to avoid collisions
- Display filename is meaningful and human-readable

**Errors**:

- 400 - Validation error (missing required fields, template requires policy but none provided)
- 404 - Template not found
- 500 - Generation failed (template rendering error, file system error)

---

## GET /api/document-templates/{template_id}/generations

Get generation history for a template.

**Query Parameters**:

- `page` - Page number (default: 1)
- `per_page` - Items per page (default: 25)

**Response** (200):

```json
{
  "logs": [
    {
      "id": 1,
      "generated_at": "2026-01-19T09:15:00",
      "generated_by": "admin@example.com",
      "success": true,
      "error_message": null,
      "client_customer_code": "123456",
      "policy_id": 789,
      "document_id": 456
    },
    {
      "id": 2,
      "generated_at": "2026-01-19T08:30:00",
      "generated_by": "user@example.com",
      "success": false,
      "error_message": "Policy not found",
      "client_customer_code": "654321",
      "policy_id": 999,
      "document_id": null
    }
  ],
  "total": 42,
  "page": 1,
  "per_page": 25,
  "pages": 2
}
```

---

## Integration Notes

### Custom Field Type Detection

The system uses a naming convention for automatic type detection:

- Fields starting with `chk_` are automatically detected as checkboxes
- Example: `chk_broker_consent`, `chk_additional_insured`

### Checkbox Rendering in Word Documents

- Boolean `true` values are rendered as `"X"` in the document
- Boolean `false` values are rendered as `""` (empty string)
- This allows Word templates to use `{{chk_broker_consent}}` and display checkboxes properly

### Template Variables

Templates use Jinja2 syntax:

- Simple variables: `{{variable_name}}`
- Nested JSON paths: `{{liability_data.general_aggregate}}`
- System-provided variables:
  - `{{current_date}}` - Today's date (YYYY-MM-DD)
  - `{{current_datetime}}` - Current timestamp
  - `{{current_year}}` - Current year
  - `{{today}}` - Alias for current_date

### Field Resolution

The system resolves fields in this order:

1. Database fields (from field_mappings)
2. Custom field values (from request)
3. Custom field defaults (from template)
4. Empty string (if not found)

### Error Handling

- **File upload**: Max 10MB, .docx only
- **Template name**: Must be unique
- **Field mappings**: Validated against available tables/fields
- **Generation**: Logs all attempts (success/failure) to `document_generation_log`
- **Missing data**: Optional fields default to empty string; required fields cause generation to fail

### Related Endpoints

- Document download: See [memory-bank/api/documents.md](documents.md)
- Document categories: See [memory-bank/api/document-categories.md](document-categories.md)

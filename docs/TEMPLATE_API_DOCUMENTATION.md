# Document Template System - API Documentation

**Base URL**: `/api`  
**Authentication**: JWT Bearer token required in `Authorization` header

---

## Table of Contents

1. [Template Management](#template-management)
2. [Field Mapping](#field-mapping)
3. [Document Generation](#document-generation)
4. [Generation History](#generation-history)

---

## Template Management

### 1. List Templates

**Endpoint**: `GET /api/document-templates`

**Description**: List all document templates with optional filtering.

**Query Parameters**:
- `category` (string): Filter by category
- `is_active` (boolean): Filter by active status
- `search` (string): Search in name and description
- `page` (integer): Page number (default: 1)
- `per_page` (integer): Items per page (default: 20)

**Example Request**:
```bash
curl -X GET "http://localhost:5000/api/document-templates?category=commercial&is_active=true" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN"
```

**Example Response** (200 OK):
```json
{
  "templates": [
    {
      "id": 1,
      "name": "Commercial Certificate of Liability",
      "description": "Certificate for commercial policies",
      "category": "commercial",
      "template_filename": "abc123-certificate.docx",
      "template_path": "instance/document_templates/abc123-certificate.docx",
      "file_size": 45678,
      "is_active": true,
      "requires_policy": true,
      "version": 1,
      "created_at": "2026-01-16T10:30:00Z",
      "updated_at": "2026-01-16T10:30:00Z",
      "uploaded_by": "john.doe"
    }
  ],
  "total": 1,
  "page": 1,
  "per_page": 20,
  "pages": 1
}
```

---

### 2. Upload Template

**Endpoint**: `POST /api/document-templates/upload`

**Description**: Upload a new .docx template file.

**Content-Type**: `multipart/form-data`

**Form Data**:
- `file` (file, required): The .docx template file (max 10MB)
- `name` (string, required): Template name
- `description` (string): Template description
- `category` (string): Template category
- `requires_policy` (boolean): Whether policy is required

**Example Request**:
```bash
curl -X POST "http://localhost:5000/api/document-templates/upload" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  -F "file=@certificate_template.docx" \
  -F "name=Commercial Certificate" \
  -F "description=Certificate for commercial policies" \
  -F "category=commercial" \
  -F "requires_policy=true"
```

**Example Response** (201 Created):
```json
{
  "message": "Template uploaded successfully",
  "template": {
    "id": 2,
    "name": "Commercial Certificate",
    "description": "Certificate for commercial policies",
    "category": "commercial",
    "template_filename": "def456-certificate_template.docx",
    "file_size": 52340,
    "is_active": true,
    "requires_policy": true,
    "version": 1,
    "created_at": "2026-01-16T11:00:00Z"
  },
  "extracted_variables": [
    "client_name",
    "client_address",
    "policy_number",
    "effective_date",
    "expiry_date",
    "general_aggregate",
    "products_aggregate"
  ]
}
```

**Error Responses**:
- `400 Bad Request`: Invalid file type or size
- `409 Conflict`: Template name already exists

---

### 3. Get Template Details

**Endpoint**: `GET /api/document-templates/{template_id}`

**Description**: Get detailed information about a specific template.

**Example Request**:
```bash
curl -X GET "http://localhost:5000/api/document-templates/1" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN"
```

**Example Response** (200 OK):
```json
{
  "id": 1,
  "name": "Commercial Certificate of Liability",
  "description": "Certificate for commercial policies",
  "category": "commercial",
  "template_filename": "abc123-certificate.docx",
  "file_size": 45678,
  "is_active": true,
  "requires_policy": true,
  "version": 1,
  "field_mappings": [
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
      "name": "broker_name",
      "default_value": "Martel Insurance"
    }
  ],
  "created_at": "2026-01-16T10:30:00Z",
  "updated_at": "2026-01-16T10:30:00Z"
}
```

---

### 4. Update Template

**Endpoint**: `PUT /api/document-templates/{template_id}`

**Description**: Update template metadata (name, description, category).

**JSON Body**:
```json
{
  "name": "Updated Template Name",
  "description": "Updated description",
  "category": "commercial",
  "is_active": true
}
```

**Example Request**:
```bash
curl -X PUT "http://localhost:5000/api/document-templates/1" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Updated Certificate Template",
    "description": "Updated description",
    "is_active": true
  }'
```

**Example Response** (200 OK):
```json
{
  "message": "Template updated successfully",
  "template": {
    "id": 1,
    "name": "Updated Certificate Template",
    "description": "Updated description",
    "version": 2,
    "updated_at": "2026-01-16T11:30:00Z"
  }
}
```

---

### 5. Delete Template

**Endpoint**: `DELETE /api/document-templates/{template_id}`

**Description**: Soft delete a template (sets `is_active = false`).

**Example Request**:
```bash
curl -X DELETE "http://localhost:5000/api/document-templates/1" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN"
```

**Example Response** (200 OK):
```json
{
  "message": "Template deleted successfully"
}
```

---

## Field Mapping

### 6. Configure Field Mappings

**Endpoint**: `POST /api/document-templates/{template_id}/field-mappings`

**Description**: Configure how template variables map to database fields.

**JSON Body**:
```json
{
  "database_fields": [
    {
      "variable_name": "client_name",
      "source_table": "client",
      "source_field": "name"
    },
    {
      "variable_name": "general_aggregate",
      "source_table": "commercial_coverage",
      "source_field": "liability_data.general_aggregate"
    }
  ],
  "custom_fields": [
    {
      "name": "broker_name",
      "default_value": "Martel Insurance"
    }
  ]
}
```

**Example Request**:
```bash
curl -X POST "http://localhost:5000/api/document-templates/1/field-mappings" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "database_fields": [
      {
        "variable_name": "client_name",
        "source_table": "client",
        "source_field": "name"
      }
    ],
    "custom_fields": []
  }'
```

**Example Response** (200 OK):
```json
{
  "message": "Field mappings updated successfully",
  "template": {
    "id": 1,
    "field_mappings": [...],
    "custom_fields": [...],
    "version": 3
  }
}
```

**Notes**:
- `source_field` supports nested JSON paths (e.g., `liability_data.general_aggregate`)
- Use `/api/template-fields/available-tables` to get valid table names
- Use `/api/template-fields/table/{table_name}/fields` to get field names

---

### 7. Get Available Tables

**Endpoint**: `GET /api/template-fields/available-tables`

**Description**: Get list of database tables available for field mapping.

**Example Request**:
```bash
curl -X GET "http://localhost:5000/api/template-fields/available-tables" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN"
```

**Example Response** (200 OK):
```json
{
  "tables": [
    {
      "name": "client",
      "label": "Client",
      "description": "Client contact and profile information",
      "requires": null
    },
    {
      "name": "policy",
      "label": "Policy",
      "description": "Policy details, dates, and coverage information",
      "requires": "policy_id"
    },
    {
      "name": "commercial_coverage",
      "label": "Commercial Coverage",
      "description": "Commercial liability coverage details (JSON data)",
      "requires": "policy_id"
    },
    {
      "name": "contact",
      "label": "Contact",
      "description": "Additional client contacts",
      "requires": "client_code"
    },
    {
      "name": "insurance_company",
      "label": "Insurance Company",
      "description": "Insurance company details",
      "requires": null
    },
    {
      "name": "policy_type",
      "label": "Policy Type",
      "description": "Policy types and line of business",
      "requires": null
    }
  ]
}
```

---

### 8. Get Table Fields

**Endpoint**: `GET /api/template-fields/table/{table_name}/fields`

**Description**: Get list of fields available in a specific table.

**Example Request**:
```bash
curl -X GET "http://localhost:5000/api/template-fields/table/client/fields" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN"
```

**Example Response** (200 OK):
```json
{
  "table": "client",
  "fields": [
    {
      "name": "customer_code",
      "type": "String(6)",
      "description": "Client primary key"
    },
    {
      "name": "name",
      "type": "String(255)",
      "description": null
    },
    {
      "name": "email",
      "type": "String(255)",
      "description": null
    },
    {
      "name": "phone",
      "type": "String(50)",
      "description": null
    },
    {
      "name": "address",
      "type": "Text",
      "description": null
    },
    {
      "name": "city",
      "type": "String(100)",
      "description": null
    },
    {
      "name": "province",
      "type": "String(50)",
      "description": null
    },
    {
      "name": "postal_code",
      "type": "String(20)",
      "description": null
    }
  ]
}
```

---

## Document Generation

### 9. Generate Document

**Endpoint**: `POST /api/document-templates/{template_id}/generate`

**Description**: Generate a document from template using database data.

**JSON Body**:
```json
{
  "client_code": "123456",
  "policy_id": 789,
  "custom_values": {
    "broker_name": "Custom Broker Name",
    "special_note": "Additional information"
  }
}
```

**Example Request**:
```bash
curl -X POST "http://localhost:5000/api/document-templates/1/generate" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "client_code": "123456",
    "policy_id": 789,
    "custom_values": {
      "broker_name": "Martel Insurance"
    }
  }'
```

**Example Response** (201 Created):
```json
{
  "message": "Document generated successfully",
  "document": {
    "id": 1001,
    "document_type": "generated_template",
    "file_path": "instance/documents/123456/789/certificate_2026-01-16_11-45-30.docx",
    "filename": "certificate_2026-01-16_11-45-30.docx",
    "uploaded_at": "2026-01-16T11:45:30Z",
    "template_id": 1
  },
  "generation_log_id": 501
}
```

**Error Responses**:
- `400 Bad Request`: Missing required parameters
- `404 Not Found`: Template, client, or policy not found
- `500 Internal Server Error`: Generation failed (check logs)

**Notes**:
- Generated files are stored in: `instance/documents/{client_code}/{policy_id}/`
- All generation attempts are logged in `document_generation_log` table
- `custom_values` can override database field values

---

## Generation History

### 10. Get Generation History

**Endpoint**: `GET /api/document-templates/{template_id}/generations`

**Description**: Get generation history for a template.

**Query Parameters**:
- `page` (integer): Page number (default: 1)
- `per_page` (integer): Items per page (default: 20)
- `success` (boolean): Filter by success status

**Example Request**:
```bash
curl -X GET "http://localhost:5000/api/document-templates/1/generations?success=true" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN"
```

**Example Response** (200 OK):
```json
{
  "generations": [
    {
      "id": 501,
      "template_id": 1,
      "document_id": 1001,
      "client_customer_code": "123456",
      "policy_id": 789,
      "generated_by": "john.doe",
      "generated_at": "2026-01-16T11:45:30Z",
      "success": true,
      "error_message": null,
      "field_values_snapshot": {
        "client_name": "ACME Corporation",
        "policy_number": "POL-2026-001",
        "general_aggregate": "2000000"
      }
    }
  ],
  "total": 1,
  "page": 1,
  "per_page": 20,
  "pages": 1
}
```

---

## Error Codes

All endpoints return standard HTTP status codes:

- **200 OK**: Request successful
- **201 Created**: Resource created successfully
- **400 Bad Request**: Invalid request parameters or data
- **401 Unauthorized**: Missing or invalid authentication token
- **404 Not Found**: Resource not found
- **409 Conflict**: Resource already exists (duplicate name)
- **500 Internal Server Error**: Server error (check logs)

**Error Response Format**:
```json
{
  "error": "Error type",
  "message": "Detailed error message"
}
```

---

## Database Field Mapping Examples

### Simple Field Mapping

```json
{
  "variable_name": "client_name",
  "source_table": "client",
  "source_field": "name"
}
```

### Nested JSON Field (Commercial Coverage)

```json
{
  "variable_name": "general_aggregate",
  "source_table": "commercial_coverage",
  "source_field": "liability_data.general_aggregate"
}
```

### Custom Field with Default Value

```json
{
  "name": "broker_name",
  "default_value": "Martel Insurance"
}
```

---

## Template Variable Syntax

Templates use Jinja2 syntax for variables:

**Simple Variable**:
```
{{ client_name }}
```

**With Formatting**:
```
{{ effective_date|format_date }}
{{ premium|format_currency }}
```

**Conditional**:
```
{% if general_aggregate %}
General Aggregate: ${{ general_aggregate }}
{% endif %}
```

**Loop (for lists)**:
```
{% for contact in additional_contacts %}
- {{ contact.name }}: {{ contact.email }}
{% endfor %}
```

---

## Complete Workflow Example

### 1. Upload a template
```bash
curl -X POST "http://localhost:5000/api/document-templates/upload" \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@certificate.docx" \
  -F "name=Commercial Certificate" \
  -F "category=commercial"
```

### 2. Get available tables
```bash
curl -X GET "http://localhost:5000/api/template-fields/available-tables" \
  -H "Authorization: Bearer $TOKEN"
```

### 3. Get table fields
```bash
curl -X GET "http://localhost:5000/api/template-fields/table/client/fields" \
  -H "Authorization: Bearer $TOKEN"
```

### 4. Configure field mappings
```bash
curl -X POST "http://localhost:5000/api/document-templates/1/field-mappings" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "database_fields": [
      {"variable_name": "client_name", "source_table": "client", "source_field": "name"},
      {"variable_name": "policy_number", "source_table": "policy", "source_field": "policy_number"}
    ]
  }'
```

### 5. Generate document
```bash
curl -X POST "http://localhost:5000/api/document-templates/1/generate" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "client_code": "123456",
    "policy_id": 789
  }'
```

### 6. View generation history
```bash
curl -X GET "http://localhost:5000/api/document-templates/1/generations" \
  -H "Authorization: Bearer $TOKEN"
```

---

## Notes

- All datetime values are in UTC ISO 8601 format
- File sizes are in bytes
- Maximum template file size is 10MB
- Supported file format: `.docx` only
- All `/api/*` endpoints require JWT authentication
- Template names must be unique
- Soft deletes preserve historical data

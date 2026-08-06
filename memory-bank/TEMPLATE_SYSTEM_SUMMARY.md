# Template & Document Generation System - Quick Reference

**Last Updated**: January 19, 2026  
**Status**: Production-Ready ✅

---

## What Was Built

A complete document generation system that allows uploading Word templates with variables, mapping those variables to database fields or custom inputs, and generating personalized documents through an intuitive multi-step wizard.

---

## Documentation Index

### API Documentation

📄 **[memory-bank/api/templates.md](api/templates.md)**

- Complete API reference for all 11 template endpoints
- Request/response examples
- Error codes and handling
- Integration notes

### Model Documentation

📄 **[memory-bank/models/template-system.md](models/template-system.md)**

- `DocumentTemplate` model schema and relationships
- `DocumentGenerationLog` audit trail model
- `Document` template integration
- Service layer (`TemplateService`, `FieldResolver`)
- Database migrations

### Feature Documentation

📄 **[memory-bank/features/template-document-generation.md](features/template-document-generation.md)**

- System architecture and component overview
- Complete workflow documentation
- Template upload and configuration
- Document generation process
- Storage and organization strategy
- Frontend integration details
- Usage examples and best practices
- Troubleshooting guide

---

## Quick Facts

### Technology Stack

- **Backend**: Flask + SQLAlchemy + docxtpl (Jinja2 template rendering)
- **Frontend**: Vue 3 + Vuetify (Material Design)
- **Storage**: Local filesystem (UUID-based collision-proof naming)
- **Database**: 3 tables (document_templates, document_generation_log, documents)

### Key Capabilities

✅ Upload .docx templates (max 10MB)  
✅ Auto-extract Jinja2 variables  
✅ Map variables to 6 database tables  
✅ Custom fields (text, date, checkbox)  
✅ Multi-step generation wizard  
✅ Client/policy pre-selection  
✅ Meaningful document filenames  
✅ Intelligent storage paths (client → policy → files)  
✅ Complete audit trail  
✅ Checkbox support with `chk_` prefix convention  
✅ Authenticated downloads  
✅ DB-driven categories

### File Locations

```
Backend:
├── app/api/template.py              (11 API endpoints)
├── app/utils/template_service.py    (Core generation logic)
└── app/utils/field_resolver.py      (Database field resolution)

Frontend:
├── components/TemplateUploadDialog.vue      (Upload templates)
├── components/FieldMappingDialog.vue        (Configure mappings)
├── components/GenerateDocumentDialog.vue    (Generation wizard)
├── components/DocumentsTab.vue              (Client documents + Generate)
└── views/pages/admin/templates.vue          (Admin management)

Services:
└── frontend-new/src/services/templateApi.js (API client)

Storage:
├── instance/document_templates/             (Template .docx files)
└── docs/clientdocuments/                    (Generated documents)
    └── {customer_code}/
        ├── general/                         (No policy)
        └── {policy_number}/                 (Policy-specific)

Models:
└── models.py
    ├── DocumentTemplate                     (Line 1241)
    ├── DocumentGenerationLog                (Line 1279)
    └── Document (template_id column)        (Line 1340)
```

---

## API Endpoints

| Method | Endpoint                                      | Purpose                                |
| ------ | --------------------------------------------- | -------------------------------------- |
| GET    | `/api/document-templates`                     | List templates (paginated, filterable) |
| POST   | `/api/document-templates/upload`              | Upload new template                    |
| GET    | `/api/document-templates/{id}`                | Get template details + mappings        |
| PUT    | `/api/document-templates/{id}`                | Update metadata                        |
| DELETE | `/api/document-templates/{id}`                | Delete template                        |
| POST   | `/api/document-templates/{id}/field-mappings` | Configure mappings                     |
| GET    | `/api/template-fields/available-tables`       | List available DB tables               |
| GET    | `/api/template-fields/table/{name}/fields`    | List table fields                      |
| POST   | `/api/document-templates/{id}/generate`       | Generate document                      |
| GET    | `/api/document-templates/{id}/generations`    | Generation history                     |

**All endpoints require JWT authentication.**

---

## Database Schema

### document_templates

Primary template storage with metadata, field mappings, and custom field definitions.

**Key Fields**:

- `name` (unique), `category`, `is_active`, `requires_policy`
- `template_path` (physical .docx file)
- `field_mappings` (JSON: database fields + custom fields + extracted variables)
- `custom_fields` (JSON: custom field definitions with types)
- `version` (increments on updates)

### document_generation_log

Complete audit trail of all generation attempts (success + failure).

**Key Fields**:

- `template_id`, `document_id`, `client_customer_code`, `policy_id`
- `success`, `error_message`
- `field_values_snapshot` (JSON: complete render context)
- `generated_by`, `generated_at`

### documents (template integration)

Links generated documents to templates.

**Template Fields**:

- `template_id` (nullable FK)
- `metadata_json` (includes template name, version, timestamp)

---

## Naming & Storage Conventions

### Display Filename (Human-Readable)

```
Format: {TemplateName}_{ClientName}_{PolicyNumber}_{Timestamp}.docx
Example: Auto_Certificate_John_Doe_POL12345_20260119_143000.docx
```

### Stored Filename (Collision-Proof)

```
Format: {UUID}.docx
Example: a1b2c3d4-5678-90ab-cdef-1234567890ab.docx
```

### Storage Paths

```
Client + Policy: docs/clientdocuments/{customer_code}/{policy_number}/
Client Only:     docs/clientdocuments/{customer_code}/general/
No Client:       docs/templates/{template_name}/
```

**Note**: Uses `policy_number` (not `policy_id`) for human-friendly folders.

---

## Field System

### Database Fields

Map template variables to database table fields.

**Supported Tables**:

- `client` - Client information
- `policy` - Policy details
- `contact` - Contact information
- `insurance_company` - Insurer details
- `commercial_coverage` - Commercial coverage data
- `policy_type` - Line of business

**Field Paths**:

- Simple: `name`, `policy_number`
- Nested JSON: `liability_data.general_aggregate`

### Custom Fields

User-provided inputs at generation time.

**Field Types**:

- `text` - Text input
- `date` - Date picker
- `checkbox` - Boolean (rendered as "X" or "")

**Checkbox Convention**:

- Name prefix: `chk_` (e.g., `chk_broker_consent`)
- Frontend auto-detects and offers checkbox input
- Backend converts: `true` → `"X"`, `false` → `""`

### System Variables

Automatically provided:

- `{{current_date}}` - Today's date (YYYY-MM-DD)
- `{{current_datetime}}` - Current timestamp
- `{{current_year}}` - Current year
- `{{today}}` - Alias for current_date

---

## Generation Workflow

### From Client Page

1. Client Details → Documents Tab → **Generate** button
2. Wizard opens with client pre-selected
3. Select Category → Template
4. Select Policy (if template requires)
5. Fill custom fields
6. Review → Generate
7. Document created and downloaded
8. Appears in client's document list

### From Admin Page

1. Admin → Templates → Generate (on template row)
2. Wizard opens with template pre-selected
3. Select Client (or skip if template doesn't need one)
4. Select Policy (if template requires)
5. Fill custom fields
6. Review → Generate
7. Test document created

### Backend Process

1. Validate template and requirements
2. Build context (database fields + custom values + system vars)
3. Render template with docxtpl
4. Build meaningful filename
5. Determine storage path
6. Save to filesystem with UUID
7. Create Document record
8. Create DocumentGenerationLog entry
9. Return document for download

---

## Checkbox Implementation Details

### Naming Convention

Fields starting with `chk_` are treated as checkboxes:

- `chk_broker_consent`
- `chk_additional_insured`
- `chk_waiver_subrogation`

### Auto-Detection

**FieldMappingDialog.vue**:

```javascript
// Auto-detect checkbox type from name
if (fieldName.startsWith("chk_")) {
  fieldType.value = "checkbox";
}
```

### Rendering

**template_service.py**:

```python
# Convert checkbox values for Word
if field_type == 'checkbox':
    if value is True or str(value).lower() == 'true':
        context[field_name] = 'X'
    else:
        context[field_name] = ''
```

### Template Usage

```
☐ Broker Consent: {{chk_broker_consent}}
☐ Additional Insured: {{chk_additional_insured}}
```

When `true`, displays as:

```
☑ Broker Consent: X
☐ Additional Insured:
```

---

## Security Features

✅ **File Upload Validation**: Extension, size, MIME type  
✅ **UUID Filenames**: Prevents path traversal  
✅ **JWT Authentication**: All endpoints protected  
✅ **Audit Logging**: Complete generation trail  
✅ **Jinja2 Sandboxing**: Safe template rendering  
✅ **Parameterized Queries**: SQL injection prevention  
✅ **Authenticated Downloads**: Blob downloads with token

---

## Integration with Existing Systems

### Document Categories

- Templates use `document_categories` table (already existed)
- Generated documents assigned to category (from template or fallback)
- Categories filter available in wizard

### Document Management

- Generated documents appear in client's Documents Tab
- Uses existing document download infrastructure
- Respects existing document permissions

### Client & Policy System

- Integrates with existing Client and Policy models
- Uses customer_code (6-digit string) for client lookup
- Policy selection loads from client's policies

---

## Testing Checklist

### Template Upload

- [x] Upload valid .docx
- [x] Reject invalid file types
- [x] Reject files > 10MB
- [x] Extract variables correctly
- [x] Duplicate name prevented

### Field Mapping

- [x] Map database fields
- [x] Add custom fields
- [x] Auto-detect checkboxes
- [x] Validate table/field names
- [x] Save mappings

### Document Generation

- [x] Generate with client + policy
- [x] Generate with client only
- [x] Generate with no client
- [x] Checkbox rendering (true → X)
- [x] Meaningful filenames
- [x] Correct storage paths
- [x] Authenticated download
- [x] Audit log created

### Wizard Flow

- [x] Pre-select client from client page
- [x] Pre-select template from admin page
- [x] Dynamic steps based on template
- [x] Policy selection from client
- [x] Custom field inputs by type
- [x] Review summary accuracy

---

## Known Limitations

❌ Only .docx format (no .doc, .pdf)  
❌ No template preview without generation  
❌ No template versioning (can't keep multiple versions)  
❌ No bulk generation  
❌ Field resolver limited to 6 predefined tables  
❌ No PDF output option  
❌ Templates not cached (loaded from disk each time)  
❌ No async generation (blocks during render)

---

## Performance Metrics

**Template Upload**: ~100-500ms (includes variable extraction)  
**Field Mapping**: ~50-100ms per field validation  
**Document Generation**: ~500-1100ms total

- Context building: ~100-300ms
- Template rendering: ~200-500ms
- File I/O: ~50-100ms
- Database: ~100-200ms

**Optimization Opportunities**:

- Cache field resolver queries
- Template caching in memory
- Async generation queue
- Pre-load related data

---

## Future Enhancements

### High Priority

- Preview before generation
- Bulk document generation
- PDF output format
- Email delivery integration
- Template marketplace

### Medium Priority

- Template versioning
- Advanced Jinja2 features
- Image embedding
- Digital signatures
- Approval workflow

### Low Priority

- In-app template editor
- Scheduled generation
- Background job queue
- Usage analytics
- Template comparison

---

## Troubleshooting Quick Reference

| Issue                      | Check                                      |
| -------------------------- | ------------------------------------------ |
| Template won't generate    | is_active=true, requires_policy satisfied  |
| Variables blank            | Field mapping exists, correct IDs provided |
| Checkbox not working       | Name starts with `chk_`, type=checkbox     |
| Download fails             | Document exists, auth token valid          |
| Wrong storage path         | customer_code/policy_number correct        |
| Generation log shows error | Read error_message in log                  |

---

## Related Systems

- **Document Management**: [memory-bank/features/document-management-system.md](features/document-management-system.md)
- **Document Categories**: Part of document management
- **Client System**: [memory-bank/api/clients.md](api/clients.md)
- **Policy System**: [memory-bank/api/policies.md](api/policies.md)

---

## Contact & Maintenance

**Backend Code**: `app/api/template.py`, `app/utils/template_service.py`, `app/utils/field_resolver.py`  
**Frontend Code**: `frontend-new/src/components/` (4 dialogs)  
**Database Models**: `models.py` lines 1241-1370  
**Dependencies**: `docxtpl`, `python-docx` (installed Jan 18, 2026)

For detailed documentation, see the three main documents listed at the top of this file.

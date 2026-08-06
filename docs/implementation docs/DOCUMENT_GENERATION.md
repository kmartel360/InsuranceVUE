# Commercial Application Document Generation

## Overview

This system generates filled Word documents from commercial application wizard data.

## How It Works

### 1. Frontend (Vue 3)

Located: `frontend-new/src/views/commercial-applications/ApplicationWizard.vue`

- **Generate Document Button**: Available on all wizard steps (only when application is saved)
- **Functionality**:
  - Saves current form data
  - Calls backend API endpoint `/api/commercial-applications/{id}/generate`
  - Shows success message with document path

### 2. Backend API (Flask)

Located: `app/api/commercial_application.py`

**Endpoint**: `POST /api/commercial-applications/<int:app_id>/generate`

**Process**:

1. Retrieves application by ID
2. Calls `CommercialApplicationGenerator.generate(application)`
3. Updates `application.generated_document_id` with document path
4. Saves to database
5. Returns JSON with success status and document path

### 3. Document Generator Service

Located: `app/services/document_generator.py`

**Class**: `CommercialApplicationGenerator`

**Methods**:

- `generate(application)`: Main entry point
  - Creates new Word document
  - Builds document based on application type
  - Saves to `instance/generated_documents/`
  - Returns file path

- `_build_contractor_with_location_doc(doc, form_data, application)`:
  - Builds comprehensive document with all 10 wizard steps
  - Formats sections with proper headings
  - Handles tables for revenue breakdown, claims, policies
  - Formats currency and percentages
  - Shows "Yes/No" for boolean fields

**Document Sections** (for Contractors WITH Business Location):

1. Business Information (Step 1)
   - Broker information
   - Customer/insured details
   - Postal address
   - Contact information
   - Credit consent
   - Policy information

2. Operations & Revenue (Step 2)
   - Operations description
   - Revenue breakdown table
   - Subcontracting details
   - Experience information

3. Location & Premises (Step 3)
   - Physical address
   - Construction details
   - Building updates
   - Fire protection
   - Crime protection
   - Occupancy details

4. Coverage Schedule (Step 4)
   - Property coverage
   - Multi-peril coverage (CEF, Tool Floater, Installation)
   - Business interruption
   - Equipment breakdown
   - Crime coverage
   - Cyber coverage
   - Legal expense
   - Liability coverage (CGL, Products/Ops, Tenant's Legal, etc.)

5. Employees (Step 5)
   - Employee counts
   - Payroll breakdown
   - WSIB information
   - Workers compensation claims
   - Safety program

6. Insurance History (Step 6)
   - Current/expiring policies table
   - Other policies table
   - Claims table (5 years)
   - Commercial insurance history
   - Lease agreements

7. Additional Parties (Step 8)
   - Mortgagees
   - Loss payees
   - Additional insureds (liability)

8. High Hazard Operations (Step 8)
   - 30 hazard operation checkboxes
   - Performed by others details

9. XCU & Special Exposures (Step 9)
   - Design exposure
   - XCU operations
   - USA operations
   - Foreign operations

10. Broker Recommendation
    - Recommendation status
    - Comments

## File Locations

### Input Template (Not used currently - we create new docs)

- `docs/commercialapplication/APPLICATION - Contractors (With Business Location).docx`
- `docs/commercialapplication/APPLICATION - Contractors (No Business Location).docx`
- `docs/commercialapplication/APPLICATION - Business Services.docx`

### Output Documents

- `instance/generated_documents/CommercialApp_{client_code}_{timestamp}.docx`
- Example: `CommercialApp_12345_20240115_143022.docx`

### Field Analysis

- `docs/commercialapplication/field_analysis.json`
  - Contains extracted form fields from Word templates
  - 579 fields for "With Business Location"
  - 333 fields for "No Business Location"

## Current Implementation Status

### ✅ Completed

- [x] Backend API endpoint for document generation
- [x] Document generator service class
- [x] Full document building for "Contractors With Business Location"
- [x] Frontend "Generate Document" button
- [x] Integration with wizard save functionality
- [x] Comprehensive field mapping from wizard to document
- [x] Proper formatting (headings, tables, currency, booleans)
- [x] Auto-save before generation

### 🚧 To-Do

- [ ] Add document download endpoint (GET /api/commercial-applications/<id>/download)
- [ ] Implement "Contractors No Location" document builder
- [ ] Implement "Business Services" document builder
- [ ] Add download link in frontend after generation
- [ ] Store document metadata in database (filename, size, generated_at)
- [ ] Add document preview functionality
- [ ] Implement template-based field filling (fill actual Word form fields)
- [ ] Validation before document generation
- [ ] Document regeneration (delete old, create new)
- [ ] Document versioning

## Testing

### Manual Test Steps

1. Start backend: `python run.py`
2. Start frontend: `cd frontend-new && npm run dev`
3. Navigate to a client
4. Create a new commercial application (Contractors WITH Business Location)
5. Fill in some fields across multiple steps
6. Click "Generate Document" button
7. Check success message
8. Verify document created in `instance/generated_documents/`
9. Open Word document and review content

### Test with Sample Data

```python
# In Python console
from models import CommercialApplication, db
from app.services.document_generator import CommercialApplicationGenerator

# Get an application
app = CommercialApplication.query.first()

# Generate document
generator = CommercialApplicationGenerator()
doc_path = generator.generate(app)
print(f"Document generated: {doc_path}")
```

## Dependencies

### Python (backend)

- `python-docx`: Word document creation and manipulation
- Listed in `requirements.txt`

### Vue (frontend)

- Vuetify 3: UI components for button and notifications
- Axios/API service: HTTP requests to backend

## Notes

### Why Create New Documents vs Fill Templates?

- Word form fields (FORMTEXT, FORMCHECKBOX) are complex to programmatically fill
- python-docx has limited support for legacy form fields
- Creating new documents gives us:
  - Full control over formatting
  - Easier maintenance
  - Better error handling
  - Cleaner output
  - No template corruption risk

### Future Enhancement: Template Filling

If we need to fill the actual templates in the future:

1. Extract field names from templates using `extract_word_fields.py`
2. Map wizard field names to template field names
3. Use `python-docx-template` or `docxtpl` library
4. Iterate through form fields and populate values
5. Handle checkboxes, dropdowns, and text fields separately

## Field Mapping Reference

```
Wizard Data Structure → Document Section
-------------------------------------------
formData.broker → BROKERAGE INFORMATION
formData.customer → CUSTOMER INFORMATION
formData.address → POSTAL ADDRESS
formData.contact → CONTACT INFORMATION
formData.credit_consent → CREDIT CONSENT
formData.policy → POLICY INFORMATION
formData.website → WEBSITE
formData.operations → OPERATIONS & REVENUE
formData.location.premises → LOCATION & PREMISES
formData.coverage → COVERAGE SCHEDULE
formData.employees → EMPLOYEES
formData.insurance_history → INSURANCE HISTORY
formData.mortgagees → MORTGAGEES
formData.loss_payees → LOSS PAYEES
formData.additional_insureds → ADDITIONAL INSUREDS
formData.high_hazard → HIGH HAZARD OPERATIONS
formData.xcu → XCU & SPECIAL EXPOSURES
```

## Error Handling

### Common Errors

1. **Template not found**: Check `docs/commercialapplication/` directory
2. **Permission denied**: Check write permissions on `instance/generated_documents/`
3. **Missing python-docx**: Run `pip install python-docx`
4. **Import error**: Check `app/services/__init__.py` exists
5. **Data serialization**: Ensure all form_data values are JSON-serializable

### Troubleshooting

- Check Flask logs for detailed error messages
- Verify application exists in database
- Ensure form_data is valid JSON
- Check file system permissions
- Verify output directory exists

## API Response Examples

### Success

```json
{
  "success": true,
  "document_path": "d:\\Insurance Client Management\\instance\\generated_documents\\CommercialApp_12345_20240115_143022.docx",
  "application_id": 1
}
```

### Error

```json
{
  "error": "Application not found",
  "application_id": 999
}
```

## Security Considerations

- Only authenticated users can generate documents
- Document files stored in instance/ directory (not publicly accessible)
- TODO: Add user authorization check (verify user owns the client)
- TODO: Add rate limiting to prevent abuse
- TODO: Add document access logs

## Performance

- Document generation takes ~1-2 seconds for typical application
- No significant database load (single query + update)
- File I/O is main bottleneck
- TODO: Consider async generation for large batches
- TODO: Add document generation queue for scalability

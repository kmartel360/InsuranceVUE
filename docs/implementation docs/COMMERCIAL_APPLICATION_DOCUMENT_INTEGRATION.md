# Commercial Application Document Integration

## Overview

The commercial application wizard is now fully integrated with the document management system. Generated application documents are automatically saved as `Document` records in the database with proper categorization and metadata.

## Changes Made

### 1. Document Category Creation

A new document category was created:

- **Name**: Commercial Application
- **Category Type**: client_document
- **Description**: Generated commercial insurance application documents
- **Requires Policy**: False (applications are created before policies)
- **Sort Order**: 10

Run the following script to ensure the category exists:

```bash
python scripts/database/ensure_commercial_app_category.py
```

### 2. Document Generator Updates

**File**: `app/services/document_generator.py`

**Changes**:

- Added imports for `Document`, `DocumentCategory`, and `db` models
- Added `_get_or_create_document_category()` method
- Modified `generate()` method to:
  - Accept `uploaded_by` parameter
  - Create `Document` record after generating file
  - Store metadata about application type and template used
  - Return both file path and document object
  - Link document to CommercialApplication via `generated_document_id`

**Example Usage**:

```python
generator = CommercialApplicationGenerator()
output_path, document = generator.generate(application, uploaded_by='john.doe')
```

### 3. API Endpoint Updates

**File**: `app/api/commercial_application.py`

#### Generate Document Endpoint

**POST** `/api/commercial-applications/<id>/generate`

**Request Body**:

```json
{
  "uploaded_by": "username" // Optional, defaults to 'system'
}
```

**Response**:

```json
{
  "success": true,
  "document_path": "/path/to/file.docx",
  "document": {
    "id": 123,
    "filename": "CommercialApp_CLI001_20260122_143025.docx",
    "stored_filename": "comm_app_45_20260122_143025.docx",
    "file_path": "instance/generated_documents/...",
    "file_size": 245678,
    "mime_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "uploaded_by": "john.doe",
    "uploaded_at": "2026-01-22",
    "document_type": "client",
    "client_customer_code": "CLI001",
    "document_category_id": 25,
    "notes": "Generated from Contractor with Location application",
    "metadata": {
      "application_id": 45,
      "application_type": "Contractor with Location",
      "generated_from": "commercial_application_wizard",
      "template_used": "APPLICATION - Contractors (With Business Location) TEMPLATE.docx"
    }
  },
  "message": "Document generated successfully"
}
```

#### Download Document Endpoint (NEW)

**GET** `/api/commercial-applications/<id>/download`

Downloads the generated document file.

**Response**: Binary file download with proper MIME type and filename

**Error Responses**:

- `404`: No document has been generated
- `404`: Document record not found
- `404`: Document file not found on disk

#### Get Application with Document

**GET** `/api/commercial-applications/<id>?include_document=true`

Returns application data including full document details when `include_document=true`.

### 4. Model Updates

**File**: `models.py`

Updated `CommercialApplication.to_dict()` method:

- Added `include_document` parameter
- When `True`, includes full document details in response

## Document Storage

### File System

Generated documents are stored in:

```
instance/generated_documents/CommercialApp_{client_code}_{timestamp}.docx
```

### Database Record

Each generated document creates a `Document` record with:

- **document_type**: `'client'`
- **document_category_id**: References "Commercial Application" category
- **client_customer_code**: Links to client
- **policy_id**: `NULL` (no policy yet)
- **metadata_json**: Contains application details

## Usage Examples

### Generate Document from Frontend

```javascript
const response = await fetch(`/api/commercial-applications/${applicationId}/generate`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ uploaded_by: currentUser.username }),
});

const result = await response.json();
console.log("Document ID:", result.document.id);
console.log("Download URL:", `/api/commercial-applications/${applicationId}/download`);
```

### Download Document

```javascript
// Direct download link
window.location.href = `/api/commercial-applications/${applicationId}/download`;

// Or with fetch for error handling
const response = await fetch(`/api/commercial-applications/${applicationId}/download`);
if (response.ok) {
  const blob = await response.blob();
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "commercial_application.docx";
  a.click();
}
```

### View Client's Application Documents

```javascript
// Get all documents for a client filtered by category
const response = await fetch(`/api/documents?client_code=${clientCode}&category_id=25`);
const documents = await response.json();
```

## Benefits

1. **Unified Document Management**: All generated applications appear in the client's document list alongside certificates, policies, and other documents.

2. **Full Audit Trail**: Track who generated each document and when, with metadata about application type and template used.

3. **Easy Retrieval**: Documents can be found through:
   - Client document list
   - Application record directly
   - Document management system filters

4. **Consistent Storage**: Uses the same document storage patterns as the rest of the system.

5. **Metadata Rich**: Each document stores details about which wizard and template was used for generation.

6. **Category Organization**: Documents are properly categorized for filtering and reporting.

## Migration Notes

### Existing Generated Documents

If you have applications that were generated before this integration:

- Old documents are still accessible via file path stored in `generated_document_id` (as string path)
- New generations will create proper `Document` records and update `generated_document_id` to reference the document ID (integer)
- Consider running a migration script to import existing files into the document system

### Field Type Change

The `CommercialApplication.generated_document_id` field changed semantic meaning:

- **Before**: String path to file (e.g., `/instance/generated_documents/file.docx`)
- **After**: Integer foreign key to `documents.id`

The field type in database was already Integer with proper foreign key, so no schema migration needed.

## API Reference Summary

| Endpoint                                                  | Method | Purpose                             |
| --------------------------------------------------------- | ------ | ----------------------------------- |
| `/api/commercial-applications/<id>/generate`              | POST   | Generate document                   |
| `/api/commercial-applications/<id>/download`              | GET    | Download document                   |
| `/api/commercial-applications/<id>?include_document=true` | GET    | Get app with doc details            |
| `/api/documents?client_code=X&category_id=25`             | GET    | List all commercial apps for client |

## Testing

Test the integration:

1. **Generate a document**:

   ```bash
   curl -X POST http://localhost:5000/api/commercial-applications/1/generate \
     -H "Content-Type: application/json" \
     -d '{"uploaded_by": "test_user"}'
   ```

2. **Download the document**:

   ```bash
   curl http://localhost:5000/api/commercial-applications/1/download \
     --output test_application.docx
   ```

3. **Verify in database**:
   ```python
   from models import Document, DocumentCategory

   category = DocumentCategory.query.filter_by(name='Commercial Application').first()
   docs = Document.query.filter_by(document_category_id=category.id).all()
   print(f"Found {len(docs)} commercial application documents")
   ```

## Future Enhancements

Potential improvements:

- Add versioning for regenerated applications
- PDF conversion option
- Email delivery directly from document record
- Bulk generation for multiple applications
- Template version tracking
- Document preview in UI

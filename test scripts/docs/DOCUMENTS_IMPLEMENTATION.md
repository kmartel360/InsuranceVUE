# Certificate & Document Management - Implementation Summary

## ✅ What's Been Implemented

### Backend Components

#### 1. Documents Blueprint (`app/documents.py`)

- **Complete certificate generation endpoints**:
  - Commercial Certificate of Liability
  - Auto Binder
  - Home Binder
  - Liability Slip
- **Document management endpoints**:
  - List client documents
  - Download documents (DOCX)
  - Download documents as PDF
  - Delete documents
- **Security features**:
  - Short-lived public download tokens
  - JWT authentication for management endpoints
  - HMAC-signed tokens with SECRET_KEY

#### 2. Export Utilities (`app/export_utils.py`)

- Contact resolution and flattening
- Filename sanitization
- Template selection
- Client name formatting
- Download URL generation
- PDF conversion (LibreOffice, python-docx, reportlab)

#### 3. Blueprint Registration

- Documents blueprint registered in `app/__init__.py`
- Routes available under `/api` prefix

### Frontend Components

#### 1. Certificates Page (`frontend-new/src/views/pages/certificates.vue`)

- **Generate New Certificate Section**:
  - Client selection with autocomplete
  - Policy selection filtered by client
  - Certificate type dropdown (4 types)
  - Optional certificate holder selection
  - Generate & download button

- **Recent Documents Section**:
  - Client-specific document list
  - Download as DOCX or PDF
  - Delete with confirmation
  - Refresh capability

- **All Documents Table**:
  - Searchable and sortable
  - Shows all documents across all clients
  - Pagination support
  - Action buttons (download DOCX/PDF, delete)

#### 2. API Service Updates (`frontend-new/src/services/api.js`)

- `certificateApi` with full CRUD operations
- `contactApi` for certificate holder management
- Proper error handling and response types

#### 3. Navigation

- Added "Certificates" menu item with icon
- Route registered: `/certificates`

### Database

- Uses existing `client_document` table
- No migrations needed

### Dependencies

- ✅ `docxtpl` - Template rendering
- ✅ `python-docx` - Document manipulation
- ✅ `reportlab` - PDF generation
- All added to `requirements.txt`

## 📋 What You Need to Do Next

### 1. Create Word Templates

Create `.docx` templates in the `docs/` directory:

- `certifcateofliability.docx` (or variants)
- `auto_binder.docx`
- `home_binder.docx`
- `liability_slip.docx`

See `docs/SAMPLE_TEMPLATES.md` for structure and `docs/README.md` for variable reference.

### 2. Test the System

1. Ensure backend is running: `python run.py`
2. Ensure frontend is running: `cd frontend-new && npm run dev`
3. Navigate to http://localhost:3000/certificates
4. Try generating a certificate for a test policy

### 3. Optional: Install LibreOffice

For high-quality PDF conversion:

- Download from https://www.libreoffice.org/
- Add `soffice.exe` to PATH
- System will automatically use it for PDF generation

## 🎯 How It Works

### Certificate Generation Flow:

1. User selects client, policy, and certificate type
2. Frontend calls `/api/terms/{id}/export/{type}` with optional payload
3. Backend loads policy and coverage data
4. Backend renders Word template with Jinja2 variables
5. Document saved to `instance/exported_certificates/{client_code}/`
6. Metadata saved to `client_document` table
7. Frontend receives download URL or file

### Document Management Flow:

1. Frontend loads documents via `/api/clients/{code}/documents`
2. Downloads use either:
   - Public token (short-lived, generated on export)
   - JWT authentication (for listing/management)
3. PDF conversion happens on-demand when requested
4. Deletes remove both file and database record

## 🔒 Security Features

- Public download tokens expire in 5 minutes
- HMAC-signed tokens prevent tampering
- JWT required for document management
- Filename sanitization prevents directory traversal
- Client-scoped document access

## 📊 API Endpoints Reference

### Certificate Generation (POST)

- `/api/terms/<id>/export/commercial_certificate`
- `/api/terms/<id>/export/auto_binder`
- `/api/terms/<id>/export/home_binder`
- `/api/terms/<id>/export/liability_slip`

**Request Body (optional)**:

```json
{
  "certificate_holder": { "id": 123 },
  "certificate_specific_description": "Additional details"
}
```

**Response**:

```json
{
  "doc_id": 789,
  "filename": "Commercial_Certificate_ClientName_PolicyNum_20260108.docx",
  "download_url": "http://host/api/clients/CLI001/documents/789?public_token=..."
}
```

### Document Management (GET)

- `/api/clients/<code>/documents` - List all
- `/api/clients/<code>/documents/<id>` - Download DOCX
- `/api/clients/<code>/documents/<id>/pdf` - Download PDF

### Document Management (DELETE)

- `/api/clients/<code>/documents/<id>`

## 🎨 Customization

### Template Variables

See `docs/README.md` for complete list. Common ones:

- `{{ client_name }}`, `{{ policy_number }}`
- `{{ general_aggregate }}`, `{{ each_occurrence }}`
- `{{ chk_claims_made }}` (shows ☑ or ☐)
- `{{ certificate_holder_name }}`
- `{{ description_of_operations }}`

### Adding New Certificate Types

1. Create template in `docs/`
2. Add endpoint in `app/documents.py`
3. Add to `certificateTypes` array in `certificates.vue`
4. Add to API service if needed

### Styling Templates

- Use Word's native formatting
- Tables, colors, fonts all supported
- Headers and footers work
- Images and logos can be embedded

## 🐛 Troubleshooting

| Issue                     | Solution                                           |
| ------------------------- | -------------------------------------------------- |
| "Template not found"      | Create .docx files in `docs/` directory            |
| "docxtpl not installed"   | Run `pip install docxtpl`                          |
| PDF conversion fails      | Install LibreOffice or check python-docx/reportlab |
| "Authentication required" | Ensure user is logged in                           |
| Variables not replacing   | Check template syntax: `{{ variable }}`            |
| Checkboxes show text      | Use exact variable names: `{{ chk_field_name }}`   |

## 📚 Documentation

- `CERTIFICATE_SETUP.md` - Complete setup guide
- `docs/README.md` - Template documentation
- `docs/SAMPLE_TEMPLATES.md` - Template examples

## ✨ Features Ready to Use

- ✅ 4 certificate types
- ✅ Template-based generation
- ✅ PDF conversion
- ✅ Document storage
- ✅ Search and filter
- ✅ Download management
- ✅ Certificate holder support
- ✅ Secure token-based downloads
- ✅ Full audit trail

The system is fully implemented and ready for testing once you add the Word templates!

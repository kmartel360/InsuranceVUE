# Certificate Generation Setup

## Overview

The system now includes comprehensive certificate and document generation capabilities using Word templates with variable substitution.

## Features Implemented

### Frontend (Certificates Page)

- **Location**: `/certificates` route
- **Generate New Certificate Section**:
  - Select client and policy
  - Choose certificate type (Commercial Certificate, Auto Binder, Home Binder, Liability Slip)
  - Optional certificate holder selection
  - Generate and download certificates

- **Recent Documents Section**:
  - View documents for selected client
  - Download as DOCX or PDF
  - Delete documents

- **All Documents Table**:
  - Searchable/sortable table of all documents
  - Actions: Download DOCX, Download PDF, Delete

### Backend API Endpoints

All endpoints are registered under `/api`:

#### Certificate Generation

- `POST /api/terms/<term_id>/export/commercial_certificate`
- `POST /api/terms/<term_id>/export/auto_binder`
- `POST /api/terms/<term_id>/export/home_binder`
- `POST /api/terms/<term_id>/export/liability_slip`
- `POST /api/terms/<term_id>/export/certificate` (alias for commercial_certificate)

#### Document Management

- `GET /api/clients/<customer_code>/documents` - List all documents for a client
- `GET /api/clients/<customer_code>/documents/<doc_id>` - Download document (DOCX)
- `GET /api/clients/<customer_code>/documents/<doc_id>/pdf` - Download document as PDF
- `DELETE /api/clients/<customer_code>/documents/<doc_id>` - Delete document

## Installation

### 1. Install Required Python Packages

```bash
# Activate virtual environment
.venv\Scripts\activate

# Install dependencies
pip install docxtpl python-docx reportlab
```

These are already added to `requirements.txt`.

### 2. Create Document Templates

Create Word (.docx) templates in the `docs/` directory with the following names:

#### Required Templates:

- **Commercial Certificate**: `certifcateofliability.docx` (or variants)
- **Auto Binder**: `auto_binder.docx`
- **Home Binder**: `home_binder.docx`
- **Liability Slip**: `liability_slip.docx`

#### Template Variables

Use Jinja2 syntax in your Word documents:

- `{{ client_name }}` - Client's name
- `{{ policy_number }}` - Policy number
- `{{ term_start_date }}` - Policy start date
- `{{ general_aggregate }}` - Coverage amounts
- `{{ chk_claims_made }}` - Checkboxes (☑ or ☐)
- And many more (see [docs/README.md](../docs/README.md))

### 3. Configure Storage Directory

The system automatically creates:

```
instance/
  exported_certificates/
    <customer_code>/
      <generated_files>.docx
```

Ensure the `instance/` directory has proper write permissions.

### 4. Optional: Install LibreOffice for PDF Conversion

For high-quality PDF conversion, install LibreOffice:

- **Windows**: Download from https://www.libreoffice.org/
- Ensure `soffice.exe` is in your PATH

Without LibreOffice, the system will use python-docx + reportlab for basic PDF generation.

## Database Schema

The system uses the existing `client_document` table:

```sql
CREATE TABLE client_document (
    id INTEGER PRIMARY KEY,
    client_customer_code VARCHAR(6) REFERENCES client(customer_code),
    policy_id INTEGER REFERENCES policy(id),
    filename VARCHAR(512) NOT NULL,
    original_filename VARCHAR(512),
    certificate_holder_name VARCHAR(256),
    certificate_holder_id VARCHAR(64),
    created_at DATETIME,
    updated_at DATETIME
);
```

## Usage

### Via UI (Certificates Page)

1. Navigate to **Certificates** in the sidebar
2. Select a client from the dropdown
3. Select a policy
4. Choose certificate type
5. (Optional) Select certificate holder
6. Click **Generate & Download**

### Via API

```python
import requests

# Generate commercial certificate
response = requests.post(
    'http://localhost:5000/api/terms/123/export/commercial_certificate',
    json={
        'certificate_holder': {'id': 456},
        'certificate_specific_description': 'Additional coverage details'
    },
    headers={'Accept': 'application/json'}
)

data = response.json()
# Returns: {'doc_id': 789, 'filename': '...', 'download_url': '...'}
```

## Testing

### 1. Test Certificate Generation

```bash
# Start the backend server
python run.py

# In another terminal, start frontend
cd frontend-new
npm run dev
```

Navigate to http://localhost:3000/certificates

### 2. Test API Endpoints

```bash
# List documents for a client
curl http://localhost:5000/api/clients/CLI001/documents

# Generate a certificate
curl -X POST http://localhost:5000/api/terms/1/export/commercial_certificate \
  -H "Content-Type: application/json" \
  -H "Accept: application/json"
```

## Troubleshooting

### Issue: "Template not found"

- **Solution**: Ensure Word templates exist in the `docs/` directory with correct filenames

### Issue: "docxtpl library is not installed"

- **Solution**: Run `pip install docxtpl`

### Issue: PDF conversion fails

- **Solution**: Install LibreOffice or ensure python-docx and reportlab are installed

### Issue: "Authentication required" errors

- **Solution**: Ensure you're logged in. The frontend handles authentication automatically.

### Issue: Files not saving

- **Solution**: Check `instance/exported_certificates/` directory permissions

## File Structure

```
Insurance Client Management/
├── app/
│   ├── documents.py           # Documents blueprint
│   ├── export_utils.py        # Helper functions
│   └── api/
│       └── contact.py         # Contact API (for certificate holders)
├── docs/                      # Word templates directory
│   ├── README.md             # Template documentation
│   ├── certifcateofliability.docx
│   ├── auto_binder.docx
│   ├── home_binder.docx
│   └── liability_slip.docx
├── frontend-new/
│   └── src/
│       └── views/
│           └── pages/
│               └── certificates.vue  # Certificates page
└── instance/
    └── exported_certificates/ # Generated documents storage
```

## Security Notes

- Document downloads support short-lived public tokens (5 minutes)
- Authenticated endpoints require valid JWT tokens
- Public tokens are HMAC-signed with the app's SECRET_KEY
- File paths are sanitized to prevent directory traversal

## Next Steps

1. Create your Word templates with proper variable placeholders
2. Test certificate generation with sample data
3. Customize templates to match your business requirements
4. Set up automated backups of the `instance/exported_certificates/` directory

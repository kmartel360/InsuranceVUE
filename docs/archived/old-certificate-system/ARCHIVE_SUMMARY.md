# Old Certificate System - Archive Summary

**Date Archived:** January 24, 2026  
**Reason:** Consolidated into unified template system with document_templates table

## What Was Archived

### Backend Files (app/)
- **documents.py** (1,095 lines)
  - 9 routes for old certificate generation:
    - `/terms/<term_id>/export/commercial`
    - `/terms/<term_id>/export/auto_binder`
    - `/terms/<term_id>/export/home_binder`
    - `/clients/<customer_code>/documents`
    - And 5 more endpoints
  
- **export_utils.py**
  - Old utility functions for certificate generation
  - Replaced by `app/utils/template_service.py`

### Frontend Files (frontend-new/src/)
- **views/pages/certificates.vue** (1,512 lines)
  - Old wizard-based certificate generation UI
  - Replaced by GenerateDocumentDialog component
  
- **views/pages/certificates - Copy.vue**
  - Backup copy of old certificate page
  
- **services/api.js** - Modified
  - Commented out `certificateApi.generate()` function
  - Kept `getClientDocuments()` and `downloadDocument()` (still used)

### Template Files (docs/)
- **certifcateofliability.docx**
- **auto_binder.docx**
- **home_binder.docx**
- **liability_slip.docx**

All templates have been uploaded to the new document_templates system.

## Changes to Active Code

### app/__init__.py
```python
# Line 48: Commented out import
# from .documents import documents_bp  # ARCHIVED: Old certificate system

# Line 54: Commented out blueprint registration
# app.register_blueprint(documents_bp)  # ARCHIVED: Old certificate system
```

### frontend-new/src/services/api.js
```javascript
// Lines 292-302: Commented out generate() function
// Use documentTemplateApi.generate() instead
```

## New System Features

The consolidated template system provides:

1. **Unified Generation**: All document types (certificates, binders, applications) use the same template engine
2. **Certificate Support**: Three metadata flags control certificate-specific features:
   - `show_coverages` - Display commercial coverage table
   - `show_certificate_holder` - Show certificate holder fields
   - `show_named_insured` - Show named insured fields
3. **PDF Output**: Platform-aware PDF conversion (docx2pdf on Windows, LibreOffice on Linux/Docker)
4. **Field Mapping**: Visual field mapper with support for nested JSON paths (3 levels deep)
5. **Checkbox Formatting**: Automatic Unicode checkbox symbols (☒/☐) for chk_ prefixed variables

## Restoration Instructions

If you need to restore the old system:

1. Copy files from `backend/` to `app/`
2. Copy files from `frontend/` to `frontend-new/src/views/pages/`
3. Uncomment lines in `app/__init__.py` (lines 48, 54)
4. Uncomment `certificateApi.generate()` in `frontend-new/src/services/api.js`
5. Restart Flask and frontend dev server

## Notes

- **No Database Migration Needed**: `ExportedCertificate` model was not in use
- **Old API Endpoints Removed**: `/terms/:id/export/:type` routes no longer exist
- **Testing Status**: Flask initialization tested successfully after archival
- **Total Lines Archived**: ~2,700 lines of code

## Related Documentation

- [CERTIFICATE_CLEANUP_PLAN.md](../../CERTIFICATE_CLEANUP_PLAN.md) - Original cleanup strategy
- [TEMPLATE_SYSTEM_TUTORIAL.md](../../TEMPLATE_SYSTEM_TUTORIAL.md) - New system documentation
- [COMMERCIAL_COVERAGE_FIELD_PATHS.md](../../COMMERCIAL_COVERAGE_FIELD_PATHS.md) - Field mapping reference

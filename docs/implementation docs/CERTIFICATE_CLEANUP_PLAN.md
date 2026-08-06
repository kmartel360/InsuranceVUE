# Certificate System Cleanup Plan

## Overview

Certificate generation has been **fully consolidated into the Document Template system**. The old separate certificate generation system (`documents.py` blueprint) is now redundant and can be removed.

---

## Current State Analysis

### ✅ **NEW SYSTEM (Keep - In Active Use)**

#### Backend

- **`app/api/template.py`** - Template-based document generation API
  - `POST /api/templates/<id>/generate` - Generates documents including certificates
  - `show_certificate_holder`, `show_named_insured`, `show_coverages` flags
  - Handles certificate_holder_id and named_insured_id parameters
  - **STATUS**: ✅ **KEEP** - Core template system

- **`app/utils/template_service.py`** - Template processing service
  - `generate_document()` - Universal document generation
  - `build_context()` - Resolves fields including certificate contacts
  - PDF conversion support
  - **STATUS**: ✅ **KEEP** - Core service

- **`app/utils/field_resolver.py`** - Database field resolution
  - Resolves certificate_holder and named_insured from Contact table
  - Handles JSON path navigation for CommercialCoverage
  - **STATUS**: ✅ **KEEP** - Core field mapping

- **`models.py` - DocumentTemplate model**
  - `show_certificate_holder`, `show_named_insured`, `show_coverages` columns
  - **STATUS**: ✅ **KEEP** - Core model

#### Frontend

- **`frontend-new/src/components/GenerateDocumentDialog.vue`** - Template-based generation UI
  - Multi-step wizard with certificate details step
  - Certificate holder and named insured selection
  - Commercial coverage display
  - **STATUS**: ✅ **KEEP** - Core component

- **`frontend-new/src/components/FieldMappingDialog.vue`** - Field mapping UI
  - VCombobox for JSON path input
  - Database field to template variable mapping
  - **STATUS**: ✅ **KEEP** - Core component

---

### ❌ **OLD SYSTEM (Remove - Obsolete)**

#### Backend - `app/documents.py` Blueprint (1095 lines)

**Purpose**: Old certificate generation system using hardcoded templates

**Routes to Remove**:

1. `POST /api/terms/<term_id>/export/commercial_certificate` (lines 80-348)
   - Generates commercial certificates using `certifcateofliability.docx`
   - Hardcoded field mappings
   - **Replaced by**: Template system with field mappings

2. `GET/POST /api/terms/<term_id>/export/certificate` (lines 351-354)
   - Generic certificate endpoint (redirects)
   - **Replaced by**: Template system

3. `POST /api/terms/<term_id>/export/auto_binder` (lines 357-510)
   - Generates auto binders using `auto_binder.docx`
   - Hardcoded template
   - **Replaced by**: Template system

4. `POST /api/terms/<term_id>/export/home_binder` (lines 513-666)
   - Generates home binders using `home_binder.docx`
   - Hardcoded template
   - **Replaced by**: Template system

5. `POST /api/terms/<term_id>/export/liability_slip` (lines 669-822)
   - Generates liability slips
   - **Replaced by**: Template system

6. `GET /api/clients/<customer_code>/documents` (lines 825-915)
   - Lists client documents from `exported_certificates` table
   - **Status**: Check if still used for document listing

7. `GET /api/clients/<customer_code>/documents/<doc_id>` (lines 918-960)
   - Downloads documents
   - **Status**: Check if still used

8. `DELETE /api/clients/<customer_code>/documents/<doc_id>` (lines 963-995)
   - Deletes documents
   - **Status**: Check if still used

9. Public download endpoints (lines 998-1095)
   - Token-based public downloads
   - **Status**: Check if still used

**Dependencies**:

- Uses `app/export_utils.py` - Utility functions for old system
- Uses `ExportedCertificate` model from `models.py`

**Impact**: 🔴 **HIGH** - Entire blueprint can be removed

---

#### Backend - `app/export_utils.py`

**Purpose**: Utility functions for old certificate generation

**Functions**:

- `resolve_contact_payload()` - Resolves contact from payload
- `flatten_contact_to_context()` - Flattens contact to template context
- `safe_filename_part()` - Sanitizes filenames
- `choose_template()` - Selects template based on type
- `make_download_url()` - Creates download URLs
- `format_client_name()` - Formats client names
- `convert_docx_to_pdf()` - Old PDF conversion (replaced)

**Status**: 🟡 **PARTIAL REMOVAL**

- Some functions may be used elsewhere
- PDF conversion replaced by `template_service.py`
- Check for other usages before removing

---

#### Frontend - Old Certificate UI

**Files to Remove**:

1. **`frontend-new/src/views/pages/certificates.vue`** (1512 lines)
   - Old certificate generation wizard
   - Hardcoded certificate types (commercial, auto, home)
   - Uses old `/api/terms/<id>/export/<type>` endpoints
   - **Replaced by**: GenerateDocumentDialog.vue with templates
   - **STATUS**: ❌ **REMOVE** - Obsolete UI

2. **`frontend-new/src/views/pages/certificates - Copy.vue`** (backup copy)
   - Backup of old certificate UI
   - **STATUS**: ❌ **REMOVE** - Backup file

**API Service Functions to Remove**:

3. **`frontend-new/src/services/api.js` - certificateApi object** (lines 291-325)
   ```javascript
   export const certificateApi = {
     generate(termId, type, payload) { ... },  // OLD: Remove
     getClientDocuments(customerCode) { ... },  // CHECK: May still be used
     downloadDocument(...) { ... },             // CHECK: May still be used
     downloadPDF(...) { ... },                  // CHECK: May still be used
     deleteDocument(...) { ... },               // CHECK: May still be used
     getContacts() { ... }                      // KEEP: Used by new system
   }
   ```
   - `generate()` - Uses old endpoints → **REMOVE**
   - Document CRUD functions - **CHECK** if used by document management
   - `getContacts()` - Used by new system → **KEEP**

---

#### Database Tables

**`ExportedCertificate` Model** (`models.py` lines ~800-850)

**Purpose**: Stored generated certificates from old system

**Columns**:

- `id`, `client_customer_code`, `policy_id`, `filename`
- `certificate_holder_name`, `certificate_holder_id`
- `file_path`, `file_size`, `mime_type`
- `created_at`, `created_by`

**Status**: 🟡 **EVALUATE**

- Check if any certificates still reference this table
- May need migration to `Document` table
- Or keep for historical records

**Recommendation**:

1. Check row count: `SELECT COUNT(*) FROM exported_certificate`
2. If data exists, migrate to `Document` table
3. Add migration script to copy records
4. Drop table after migration

---

#### Template Files in `/docs` and `/instance`

**Old Template Files to Archive**:

Located in `/docs`:

- ✅ `certifcateofliability.docx` - Old commercial certificate template
- ✅ `auto_binder.docx` - Old auto binder template
- ✅ `home_binder.docx` - Old home binder template
- ✅ `liability_slip.docx` - Old liability slip template

Located in `/instance`:

- ✅ `certifcateofliability.docx` - Duplicate
- ✅ `auto_binder.docx` - Duplicate
- ✅ `home_binder.docx` - Duplicate
- ✅ `liability_slip.docx` - Duplicate

**Status**: 🟡 **ARCHIVE** - Don't delete yet

- These templates should be uploaded to new template system
- After uploading, move to `/docs/backup/old-templates/`
- Keep as reference for field mapping

**Directories to Remove**:

- `/instance/exported_certificates/` - Old certificate storage
- `/docs/clientcertificates/` - Old certificate storage
- ⚠️ **IMPORTANT**: Migrate any files first!

---

## Cleanup Phases

### **Phase 1: Verification** ✅ (Do This First)

1. **Verify Template Upload**

   ```bash
   # Check if old templates are in new system
   SELECT name, category FROM document_template WHERE category LIKE '%certificate%' OR category LIKE '%binder%';
   ```

2. **Check API Usage**

   ```bash
   # Search for old endpoint usage in frontend
   cd frontend-new
   grep -r "/terms/.*/export/" src/
   ```

3. **Check ExportedCertificate Data**

   ```sql
   SELECT COUNT(*) FROM exported_certificate;
   SELECT * FROM exported_certificate ORDER BY created_at DESC LIMIT 5;
   ```

4. **Test New System**
   - Generate a commercial certificate via template system
   - Generate an auto binder via template system
   - Verify PDF conversion works
   - Verify certificate holder selection works

---

### **Phase 2: Frontend Cleanup** 🟨 (Safe to do now)

**Remove Files**:

```bash
cd frontend-new/src
rm views/pages/certificates.vue
rm "views/pages/certificates - Copy.vue"
```

**Update `api.js`**:

```javascript
// Remove certificateApi.generate() function
// Keep document CRUD if still used by document management
// Keep getContacts() - used by new system
```

**Update Routes** (if certificates.vue was routed):

- Remove route from `router/index.js`
- Update any navigation links

**Impact**: 🟢 **LOW RISK** - These files aren't used anymore

---

### **Phase 3: Backend Cleanup** 🟧 (Requires careful testing)

**Step 1: Create Data Migration**

Create migration script: `scripts/migration/migrate_exported_certificates.py`

```python
"""
Migrate ExportedCertificate records to Document table
"""
from models import db, ExportedCertificate, Document, DocumentCategory

def migrate():
    # Get or create category
    category = DocumentCategory.query.filter_by(name='CERTIFICATE').first()

    # Migrate records
    certs = ExportedCertificate.query.all()
    for cert in certs:
        doc = Document(
            client_customer_code=cert.client_customer_code,
            policy_id=cert.policy_id,
            document_category_id=category.id,
            document_type='client',
            filename=cert.filename,
            stored_filename=cert.filename,
            file_path=cert.file_path,
            file_size=cert.file_size,
            mime_type=cert.mime_type,
            uploaded_by=cert.created_by,
            uploaded_at=cert.created_at.date(),
            metadata_json=json.dumps({
                'migrated_from': 'exported_certificate',
                'certificate_holder_name': cert.certificate_holder_name,
                'certificate_holder_id': cert.certificate_holder_id
            })
        )
        db.session.add(doc)

    db.session.commit()
    print(f"Migrated {len(certs)} certificates")
```

**Step 2: Remove documents.py Blueprint**

1. Comment out blueprint registration in `app/__init__.py`:

   ```python
   # from .documents import documents_bp
   # app.register_blueprint(documents_bp)
   ```

2. Test application - ensure no errors

3. Delete file:
   ```bash
   rm app/documents.py
   ```

**Step 3: Remove export_utils.py** (Check dependencies first!)

```bash
# Check if other files use export_utils
grep -r "from.*export_utils import\|import.*export_utils" app/
```

If only used by documents.py:

```bash
rm app/export_utils.py
```

**Step 4: Drop ExportedCertificate Model**

After data migration:

```python
# Create Alembic migration
flask db revision -m "Remove exported_certificate table"

# In migration file:
def upgrade():
    op.drop_table('exported_certificate')

def downgrade():
    # Recreate table structure if needed
    pass
```

**Impact**: 🟡 **MEDIUM RISK** - Test thoroughly in dev first

---

### **Phase 4: File System Cleanup** 🟦 (After Phase 3)

**Archive Old Templates**:

```bash
mkdir -p docs/backup/old-templates
mv docs/certifcateofliability.docx docs/backup/old-templates/
mv docs/auto_binder.docx docs/backup/old-templates/
mv docs/home_binder.docx docs/backup/old-templates/
mv docs/liability_slip.docx docs/backup/old-templates/

mv instance/certifcateofliability.docx docs/backup/old-templates/
mv instance/auto_binder.docx docs/backup/old-templates/
mv instance/home_binder.docx docs/backup/old-templates/
mv instance/liability_slip.docx docs/backup/old-templates/
```

**Archive Old Certificate Storage** (after verifying migration):

```bash
# If exported_certificates has files
mkdir -p docs/backup/old-exports
mv instance/exported_certificates/* docs/backup/old-exports/ 2>/dev/null || true
mv docs/clientcertificates/* docs/backup/old-exports/ 2>/dev/null || true

# After confirming backup
rmdir instance/exported_certificates
rmdir docs/clientcertificates
```

**Impact**: 🟢 **LOW RISK** - Just moving files

---

## Testing Checklist

Before removing any code, verify:

### ✅ **Template System Tests**

- [ ] Upload certificate template via UI
- [ ] Configure field mappings for certificate
- [ ] Set show_certificate_holder = true
- [ ] Generate certificate with certificate holder
- [ ] Verify PDF generation works
- [ ] Check document appears in document list
- [ ] Download generated certificate

### ✅ **Data Migration Tests**

- [ ] Run migration script in dev
- [ ] Verify all records migrated
- [ ] Check file paths still valid
- [ ] Verify metadata preserved
- [ ] Test document downloads after migration

### ✅ **Backend Tests**

- [ ] Remove documents_bp from **init**.py
- [ ] Start application - no import errors
- [ ] Test template generation API
- [ ] Check logs for errors
- [ ] Verify no 404s in frontend

### ✅ **Frontend Tests**

- [ ] Remove old certificate pages
- [ ] Check router for broken routes
- [ ] Test document generation via templates
- [ ] Verify no console errors
- [ ] Test all document CRUD operations

---

## Rollback Plan

If issues arise:

1. **Rollback Phase 2 (Frontend)**:

   ```bash
   git checkout HEAD -- frontend-new/src/views/pages/certificates.vue
   git checkout HEAD -- frontend-new/src/services/api.js
   ```

2. **Rollback Phase 3 (Backend)**:

   ```bash
   git checkout HEAD -- app/__init__.py
   git checkout HEAD -- app/documents.py
   git checkout HEAD -- app/export_utils.py
   ```

3. **Rollback Database**:
   ```bash
   flask db downgrade
   ```

---

## Estimated Effort

- **Phase 1 (Verification)**: 2-3 hours
- **Phase 2 (Frontend)**: 1 hour
- **Phase 3 (Backend)**: 3-4 hours (including migration)
- **Phase 4 (Files)**: 30 minutes
- **Testing**: 2-3 hours

**Total**: ~10-12 hours

---

## Benefits After Cleanup

1. **Code Reduction**: Remove ~1500+ lines of obsolete code
2. **Maintainability**: Single system for all document generation
3. **Flexibility**: Templates easily customizable via UI
4. **Consistency**: All documents use same generation pipeline
5. **Clarity**: No confusion about which system to use

---

## Next Steps

1. **Review this plan** with team
2. **Create backup** of current state
3. **Execute Phase 1** (Verification)
4. **Get approval** for Phase 2-4
5. **Execute cleanup** in phases
6. **Monitor production** after each phase
7. **Document lessons learned**

---

## Questions to Answer Before Proceeding

1. ❓ Are there any certificates still being generated via old system?
2. ❓ Are old certificate templates already uploaded to new system?
3. ❓ How many records in `exported_certificate` table?
4. ❓ Are any external systems calling old API endpoints?
5. ❓ Is there user documentation referencing old system?
6. ❓ Are there automated tests covering old endpoints?

**Answer these questions before starting Phase 2+**

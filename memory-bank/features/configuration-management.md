# Configuration Management System - Memory Bank

**Status**: Phase 1, 2 & 3 Complete | Phase 4-5 Pending  
**Last Updated**: January 16, 2026

## Quick Reference

### What Is It?

Centralized configuration management system that eliminates hardcoded values throughout the application. All settings stored in database with type-safe conversion, in-memory caching, and admin UI management (coming in Phase 3).

### Why It Exists

**Problem Solved**:

- Hardcoded certificate category names caused issues when IDs changed between environments
- Document storage paths hardcoded in multiple files
- Template file locations not configurable
- Pagination defaults scattered across codebase
- No way to change settings without code deployment

**Key Benefit**: Production environments can have different settings without code changes.

---

## Architecture Overview

### Three-Layer Design

1. **Database Layer** (`system_settings` table)
   - Persistent storage for all configuration
   - Indexed on key and category for fast lookups

2. **Service Layer** (`SettingsService`)
   - In-memory caching (614x faster than DB)
   - Type conversion (string ↔ int/float/bool/json)
   - Bulk operations support

3. **Application Layer** (usage in code)
   - Replace hardcoded values with `SettingsService.get()`
   - Fallback to defaults if setting not found

---

## Database Schema

### system_settings Table

```sql
CREATE TABLE system_settings (
    id INTEGER PRIMARY KEY,
    key VARCHAR(128) NOT NULL UNIQUE,
    value TEXT,
    value_type VARCHAR(32) NOT NULL,  -- string, int, float, bool, json
    category VARCHAR(64) NOT NULL,
    description VARCHAR(512),
    is_editable BOOLEAN DEFAULT 1 NOT NULL,
    created_at DATETIME,
    updated_at DATETIME
);

CREATE INDEX ix_system_settings_key ON system_settings(key);
CREATE INDEX ix_system_settings_category ON system_settings(category);
```

### Seeded Settings (30 total)

**Documents Category (5)**

- `storage_base_path` = 'docs'
- `client_documents_folder` = 'clientdocuments'
- `certificates_folder` = 'clientcertificates'
- `max_file_size_mb` = 50
- `template_base_path` = 'docs'

**Certificates Category (11)**

- `commercial_certificate_category_name` = 'COMMERCIAL CERTIFICATE'
- `auto_binder_category_name` = 'AUTO BINDER'
- `home_binder_category_name` = 'HOME BINDER'
- `liability_slip_category_name` = 'LIABILITY SLIP'
- `commercial_certificate_template` = 'certifcateofliability.docx'
- `auto_binder_template` = 'auto_binder.docx'
- `home_binder_template` = 'home_binder.docx'
- `liability_slip_template` = 'liability_slip.docx'
- `enable_pdf_conversion` = true
- `certificate_token_ttl_hours` = 24
- `auto_categorize_certificates` = true

**System Category (8)**

- `admin_role_name` = 'admin' (NOT editable via UI)
- `default_timezone` = 'America/Vancouver'
- `date_format` = '%Y-%m-%d'
- `datetime_format` = '%Y-%m-%d %H:%M:%S'
- `company_name` = 'Insurance Management System'
- `support_email` = 'support@example.com'
- `default_language` = 'en'
- `session_timeout_minutes` = 1440

**Pagination Category (4)**

- `default_page_size` = 50
- `max_page_size` = 500
- `default_sort_order` = 'asc'
- `enable_infinite_scroll` = false

**Categories Category (2)**

- `default_category_type` = 'client_document'
- `require_policy_for_client_docs` = true

---

## Implementation

### SystemSettings Model (models.py)

```python
class SystemSettings(db.Model):
    """Application-wide configuration settings."""
    __tablename__ = 'system_settings'

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(128), unique=True, nullable=False, index=True)
    value = db.Column(db.Text, nullable=True)
    value_type = db.Column(db.String(32), nullable=False)
    category = db.Column(db.String(64), nullable=False, index=True)
    description = db.Column(db.String(512), nullable=True)
    is_editable = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow)

    def get_typed_value(self):
        """Convert stored string to appropriate Python type."""
        if self.value is None:
            return None
        if self.value_type == 'int':
            return int(self.value)
        elif self.value_type == 'float':
            return float(self.value)
        elif self.value_type == 'bool':
            return self.value.lower() in ('true', '1', 'yes')
        elif self.value_type == 'json':
            import json
            return json.loads(self.value)
        return self.value

    def set_typed_value(self, val):
        """Convert Python value to string for storage."""
        if val is None:
            self.value = None
        elif self.value_type == 'json':
            import json
            self.value = json.dumps(val)
        else:
            self.value = str(val)
```

### SettingsService (app/utils/settings_service.py)

**Core Methods**:

```python
class SettingsService:
    _cache = {}  # In-memory cache

    @classmethod
    def get(cls, key, default=None, category=None):
        """Get setting value with caching."""
        # Check cache first → 614x faster!
        # Fall back to database query
        # Cache result for next time
        # Return default if not found

    @classmethod
    def set(cls, key, value, value_type='string', category='general',
            description=None, is_editable=True):
        """Create or update setting."""
        # Update existing or create new
        # Clear cache for this key
        # Commit to database

    @classmethod
    def get_category(cls, category):
        """Get all settings in a category as dict."""
        # Returns: {key: typed_value, ...}

    @classmethod
    def get_all(cls, include_non_editable=True):
        """Get all settings grouped by category."""
        # Returns: {category: {key: value, ...}, ...}

    @classmethod
    def clear_cache(cls):
        """Manually clear all cached settings."""

    @classmethod
    def bulk_set(cls, settings_dict, category=None):
        """Efficiently set multiple settings at once."""
```

**Performance**:

- First access: ~3.7ms (database query)
- Cached access: ~0.006ms (614x faster!)
- Cache invalidated on update/set operations

---

## Usage Patterns

### Reading Settings

```python
from app.utils.settings_service import SettingsService

# Basic usage with default
max_size = SettingsService.get('max_file_size_mb', default=50, category='documents')

# Certificate category name (replaces hardcoded 'AUTO BINDER')
cat_name = SettingsService.get('auto_binder_category_name', category='certificates')

# Boolean value (properly typed)
pdf_enabled = SettingsService.get('enable_pdf_conversion', category='certificates')
# Returns: True (bool, not string "true")

# Get all settings in category
cert_settings = SettingsService.get_category('certificates')
# Returns: {'commercial_certificate_category_name': 'COMMERCIAL CERTIFICATE', ...}
```

### Updating Settings

```python
# Single update
SettingsService.set(
    key='max_file_size_mb',
    value=100,
    value_type='int',
    category='documents',
    description='Maximum upload size in MB'
)

# Bulk update
SettingsService.bulk_set({
    'company_name': 'Acme Insurance',
    'support_email': 'help@acme.com'
}, category='system')
```

### Migration Pattern

```python
# OLD (hardcoded):
docs_dir = os.path.join(base_docs, "clientcertificates", client_code)
category = DocumentCategory.query.filter_by(name='AUTO BINDER').first()

# NEW (configurable):
from app.utils.settings_service import SettingsService

certs_folder = SettingsService.get('certificates_folder', 'clientcertificates', 'documents')
docs_dir = os.path.join(base_docs, certs_folder, client_code)

cat_name = SettingsService.get('auto_binder_category_name', 'AUTO BINDER', 'certificates')
category = DocumentCategory.query.filter_by(name=cat_name).first()
```

---

## Implementation Phases

### ✅ Phase 1: Database & Core Infrastructure (COMPLETE)

**Time**: 2-3 hours  
**Deliverables**:

- SystemSettings model in models.py
- SettingsService with caching in app/utils/settings_service.py
- Migration with 30 seeded settings
- Indexes on key and category
- Test scripts verifying functionality

**Results**:

- ✅ All 30 settings seeded successfully
- ✅ 614x cache performance improvement verified
- ✅ Type conversion working (bool, int, float, string, json)
- ✅ Bulk operations functional

### ✅ Phase 2: Certificate System Refactoring (COMPLETE)

**Time**: 3-4 hours (actual: 2 hours)  
**Goal**: Replace all hardcoded certificate values with SettingsService  
**Completed**: January 16, 2026

**Files Updated**:

- `app/documents.py` (4 certificate generation functions)
  - ✅ export_commercial_certificate()
  - ✅ export_auto_binder()
  - ✅ export_home_binder()
  - ✅ export_liability_slip()

**Changes Made**:

```python
# OLD (hardcoded):
category = DocumentCategory.query.filter_by(name='COMMERCIAL CERTIFICATE').first()
base_docs = os.path.join(current_app.root_path, "..", "docs")
docs_dir = os.path.join(base_docs, "clientcertificates", client_code)

# NEW (configurable):
cat_name = SettingsService.get('commercial_certificate_category_name',
                                'COMMERCIAL CERTIFICATE', 'certificates')
category = DocumentCategory.query.filter_by(name=cat_name).first()
storage_base = SettingsService.get('storage_base_path', 'docs', 'documents')
certs_folder = SettingsService.get('certificates_folder', 'clientcertificates', 'documents')
base_docs = os.path.join(current_app.root_path, "..", storage_base)
docs_dir = os.path.join(base_docs, certs_folder, client_code)
```

**Updated**:

- ✅ Template path resolution (uses `template_base_path` + `commercial_certificate_template` settings)
- ✅ Storage folder paths (uses `storage_base_path` + `certificates_folder` settings)
- ✅ Category names (all 4 certificate types use `*_category_name` settings)

**Testing**:

- Created `test_certificate_refactoring.py` with 5 test suites
- ✅ All required settings exist in database
- ✅ SettingsService retrieval works for all certificate types
- ✅ Cache performance: 153x faster (0.292ms → 0.002ms)
- ✅ Fallback defaults work correctly
- ✅ No hardcoded category names remain
- ✅ All 4 certificate functions verified to use SettingsService

**Impact**:

- Certificate categories can now be renamed per environment
- Storage paths configurable without code changes
- Template files can be swapped via settings
- Backward compatible (defaults in place)

### ✅ Phase 3: System Settings Admin UI (COMPLETE)

**Time**: 4-5 hours (actual: 3 hours)  
**Goal**: Web interface for managing settings without code changes  
**Completed**: January 16, 2026

**Backend** (`app/api/system_settings.py`):

- ✅ GET /system-settings - List all settings or filter by category
- ✅ GET /system-settings/:id - Get single setting
- ✅ PUT /system-settings/:id - Update setting value with validation
- ✅ POST /system-settings/cache/clear - Manual cache invalidation
- ✅ GET /system-settings/categories - Get category list with counts
- ✅ Admin-only permission checks
- ✅ Audit logging for changes
- ✅ Type validation (string, int, float, bool, json)
- ✅ Read-only setting protection

**Frontend** (`frontend-new/src/views/pages/admin/SystemSettings.vue`):

- ✅ Tabbed interface (All, Documents, Certificates, System, Pagination, Categories)
- ✅ Real-time search/filter by key, value, description
- ✅ Data table with sortable columns
- ✅ Edit dialog with type-appropriate inputs:
  - String: Text field
  - Int/Float: Number field
  - Bool: Checkbox
  - JSON: Textarea with validation
- ✅ Read-only badge for non-editable settings
- ✅ Color-coded chips for types and categories
- ✅ Clear cache button
- ✅ Tooltips for long values
- ✅ Success/error snackbar notifications

**Service Layer** (`frontend-new/src/services/systemSettingsApi.js`):

- ✅ Complete API wrapper with all endpoints
- ✅ Authentication headers
- ✅ Query parameter building
- ✅ Error handling

**Routes** (`frontend-new/src/plugins/router/routes.js`):

- ✅ /admin/system-settings route configured
- ✅ Route accessible to admin users

**Testing**:

- Created `test_system_settings_api.py` with 9 test cases
- ✅ All endpoints tested and working
- ✅ Permission checks verified (admin-only)
- ✅ Update validation working (type conversion, editable flag)
- ✅ Cache invalidation working
- ✅ Search/filter working
- ✅ Audit logging integrated
- ✅ 34 settings manageable via UI

**Test Results**:

```
✓ GET /api/system-settings (all) - 34 settings in 6 categories
✓ GET /api/system-settings?category=certificates - 11 settings
✓ GET /api/system-settings/<id> - Single setting retrieval
✓ PUT /api/system-settings/<id> - Update with type validation
✓ Non-editable setting rejection (403 Forbidden)
✓ POST /api/system-settings/cache/clear - Cache cleared
✓ GET /api/system-settings/categories - 6 categories with counts
✓ Search functionality - 6 results for "certificate"
✓ Unauthenticated request rejection (401 Unauthorized)
```

**Impact**:

- Admins can now modify all editable settings via web UI
- No database access needed for configuration changes
- Immediate cache invalidation ensures changes take effect
- Type validation prevents invalid values
- Audit trail tracks all changes
- Production-ready configuration management
- Edit dialog with type-appropriate input:
  - String: Text field
  - Int/Float: Number field
  - Bool: Checkbox
  - JSON: Code editor
- Read-only badge for non-editable settings
- Save/cancel with confirmation

### ⏳ Phase 4: User Management Admin UI

**Time**: 4-5 hours  
**Goal**: Manage users, roles, passwords via admin interface

**Backend** (`app/api/users.py` or enhancement):

- List users with pagination
- Create/update user
- Enable/disable user
- Reset password
- Assign/remove roles

**Frontend** (`frontend-new/src/views/pages/admin/users.vue`):

- User list with search
- Create user dialog
- Edit user (email, username, roles, active status)
- Reset password action
- Delete confirmation
- Role badges with colors

### ⏳ Phase 5: Navigation & Permissions

**Time**: 1-2 hours  
**Goal**: Wire up admin pages and secure with role checks

**Updates**:

- Add "Administration" section to nav
- Routes for system-settings and users pages
- Admin role guard on routes
- Backend permission checks

---

## Testing

### Automated Tests

```bash
# Test settings model and service
python test_system_settings.py

# Test caching performance
python test_settings_caching.py

# Verify database structure
python verify_system_settings_db.py
```

### Manual Testing

```python
from app import create_app
from app.utils.settings_service import SettingsService

app = create_app()
with app.app_context():
    # Test retrieval
    value = SettingsService.get('commercial_certificate_category_name',
                                 category='certificates')
    print(f"Category name: {value}")

    # Test type conversion
    is_bool = SettingsService.get('enable_pdf_conversion', category='certificates')
    print(f"PDF conversion: {is_bool} (type: {type(is_bool)})")

    # Test update
    SettingsService.set('test_key', 'test_value', category='test')
    print(f"Test value: {SettingsService.get('test_key', category='test')}")
```

---

## Migration Strategy

### Production Deployment Checklist

1. **Pre-Deployment**:
   - ✅ Backup database
   - ✅ Review all seeded settings values
   - ✅ Test migration on staging environment
   - ✅ Verify backward compatibility (defaults in place)

2. **Deployment**:
   - Run migration: `flask db upgrade add_system_settings`
   - Verify 30 settings created: `SELECT COUNT(*) FROM system_settings`
   - Check indexes: `PRAGMA index_list('system_settings')`

3. **Post-Deployment**:
   - Customize production settings via database
   - Verify certificate generation still works
   - Test document upload/download
   - Check cache performance in logs

4. **Validation**:
   ```sql
   -- Verify category names match existing categories
   SELECT ss.value, dc.name, dc.id
   FROM system_settings ss
   LEFT JOIN document_categories dc ON ss.value = dc.name
   WHERE ss.category = 'certificates'
   AND ss.key LIKE '%_category_name'
   ```

### Rollback Plan

If issues arise:

```bash
# Rollback migration
flask db downgrade add_document_system

# Application continues working (uses hardcoded fallbacks)
```

---

## Best Practices

### When Adding New Settings

1. Choose appropriate `value_type` (string, int, float, bool, json)
2. Provide clear `description` (shows in admin UI)
3. Set `is_editable=False` for system-critical settings
4. Use descriptive `key` names (lowercase with underscores)
5. Group related settings under same `category`
6. Always provide default in `SettingsService.get()` calls

### When Using Settings in Code

```python
# ✅ GOOD: Provides default fallback
docs_folder = SettingsService.get('certificates_folder',
                                   'clientcertificates',
                                   'documents')

# ❌ BAD: No fallback, will return None if missing
docs_folder = SettingsService.get('certificates_folder')

# ✅ GOOD: Type will be automatically converted
page_size = SettingsService.get('default_page_size', 50, 'pagination')
# Returns: 50 (int)

# ❌ BAD: Hardcoded value bypasses configuration
page_size = 50
```

### Security Considerations

- Mark sensitive settings as `is_editable=False`
- Never store passwords in settings (use environment variables)
- Validate setting values before save (especially paths)
- Log setting changes for audit trail
- Restrict admin UI to users with admin role

---

## Future Enhancements

### Environment-Specific Overrides

Allow settings to vary by environment:

```python
class SystemSettingsOverride(db.Model):
    setting_id = db.Column(db.Integer, db.ForeignKey('system_settings.id'))
    environment = db.Column(db.String(32))  # dev, staging, production
    value = db.Column(db.Text)
```

### Setting Validation Rules

Add constraints to prevent invalid values:

```python
validation_rule = db.Column(db.String(256))
# Examples: "regex:^[0-9]+$", "range:1-100", "enum:asc,desc"
```

### Audit History

Track all setting changes:

```python
class SystemSettingsHistory(db.Model):
    setting_id = db.Column(db.Integer, db.ForeignKey('system_settings.id'))
    old_value = db.Column(db.Text)
    new_value = db.Column(db.Text)
    changed_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    changed_at = db.Column(db.DateTime, default=datetime.utcnow)
```

### Import/Export

Bulk operations for backups and environment cloning:

- Export all settings to JSON
- Import settings from JSON
- Template configurations for quick setup

---

## Success Metrics

✅ **Phase 1 Complete**:

- SystemSettings model created with full type conversion
- SettingsService implemented with 614x cache performance
- Migration seeded 30 settings across 5 categories
- All tests passing (settings, caching, database structure)
- Zero syntax errors in any files

**System is ready for Phase 2: Certificate refactoring to use settings!**

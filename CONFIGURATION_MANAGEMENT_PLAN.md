# Configuration Management Plan
## Addressing Hardcoded Values Across the System

### Executive Summary
The application currently has multiple hardcoded values scattered throughout the codebase that create deployment challenges, reduce flexibility, and pose risks when moving between environments (dev/staging/production). This plan identifies all hardcoded values and proposes a comprehensive configuration management solution.

---

## 1. Identified Hardcoded Values

### 1.1 Certificate System
**Location:** `app/documents.py` (Lines 285, 443, 621, 753)
**Issue:** Certificate category names hardcoded
```python
category = DocumentCategory.query.filter_by(name='COMMERCIAL CERTIFICATE').first()
category = DocumentCategory.query.filter_by(name='AUTO BINDER').first()
category = DocumentCategory.query.filter_by(name='HOME BINDER').first()
category = DocumentCategory.query.filter_by(name='LIABILITY SLIP').first()
```
**Risk:** If category names change or IDs differ between environments, certificates won't be categorized correctly

### 1.2 Document Storage Paths
**Location:** Multiple files
- `app/documents.py`: Lines 272, 430, 593, 740 - `clientcertificates` folder hardcoded
- `app/utils/document_service.py`: Line 94 - `clientdocuments` folder hardcoded
- `app/export_utils.py`: Template paths hardcoded

**Current Structure:**
```python
docs_dir = os.path.join(base_docs, "clientcertificates", str(client_code))
docs_dir = os.path.join(base_docs, "clientdocuments", customer_code, policy_folder)
```
**Risk:** Cannot easily relocate document storage without code changes

### 1.3 Template File Locations
**Location:** `app/documents.py` and `app/export_utils.py`
**Issue:** Template paths relative to `docs/` folder
```python
template_path = choose_template(template_dir, [
    "certifcateofliability.docx",
    "commercial_certificate.docx"
])
```
**Templates Found:**
- `docs/auto_binder.docx`
- `docs/certifcateofliability.docx`
- `docs/home_binder.docx`
- `docs/liability_slip.docx`

**Risk:** Cannot customize templates per environment or client

### 1.4 User Role Management
**Location:** `app/__init__.py` (Lines 116-131)
**Issue:** Admin role name hardcoded as 'admin'
```python
admin_role = app_models.Role.query.filter_by(name='admin').first()
if not admin_role:
    admin_role = app_models.Role(name='admin', description='Administrator')
```
**Risk:** No flexibility for custom roles or permission structures

### 1.5 Default Values
**Location:** Various files
- `app/utils/pagination.py`: `max_limit=500, default_limit=50` hardcoded
- `app/config.py`: `SESSION_TYPE`, `SESSION_PERMANENT`, date formats
- Category types: `'client_document'`, `'tax_document'`, `'general'` hardcoded in migrations

### 1.6 Email Templates
**Location:** `migrations/versions/f5df03c72667_add_email_template_table.py`
**Issue:** System email templates inserted via migration
**Risk:** Cannot update templates without new migration

### 1.7 Commission Rates
**Location:** `models.py` (Lines 9-16)
**Issue:** Policy commission rates hardcoded in dict and model
```python
Policy_Type = {
    "Auto Insurance": Decimal("0.125"),
    "Home Insurance": Decimal("0.20"),
    "Commercial Insurance": Decimal("0.20"),
}
```

### 1.8 Insurance Company Fallbacks
**Location:** `app/api/commercial_coverage.py` (Line 99)
**Issue:** Auto-creates insurance companies by name lookup
```python
existing_company = models.InsuranceCompany.query.filter_by(name=company_name).first()
```

---

## 2. Proposed Solution Architecture

### 2.1 System Settings Model
Create a new `SystemSettings` table to store application-wide configuration:

```python
class SystemSettings(db.Model):
    """Application-wide configuration settings."""
    __tablename__ = 'system_settings'
    
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(128), unique=True, nullable=False, index=True)
    value = db.Column(db.Text, nullable=True)
    value_type = db.Column(db.String(32), nullable=False)  # string, int, float, bool, json
    category = db.Column(db.String(64), nullable=False, index=True)  # documents, certificates, system, etc.
    description = db.Column(db.String(512), nullable=True)
    is_editable = db.Column(db.Boolean, default=True)  # Some settings shouldn't be changed via UI
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def get_typed_value(self):
        """Convert stored value to appropriate Python type."""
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

### 2.2 Settings Service Layer
Create `app/utils/settings_service.py`:

```python
"""
Service for managing system settings with caching.
"""
from functools import lru_cache
from models import db, SystemSettings

class SettingsService:
    """Service for retrieving and managing system settings."""
    
    # Cache settings in memory for performance
    _cache = {}
    
    @classmethod
    def get(cls, key, default=None, category=None):
        """Get a setting value by key."""
        cache_key = f"{category}:{key}" if category else key
        
        # Check memory cache first
        if cache_key in cls._cache:
            return cls._cache[cache_key]
        
        # Query database
        query = SystemSettings.query.filter_by(key=key)
        if category:
            query = query.filter_by(category=category)
        
        setting = query.first()
        if setting:
            value = setting.get_typed_value()
            cls._cache[cache_key] = value
            return value
        
        return default
    
    @classmethod
    def set(cls, key, value, value_type='string', category='general', description=None):
        """Set or update a setting value."""
        setting = SystemSettings.query.filter_by(key=key).first()
        if setting:
            setting.set_typed_value(value)
            setting.updated_at = datetime.utcnow()
        else:
            setting = SystemSettings(
                key=key,
                value_type=value_type,
                category=category,
                description=description
            )
            setting.set_typed_value(value)
            db.session.add(setting)
        
        db.session.commit()
        
        # Clear cache
        cache_key = f"{category}:{key}" if category else key
        cls._cache.pop(cache_key, None)
        
        return setting
    
    @classmethod
    def get_category(cls, category):
        """Get all settings in a category."""
        settings = SystemSettings.query.filter_by(category=category).all()
        return {s.key: s.get_typed_value() for s in settings}
    
    @classmethod
    def clear_cache(cls):
        """Clear the settings cache."""
        cls._cache.clear()
```

### 2.3 Default Settings Configuration

#### Category: `documents`
```python
{
    'storage_base_path': 'docs',
    'client_documents_folder': 'clientdocuments',
    'certificates_folder': 'clientcertificates',
    'max_file_size_mb': 50,
    'allowed_extensions': ['pdf', 'docx', 'xlsx', 'jpg', 'png'],
    'template_base_path': 'docs',
}
```

#### Category: `certificates`
```python
{
    'commercial_certificate_category_name': 'COMMERCIAL CERTIFICATE',
    'auto_binder_category_name': 'AUTO BINDER',
    'home_binder_category_name': 'HOME BINDER',
    'liability_slip_category_name': 'LIABILITY SLIP',
    
    'commercial_certificate_template': 'certifcateofliability.docx',
    'auto_binder_template': 'auto_binder.docx',
    'home_binder_template': 'home_binder.docx',
    'liability_slip_template': 'liability_slip.docx',
    
    'enable_pdf_conversion': True,
    'certificate_token_ttl_hours': 24,
}
```

#### Category: `system`
```python
{
    'admin_role_name': 'admin',
    'default_timezone': 'America/Vancouver',
    'date_format': '%Y-%m-%d',
    'datetime_format': '%Y-%m-%d %H:%M:%S',
    'company_name': 'Your Insurance Company',
    'support_email': 'support@example.com',
}
```

#### Category: `pagination`
```python
{
    'default_page_size': 50,
    'max_page_size': 500,
    'default_sort_order': 'asc',
}
```

#### Category: `categories`
```python
{
    'default_category_type': 'client_document',
    'category_types': ['client_document', 'tax_document', 'general'],
}
```

---

## 3. Implementation Plan

### Phase 1: Database and Core Infrastructure (2-3 hours)

#### Task 1.1: Create SystemSettings Model
- Add `SystemSettings` model to `models.py`
- Create migration for `system_settings` table
- Add indexes on `key` and `category` columns

#### Task 1.2: Create Settings Service
- Implement `app/utils/settings_service.py`
- Add caching layer for performance
- Create helper functions for common operations

#### Task 1.3: Seed Default Settings
- Create migration to insert default settings
- Organize by category
- Mark system-critical settings as non-editable

### Phase 2: Refactor Certificate System (3-4 hours)

#### Task 2.1: Update Document Generation
**Files to modify:**
- `app/documents.py` (4 certificate functions)

**Changes:**
```python
# OLD:
category = DocumentCategory.query.filter_by(name='COMMERCIAL CERTIFICATE').first()

# NEW:
from app.utils.settings_service import SettingsService
category_name = SettingsService.get('commercial_certificate_category_name', 'COMMERCIAL CERTIFICATE', 'certificates')
category = DocumentCategory.query.filter_by(name=category_name).first()
```

#### Task 2.2: Update Template Selection
```python
# OLD:
template_path = os.path.join(base_docs, "certifcateofliability.docx")

# NEW:
template_base = SettingsService.get('template_base_path', 'docs', 'documents')
template_name = SettingsService.get('commercial_certificate_template', 'certifcateofliability.docx', 'certificates')
template_path = os.path.join(template_base, template_name)
```

#### Task 2.3: Update Storage Paths
```python
# OLD:
docs_dir = os.path.join(base_docs, "clientcertificates", str(client_code))

# NEW:
certs_folder = SettingsService.get('certificates_folder', 'clientcertificates', 'documents')
docs_dir = os.path.join(base_docs, certs_folder, str(client_code))
```

### Phase 3: Admin UI - System Settings (4-5 hours)

#### Task 3.1: Backend API Endpoints
Create `app/api/system_settings.py`:

```python
@api_bp.route('/system-settings', methods=['GET'])
def get_system_settings():
    """Get all system settings, grouped by category."""
    # Check admin permission
    category = request.args.get('category')
    if category:
        settings = SystemSettings.query.filter_by(category=category).all()
    else:
        settings = SystemSettings.query.all()
    
    # Group by category
    grouped = {}
    for setting in settings:
        if setting.category not in grouped:
            grouped[setting.category] = []
        grouped[setting.category].append({
            'id': setting.id,
            'key': setting.key,
            'value': setting.get_typed_value(),
            'value_type': setting.value_type,
            'description': setting.description,
            'is_editable': setting.is_editable,
        })
    
    return jsonify(grouped)

@api_bp.route('/system-settings/<int:setting_id>', methods=['PUT'])
def update_system_setting(setting_id):
    """Update a single system setting."""
    # Check admin permission
    setting = SystemSettings.query.get_or_404(setting_id)
    
    if not setting.is_editable:
        return jsonify({'error': 'This setting cannot be modified'}), 403
    
    data = request.get_json()
    setting.set_typed_value(data['value'])
    setting.updated_at = datetime.utcnow()
    db.session.commit()
    
    # Clear settings cache
    SettingsService.clear_cache()
    
    return jsonify({'message': 'Setting updated'})
```

#### Task 3.2: Vue Frontend Component
Create `frontend-new/src/views/pages/admin/system-settings.vue`:

**Features:**
- Tabbed interface by category (Documents, Certificates, System, Pagination)
- Each setting shows:
  - Key name
  - Description
  - Current value
  - Edit button (if editable)
- Input type based on `value_type`:
  - String: Text field
  - Int/Float: Number field
  - Bool: Checkbox
  - JSON: Code editor (Monaco or textarea)
- Save/Cancel buttons
- Search/filter settings

**UI Structure:**
```vue
<template>
  <VCard>
    <VCardTitle>System Settings</VCardTitle>
    
    <VTabs v-model="selectedCategory">
      <VTab value="documents">Documents</VTab>
      <VTab value="certificates">Certificates</VTab>
      <VTab value="system">System</VTab>
      <VTab value="pagination">Pagination</VTab>
    </VTabs>
    
    <VCardText>
      <VTextField
        v-model="search"
        label="Search settings"
        prepend-inner-icon="ri-search-line"
        clearable
      />
      
      <VList>
        <VListItem
          v-for="setting in filteredSettings"
          :key="setting.id"
        >
          <VListItemTitle>{{ setting.key }}</VListItemTitle>
          <VListItemSubtitle>{{ setting.description }}</VListItemSubtitle>
          
          <template #append>
            <VChip v-if="!setting.is_editable" size="small">Read-only</VChip>
            <VBtn
              v-else
              icon="ri-pencil-line"
              size="small"
              @click="editSetting(setting)"
            />
          </template>
        </VListItem>
      </VList>
    </VCardText>
  </VCard>
</template>
```

### Phase 4: Admin UI - User Management (4-5 hours)

#### Task 4.1: Backend User Management API
Enhance existing user endpoints or create new ones:

```python
@api_bp.route('/users', methods=['GET'])
def list_users():
    """List all users with pagination."""
    # Admin only
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 50, type=int)
    search = request.args.get('search', '')
    
    query = User.query
    if search:
        query = query.filter(
            db.or_(
                User.email.ilike(f'%{search}%'),
                User.username.ilike(f'%{search}%')
            )
        )
    
    pagination = query.paginate(page=page, per_page=per_page)
    
    return jsonify({
        'users': [u.to_dict() for u in pagination.items],
        'total': pagination.total,
        'pages': pagination.pages,
        'current_page': page,
    })

@api_bp.route('/users/<int:user_id>', methods=['PUT'])
def update_user(user_id):
    """Update user details."""
    # Admin only
    user = User.query.get_or_404(user_id)
    data = request.get_json()
    
    # Update fields
    if 'email' in data:
        user.email = data['email']
    if 'username' in data:
        user.username = data['username']
    if 'active' in data:
        user.active = data['active']
    if 'roles' in data:
        # Update roles
        user.roles = [Role.query.get(rid) for rid in data['roles']]
    
    db.session.commit()
    return jsonify(user.to_dict())

@api_bp.route('/users/<int:user_id>/reset-password', methods=['POST'])
def admin_reset_password(user_id):
    """Admin force password reset."""
    # Admin only
    user = User.query.get_or_404(user_id)
    data = request.get_json()
    
    user.password = hash_password(data['new_password'])
    db.session.commit()
    
    return jsonify({'message': 'Password reset successfully'})

@api_bp.route('/roles', methods=['GET'])
def list_roles():
    """List all available roles."""
    roles = Role.query.all()
    return jsonify([{'id': r.id, 'name': r.name, 'description': r.description} for r in roles])
```

#### Task 4.2: Vue User Management Component
Create `frontend-new/src/views/pages/admin/users.vue`:

**Features:**
- User list with search/filter
- Columns: Email, Username, Roles, Active Status, Actions
- Actions:
  - Edit user details
  - Enable/Disable user
  - Reset password
  - Assign roles
  - Delete user (with confirmation)
- Create new user button
- Role badges with colors
- Active/Inactive status indicator

**UI Structure:**
```vue
<template>
  <VCard>
    <VCardTitle>
      User Management
      <VSpacer />
      <VBtn
        color="primary"
        prepend-icon="ri-add-line"
        @click="openCreateDialog"
      >
        Create User
      </VBtn>
    </VCardTitle>
    
    <VCardText>
      <VTextField
        v-model="search"
        label="Search users"
        prepend-inner-icon="ri-search-line"
        clearable
      />
      
      <VDataTable
        :items="users"
        :headers="headers"
        :loading="loading"
      >
        <template #item.active="{ item }">
          <VChip
            :color="item.active ? 'success' : 'error'"
            size="small"
          >
            {{ item.active ? 'Active' : 'Inactive' }}
          </VChip>
        </template>
        
        <template #item.roles="{ item }">
          <VChip
            v-for="role in item.roles"
            :key="role.id"
            size="small"
            class="mr-1"
          >
            {{ role.name }}
          </VChip>
        </template>
        
        <template #item.actions="{ item }">
          <VBtn
            icon="ri-pencil-line"
            size="small"
            variant="text"
            @click="editUser(item)"
          />
          <VBtn
            icon="ri-lock-password-line"
            size="small"
            variant="text"
            @click="resetPassword(item)"
          />
          <VBtn
            icon="ri-delete-bin-line"
            size="small"
            variant="text"
            color="error"
            @click="deleteUser(item)"
          />
        </template>
      </VDataTable>
    </VCardText>
  </VCard>
</template>
```

### Phase 5: Update Navigation and Permissions (1-2 hours)

#### Task 5.1: Add Admin Menu
Update `frontend-new/src/layouts/components/NavItems.vue`:

```vue
<VerticalNavSectionTitle title="Administration" />

<VerticalNavLink
  :item="{
    title: 'System Settings',
    icon: 'ri-settings-3-line',
    to: '/admin/system-settings',
  }"
/>

<VerticalNavLink
  :item="{
    title: 'User Management',
    icon: 'ri-user-settings-line',
    to: '/admin/users',
  }"
/>

<VerticalNavLink
  :item="{
    title: 'Document Categories',
    icon: 'ri-folder-settings-line',
    to: '/admin/document-categories',
  }"
/>
```

#### Task 5.2: Add Routes
Update `frontend-new/src/plugins/router/routes.js`:

```javascript
{
  path: '/admin',
  redirect: '/admin/system-settings',
  children: [
    {
      path: 'system-settings',
      component: () => import('@/views/pages/admin/system-settings.vue'),
      meta: { requiresAdmin: true },
    },
    {
      path: 'users',
      component: () => import('@/views/pages/admin/users.vue'),
      meta: { requiresAdmin: true },
    },
  ],
},
```

#### Task 5.3: Add Admin Guard
Update router to check for admin role before allowing access.

---

## 4. Migration Strategy

### Step 1: Database Changes
1. Create `system_settings` table migration
2. Run migration on dev/staging/production
3. Seed default settings via migration

### Step 2: Code Refactoring (Backward Compatible)
1. Update all certificate generation functions to use `SettingsService`
2. Fall back to hardcoded values if setting not found
3. Update document storage path resolution
4. Update template path resolution

### Step 3: Admin UI Deployment
1. Deploy system settings management UI
2. Deploy user management UI
3. Update navigation

### Step 4: Production Configuration
1. Review all seeded settings
2. Customize values for production environment
3. Set correct category names (verify IDs match)
4. Set correct file paths
5. Set correct template names

### Step 5: Testing
1. Test certificate generation with new settings
2. Test document upload/download with new paths
3. Test user management CRUD operations
4. Test role assignment
5. Verify backward compatibility

---

## 5. Benefits

### 5.1 Flexibility
- Change settings without code deployment
- Different configurations per environment
- Easy A/B testing of features

### 5.2 Maintainability
- Centralized configuration
- Self-documenting settings with descriptions
- Version control of setting changes via audit log

### 5.3 Scalability
- Add new settings without code changes
- Support multi-tenancy in future
- Easy to extend with environment-specific overrides

### 5.4 Security
- Permissions-based settings access
- Audit trail of setting changes
- Prevent unauthorized modifications

---

## 6. Future Enhancements

### 6.1 Environment-Specific Overrides
Allow settings to have different values per environment:
```python
class SystemSettingsOverride(db.Model):
    """Environment-specific setting overrides."""
    id = db.Column(db.Integer, primary_key=True)
    setting_id = db.Column(db.Integer, db.ForeignKey('system_settings.id'))
    environment = db.Column(db.String(32))  # dev, staging, production
    value = db.Column(db.Text)
```

### 6.2 Setting Validation
Add validation rules to settings:
```python
validation_rule = db.Column(db.String(256))  # e.g., "regex:^[0-9]+$", "range:1-100"
```

### 6.3 Setting History/Audit
Track all changes to settings:
```python
class SystemSettingsHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    setting_id = db.Column(db.Integer, db.ForeignKey('system_settings.id'))
    old_value = db.Column(db.Text)
    new_value = db.Column(db.Text)
    changed_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    changed_at = db.Column(db.DateTime, default=datetime.utcnow)
```

### 6.4 Import/Export Settings
Allow bulk export/import of settings for:
- Backup/restore
- Environment cloning
- Template configurations

### 6.5 API Keys Management
Move API keys and secrets to settings with encryption:
- Stripe keys
- SendGrid keys
- External service credentials

---

## 7. Risk Assessment

### 7.1 Low Risk
- Adding new settings table (non-breaking)
- Creating admin UI (additive feature)
- Backward compatible refactoring

### 7.2 Medium Risk
- Certificate generation changes (test thoroughly)
- Path resolution changes (verify all file operations)
- User management changes (ensure permissions work)

### 7.3 Mitigation
- Deploy to staging first
- Extensive testing of certificate generation
- Backup database before production deployment
- Keep fallback to hardcoded values initially
- Monitor logs for setting-related errors

---

## 8. Estimated Timeline

| Phase | Time Estimate | Priority |
|-------|---------------|----------|
| Phase 1: Database & Core | 2-3 hours | HIGH |
| Phase 2: Certificate Refactor | 3-4 hours | HIGH |
| Phase 3: System Settings UI | 4-5 hours | HIGH |
| Phase 4: User Management UI | 4-5 hours | MEDIUM |
| Phase 5: Navigation & Permissions | 1-2 hours | MEDIUM |
| Testing & Deployment | 3-4 hours | HIGH |
| **TOTAL** | **17-23 hours** | |

---

## 9. Recommended Prioritization

### Phase 1 (Critical - Do First)
1. System Settings model and service
2. Certificate system refactoring
3. Basic settings admin UI

### Phase 2 (Important - Do Soon)
4. User management UI
5. Navigation updates
6. Production deployment

### Phase 3 (Nice to Have - Do Later)
7. Environment-specific overrides
8. Setting validation
9. Audit history
10. Import/export

---

## 10. Success Criteria

✅ All hardcoded certificate category names moved to settings
✅ All document storage paths configurable
✅ All template paths configurable  
✅ Admin can manage settings via UI without code changes
✅ Admin can manage users and roles via UI
✅ Settings cached for performance
✅ Backward compatible (fallback to defaults)
✅ Zero downtime deployment possible
✅ Full test coverage of new functionality
✅ Documentation updated

---

## Appendix A: Complete Settings List

### Documents Category
```yaml
storage_base_path: "docs"
client_documents_folder: "clientdocuments"
certificates_folder: "clientcertificates"
max_file_size_mb: 50
allowed_extensions: ["pdf", "docx", "xlsx", "jpg", "png", "gif"]
template_base_path: "docs"
enable_document_versioning: false
```

### Certificates Category
```yaml
commercial_certificate_category_name: "COMMERCIAL CERTIFICATE"
auto_binder_category_name: "AUTO BINDER"
home_binder_category_name: "HOME BINDER"
liability_slip_category_name: "LIABILITY SLIP"

commercial_certificate_template: "certifcateofliability.docx"
auto_binder_template: "auto_binder.docx"
home_binder_template: "home_binder.docx"
liability_slip_template: "liability_slip.docx"

enable_pdf_conversion: true
certificate_token_ttl_hours: 24
auto_categorize_certificates: true
```

### System Category
```yaml
admin_role_name: "admin"
default_timezone: "America/Vancouver"
date_format: "%Y-%m-%d"
datetime_format: "%Y-%m-%d %H:%M:%S"
company_name: "Your Insurance Company"
support_email: "support@example.com"
default_language: "en"
session_timeout_minutes: 1440
```

### Pagination Category
```yaml
default_page_size: 50
max_page_size: 500
default_sort_order: "asc"
enable_infinite_scroll: false
```

### Categories Category
```yaml
default_category_type: "client_document"
category_types: ["client_document", "tax_document", "general"]
require_policy_for_client_docs: true
```

### Email Category
```yaml
smtp_host: "smtp.gmail.com"
smtp_port: 587
smtp_use_tls: true
from_email: "noreply@example.com"
from_name: "Insurance Management System"
```

---

## Appendix B: Database Schema

```sql
CREATE TABLE system_settings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    key VARCHAR(128) NOT NULL UNIQUE,
    value TEXT,
    value_type VARCHAR(32) NOT NULL,
    category VARCHAR(64) NOT NULL,
    description VARCHAR(512),
    is_editable BOOLEAN NOT NULL DEFAULT 1,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX ix_system_settings_key ON system_settings(key);
CREATE INDEX ix_system_settings_category ON system_settings(category);
```

---

## Conclusion

This comprehensive plan addresses all identified hardcoded values and provides a scalable, maintainable solution for configuration management. The phased approach ensures minimal risk while delivering immediate value. The system settings infrastructure will serve as a foundation for future enhancements and make the application more flexible across different deployment environments.

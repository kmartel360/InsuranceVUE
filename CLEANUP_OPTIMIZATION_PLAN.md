# Insurance Management System - Cleanup & Optimization Plan

**Version:** 1.0  
**Date:** January 31, 2026  
**Duration:** 3 months  
**Focus:** Code quality, performance, documentation, testing

---

## Executive Summary

This plan addresses technical debt accumulated during rapid feature development. The approach prioritizes:
1. **Week 1**: Critical cleanup, APIFairy implementation, JSON field migration, documentation
2. **Week 2**: Performance optimizations (pagination, query optimization)
3. **Weeks 3-4**: Code organization (split large files, extract reusable logic)
4. **Month 2**: Architecture improvements (service layer, testing)
5. **Month 3**: Performance monitoring and advanced optimizations

**Key Metrics:**
- Backend: 26+ API files, 34 models, 139+ endpoints
- Frontend: 125 Vue components
- Technical Debt Score: 6/10 (manageable)

---

## Week 1: Foundation Cleanup (Modified Plan)

**Goal:** Clean codebase, implement APIFairy, complete JSON migrations, update documentation

**Estimated Time:** 5 days (40 hours)

### Task 1: Code Cleanup - Console & Print Statements (4 hours)

**Objective:** Remove all debug statements from production code

#### Backend - Remove print() statements

**Files to check:**
```python
# Keep these (config logging):
app/__init__.py (lines 12-13)  # Config logging - OK
run.py (line 10)               # .env loading - OK

# REMOVE from:
app/api/dashboard.py           # Debug statements
app/api/client.py              # Debug statements
app/api/policy.py              # Debug statements
app/api/analytics.py           # Debug statements
app/api/template.py            # Debug statements
app/utils/*                    # Any debug prints
```

**Search pattern:**
```bash
grep -rn "print(" app/api/ app/utils/ --include="*.py" | grep -v "#.*print"
```

**Action:**
1. Run grep to find all print() statements
2. Review each one - keep config/startup logging, remove debug statements
3. Replace with proper logging where needed:
```python
# Instead of:
print(f"Debug: {value}")

# Use:
import logging
logger = logging.getLogger(__name__)
logger.debug(f"Debug: {value}")
```

#### Frontend - Remove console.log statements (2 hours)

**Files to clean (30+ statements):**
```javascript
frontend-new/src/views/pages/dashboard.vue          # 5+ statements
frontend-new/src/views/pages/commercial-applications/ # 10+ statements
frontend-new/src/views/pages/clients/[customerCode].vue # 4 statements
frontend-new/src/views/pages/policies.vue           # 6 statements
frontend-new/src/components/*                        # Various
```

**Search pattern:**
```bash
cd frontend-new
grep -rn "console.log" src/ --include="*.vue" --include="*.js"
```

**Action:**
1. Find all console.log statements
2. Remove or replace with proper logging utility
3. Consider creating logging composable:

```javascript
// src/composables/useLogger.js
export function useLogger() {
  const isDev = import.meta.env.DEV
  
  return {
    debug: (...args) => isDev && console.log('[DEBUG]', ...args),
    info: (...args) => isDev && console.info('[INFO]', ...args),
    warn: (...args) => console.warn('[WARN]', ...args),
    error: (...args) => console.error('[ERROR]', ...args)
  }
}
```

**Checklist:**
- [ ] Remove all backend print() debug statements
- [ ] Remove all frontend console.log statements  
- [ ] Create logging composable (optional)
- [ ] Test that startup logging still works
- [ ] Commit: "chore: remove debug statements from production code"

---

### Task 2: Code Cleanup - Duplicates & ARCHIVED Code (2 hours)

#### Fix Duplicate Imports in app/__init__.py

**File:** `app/__init__.py`

**Issue:** Multiple imports duplicated (admin, admin_bp, ModelView)

**Action:**
1. Open app/__init__.py
2. Remove duplicate import lines
3. Consolidate to single imports at top

**Before:**
```python
from flask_admin import Admin
# ... 30 lines later ...
from flask_admin.contrib.sqla import ModelView
# ... 10 lines later ...
from flask_admin import Admin  # DUPLICATE
```

**After:**
```python
from flask_admin import Admin
from flask_admin.contrib.sqla import ModelView
```

#### Remove ARCHIVED Commented Code

**Files to clean:**

**1. app/__init__.py (line ~56)**
```python
# app.register_blueprint(documents_bp)  # ARCHIVED: Old certificate system
```
**Action:** Delete entirely - this system is fully replaced

**2. app/api/document.py**
```python
# ARCHIVED: Old certificate generation code
# [50+ lines of commented code]
```
**Action:** Delete entire ARCHIVED section - keep only current code

**3. models.py**
```python
# ARCHIVED fields in Client model
# old_phone_field  # Replaced by phones JSON
# old_email_field  # Replaced by emails JSON
```
**Action:** Will be removed as part of Task 4 (JSON migration)

#### Pin Dependency Versions

**File 1:** `requirements.txt`

**Current:** Unpinned versions create deployment risk

**Action:**
```bash
cd "D:\Insurance Client Management"
.venv\Scripts\Activate.ps1
pip freeze > requirements_pinned.txt
# Review, then replace requirements.txt
```

**File 2:** `frontend-new/package.json`

**Current:** Uses ^ and ~ for version ranges

**Action:**
```bash
cd frontend-new
npm list --depth=0 > current_versions.txt
# Update package.json to remove ^ ~ and use exact versions
npm install --save-exact
```

**Checklist:**
- [ ] Fix duplicate imports in app/__init__.py
- [ ] Remove ARCHIVED commented code blocks
- [ ] Pin Python dependencies with exact versions
- [ ] Pin npm dependencies with exact versions
- [ ] Test backend starts successfully
- [ ] Test frontend builds successfully
- [ ] Commit: "chore: remove duplicates, ARCHIVED code, pin dependencies"

---

### Task 3: Implement APIFairy Across All APIs (16 hours)

**Objective:** Add proper OpenAPI documentation, schemas, and validation to all 26+ API files

**Current State:**
- APIFairy partially implemented
- Some endpoints have schemas, many don't
- Inconsistent documentation

**Target State:**
- All endpoints documented with @apifairy decorators
- Request/response schemas for all endpoints
- Auto-generated OpenAPI/Swagger docs
- Input validation via marshmallow schemas

#### Step 1: Audit Current APIFairy Usage (1 hour)

**Check which files already use APIFairy:**
```bash
cd "D:\Insurance Client Management"
grep -l "@apifairy" app/api/*.py
```

**Create implementation checklist:**
```
[ ] app/api/client.py          - 7 endpoints
[ ] app/api/policy.py          - 5 endpoints  
[ ] app/api/todo.py            - 7 endpoints
[ ] app/api/analytics.py       - 8 endpoints
[ ] app/api/dashboard.py       - 4 endpoints
[ ] app/api/policy_type.py     - 5 endpoints
[ ] app/api/insurance_company.py - 7 endpoints
[ ] app/api/contact.py         - 7 endpoints
[ ] app/api/document.py        - 13 endpoints
[ ] app/api/email_template.py  - 8 endpoints
[ ] app/api/template.py        - Multiple
[ ] app/api/referral.py        - 7 endpoints
[ ] app/api/renewals.py        - Multiple
[ ] app/api/outlook.py         - 4 endpoints
[ ] app/api/user_management.py - Multiple
[ ] app/api/tax.py             - Multiple
[ ] app/api/budget.py          - Multiple
[ ] app/api/commercial_coverage.py - Multiple
[ ] app/api/commercial_application.py - Multiple
[ ] app/api/policy_event.py    - Multiple
[ ] app/api/audit.py           - Multiple
... (remaining files)
```

#### Step 2: Create Schema Library (4 hours)

**Create:** `app/schemas/` directory structure

```
app/schemas/
├── __init__.py
├── client_schemas.py      # Client, ClientList, ClientCreate, ClientUpdate
├── policy_schemas.py      # Policy, PolicyList, PolicyCreate, PolicyUpdate
├── todo_schemas.py        # TodoItem, TodoList, TodoCreate, TodoUpdate
├── document_schemas.py    # Document schemas
├── template_schemas.py    # Template schemas
├── common_schemas.py      # Pagination, Error, Success responses
└── ... (one per domain)
```

**Example Schema Structure:**

**File:** `app/schemas/client_schemas.py`
```python
from marshmallow import Schema, fields, validate, validates, ValidationError
from app.extensions import ma
import models

class ClientSchema(ma.SQLAlchemyAutoSchema):
    """Full client schema for responses"""
    class Meta:
        model = models.Client
        load_instance = True
        include_fk = True
        
    # Override JSON fields to properly serialize
    phones = fields.List(fields.Dict(), dump_only=False)
    emails = fields.List(fields.Dict(), dump_only=False)
    
    # Add computed fields
    full_address = fields.Method("get_full_address")
    
    def get_full_address(self, obj):
        return obj.get_full_address()

class ClientListSchema(Schema):
    """Paginated client list response"""
    clients = fields.List(fields.Nested(ClientSchema))
    total = fields.Integer()
    page = fields.Integer()
    per_page = fields.Integer()
    pages = fields.Integer()

class ClientCreateSchema(Schema):
    """Schema for creating a new client"""
    customer_code = fields.String(required=True, validate=validate.Length(min=1, max=50))
    first_name = fields.String(required=True, validate=validate.Length(min=1, max=100))
    last_name = fields.String(required=True, validate=validate.Length(min=1, max=100))
    client_type = fields.String(validate=validate.OneOf(['Personal', 'Commercial']))
    phones = fields.List(fields.Dict())
    emails = fields.List(fields.Dict())
    # ... all other fields
    
    @validates('customer_code')
    def validate_customer_code(self, value):
        """Ensure customer code is unique"""
        if models.Client.query.filter_by(customer_code=value).first():
            raise ValidationError("Customer code already exists")

class ClientUpdateSchema(Schema):
    """Schema for updating a client (all fields optional)"""
    first_name = fields.String(validate=validate.Length(min=1, max=100))
    last_name = fields.String(validate=validate.Length(min=1, max=100))
    phones = fields.List(fields.Dict())
    emails = fields.List(fields.Dict())
    # ... all other fields, all optional
    version = fields.Integer(required=True)  # For optimistic locking

class ClientSearchSchema(Schema):
    """Schema for search query parameters"""
    q = fields.String(required=True, validate=validate.Length(min=1))
    limit = fields.Integer(missing=10, validate=validate.Range(min=1, max=100))
```

**File:** `app/schemas/common_schemas.py`
```python
from marshmallow import Schema, fields

class PaginationSchema(Schema):
    """Common pagination query parameters"""
    page = fields.Integer(missing=1, validate=validate.Range(min=1))
    per_page = fields.Integer(missing=20, validate=validate.Range(min=1, max=100))
    sort_by = fields.String(missing='id')
    order = fields.String(missing='asc', validate=validate.OneOf(['asc', 'desc']))

class ErrorSchema(Schema):
    """Standard error response"""
    error = fields.String(required=True)
    message = fields.String()
    code = fields.Integer()

class SuccessSchema(Schema):
    """Standard success response"""
    message = fields.String(required=True)
    data = fields.Dict()

class VersionConflictSchema(Schema):
    """Version conflict error (optimistic locking)"""
    error = fields.String(required=True)
    message = fields.String(required=True)
    current_version = fields.Integer()
    provided_version = fields.Integer()
```

**Action Items:**
1. Create `app/schemas/` directory
2. Create schema files for each domain (15-20 files)
3. Define schemas for all request/response types
4. Add validation rules
5. Export schemas in `__init__.py`

#### Step 3: Implement APIFairy Decorators (8 hours)

**Pattern for each endpoint:**

**Before (no APIFairy):**
```python
# app/api/client.py
@bp.route('/', methods=['GET'])
@token_required
def get_clients():
    """Get all clients"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        
        query = models.Client.query
        pagination = query.paginate(page=page, per_page=per_page)
        
        clients = [client.to_dict() for client in pagination.items]
        return jsonify({
            'clients': clients,
            'total': pagination.total,
            'page': page,
            'per_page': per_page,
            'pages': pagination.pages
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500
```

**After (with APIFairy):**
```python
# app/api/client.py
from apifairy import authenticate, body, response, other_responses
from app.schemas.client_schemas import (
    ClientListSchema, ClientSchema, ClientCreateSchema, 
    ClientUpdateSchema, ClientSearchSchema
)
from app.schemas.common_schemas import (
    PaginationSchema, ErrorSchema, SuccessSchema, VersionConflictSchema
)

@bp.route('/', methods=['GET'])
@authenticate(token_auth)  # APIFairy auth
@arguments(PaginationSchema, location='query')  # Query params validation
@response(ClientListSchema)  # Response serialization
@other_responses({
    401: 'Unauthorized',
    500: ErrorSchema
})
def get_clients(args):
    """Get paginated list of clients
    
    Returns a paginated list of all clients with optional filtering.
    Supports sorting and pagination parameters.
    """
    page = args['page']
    per_page = args['per_page']
    sort_by = args.get('sort_by', 'customer_code')
    order = args.get('order', 'asc')
    
    query = models.Client.query
    
    # Apply sorting
    if order == 'desc':
        query = query.order_by(getattr(models.Client, sort_by).desc())
    else:
        query = query.order_by(getattr(models.Client, sort_by))
    
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    
    return {
        'clients': pagination.items,
        'total': pagination.total,
        'page': page,
        'per_page': per_page,
        'pages': pagination.pages
    }

@bp.route('/', methods=['POST'])
@authenticate(token_auth)
@body(ClientCreateSchema)  # Request body validation
@response(ClientSchema, 201)  # Response with 201 status
@other_responses({
    400: ErrorSchema,
    401: 'Unauthorized',
    409: 'Customer code already exists',
    500: ErrorSchema
})
def create_client(args):
    """Create a new client
    
    Creates a new client with the provided information.
    Customer code must be unique.
    """
    client = models.Client(**args)
    db.session.add(client)
    db.session.commit()
    
    return client

@bp.route('/<customer_code>', methods=['PUT'])
@authenticate(token_auth)
@body(ClientUpdateSchema)
@response(ClientSchema)
@other_responses({
    400: ErrorSchema,
    401: 'Unauthorized',
    404: 'Client not found',
    409: VersionConflictSchema,
    500: ErrorSchema
})
def update_client(customer_code, args):
    """Update client information
    
    Updates an existing client. Requires version field for optimistic locking.
    Returns 409 if version conflict detected.
    """
    client = models.Client.query.filter_by(customer_code=customer_code).first()
    if not client:
        abort(404, description='Client not found')
    
    # Check version for optimistic locking
    if client.version != args['version']:
        return {
            'error': 'Version conflict',
            'message': 'Client was modified by another user',
            'current_version': client.version,
            'provided_version': args['version']
        }, 409
    
    # Update fields
    for key, value in args.items():
        if key != 'version' and hasattr(client, key):
            setattr(client, key, value)
    
    client.version += 1
    db.session.commit()
    
    return client

@bp.route('/search', methods=['GET'])
@authenticate(token_auth)
@arguments(ClientSearchSchema, location='query')
@response(ClientListSchema)
@other_responses({
    400: ErrorSchema,
    401: 'Unauthorized',
    500: ErrorSchema
})
def search_clients(args):
    """Search for clients
    
    Searches clients by name, email, phone, or customer code.
    Returns up to limit results (max 100).
    """
    query_text = args['q']
    limit = args['limit']
    
    # Build search query
    search = f"%{query_text}%"
    clients = models.Client.query.filter(
        db.or_(
            models.Client.first_name.ilike(search),
            models.Client.last_name.ilike(search),
            models.Client.customer_code.ilike(search)
        )
    ).limit(limit).all()
    
    return {
        'clients': clients,
        'total': len(clients),
        'page': 1,
        'per_page': limit,
        'pages': 1
    }
```

**Implementation Order:**

**Priority 1 - Core APIs (4 hours):**
1. app/api/client.py (7 endpoints)
2. app/api/policy.py (5 endpoints)
3. app/api/todo.py (7 endpoints)
4. app/api/dashboard.py (4 endpoints)

**Priority 2 - Secondary APIs (4 hours):**
5. app/api/insurance_company.py
6. app/api/policy_type.py
7. app/api/contact.py
8. app/api/referral.py
9. app/api/document.py
10. app/api/email_template.py

**Priority 3 - Remaining APIs (as time permits):**
11-26. All other API files

#### Step 4: Configure APIFairy Settings (1 hour)

**File:** `app/config.py`

**Add APIFairy configuration:**
```python
class Config:
    # ... existing config ...
    
    # APIFairy Configuration
    APIFAIRY_TITLE = 'Insurance Client Management API'
    APIFAIRY_VERSION = '1.0'
    APIFAIRY_DESCRIPTION = '''
    Complete API for managing insurance clients, policies, documents, and operations.
    
    ## Authentication
    All endpoints require JWT token in Authorization header:
    `Authorization: Bearer <your_token>`
    
    ## Versioning
    API uses optimistic locking for concurrent updates. Include `version` field in PUT requests.
    
    ## Pagination
    List endpoints support pagination via query parameters:
    - page: Page number (default: 1)
    - per_page: Items per page (default: 20, max: 100)
    '''
    APIFAIRY_UI_PATH = '/api/docs'  # Swagger UI path
    APIFAIRY_APISPEC_PATH = '/api/apispec.json'  # OpenAPI spec path
    
    # API Documentation Tags
    APIFAIRY_TAGS = [
        {'name': 'Clients', 'description': 'Client management operations'},
        {'name': 'Policies', 'description': 'Insurance policy operations'},
        {'name': 'Documents', 'description': 'Document generation and management'},
        {'name': 'Templates', 'description': 'Document and email templates'},
        {'name': 'Todos', 'description': 'Task management'},
        {'name': 'Analytics', 'description': 'Business intelligence and reporting'},
        {'name': 'Dashboard', 'description': 'Dashboard metrics and stats'},
        {'name': 'Renewals', 'description': 'Policy renewal tracking'},
        {'name': 'Referrals', 'description': 'Client referral management'},
        {'name': 'Budget', 'description': 'Financial planning and budgets'},
        {'name': 'Authentication', 'description': 'User authentication'},
        {'name': 'User Management', 'description': 'User administration'},
    ]
```

**Update blueprint tags:**
```python
# app/api/client.py
from apifairy import APIFairy

bp = Blueprint('client', __name__)
apifairy = APIFairy()

# Add tag to blueprint
@bp.before_app_first_request
def register_tag():
    apifairy.tags = ['Clients']
```

#### Step 5: Test & Validate (2 hours)

**Tests to run:**

1. **Access Swagger UI:**
   - Start backend: `python run.py`
   - Visit: `http://localhost:5000/api/docs`
   - Verify all endpoints appear
   - Check schemas are correct

2. **Test Schema Validation:**
```bash
# Test invalid request (should return 400 with validation error)
curl -X POST http://localhost:5000/api/clients \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"invalid_field": "test"}'

# Should return:
# {
#   "error": "Validation error",
#   "message": "Missing required field: customer_code"
# }
```

3. **Test Response Serialization:**
```bash
# Get clients - should match ClientListSchema
curl http://localhost:5000/api/clients?page=1&per_page=10 \
  -H "Authorization: Bearer <token>"
```

4. **Validate OpenAPI Spec:**
```bash
# Download spec
curl http://localhost:5000/api/apispec.json > apispec.json

# Validate with online tool or:
npm install -g @apidevtools/swagger-cli
swagger-cli validate apispec.json
```

**Checklist:**
- [ ] Create app/schemas/ directory and schema files
- [ ] Implement APIFairy decorators for Priority 1 APIs (client, policy, todo, dashboard)
- [ ] Implement APIFairy decorators for Priority 2 APIs
- [ ] Configure APIFairy settings in config.py
- [ ] Add tags to all blueprints
- [ ] Test Swagger UI loads and shows all endpoints
- [ ] Test request validation works
- [ ] Test response serialization works
- [ ] Validate OpenAPI spec is correct
- [ ] Update frontend API calls if needed (response format changes)
- [ ] Commit: "feat: implement APIFairy across all APIs with schemas and documentation"

---

### Task 4: Complete Phone/Email JSON Fields Migration (12 hours)

**Objective:** Fully migrate from legacy `phone`, `email`, `phone2`, `phone3` text fields to `phones` and `emails` JSON array fields

**Current State:**
- Models have both legacy fields AND JSON fields
- Some APIs use old fields, some use new
- Frontend inconsistently uses both
- Data exists in both formats

**Target State:**
- Only `phones` and `emails` JSON fields exist
- All APIs use JSON format exclusively
- Frontend consistently uses JSON format
- Legacy data migrated to JSON format

#### Step 1: Data Migration Script (3 hours)

**Create:** `scripts/migration/migrate_phone_email_to_json.py`

```python
#!/usr/bin/env python3
"""
Migrate legacy phone and email fields to JSON arrays

This script:
1. Finds all clients with data in legacy phone/email fields
2. Converts to JSON format
3. Moves data to phones/emails arrays
4. Validates migration
5. Optionally clears legacy fields
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from app import create_app, db
import models
from sqlalchemy import or_

def migrate_phones_and_emails(dry_run=True):
    """Migrate legacy phone/email fields to JSON arrays"""
    app = create_app()
    
    with app.app_context():
        print("=" * 80)
        print("PHONE/EMAIL MIGRATION TO JSON FIELDS")
        print("=" * 80)
        print(f"Mode: {'DRY RUN' if dry_run else 'LIVE MIGRATION'}")
        print()
        
        # Find clients with legacy data that's not in JSON yet
        clients_to_migrate = models.Client.query.filter(
            or_(
                models.Client.phone != None,
                models.Client.phone2 != None,
                models.Client.phone3 != None,
                models.Client.email != None
            )
        ).all()
        
        print(f"Found {len(clients_to_migrate)} clients with legacy phone/email data")
        print()
        
        migrated_count = 0
        error_count = 0
        
        for client in clients_to_migrate:
            try:
                print(f"Processing: {client.customer_code} - {client.first_name} {client.last_name}")
                
                # Initialize JSON arrays if None
                if client.phones is None:
                    client.phones = []
                if client.emails is None:
                    client.emails = []
                
                changes_made = False
                
                # Migrate phone fields
                legacy_phones = []
                if client.phone and client.phone.strip():
                    legacy_phones.append(('Primary', client.phone.strip()))
                if client.phone2 and client.phone2.strip():
                    legacy_phones.append(('Secondary', client.phone2.strip()))
                if client.phone3 and client.phone3.strip():
                    legacy_phones.append(('Other', client.phone3.strip()))
                
                # Add to JSON if not already there
                existing_phone_numbers = [p.get('number', '').lower() for p in client.phones]
                for label, number in legacy_phones:
                    if number.lower() not in existing_phone_numbers:
                        phone_entry = {
                            'type': 'mobile',  # default type
                            'label': label,
                            'number': number,
                            'isPrimary': label == 'Primary'
                        }
                        client.phones.append(phone_entry)
                        print(f"  + Added phone: {label} - {number}")
                        changes_made = True
                
                # Migrate email field
                if client.email and client.email.strip():
                    email = client.email.strip().lower()
                    existing_emails = [e.get('email', '').lower() for e in client.emails]
                    if email not in existing_emails:
                        email_entry = {
                            'email': email,
                            'label': 'Primary',
                            'isPrimary': True
                        }
                        client.emails.append(email_entry)
                        print(f"  + Added email: {email}")
                        changes_made = True
                
                if changes_made:
                    if not dry_run:
                        # Mark for update (flag_modified for JSON columns)
                        from sqlalchemy.orm.attributes import flag_modified
                        flag_modified(client, 'phones')
                        flag_modified(client, 'emails')
                        
                        # Optional: Clear legacy fields after migration
                        # client.phone = None
                        # client.phone2 = None
                        # client.phone3 = None
                        # client.email = None
                    
                    migrated_count += 1
                    print(f"  ✓ Migrated")
                else:
                    print(f"  - No changes needed")
                
                print()
                
            except Exception as e:
                error_count += 1
                print(f"  ✗ ERROR: {str(e)}")
                print()
        
        if not dry_run:
            try:
                db.session.commit()
                print("=" * 80)
                print(f"✓ MIGRATION COMPLETE")
                print(f"  Migrated: {migrated_count} clients")
                print(f"  Errors: {error_count} clients")
                print("=" * 80)
            except Exception as e:
                db.session.rollback()
                print(f"✗ ROLLBACK: {str(e)}")
        else:
            print("=" * 80)
            print(f"DRY RUN COMPLETE - NO CHANGES MADE")
            print(f"  Would migrate: {migrated_count} clients")
            print(f"  Errors: {error_count} clients")
            print("=" * 80)
            print()
            print("Run with --execute to perform actual migration")

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Migrate phone/email to JSON')
    parser.add_argument('--execute', action='store_true', 
                       help='Actually perform migration (default is dry-run)')
    args = parser.parse_args()
    
    migrate_phones_and_emails(dry_run=not args.execute)
```

**Run migration:**
```bash
cd "D:\Insurance Client Management"
.venv\Scripts\Activate.ps1

# Dry run first
python scripts/migration/migrate_phone_email_to_json.py

# If looks good, execute
python scripts/migration/migrate_phone_email_to_json.py --execute
```

#### Step 2: Update Backend Models (2 hours)

**File:** `models.py`

**Remove legacy fields from Client model:**

**Find:**
```python
class Client(db.Model):
    # ... existing fields ...
    phone = db.Column(db.String(50))
    phone2 = db.Column(db.String(50))
    phone3 = db.Column(db.String(50))
    email = db.Column(db.String(120))
    # ... more fields ...
    
    phones = db.Column(JSON)  # New JSON field
    emails = db.Column(JSON)  # New JSON field
```

**Replace with:**
```python
class Client(db.Model):
    # ... existing fields ...
    
    # JSON arrays for phones and emails
    phones = db.Column(JSON, nullable=False, default=list)
    emails = db.Column(JSON, nullable=False, default=list)
    
    # ... more fields ...
    
    # Helper methods for phone/email access
    @property
    def primary_phone(self):
        """Get primary phone number"""
        if not self.phones:
            return None
        primary = next((p for p in self.phones if p.get('isPrimary')), None)
        return primary.get('number') if primary else (self.phones[0].get('number') if self.phones else None)
    
    @property
    def primary_email(self):
        """Get primary email address"""
        if not self.emails:
            return None
        primary = next((e for e in self.emails if e.get('isPrimary')), None)
        return primary.get('email') if primary else (self.emails[0].get('email') if self.emails else None)
    
    def add_phone(self, number, phone_type='mobile', label='Primary', is_primary=False):
        """Add a phone number to the phones array"""
        if self.phones is None:
            self.phones = []
        
        phone_entry = {
            'type': phone_type,  # mobile, home, work, fax
            'label': label,
            'number': number,
            'isPrimary': is_primary
        }
        self.phones.append(phone_entry)
        flag_modified(self, 'phones')
    
    def add_email(self, email, label='Primary', is_primary=False):
        """Add an email to the emails array"""
        if self.emails is None:
            self.emails = []
        
        email_entry = {
            'email': email.lower(),
            'label': label,
            'isPrimary': is_primary
        }
        self.emails.append(email_entry)
        flag_modified(self, 'emails')
```

**Do the same for other models:**
- Contact model (has phone, email)
- InsuranceCompany model (has phone, email)
- Any other models with legacy fields

#### Step 3: Update Backend APIs (4 hours)

**Update all API endpoints that reference legacy fields:**

**Files to update:**
- app/api/client.py - GET/POST/PUT endpoints
- app/api/contact.py - GET/POST/PUT endpoints
- app/api/insurance_company.py - GET/POST/PUT endpoints
- app/api/outlook.py - lookup-by-email endpoint
- Any search/filter endpoints

**Example changes:**

**Before:**
```python
# app/api/client.py
@bp.route('/search', methods=['GET'])
def search_clients():
    q = request.args.get('q', '')
    clients = Client.query.filter(
        or_(
            Client.first_name.ilike(f'%{q}%'),
            Client.email.ilike(f'%{q}%'),  # OLD FIELD
            Client.phone.ilike(f'%{q}%')   # OLD FIELD
        )
    ).limit(10).all()
    return jsonify([c.to_dict() for c in clients])
```

**After:**
```python
# app/api/client.py
@bp.route('/search', methods=['GET'])
def search_clients():
    q = request.args.get('q', '')
    search_pattern = f'%{q}%'
    
    # Search in JSON arrays requires different approach
    clients = Client.query.filter(
        or_(
            Client.first_name.ilike(search_pattern),
            Client.last_name.ilike(search_pattern),
            Client.customer_code.ilike(search_pattern),
            # Search in JSON arrays (PostgreSQL)
            db.text(f"phones::text ILIKE :pattern"),
            db.text(f"emails::text ILIKE :pattern")
        )
    ).params(pattern=search_pattern).limit(10).all()
    
    return jsonify([c.to_dict() for c in clients])
```

**Update to_dict() methods:**
```python
# models.py - Client model
def to_dict(self):
    return {
        'customer_code': self.customer_code,
        'first_name': self.first_name,
        'last_name': self.last_name,
        'client_type': self.client_type,
        'phones': self.phones or [],  # JSON array
        'emails': self.emails or [],  # JSON array
        'primary_phone': self.primary_phone,  # Helper property
        'primary_email': self.primary_email,  # Helper property
        # ... other fields
    }
```

#### Step 4: Update Frontend Components (3 hours)

**Update all components that reference legacy phone/email fields:**

**Files to update:**
```
frontend-new/src/views/pages/clients/[customerCode].vue
frontend-new/src/views/pages/clients.vue
frontend-new/src/views/pages/contacts.vue
frontend-new/src/views/pages/insurance-companies.vue
frontend-new/src/components/ClientForm.vue (if exists)
frontend-new/src/components/ContactForm.vue (if exists)
```

**Example changes:**

**Before:**
```vue
<!-- Client detail view -->
<template>
  <div>
    <p><strong>Phone:</strong> {{ client.phone }}</p>
    <p><strong>Email:</strong> {{ client.email }}</p>
  </div>
</template>
```

**After:**
```vue
<template>
  <div>
    <!-- Display all phones -->
    <div v-if="client.phones && client.phones.length">
      <strong>Phones:</strong>
      <v-chip
        v-for="(phone, index) in client.phones"
        :key="index"
        :color="phone.isPrimary ? 'primary' : 'default'"
        class="ma-1"
      >
        <v-icon start>{{ getPhoneIcon(phone.type) }}</v-icon>
        {{ phone.number }}
        <v-tooltip activator="parent">
          {{ phone.label }} - {{ phone.type }}
        </v-tooltip>
      </v-chip>
    </div>
    
    <!-- Display all emails -->
    <div v-if="client.emails && client.emails.length">
      <strong>Emails:</strong>
      <v-chip
        v-for="(email, index) in client.emails"
        :key="index"
        :color="email.isPrimary ? 'primary' : 'default'"
        class="ma-1"
      >
        <v-icon start>mdi-email</v-icon>
        {{ email.email }}
        <v-tooltip activator="parent">{{ email.label }}</v-tooltip>
      </v-chip>
    </div>
  </div>
</template>

<script setup>
const getPhoneIcon = (type) => {
  const icons = {
    mobile: 'mdi-cellphone',
    home: 'mdi-home',
    work: 'mdi-office-building',
    fax: 'mdi-fax'
  }
  return icons[type] || 'mdi-phone'
}
</script>
```

**Create reusable components:**

**File:** `frontend-new/src/components/PhoneEmailDisplay.vue`
```vue
<template>
  <div class="phone-email-display">
    <!-- Phones -->
    <div v-if="phones && phones.length" class="mb-2">
      <strong v-if="showLabels">Phones:</strong>
      <v-chip
        v-for="(phone, index) in phones"
        :key="`phone-${index}`"
        :color="phone.isPrimary ? 'primary' : 'default'"
        :size="size"
        class="ma-1"
      >
        <v-icon start :size="size">{{ getPhoneIcon(phone.type) }}</v-icon>
        {{ formatPhone(phone.number) }}
        <v-tooltip activator="parent" location="top">
          {{ phone.label }} - {{ phone.type }}
          {{ phone.isPrimary ? ' (Primary)' : '' }}
        </v-tooltip>
      </v-chip>
    </div>
    
    <!-- Emails -->
    <div v-if="emails && emails.length">
      <strong v-if="showLabels">Emails:</strong>
      <v-chip
        v-for="(email, index) in emails"
        :key="`email-${index}`"
        :color="email.isPrimary ? 'primary' : 'default'"
        :size="size"
        class="ma-1"
      >
        <v-icon start :size="size">mdi-email</v-icon>
        {{ email.email }}
        <v-tooltip activator="parent" location="top">
          {{ email.label }}
          {{ email.isPrimary ? ' (Primary)' : '' }}
        </v-tooltip>
      </v-chip>
    </div>
  </div>
</template>

<script setup>
const props = defineProps({
  phones: { type: Array, default: () => [] },
  emails: { type: Array, default: () => [] },
  showLabels: { type: Boolean, default: true },
  size: { type: String, default: 'default' }
})

const getPhoneIcon = (type) => {
  const icons = {
    mobile: 'mdi-cellphone',
    home: 'mdi-home',
    work: 'mdi-office-building',
    fax: 'mdi-fax'
  }
  return icons[type] || 'mdi-phone'
}

const formatPhone = (number) => {
  // Format phone number (simple US format)
  const cleaned = number.replace(/\D/g, '')
  if (cleaned.length === 10) {
    return `(${cleaned.slice(0, 3)}) ${cleaned.slice(3, 6)}-${cleaned.slice(6)}`
  }
  return number
}
</script>
```

**File:** `frontend-new/src/components/PhoneEmailEditor.vue`
```vue
<template>
  <div class="phone-email-editor">
    <!-- Phone Editor -->
    <div class="mb-4">
      <h6 class="text-subtitle-1 mb-2">Phone Numbers</h6>
      <v-row v-for="(phone, index) in localPhones" :key="`phone-${index}`" class="mb-2">
        <v-col cols="12" md="3">
          <v-select
            v-model="phone.type"
            :items="phoneTypes"
            label="Type"
            density="compact"
          />
        </v-col>
        <v-col cols="12" md="3">
          <v-text-field
            v-model="phone.label"
            label="Label"
            density="compact"
          />
        </v-col>
        <v-col cols="12" md="4">
          <v-text-field
            v-model="phone.number"
            label="Number"
            density="compact"
          />
        </v-col>
        <v-col cols="12" md="2">
          <v-checkbox
            v-model="phone.isPrimary"
            label="Primary"
            density="compact"
            @update:model-value="setPrimaryPhone(index)"
          />
          <v-btn
            icon="mdi-delete"
            size="small"
            color="error"
            variant="text"
            @click="removePhone(index)"
          />
        </v-col>
      </v-row>
      <v-btn
        prepend-icon="mdi-plus"
        color="primary"
        variant="outlined"
        size="small"
        @click="addPhone"
      >
        Add Phone
      </v-btn>
    </div>
    
    <!-- Email Editor -->
    <div>
      <h6 class="text-subtitle-1 mb-2">Email Addresses</h6>
      <v-row v-for="(email, index) in localEmails" :key="`email-${index}`" class="mb-2">
        <v-col cols="12" md="4">
          <v-text-field
            v-model="email.label"
            label="Label"
            density="compact"
          />
        </v-col>
        <v-col cols="12" md="6">
          <v-text-field
            v-model="email.email"
            label="Email"
            type="email"
            density="compact"
          />
        </v-col>
        <v-col cols="12" md="2">
          <v-checkbox
            v-model="email.isPrimary"
            label="Primary"
            density="compact"
            @update:model-value="setPrimaryEmail(index)"
          />
          <v-btn
            icon="mdi-delete"
            size="small"
            color="error"
            variant="text"
            @click="removeEmail(index)"
          />
        </v-col>
      </v-row>
      <v-btn
        prepend-icon="mdi-plus"
        color="primary"
        variant="outlined"
        size="small"
        @click="addEmail"
      >
        Add Email
      </v-btn>
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'

const props = defineProps({
  phones: { type: Array, default: () => [] },
  emails: { type: Array, default: () => [] }
})

const emit = defineEmits(['update:phones', 'update:emails'])

const phoneTypes = ['mobile', 'home', 'work', 'fax']

const localPhones = ref([...props.phones])
const localEmails = ref([...props.emails])

// Watch for changes and emit
watch(localPhones, (newVal) => {
  emit('update:phones', newVal)
}, { deep: true })

watch(localEmails, (newVal) => {
  emit('update:emails', newVal)
}, { deep: true })

const addPhone = () => {
  localPhones.value.push({
    type: 'mobile',
    label: 'Primary',
    number: '',
    isPrimary: localPhones.value.length === 0
  })
}

const removePhone = (index) => {
  localPhones.value.splice(index, 1)
}

const setPrimaryPhone = (index) => {
  localPhones.value.forEach((phone, i) => {
    phone.isPrimary = i === index
  })
}

const addEmail = () => {
  localEmails.value.push({
    label: 'Primary',
    email: '',
    isPrimary: localEmails.value.length === 0
  })
}

const removeEmail = (index) => {
  localEmails.value.splice(index, 1)
}

const setPrimaryEmail = (index) => {
  localEmails.value.forEach((email, i) => {
    email.isPrimary = i === index
  })
}
</script>
```

**Update form components to use new editor:**
```vue
<!-- In client form -->
<PhoneEmailEditor
  v-model:phones="formData.phones"
  v-model:emails="formData.emails"
/>
```

#### Step 5: Database Migration (1 hour)

**Create Alembic migration to drop legacy columns:**

```bash
cd "D:\Insurance Client Management"
.venv\Scripts\Activate.ps1

# Generate migration
flask db revision -m "drop_legacy_phone_email_columns"
```

**Edit migration file:**
```python
# migrations/versions/XXXX_drop_legacy_phone_email_columns.py

def upgrade():
    # Drop legacy columns from Client table
    op.drop_column('client', 'phone')
    op.drop_column('client', 'phone2')
    op.drop_column('client', 'phone3')
    op.drop_column('client', 'email')
    
    # Drop from Contact table
    op.drop_column('contact', 'phone')
    op.drop_column('contact', 'email')
    
    # Drop from InsuranceCompany table
    op.drop_column('insurance_company', 'phone')
    op.drop_column('insurance_company', 'email')

def downgrade():
    # Restore columns (but data will be lost)
    op.add_column('client', sa.Column('phone', sa.String(50)))
    op.add_column('client', sa.Column('phone2', sa.String(50)))
    op.add_column('client', sa.Column('phone3', sa.String(50)))
    op.add_column('client', sa.Column('email', sa.String(120)))
    
    op.add_column('contact', sa.Column('phone', sa.String(50)))
    op.add_column('contact', sa.Column('email', sa.String(120)))
    
    op.add_column('insurance_company', sa.Column('phone', sa.String(50)))
    op.add_column('insurance_company', sa.Column('email', sa.String(120)))
```

**Run migration:**
```bash
flask db upgrade
```

**Checklist:**
- [ ] Create and test data migration script (dry run)
- [ ] Run migration script with --execute
- [ ] Update Client, Contact, InsuranceCompany models (remove legacy fields)
- [ ] Add helper methods (primary_phone, primary_email properties)
- [ ] Update all backend API endpoints to use JSON fields
- [ ] Update search/filter queries to work with JSON
- [ ] Create PhoneEmailDisplay.vue component
- [ ] Create PhoneEmailEditor.vue component
- [ ] Update all frontend views to use new components
- [ ] Test phone/email display in all views
- [ ] Test phone/email editing in forms
- [ ] Create Alembic migration to drop legacy columns
- [ ] Run database migration
- [ ] Test entire application end-to-end
- [ ] Commit: "feat: complete migration to phone/email JSON fields"

---

### Task 5: Update Memory Bank Documentation (6 hours)

**Objective:** Comprehensive update of /memory-bank/ to reflect all recent features and changes

**Current State:**
- memory-bank/ documentation is outdated
- Many new features not documented
- API changes not reflected
- Model changes not documented

**Files to update:**

#### File 1: memory-bank/progress.md (2 hours)

**Update with all completed features:**

```markdown
# Project Progress

Last Updated: January 31, 2026

## Completed Major Features

### Phase 1: Core System ✅
- [x] Client management (CRUD)
- [x] Policy management
- [x] Insurance company management
- [x] Contact management
- [x] User authentication (JWT)
- [x] Role-based access control

### Phase 2: Advanced Features ✅
- [x] Document generation system (Word templates)
- [x] Email template system with merge fields
- [x] Todo/task management
- [x] Policy renewal tracking
- [x] Referral management
- [x] Budget tracking system
- [x] Commercial applications (multi-step wizard)
- [x] Coverage schedule extraction
- [x] Policy event tracking

### Phase 3: Analytics & Reporting ✅
- [x] Dashboard with customizable cards
- [x] Analytics system (30+ metrics)
- [x] Earnings tracking
- [x] Commission calculations
- [x] Top performers/companies reports
- [x] Renewal forecasting

### Phase 4: Integrations ✅
- [x] Outlook add-in for email management
- [x] Document attachment from add-in
- [x] Email archiving
- [x] Todo creation from emails
- [x] Email template integration in add-in

### Phase 5: Data Quality ✅
- [x] Optimistic locking (version control)
- [x] Audit logging system
- [x] Data integrity checks page
- [x] Duplicate detection
- [x] JSON phone/email fields migration

### Phase 6: Developer Experience ✅
- [x] APIFairy implementation for API documentation
- [x] OpenAPI/Swagger documentation
- [x] Request/response schemas
- [x] Input validation

## Current Sprint: Code Cleanup & Optimization (Week 1)

**In Progress:**
- [ ] Remove debug console.log/print statements
- [ ] Remove ARCHIVED code blocks
- [ ] Fix duplicate imports
- [ ] Pin dependency versions
- [ ] Complete APIFairy implementation
- [ ] Finish phone/email JSON migration
- [ ] Update all memory-bank documentation

## Next Up: Performance Optimization (Week 2)

**Planned:**
- [ ] Add pagination to remaining endpoints
- [ ] Optimize client merge operation
- [ ] Implement query optimization
- [ ] Add database indexes where needed

## Technical Debt Items

**High Priority:**
- Console.log/print statement cleanup (30+)
- Missing pagination on 6 endpoints
- Large files need splitting (models.py: 1591 lines)

**Medium Priority:**
- Error handling standardization
- Service layer extraction
- Create constants module

**Low Priority:**
- Comprehensive test suite
- Performance monitoring
- Caching layer
```

#### File 2: memory-bank/techContext.md (2 hours)

**Update technology stack and architecture:**

```markdown
# Technical Context

Last Updated: January 31, 2026

## Technology Stack

### Backend
- **Framework:** Flask 3.x
- **Database:** PostgreSQL 15+
- **ORM:** SQLAlchemy 2.x with Flask-SQLAlchemy
- **Migrations:** Alembic via Flask-Migrate
- **Authentication:** JWT tokens (Flask-JWT-Extended)
- **API Documentation:** APIFairy (OpenAPI 3.0)
- **Session:** Flask-Session (PostgreSQL-backed)
- **Document Generation:** 
  - python-docx (Word documents)
  - docxtpl (template rendering)
  - reportlab (PDF generation)

### Frontend
- **Framework:** Vue 3 (Composition API)
- **Build Tool:** Vite 7.0
- **UI Library:** Vuetify 3.7
- **State Management:** Pinia
- **HTTP Client:** Axios
- **Router:** Vue Router 4

### Development Tools
- **Backend Testing:** pytest (being implemented)
- **Frontend Testing:** vitest (being implemented)
- **Linting:** ESLint, Stylelint
- **Code Quality:** APIFairy schemas for validation

### Infrastructure
- **Web Server:** Nginx (production)
- **App Server:** Gunicorn (production)
- **Docker:** Multi-container deployment
- **Domains:**
  - Frontend: insurance.kmartel.com
  - Backend API: api.kmartel.com

## Architecture Overview

### Backend Structure
```
app/
├── __init__.py           # App factory, blueprint registration
├── config.py             # Configuration (dev/prod)
├── extensions.py         # Flask extensions (CORS, SQLAlchemy, etc.)
├── auth.py               # Authentication (JWT middleware)
├── admin_views.py        # Flask-Admin custom views
├── api/                  # API blueprints (26+ files)
│   ├── client.py         # Client CRUD (7 endpoints)
│   ├── policy.py         # Policy CRUD (5 endpoints)
│   ├── todo.py           # Todo management (7 endpoints)
│   ├── analytics.py      # Business metrics (8 endpoints)
│   ├── dashboard.py      # Dashboard data (4 endpoints)
│   ├── document.py       # Document generation (13 endpoints)
│   ├── template.py       # Document templates
│   ├── email_template.py # Email templates (8 endpoints)
│   ├── outlook.py        # Outlook add-in APIs (4 endpoints)
│   └── ... (17 more files)
├── schemas/              # APIFairy/Marshmallow schemas
│   ├── client_schemas.py
│   ├── policy_schemas.py
│   ├── common_schemas.py
│   └── ...
├── utils/                # Utility modules
│   ├── query_optimization.py  # Query helpers
│   ├── audit_log.py          # Audit logging
│   └── email_renderer.py     # Email template rendering
└── services/             # Business logic layer (being created)

models.py                 # Database models (34 models)
run.py                    # Application entry point
```

### Frontend Structure
```
frontend-new/src/
├── main.js               # App initialization
├── App.vue              # Root component
├── views/
│   └── pages/           # Main pages (23 files)
│       ├── dashboard.vue
│       ├── clients.vue
│       ├── policies.vue
│       ├── clients/[customerCode].vue  # Client detail
│       └── ...
├── components/          # Reusable components (16+ files)
│   ├── PhoneEmailDisplay.vue    # New component
│   ├── PhoneEmailEditor.vue     # New component
│   └── ...
├── services/
│   └── api.js           # Axios instance + API functions
├── stores/              # Pinia stores
├── plugins/             # Vue plugins (Vuetify, Router)
└── @layouts/            # Layout components

outlook-addin/           # Outlook add-in (Office.js)
├── taskpane.html        # Add-in UI
├── taskpane.js          # Add-in logic (Vue 3)
├── commands.html        # Function file
└── manifest.xml         # Add-in manifest
```

## Database Schema

### Core Models (34 total)

**Client Management:**
- Client (extended with phones/emails JSON)
- Contact
- Referral

**Policy Management:**
- Policy
- Policy_Type
- PolicyEvent
- InsuranceCompany
- CommercialCoverage
- CommercialApplication

**Document Management:**
- Document
- DocumentTemplate
- DocumentCategory
- DocumentGenerationLog
- ClientDocument

**Communication:**
- EmailTemplate
- TodoItem

**Financial:**
- Budget
- BudgetMonth
- VehicleExpense
- HomeOfficeExpense
- HomeOfficeSettings
- TaxCategory
- TaxBracket
- TaxProfile

**System:**
- User
- Role
- RefreshToken
- AuditLog
- SystemSettings
- PersonalInfo

### Key Database Features

**Optimistic Locking:**
- Client, Policy, Contact, InsuranceCompany models have `version` field
- All updates check version and increment on success
- Returns 409 on version conflict

**JSON Columns:**
- Client.phones: `[{type, label, number, isPrimary}]`
- Client.emails: `[{email, label, isPrimary}]`
- SystemSettings.value: Flexible settings storage
- CommercialApplication.coverage_details: Complex nested data

**Indexes:**
- All foreign keys indexed
- Lookup fields indexed (customer_code, policy_number, email)
- Date fields indexed for sorting/filtering

**Audit Trail:**
- AuditLog tracks all create/update/delete operations
- Stores user, action, entity type, entity ID, old/new values
- Automatic via audit_log.py utility

## API Design

### Authentication Flow
1. POST /auth/login → Returns JWT access token + refresh token
2. Include token in all requests: `Authorization: Bearer <token>`
3. Token expires after 1 hour
4. Refresh with POST /auth/refresh using refresh token

### Pagination Pattern
```json
GET /api/clients?page=1&per_page=20&sort_by=customer_code&order=asc

Response:
{
  "clients": [...],
  "total": 150,
  "page": 1,
  "per_page": 20,
  "pages": 8
}
```

### Error Responses
```json
{
  "error": "Error type",
  "message": "Human-readable message",
  "code": 400
}
```

### Version Conflict (409)
```json
{
  "error": "Version conflict",
  "message": "Resource was modified by another user",
  "current_version": 5,
  "provided_version": 4
}
```

## Frontend State Management

### Pinia Stores
- Auth store: JWT token, user info, login/logout
- Client store: Cached client data, active client
- Dashboard store: Card preferences, layout
- Theme store: Dark mode, customization

### API Service Pattern
```javascript
// Centralized API client
import axios from 'axios'

const apiClient = axios.create({
  baseURL: 'https://api.kmartel.com',
  timeout: 30000
})

// Request interceptor (add JWT)
apiClient.interceptors.request.use(config => {
  const token = localStorage.getItem('jwt_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// Response interceptor (handle errors)
apiClient.interceptors.response.use(
  response => response,
  error => {
    if (error.response?.status === 401) {
      // Redirect to login
    }
    return Promise.reject(error)
  }
)

export const clientApi = {
  getAll: (params) => apiClient.get('/api/clients', { params }),
  getOne: (code) => apiClient.get(`/api/clients/${code}`),
  create: (data) => apiClient.post('/api/clients', data),
  update: (code, data) => apiClient.put(`/api/clients/${code}`, data),
  delete: (code) => apiClient.delete(`/api/clients/${code}`)
}
```

## Performance Considerations

### Backend Optimization
- Query optimization utilities (joinedload for relationships)
- Pagination on list endpoints (20 per page default)
- Database indexes on frequently queried fields
- Optimistic locking prevents lost updates

### Frontend Optimization
- Vue 3 Composition API (better performance than Options API)
- Vite for fast HMR and optimized builds
- Lazy loading for routes
- Component-level caching where appropriate

### Known Performance Issues (Being Addressed)
- 6 endpoints without pagination (being fixed Week 2)
- Client merge operation uses sequential queries (being optimized Week 2)
- No response caching (Redis layer planned Month 3)

## Security Features

### Authentication
- JWT with 1-hour expiration
- Refresh tokens for extended sessions
- HttpOnly cookies (production)

### Authorization
- Role-based access control (admin, operator, viewer)
- Endpoint-level auth via @token_required
- Frontend route guards

### Data Protection
- Password hashing (bcrypt)
- CORS configured for specific domains
- SQL injection prevention (SQLAlchemy parameterized queries)
- XSS protection headers
- CSRF protection

### Audit Trail
- All modifications logged with user, timestamp, changes
- Optimistic locking prevents concurrent update issues

## Development Workflow

### Backend Development
```bash
# Activate virtual environment
.venv\Scripts\Activate.ps1

# Run development server
python run.py

# Create database migration
flask db revision -m "description"
flask db upgrade

# Run tests (being implemented)
pytest
```

### Frontend Development
```bash
cd frontend-new

# Install dependencies
npm install

# Run dev server
npm run dev

# Build for production
npm run build

# Lint code
npm run lint
```

### Docker Deployment
```bash
# Build and start all services
docker-compose up -d

# View logs
docker-compose logs -f

# Rebuild specific service
docker-compose up -d --build frontend
```

## Environment Variables

### Backend (.env)
```bash
FLASK_ENV=development
DATABASE_URL=postgresql://user:pass@localhost:5432/db
SECRET_KEY=your-secret-key
JWT_SECRET_KEY=your-jwt-secret
CORS_ORIGINS=https://insurance.kmartel.com
```

### Frontend (.env)
```bash
VITE_API_BASE_URL=https://api.kmartel.com
VITE_APP_TITLE=Insurance Client Management
```

## Monitoring & Logging

### Current Logging
- Startup logs in run.py, app/__init__.py
- Error logging via try/catch blocks
- Audit logs in database

### Planned Improvements (Week 6+)
- Centralized logging system (replace print statements)
- Structured logging (JSON format)
- Log aggregation (considering: Sentry, Grafana Cloud)
- Performance monitoring (APM)
- Error tracking with stack traces

## Testing Strategy (Being Implemented)

### Backend Testing (pytest)
- Unit tests for models
- API endpoint tests
- Integration tests for complex operations (merges, document generation)
- Test database with fixtures

### Frontend Testing (vitest)
- Component unit tests
- Integration tests for forms
- E2E tests for critical flows (login, create client, generate document)

## Deployment Architecture

### Production Setup
```
Internet
    │
    ├─> Nginx (insurance.kmartel.com:443)
    │       └─> Vue Frontend (static files)
    │
    └─> Nginx (api.kmartel.com:443)
            └─> Gunicorn (Flask app)
                    └─> PostgreSQL Database
```

### Docker Containers
- frontend: Nginx serving Vue build
- backend: Gunicorn running Flask
- database: PostgreSQL 15
- (future) cache: Redis for caching layer

## API Documentation

### Swagger UI
- URL: https://api.kmartel.com/api/docs
- Auto-generated from APIFairy schemas
- Interactive testing interface
- Request/response examples

### OpenAPI Spec
- URL: https://api.kmartel.com/api/apispec.json
- OpenAPI 3.0 format
- Can import into Postman, Insomnia, etc.
```

#### File 3: memory-bank/models/phone-email-json.md (1 hour)

**Create new documentation file:**

```markdown
# Phone & Email JSON Fields System

Last Updated: January 31, 2026

## Overview

The system uses JSON array fields to store multiple phone numbers and email addresses for clients, contacts, and insurance companies. This replaces the legacy single-field approach with a flexible multi-entry system.

## Data Structure

### Phone Entry Format
```json
{
  "type": "mobile",           // mobile, home, work, fax
  "label": "Primary",         // User-defined label
  "number": "(555) 123-4567", // Formatted number
  "isPrimary": true           // Only one phone should be primary
}
```

### Email Entry Format
```json
{
  "email": "john@example.com", // Email address (lowercase)
  "label": "Work",             // User-defined label
  "isPrimary": true            // Only one email should be primary
}
```

### Example Client Data
```json
{
  "customer_code": "CLIENT001",
  "first_name": "John",
  "last_name": "Doe",
  "phones": [
    {
      "type": "mobile",
      "label": "Primary",
      "number": "(555) 123-4567",
      "isPrimary": true
    },
    {
      "type": "work",
      "label": "Office",
      "number": "(555) 987-6543",
      "isPrimary": false
    }
  ],
  "emails": [
    {
      "email": "john@example.com",
      "label": "Personal",
      "isPrimary": true
    },
    {
      "email": "jdoe@work.com",
      "label": "Work",
      "isPrimary": false
    }
  ]
}
```

## Models

### Client Model (models.py)
```python
class Client(db.Model):
    __tablename__ = 'client'
    
    # ... other fields ...
    
    phones = db.Column(JSON, nullable=False, default=list)
    emails = db.Column(JSON, nullable=False, default=list)
    
    @property
    def primary_phone(self):
        """Get primary phone number"""
        if not self.phones:
            return None
        primary = next((p for p in self.phones if p.get('isPrimary')), None)
        return primary.get('number') if primary else (
            self.phones[0].get('number') if self.phones else None
        )
    
    @property
    def primary_email(self):
        """Get primary email address"""
        if not self.emails:
            return None
        primary = next((e for e in self.emails if e.get('isPrimary')), None)
        return primary.get('email') if primary else (
            self.emails[0].get('email') if self.emails else None
        )
    
    def add_phone(self, number, phone_type='mobile', label='Primary', is_primary=False):
        """Add a phone number to the phones array"""
        if self.phones is None:
            self.phones = []
        
        phone_entry = {
            'type': phone_type,
            'label': label,
            'number': number,
            'isPrimary': is_primary
        }
        self.phones.append(phone_entry)
        flag_modified(self, 'phones')
    
    def add_email(self, email, label='Primary', is_primary=False):
        """Add an email to the emails array"""
        if self.emails is None:
            self.emails = []
        
        email_entry = {
            'email': email.lower(),
            'label': label,
            'isPrimary': is_primary
        }
        self.emails.append(email_entry)
        flag_modified(self, 'emails')
```

### Also Used In
- Contact model
- InsuranceCompany model

## API Usage

### Get Client with Phones/Emails
```bash
GET /api/clients/CLIENT001

Response:
{
  "customer_code": "CLIENT001",
  "first_name": "John",
  "last_name": "Doe",
  "phones": [...],
  "emails": [...],
  "primary_phone": "(555) 123-4567",  # Helper property
  "primary_email": "john@example.com"  # Helper property
}
```

### Create Client with Phones/Emails
```bash
POST /api/clients
Content-Type: application/json

{
  "customer_code": "CLIENT002",
  "first_name": "Jane",
  "last_name": "Smith",
  "phones": [
    {
      "type": "mobile",
      "label": "Primary",
      "number": "(555) 111-2222",
      "isPrimary": true
    }
  ],
  "emails": [
    {
      "email": "jane@example.com",
      "label": "Personal",
      "isPrimary": true
    }
  ]
}
```

### Update Phones/Emails
```bash
PUT /api/clients/CLIENT001
Content-Type: application/json

{
  "phones": [
    {
      "type": "mobile",
      "label": "Primary",
      "number": "(555) 999-8888",  # Updated number
      "isPrimary": true
    },
    {
      "type": "home",
      "label": "Home",
      "number": "(555) 777-6666",  # New phone
      "isPrimary": false
    }
  ],
  "version": 5  # Required for optimistic locking
}
```

### Search by Phone/Email (PostgreSQL)
```python
# Search in JSON arrays
search_pattern = f'%{query}%'
clients = Client.query.filter(
    or_(
        Client.first_name.ilike(search_pattern),
        db.text("phones::text ILIKE :pattern"),
        db.text("emails::text ILIKE :pattern")
    )
).params(pattern=search_pattern).all()
```

## Frontend Components

### PhoneEmailDisplay Component

**Usage:**
```vue
<PhoneEmailDisplay
  :phones="client.phones"
  :emails="client.emails"
  :show-labels="true"
  size="default"
/>
```

**Features:**
- Displays all phones with icons based on type
- Displays all emails with email icon
- Primary entries highlighted in color
- Tooltips show labels
- Responsive chip layout

### PhoneEmailEditor Component

**Usage:**
```vue
<PhoneEmailEditor
  v-model:phones="formData.phones"
  v-model:emails="formData.emails"
/>
```

**Features:**
- Add/remove phone entries
- Select phone type (mobile/home/work/fax)
- Custom labels
- Set primary flag (only one can be primary)
- Add/remove email entries
- Validation (required fields, email format)

## Migration from Legacy Fields

### Legacy Field Structure (Deprecated)
```python
# OLD - No longer used
phone = db.Column(db.String(50))
phone2 = db.Column(db.String(50))
phone3 = db.Column(db.String(50))
email = db.Column(db.String(120))
```

### Migration Process

**Step 1: Run migration script**
```bash
python scripts/migration/migrate_phone_email_to_json.py --execute
```

**Step 2: Database migration**
```bash
flask db upgrade  # Drops legacy columns
```

**Migration Script Logic:**
1. Find all records with legacy data
2. Convert to JSON format:
   - phone → phones[0] with label "Primary"
   - phone2 → phones[1] with label "Secondary"
   - phone3 → phones[2] with label "Other"
   - email → emails[0] with label "Primary"
3. Preserve existing JSON data (no overwrites)
4. Flag modified for SQLAlchemy to detect changes
5. Optional: Clear legacy fields after migration

## Best Practices

### Backend

**Always use flag_modified for JSON updates:**
```python
from sqlalchemy.orm.attributes import flag_modified

client.phones.append(new_phone)
flag_modified(client, 'phones')  # Required!
db.session.commit()
```

**Initialize arrays properly:**
```python
# In model definition
phones = db.Column(JSON, nullable=False, default=list)

# When creating new record
client = Client(
    customer_code='NEW001',
    phones=[],  # Initialize as empty array
    emails=[]
)
```

**Use helper properties:**
```python
# Instead of:
primary_phone = next((p for p in client.phones if p.get('isPrimary')), None)

# Use:
primary_phone = client.primary_phone  # Property handles the logic
```

### Frontend

**Always check for null/undefined:**
```vue
<div v-if="client.phones && client.phones.length">
  <!-- Display phones -->
</div>
```

**Use reusable components:**
```vue
<!-- Instead of custom phone/email display in every view -->
<PhoneEmailDisplay :phones="client.phones" :emails="client.emails" />
```

**Validate before submit:**
```javascript
const validatePhones = (phones) => {
  if (!phones || phones.length === 0) {
    return 'At least one phone number is required'
  }
  
  const hasPrimary = phones.some(p => p.isPrimary)
  if (!hasPrimary) {
    return 'One phone must be marked as primary'
  }
  
  return null
}
```

## Database Indexes

**Searching JSON fields (PostgreSQL):**
```sql
-- Create GIN index for JSON search (if needed for performance)
CREATE INDEX idx_client_phones_gin ON client USING gin (phones);
CREATE INDEX idx_client_emails_gin ON client USING gin (emails);
```

**Note:** Full-text search on JSON is slower than regular columns. For high-performance search, consider:
1. Materialized view with extracted phones/emails
2. Dedicated search table
3. Elasticsearch integration

## Validation Rules

### Phone Numbers
- Required: number field
- Optional: type, label, isPrimary
- Format: Any format accepted (US/international)
- Only one phone can have isPrimary=true

### Emails
- Required: email field
- Must be valid email format
- Stored lowercase
- Optional: label, isPrimary
- Only one email can have isPrimary=true

## APIFairy Schemas

```python
# app/schemas/client_schemas.py
from marshmallow import Schema, fields, validates, ValidationError

class PhoneSchema(Schema):
    type = fields.String(validate=validate.OneOf(['mobile', 'home', 'work', 'fax']))
    label = fields.String(required=True)
    number = fields.String(required=True)
    isPrimary = fields.Boolean(missing=False)

class EmailSchema(Schema):
    email = fields.Email(required=True)
    label = fields.String(required=True)
    isPrimary = fields.Boolean(missing=False)
    
    @validates('email')
    def lowercase_email(self, value):
        return value.lower()

class ClientSchema(ma.SQLAlchemyAutoSchema):
    phones = fields.List(fields.Nested(PhoneSchema))
    emails = fields.List(fields.Nested(EmailSchema))
    
    @validates('phones')
    def validate_phones(self, value):
        if not value or len(value) == 0:
            raise ValidationError('At least one phone number is required')
        
        primary_count = sum(1 for p in value if p.get('isPrimary'))
        if primary_count > 1:
            raise ValidationError('Only one phone can be primary')
```

## Troubleshooting

### JSON changes not persisting
**Problem:** Updated phones/emails but changes don't save
**Solution:** Use `flag_modified(object, 'phones')` after modifying JSON

### Primary flag on multiple entries
**Problem:** Multiple phones/emails marked as primary
**Solution:** Frontend should enforce single primary; backend validation catches this

### Search not finding entries
**Problem:** Searching by phone/email returns no results
**Solution:** Use PostgreSQL text cast: `phones::text ILIKE :pattern`

### Migration script errors
**Problem:** Migration fails with JSON decode error
**Solution:** Check for invalid JSON in existing data; script handles this gracefully

## Future Enhancements

**Planned:**
- Phone number formatting/validation (libphonenumber)
- Email verification system
- SMS integration using phone numbers
- Email campaign tracking
- Export phones/emails to CSV
- Bulk import from spreadsheet

**Under Consideration:**
- Move to dedicated phone/email tables for better search performance
- Add phone/email type icons in UI
- Click-to-call / click-to-email functionality
- Phone number masking for privacy
```

#### File 4: memory-bank/api/apifairy-implementation.md (1 hour)

**Create new documentation file for APIFairy:**

```markdown
# APIFairy Implementation Guide

Last Updated: January 31, 2026

## Overview

APIFairy is implemented across all API endpoints to provide:
- Automatic OpenAPI/Swagger documentation
- Request/response schema validation
- Type-safe API contracts
- Interactive API testing interface

## Access Points

**Swagger UI:** https://api.kmartel.com/api/docs  
**OpenAPI Spec:** https://api.kmartel.com/api/apispec.json

## Schema Organization

All schemas located in `app/schemas/` directory:

```
app/schemas/
├── __init__.py
├── common_schemas.py         # Pagination, errors, success
├── client_schemas.py         # Client CRUD schemas
├── policy_schemas.py         # Policy CRUD schemas
├── todo_schemas.py           # Todo CRUD schemas
├── document_schemas.py       # Document generation schemas
├── email_template_schemas.py # Email template schemas
└── ... (one per domain)
```

## Standard Decorators

### @authenticate
```python
from apifairy import authenticate
from app.auth import token_auth

@bp.route('/protected', methods=['GET'])
@authenticate(token_auth)  # Requires valid JWT
def protected_endpoint():
    return {'message': 'success'}
```

### @arguments (Request Validation)
```python
from apifairy import arguments
from app.schemas.client_schemas import ClientCreateSchema

@bp.route('/', methods=['POST'])
@authenticate(token_auth)
@arguments(ClientCreateSchema)  # Validates request body
def create_client(args):
    # args is validated dict matching schema
    client = Client(**args)
    db.session.add(client)
    db.session.commit()
    return client
```

**Query Parameters:**
```python
from app.schemas.common_schemas import PaginationSchema

@arguments(PaginationSchema, location='query')
def get_clients(args):
    page = args['page']  # Validated integer
    per_page = args['per_page']  # Validated integer
    # ...
```

### @response (Response Serialization)
```python
from apifairy import response
from app.schemas.client_schemas import ClientSchema, ClientListSchema

@bp.route('/<code>', methods=['GET'])
@authenticate(token_auth)
@response(ClientSchema)  # Serializes response
def get_client(code):
    client = Client.query.filter_by(customer_code=code).first_or_404()
    return client  # Auto-serialized to JSON using ClientSchema

@bp.route('/', methods=['GET'])
@authenticate(token_auth)
@arguments(PaginationSchema, location='query')
@response(ClientListSchema)
def get_clients(args):
    # Returns dict with 'clients', 'total', 'page', etc.
    pagination = Client.query.paginate(...)
    return {
        'clients': pagination.items,  # Auto-serialized
        'total': pagination.total,
        'page': args['page'],
        'per_page': args['per_page'],
        'pages': pagination.pages
    }
```

**Status Codes:**
```python
@response(ClientSchema, 201)  # Created
def create_client(args):
    # Returns 201 status code
    return client

@response(None, 204)  # No Content
def delete_client(code):
    # Returns 204 with no body
    Client.query.filter_by(customer_code=code).delete()
    db.session.commit()
```

### @other_responses (Error Documentation)
```python
from apifairy import other_responses
from app.schemas.common_schemas import ErrorSchema, VersionConflictSchema

@bp.route('/<code>', methods=['PUT'])
@authenticate(token_auth)
@body(ClientUpdateSchema)
@response(ClientSchema)
@other_responses({
    400: ErrorSchema,           # Bad request
    401: 'Unauthorized',        # String description
    404: 'Client not found',
    409: VersionConflictSchema, # Version conflict with schema
    500: ErrorSchema            # Internal error
})
def update_client(code, args):
    # Documents all possible error responses
    client = Client.query.filter_by(customer_code=code).first_or_404()
    
    if client.version != args['version']:
        return {
            'error': 'Version conflict',
            'current_version': client.version,
            'provided_version': args['version']
        }, 409
    
    # ... update logic
    return client
```

## Common Schema Patterns

### Pagination Schema
```python
# app/schemas/common_schemas.py
class PaginationSchema(Schema):
    page = fields.Integer(missing=1, validate=validate.Range(min=1))
    per_page = fields.Integer(missing=20, validate=validate.Range(min=1, max=100))
    sort_by = fields.String(missing='id')
    order = fields.String(missing='asc', validate=validate.OneOf(['asc', 'desc']))
```

### List Response Schema
```python
class ClientListSchema(Schema):
    clients = fields.List(fields.Nested(ClientSchema))
    total = fields.Integer()
    page = fields.Integer()
    per_page = fields.Integer()
    pages = fields.Integer()
```

### Create Schema (All Required)
```python
class ClientCreateSchema(Schema):
    customer_code = fields.String(required=True, validate=validate.Length(min=1, max=50))
    first_name = fields.String(required=True, validate=validate.Length(min=1, max=100))
    last_name = fields.String(required=True, validate=validate.Length(min=1, max=100))
    # ... all fields required for creation
    
    @validates('customer_code')
    def validate_unique(self, value):
        if Client.query.filter_by(customer_code=value).first():
            raise ValidationError('Customer code already exists')
```

### Update Schema (All Optional)
```python
class ClientUpdateSchema(Schema):
    first_name = fields.String(validate=validate.Length(min=1, max=100))
    last_name = fields.String(validate=validate.Length(min=1, max=100))
    # ... all fields optional
    version = fields.Integer(required=True)  # EXCEPT version for optimistic locking
```

### Error Schemas
```python
class ErrorSchema(Schema):
    error = fields.String(required=True)
    message = fields.String()
    code = fields.Integer()

class VersionConflictSchema(Schema):
    error = fields.String(required=True)
    message = fields.String(required=True)
    current_version = fields.Integer()
    provided_version = fields.Integer()

class ValidationErrorSchema(Schema):
    error = fields.String(required=True)
    message = fields.String(required=True)
    errors = fields.Dict()  # Field-level errors
```

## SQLAlchemyAutoSchema Usage

**Auto-generate from model:**
```python
from app.extensions import ma
import models

class ClientSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = models.Client
        load_instance = True  # Load as model instance (for create/update)
        include_fk = True     # Include foreign keys
        exclude = ('password_hash',)  # Exclude sensitive fields
    
    # Override JSON fields for proper serialization
    phones = fields.List(fields.Dict())
    emails = fields.List(fields.Dict())
    
    # Add computed fields
    full_name = fields.Method('get_full_name')
    full_address = fields.Method('get_full_address')
    
    def get_full_name(self, obj):
        return f"{obj.first_name} {obj.last_name}"
    
    def get_full_address(self, obj):
        return obj.get_full_address()
```

## Endpoint Pattern Example

**Complete CRUD with APIFairy:**
```python
from flask import Blueprint
from apifairy import authenticate, arguments, body, response, other_responses
from app.auth import token_auth
from app.schemas.client_schemas import (
    ClientSchema, ClientListSchema, ClientCreateSchema, 
    ClientUpdateSchema, ClientSearchSchema
)
from app.schemas.common_schemas import (
    PaginationSchema, ErrorSchema, VersionConflictSchema
)
import models
from app.extensions import db

bp = Blueprint('clients', __name__)

@bp.route('/', methods=['GET'])
@authenticate(token_auth)
@arguments(PaginationSchema, location='query')
@response(ClientListSchema)
@other_responses({401: 'Unauthorized', 500: ErrorSchema})
def get_clients(args):
    """Get paginated list of clients"""
    query = models.Client.query
    pagination = query.paginate(
        page=args['page'],
        per_page=args['per_page'],
        error_out=False
    )
    return {
        'clients': pagination.items,
        'total': pagination.total,
        'page': args['page'],
        'per_page': args['per_page'],
        'pages': pagination.pages
    }

@bp.route('/<customer_code>', methods=['GET'])
@authenticate(token_auth)
@response(ClientSchema)
@other_responses({401: 'Unauthorized', 404: 'Not found', 500: ErrorSchema})
def get_client(customer_code):
    """Get single client by customer code"""
    client = models.Client.query.filter_by(
        customer_code=customer_code
    ).first_or_404()
    return client

@bp.route('/', methods=['POST'])
@authenticate(token_auth)
@body(ClientCreateSchema)
@response(ClientSchema, 201)
@other_responses({
    400: ErrorSchema,
    401: 'Unauthorized',
    409: 'Customer code already exists',
    500: ErrorSchema
})
def create_client(args):
    """Create a new client"""
    client = models.Client(**args)
    db.session.add(client)
    db.session.commit()
    return client

@bp.route('/<customer_code>', methods=['PUT'])
@authenticate(token_auth)
@body(ClientUpdateSchema)
@response(ClientSchema)
@other_responses({
    400: ErrorSchema,
    401: 'Unauthorized',
    404: 'Not found',
    409: VersionConflictSchema,
    500: ErrorSchema
})
def update_client(customer_code, args):
    """Update client information"""
    client = models.Client.query.filter_by(
        customer_code=customer_code
    ).first_or_404()
    
    # Optimistic locking check
    if client.version != args['version']:
        return {
            'error': 'Version conflict',
            'message': 'Client was modified by another user',
            'current_version': client.version,
            'provided_version': args['version']
        }, 409
    
    # Update fields
    for key, value in args.items():
        if key != 'version' and hasattr(client, key):
            setattr(client, key, value)
    
    client.version += 1
    db.session.commit()
    return client

@bp.route('/<customer_code>', methods=['DELETE'])
@authenticate(token_auth)
@response(None, 204)
@other_responses({
    401: 'Unauthorized',
    404: 'Not found',
    500: ErrorSchema
})
def delete_client(customer_code):
    """Delete a client"""
    client = models.Client.query.filter_by(
        customer_code=customer_code
    ).first_or_404()
    db.session.delete(client)
    db.session.commit()

@bp.route('/search', methods=['GET'])
@authenticate(token_auth)
@arguments(ClientSearchSchema, location='query')
@response(ClientListSchema)
@other_responses({401: 'Unauthorized', 500: ErrorSchema})
def search_clients(args):
    """Search clients by name, email, or phone"""
    search = f"%{args['q']}%"
    clients = models.Client.query.filter(
        db.or_(
            models.Client.first_name.ilike(search),
            models.Client.last_name.ilike(search),
            models.Client.customer_code.ilike(search)
        )
    ).limit(args['limit']).all()
    
    return {
        'clients': clients,
        'total': len(clients),
        'page': 1,
        'per_page': args['limit'],
        'pages': 1
    }
```

## Configuration

**File:** `app/config.py`
```python
class Config:
    # APIFairy Configuration
    APIFAIRY_TITLE = 'Insurance Client Management API'
    APIFAIRY_VERSION = '1.0'
    APIFAIRY_DESCRIPTION = '''Complete API for insurance management...'''
    APIFAIRY_UI_PATH = '/api/docs'
    APIFAIRY_APISPEC_PATH = '/api/apispec.json'
    
    APIFAIRY_TAGS = [
        {'name': 'Clients', 'description': 'Client management'},
        {'name': 'Policies', 'description': 'Policy operations'},
        # ... more tags
    ]
```

## Swagger UI Features

**Available at:** `/api/docs`

- Interactive API testing
- Try out endpoints with real authentication
- View request/response schemas
- See all possible status codes
- Copy cURL commands
- Download OpenAPI spec

**Using Swagger UI:**
1. Click "Authorize" button
2. Enter JWT token: `Bearer <your_token>`
3. Click endpoint to expand
4. Click "Try it out"
5. Fill in parameters
6. Click "Execute"
7. View response

## Validation Examples

### Field-Level Validation
```python
class ClientCreateSchema(Schema):
    customer_code = fields.String(
        required=True,
        validate=[
            validate.Length(min=1, max=50),
            validate.Regexp(r'^[A-Z0-9]+$', error='Must be alphanumeric uppercase')
        ]
    )
    
    email = fields.Email(required=True)  # Built-in email validation
    
    age = fields.Integer(
        validate=validate.Range(min=18, max=120)
    )
    
    status = fields.String(
        validate=validate.OneOf(['active', 'inactive', 'pending'])
    )
```

### Custom Validation
```python
from marshmallow import validates, ValidationError

class ClientCreateSchema(Schema):
    @validates('customer_code')
    def validate_customer_code(self, value):
        """Ensure customer code is unique"""
        if models.Client.query.filter_by(customer_code=value).first():
            raise ValidationError('Customer code already exists')
    
    @validates('email')
    def validate_email(self, value):
        """Ensure email is unique"""
        if models.Client.query.filter_by(email=value).first():
            raise ValidationError('Email already registered')
```

### Cross-Field Validation
```python
from marshmallow import validates_schema

class DateRangeSchema(Schema):
    start_date = fields.Date(required=True)
    end_date = fields.Date(required=True)
    
    @validates_schema
    def validate_dates(self, data, **kwargs):
        if data['end_date'] < data['start_date']:
            raise ValidationError('End date must be after start date')
```

## Error Handling

### Validation Errors (400)
```json
{
  "error": "Validation error",
  "message": "Invalid request data",
  "errors": {
    "customer_code": ["Missing required field"],
    "email": ["Not a valid email address"]
  }
}
```

### Version Conflicts (409)
```json
{
  "error": "Version conflict",
  "message": "Client was modified by another user",
  "current_version": 5,
  "provided_version": 4
}
```

### Not Found (404)
```json
{
  "error": "Not found",
  "message": "Client with code CLIENT001 not found"
}
```

## Testing APIFairy Endpoints

### Using cURL
```bash
# Get token
TOKEN=$(curl -X POST http://localhost:5000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"password"}' \
  | jq -r '.token')

# Use token
curl http://localhost:5000/api/clients \
  -H "Authorization: Bearer $TOKEN"

# Create with validation
curl -X POST http://localhost:5000/api/clients \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "customer_code": "NEW001",
    "first_name": "John",
    "last_name": "Doe"
  }'
```

### Using Python requests
```python
import requests

# Login
response = requests.post('http://localhost:5000/auth/login', json={
    'username': 'admin',
    'password': 'password'
})
token = response.json()['token']

# Make authenticated request
headers = {'Authorization': f'Bearer {token}'}
response = requests.get('http://localhost:5000/api/clients', headers=headers)
clients = response.json()
```

## Best Practices

1. **Always use schemas** - Don't mix manual JSON returns with APIFairy
2. **Document all errors** - Use @other_responses for all possible codes
3. **Validate inputs** - Use @arguments for query params, @body for JSON
4. **Use SQLAlchemyAutoSchema** - DRY principle for model-based schemas
5. **Include examples** - Add example values in schema docstrings
6. **Version APIs** - Include version in APIFAIRY_VERSION config
7. **Tag endpoints** - Organize Swagger UI with meaningful tags
8. **Test via Swagger** - Use Swagger UI to validate API contracts

## Migration Checklist

For each API file:
- [ ] Create schemas in app/schemas/
- [ ] Add @authenticate to protected endpoints
- [ ] Add @arguments for query params
- [ ] Add @body for request bodies
- [ ] Add @response for responses
- [ ] Add @other_responses for errors
- [ ] Update endpoint to return dict/model (not jsonify)
- [ ] Test in Swagger UI
- [ ] Update frontend if response format changed

## Troubleshooting

**Schema not appearing in Swagger:**
- Check blueprint is registered in app/__init__.py
- Verify schema is imported in API file
- Restart Flask server

**Validation failing unexpectedly:**
- Check field names match exactly (case-sensitive)
- Verify required vs optional fields
- Test schema independently with schema.load(data)

**Response serialization error:**
- Ensure model has all fields referenced in schema
- Check for circular references in relationships
- Use exclude or dump_only for problematic fields

**Authentication not working:**
- Verify token_auth is properly configured
- Check JWT token is valid and not expired
- Ensure Authorization header format is correct
```

**Checklist:**
- [ ] Update memory-bank/progress.md with all completed features
- [ ] Update memory-bank/techContext.md with current tech stack
- [ ] Create memory-bank/models/phone-email-json.md
- [ ] Create memory-bank/api/apifairy-implementation.md
- [ ] Update memory-bank/systemPatterns.md (if needed)
- [ ] Update memory-bank/productContext.md (if needed)
- [ ] Commit: "docs: comprehensive memory-bank update with recent features"

---

## Week 1 Summary

**Total Estimated Time:** 40 hours (5 days)

**Deliverables:**
1. ✅ Clean codebase (no debug statements, no duplicates, pinned dependencies)
2. ✅ APIFairy fully implemented with schemas and Swagger UI
3. ✅ Phone/email JSON fields migration complete
4. ✅ Comprehensive memory-bank documentation updated

**Success Criteria:**
- Backend starts without warnings
- Frontend builds without errors
- Swagger UI shows all endpoints with proper documentation
- All phone/email operations use JSON format
- Memory-bank is current and accurate

**Next Steps:**
- Week 2: Performance optimizations (pagination, query optimization)
- Testing framework setup (pytest, vitest)
- Begin service layer extraction

---

## Additional Recommendations

### Free Monitoring Solutions

**Option 1: Sentry (Recommended)**
- **Pros:** Excellent error tracking, stack traces, performance monitoring, generous free tier (5K errors/month)
- **Setup:** 15 minutes
- **Cost:** Free tier sufficient for small teams

**Implementation:**
```python
# Backend
pip install sentry-sdk[flask]

# app/__init__.py
import sentry_sdk
from sentry_sdk.integrations.flask import FlaskIntegration

sentry_sdk.init(
    dsn="your-dsn-here",
    integrations=[FlaskIntegration()],
    traces_sample_rate=0.1,  # 10% of transactions
    environment="production"
)
```

```javascript
// Frontend
npm install @sentry/vue

// main.js
import * as Sentry from "@sentry/vue"

Sentry.init({
  app,
  dsn: "your-dsn-here",
  integrations: [
    new Sentry.BrowserTracing({
      routingInstrumentation: Sentry.vueRouterInstrumentation(router),
    }),
  ],
  tracesSampleRate: 0.1,
})
```

**Option 2: Grafana Cloud + Prometheus**
- **Pros:** Beautiful dashboards, metrics + logs + traces, free tier (10K series, 50GB logs)
- **Setup:** 1-2 hours
- **Best for:** Metrics-focused monitoring

**Option 3: ELK Stack (Self-Hosted)**
- **Pros:** Complete control, no data leaves your infrastructure
- **Cons:** Requires setup and maintenance
- **Setup:** 4-6 hours
- **Best for:** Organizations with infrastructure expertise

**Option 4: LogTail (formerly Timber.io)**
- **Pros:** Simple log aggregation, SQL queries on logs, 1GB/month free
- **Setup:** 30 minutes
- **Best for:** Log-focused debugging

**Recommendation:** Start with **Sentry** - easiest setup, most value for effort.

### Other Optimization Suggestions

**1. Add Redis Caching (Month 3)**
```python
# Cache reference data that rarely changes
@cache.memoize(timeout=3600)  # 1 hour
def get_policy_types():
    return PolicyType.query.all()
```

**2. Database Query Monitoring**
```python
# Add to config.py for development
SQLALCHEMY_ECHO = True  # Log all queries
SQLALCHEMY_RECORD_QUERIES = True

# Add slow query logging
from flask_sqlalchemy import get_debug_queries

@app.after_request
def after_request(response):
    for query in get_debug_queries():
        if query.duration >= 0.5:  # Slow queries > 500ms
            logger.warning(f"SLOW QUERY: {query.statement}\nDuration: {query.duration}s")
    return response
```

**3. Frontend Performance**
```javascript
// Lazy load routes
const routes = [
  {
    path: '/clients/:code',
    component: () => import('./views/pages/clients/[customerCode].vue')
  }
]

// Lazy load heavy components
const PhoneEmailEditor = defineAsyncComponent(() =>
  import('./components/PhoneEmailEditor.vue')
)
```

**4. API Response Compression**
```python
# pip install flask-compress
from flask_compress import Compress

app = create_app()
Compress(app)  # Gzip all responses
```

**5. Database Connection Pooling**
```python
# config.py
SQLALCHEMY_ENGINE_OPTIONS = {
    'pool_size': 10,
    'pool_recycle': 3600,
    'pool_pre_ping': True,  # Verify connections before use
    'max_overflow': 20
}
```

**6. Add Health Check Endpoint**
```python
# app/api/health.py
@bp.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint for monitoring"""
    try:
        # Check database connection
        db.session.execute('SELECT 1')
        db_status = 'healthy'
    except Exception as e:
        db_status = f'unhealthy: {str(e)}'
    
    return {
        'status': 'healthy' if db_status == 'healthy' else 'degraded',
        'timestamp': datetime.utcnow().isoformat(),
        'database': db_status,
        'version': '1.0.0'
    }
```

**7. Add API Rate Limiting**
```python
# pip install flask-limiter
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

limiter = Limiter(
    app,
    key_func=get_remote_address,
    default_limits=["1000 per day", "100 per hour"]
)

# Apply to expensive endpoints
@bp.route('/analytics/report', methods=['POST'])
@limiter.limit("10 per minute")
def generate_report():
    pass
```

**8. Frontend Build Optimization**
```javascript
// vite.config.js
export default {
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          'vendor': ['vue', 'vue-router', 'pinia'],
          'vuetify': ['vuetify'],
          'charts': ['apexcharts', 'vue3-apexcharts']
        }
      }
    }
  }
}
```

---

## Phase 6: Additional Optimizations (Month 3+)

**Status:** To be reviewed after completing Phases 1-5

These optimizations will be evaluated and prioritized after core cleanup is complete:

### Performance Enhancements
- [ ] Add Redis caching for reference data
- [ ] Implement database query monitoring for slow queries
- [ ] Add frontend lazy loading for routes/components
- [ ] Enable API response compression (gzip)
- [ ] Optimize database connection pooling

### Monitoring & Health
- [ ] Setup Sentry for error tracking (free tier)
- [ ] Add health check endpoint
- [ ] Implement structured logging system
- [ ] Add performance metrics collection

### Security & Reliability
- [ ] Add API rate limiting
- [ ] Implement request timeout handling
- [ ] Add circuit breaker for external services
- [ ] Setup automated backups

### Developer Experience
- [ ] Add pre-commit hooks for linting
- [ ] Setup CI/CD pipeline
- [ ] Add API response caching headers
- [ ] Implement feature flags

**Note:** This phase will be planned in detail after Week 4 completion.

---

## Tracking Progress

Use the todo list to track completion:
- Mark each task as "in-progress" when you start
- Mark as "completed" when done
- Add notes/blockers as needed

**Weekly Review:**
- Friday afternoon: Review what's done
- Adjust next week's plan based on progress
- Document any technical decisions made

**Success Metrics:**
- Code quality: No console.log, clean imports, pinned deps
- API quality: 100% APIFairy coverage, Swagger UI working
- Data quality: All phone/email data in JSON format
- Documentation: Memory-bank reflects current state

---

## Questions?

Before starting implementation:
1. Any concerns about Week 1 scope (40 hours)?
2. Want to adjust priorities or timeline?
3. Need clarification on any tasks?
4. Want to add/remove any items?

Let me know and we can adjust the plan before execution!

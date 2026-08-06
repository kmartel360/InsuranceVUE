# Marshmallow Refactoring Status

This document tracks the progress of refactoring API endpoints to properly use Marshmallow schemas for validation and serialization.

## Completed Files ✅

### 1. **app/api/budget.py** ✅

- **Status**: Fully implemented and verified
- **Changes**:
  - POST /budgets: Uses `@body(budget_schema)` for validation, extracts `initial_amount`, creates 12 BudgetMonth records
  - GET endpoints: Uses `@response(budget_schema)` with conditional `exclude=['monthly_amounts']`
  - PUT /budgets/<id>: Uses `budget_schema.validate()` + `budget_schema.load(instance=budget, partial=True)`
  - DELETE /budgets/<id>: Uses `budget_schema.dump()` for response
  - Added `@other_responses` decorators to all endpoints for API documentation
- **Patterns Used**: `@body`, `@response`, `schema.validate()`, `schema.load()`, `schema.dump()`, conditional `exclude`

### 2. **app/api/client.py** ✅

- **Status**: Refactored key endpoints
- **Changes**:
  - PUT /clients/<customer_code>: Refactored from manual field assignment loop to `client_schema.load(instance=existing_client, partial=True)`
  - POST /clients/<customer_code>/change-code: Now uses `client_schema.dump()` + `client_schema.load()` instead of manual `Client()` instantiation
- **Patterns Used**: `schema.load(instance=..., partial=True)`, `schema.dump()`
- **Lines Changed**: 400-440, 730-747

### 3. **app/api/policy.py** ✅

- **Status**: Actions endpoint refactored
- **Changes**:
  - POST /policies/<id>/actions (renewal): Uses `policy_schema.load(new_policy_data)` for Policy creation instead of `models.Policy(...)`
  - All action responses: Use `policy_schema.dump()` instead of manual dict construction
  - Added `@other_responses({500: 'Internal server error'})` to GET /policies
- **Patterns Used**: `schema.load()`, `schema.dump()`
- **Lines Changed**: 268-330

### 4. **app/api/policy_event.py** ✅

- **Status**: Fully refactored - POST/PUT/DELETE
- **Changes**:
  - Added `PolicySchema` import and initialization
  - POST /policy-events: Uses `policy_schema.load(policy_data)` for Policy creation, `policy_schema.dump()` and `policy_event_schema.dump()` for responses
  - PUT /policy-events/<id>: Uses `policy_event_schema.validate()` + `policy_event_schema.load(instance=event, partial=True)`
  - DELETE /policy-events/<id>: Uses `policy_schema.dump()` for responses
  - Added `@other_responses({500: 'Internal server error'})` to GET /policy-events
- **Patterns Used**: `schema.load()`, `schema.dump()`, `schema.validate()`, `schema.load(instance=...)`
- **Lines Changed**: 159-195, 238-244, 279-297, 357-373

### 5. **app/api/renewals.py** ✅

- **Status**: Refactored with bug fix
- **Changes**:
  - Added PolicySchema import and initialization
  - GET /renewals: Uses `PolicySchema(many=True, only=[...]).dump()` instead of manual dict construction
  - Manually adds `client_name` after serialization (not a schema field)
  - Added `@other_responses({400, 500})` decorator
- **Patterns Used**: `Schema(many=True, only=[...]).dump()`
- **Bug Fixed**: Removed `client_name` from `only` list (not a PolicySchema field)
- **Lines Changed**: 71-86

### 6. **app/api/user.py** ✅

- **Status**: Fully refactored with nested schema
- **Changes**:
  - Added `PersonalInfoSchema` import and initialization
  - GET /users/me: Simplified from 60+ lines of manual dict construction to `user_schema.dump(user)`
  - PUT /users/me: Separates user fields from personal_info fields, validates with both schemas, updates with `user_schema.load()` and `personal_info_schema.load()`, returns `user_schema.dump(user)`
- **Patterns Used**: Nested schemas (`fields.Nested()`), `schema.validate()`, `schema.load(instance=..., partial=True)`, `schema.dump()`
- **Lines Changed**: 1-11, 19-30, 77-137

### 7. **app/api/schemas.py** ✅

- **Status**: Enhanced with nested schema
- **Changes**:
  - Added **PersonalInfoSchema** (lines 223-242) with validation:
    - `full_name`, `business_name` max 200 chars
    - `phone` max 20 chars, `address` max 200 chars
    - `city` max 100 chars, `province` max 2 chars
    - `postal_code` max 10 chars, `country` max 100 chars
    - `timezone` max 50 chars
    - `num_dependent_children` range min 0
  - Updated **UserSchema** (lines 244-260):
    - Added email validation with `validate.Email()`
    - Added username length validation max 100 chars
    - Added `personal_info = fields.Nested(PersonalInfoSchema, dump_only=True)`

### 8. **frontend-new/src/views/pages/account-settings/AccountSettingsAccount.vue** ✅

- **Status**: Updated for nested personal_info structure
- **Changes**:
  - Updated data refs to use nested `personal_info` object
  - Modified `loadUserData()` to handle nested response structure from API
  - Updated `saveChanges()` to send flattened personal_info fields (backend expects flat structure in request)
  - All 10 personal info form fields updated to use `v-model="accountDataLocal.personal_info.*"`
  - Initialized both `accountData` and `accountDataLocal` with complete nested structure matching PersonalInfoSchema
- **Fields Updated**: full_name, business_name, phone, timezone, address, city, province, postal_code, has_spouse, num_dependent_children

## Pending Files 🔄

### Files That Need Review:

1. **app/api/email_template.py** - Needs Marshmallow review
2. **app/api/system_settings.py** - Needs Marshmallow review
3. **app/api/tax.py** - Needs Marshmallow review
4. **app/api/tax_profile.py** - Needs Marshmallow review
5. **app/api/document.py** - Needs Marshmallow review
6. **app/api/audit_log.py** - Needs Marshmallow review
7. **app/api/certificate.py** - Needs Marshmallow review

## Marshmallow Patterns Established

### For POST Endpoints:

```python
@body(schema)  # Automatic validation
def create_resource(data):
    resource = data  # Already a model instance from schema
    db.session.add(resource)
    db.session.commit()
    return schema.dump(resource)
```

### For PUT Endpoints:

```python
def update_resource(id):
    resource = Resource.query.get_or_404(id)
    request_data = request.get_json()
    schema.validate(request_data, partial=True)
    resource = schema.load(request_data, instance=resource, partial=True)
    db.session.commit()
    return schema.dump(resource)
```

### For GET Endpoints:

```python
@response(schema, 200)  # Automatic serialization
def get_resource(id):
    resource = Resource.query.get_or_404(id)
    return resource  # APIFairy handles serialization
```

### For Manual Serialization:

```python
# Single object
result = schema.dump(resource)

# Multiple objects with field selection
result = Schema(many=True, only=['field1', 'field2']).dump(resources)

# Conditional field exclusion
exclude_fields = ['field1'] if condition else []
result = Schema(exclude=exclude_fields).dump(resource)
```

### For Nested Schemas (1-to-1 relationships):

```python
# In schema definition
personal_info = fields.Nested(PersonalInfoSchema, dump_only=True)

# Avoid for 1-to-many relationships (performance reasons)
```

## APIFairy Decorator Requirements

All endpoints should have:

- `@response(schema, status_code)` for successful responses
- `@body(schema)` for POST/PUT endpoints that accept data
- `@other_responses({400: 'Bad request', 500: 'Internal server error'})` for error documentation

## Testing Checklist

- [ ] Test all refactored endpoints with valid data
- [ ] Test validation errors (missing required fields, invalid formats)
- [ ] Test partial updates (PUT with subset of fields)
- [ ] Verify nested personal_info structure works end-to-end
- [ ] Check frontend compatibility with nested responses
- [ ] Verify APIFairy documentation generation

## Related Issues Fixed

1. **PostgreSQL Sequence Sync** - Created `scripts/database/fix_sequences.py` to fix out-of-sync sequences after imports
2. **Budget.vue TypeError** - Fixed `parseFloat()` wrapper for amount field
3. **Renewals client_name Bug** - Removed from `only` list, added manually after serialization

## Notes

- **Nested Schemas**: Use for 1-to-1 relationships (personal_info), avoid for 1-to-many (budgets, tax) due to performance
- **Frontend Compatibility**: When changing response structure, update corresponding Vue components
- **Deep Copy**: Use `JSON.parse(JSON.stringify())` for nested objects in Vue to avoid reference issues
- **Schema Fields**: Always check schema definition before updating frontend to avoid guessing structure

## Last Updated

February 1, 2026

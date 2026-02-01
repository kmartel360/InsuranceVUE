# API Development Standards

## Core Principles

### 1. Always Use Marshmallow for Validation

**NEVER write manual validation code.** All request validation, serialization, and deserialization must use Marshmallow schemas.

### Bad Example ❌
```python
@api_bp.route('/endpoint', methods=['POST'])
def bad_endpoint():
    data = request.get_json()
    
    # NEVER DO THIS - Manual validation
    if not data:
        return jsonify({'error': 'Body required'}), 400
    
    if 'field' not in data:
        return jsonify({'error': 'field required'}), 400
    
    if data['field'] not in ['option1', 'option2']:
        return jsonify({'error': 'Invalid field'}), 400
```

### Good Example ✅
```python
from marshmallow import Schema, fields, validate, ValidationError

# Define schema
class MyRequestSchema(Schema):
    field = fields.String(required=True, validate=validate.OneOf(['option1', 'option2']))
    optional_field = fields.Integer(allow_none=True)

my_request_schema = MyRequestSchema()

@api_bp.route('/endpoint', methods=['POST'])
def good_endpoint():
    try:
        data = my_request_schema.load(request.get_json())
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422
    
    # data is now validated and typed correctly
    field_value = data['field']
```

## 2. Schema Organization

### Location
All schemas go in `app/api/schemas.py`

### Naming Convention
- Request schemas: `<Resource><Action>Schema` (e.g., `PolicyActionSchema`, `ClientCreateSchema`)
- Response schemas: `<Resource>Schema` (e.g., `PolicySchema`, `ClientSchema`)
- Nested/embedded: `<Purpose>Schema` (e.g., `ActivityParamsSchema`, `AddressSchema`)

### Example Structure
```python
class ActivityParamsSchema(Schema):
    """Nested schema for activity tracking parameters"""
    status = fields.String(validate=validate.OneOf(['open', 'closed']), load_default='closed')
    priority = fields.String(validate=validate.OneOf(['low', 'medium', 'high', 'urgent']))
    description = fields.String(allow_none=True)
    follow_up_date = fields.Date(allow_none=True)

class PolicyActionSchema(Schema):
    """Request schema for policy actions"""
    action = fields.String(required=True, validate=validate.OneOf(['renewal', 'policy_change', 'cancel']))
    start_date = fields.Date(allow_none=True)
    premium = fields.Decimal(as_string=True, allow_none=True)
    
    # Nested validation
    activity = fields.Nested(ActivityParamsSchema, allow_none=True)
```

## 3. Common Patterns

### Pattern: Optional Nested Object
```python
class ParentSchema(Schema):
    name = fields.String(required=True)
    # Optional nested object - can be null or omitted
    metadata = fields.Nested(MetadataSchema, allow_none=True)
```

### Pattern: List of Objects
```python
class ParentSchema(Schema):
    name = fields.String(required=True)
    # List of nested objects
    items = fields.List(fields.Nested(ItemSchema), load_default=list)
```

### Pattern: Enum Values
```python
class MySchema(Schema):
    status = fields.String(
        required=True,
        validate=validate.OneOf(['draft', 'active', 'archived'])
    )
```

### Pattern: Date/DateTime Fields
```python
class MySchema(Schema):
    # Date only (YYYY-MM-DD)
    start_date = fields.Date(required=True)
    
    # DateTime with timezone
    created_at = fields.DateTime(dump_only=True)
    
    # Optional date
    expiry_date = fields.Date(allow_none=True)
```

### Pattern: Decimal/Money Fields
```python
class MySchema(Schema):
    # Use Decimal for money/precision
    premium = fields.Decimal(as_string=True, places=2, allow_none=True)
    commission_rate = fields.Decimal(as_string=True, places=4, allow_none=True)
```

## 4. Endpoint Template

Every endpoint should follow this pattern:

```python
from marshmallow import ValidationError

# 1. Define schema at top of file (or in schemas.py)
my_schema = MyRequestSchema()

# 2. Endpoint implementation
@api_bp.route('/resource', methods=['POST'])
@other_responses({404: 'Not found', 422: 'Validation error'})
def my_endpoint():
    """
    Description of what this endpoint does.
    
    Request body validated by MyRequestSchema.
    """
    # 3. Load and validate in try-catch
    try:
        data = my_schema.load(request.get_json())
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422
    
    # 4. Use validated data - it's now typed and safe
    field_value = data['field']
    
    # 5. Business logic here
    result = do_something(field_value)
    
    # 6. Return serialized response
    return jsonify(result_schema.dump(result)), 200
```

## 5. Validation Rules Reference

### Common Validators
```python
from marshmallow import validate

# String length
fields.String(validate=validate.Length(min=1, max=100))
fields.String(validate=validate.Length(equal=6))  # Exactly 6 chars

# Numeric ranges
fields.Integer(validate=validate.Range(min=1, max=100))
fields.Decimal(validate=validate.Range(min=0))

# Enum/choices
fields.String(validate=validate.OneOf(['option1', 'option2', 'option3']))

# Regex pattern
fields.String(validate=validate.Regexp(r'^[A-Z]{2}\d{4}$'))

# Email
fields.Email(required=True)

# URL
fields.Url(required=True)

# Custom validator function
def validate_customer_code(value):
    if len(value) != 6 or not value.isdigit():
        raise ValidationError('Customer code must be 6 digits')

fields.String(validate=validate_customer_code)
```

### Field Options
```python
# Required field (default)
fields.String(required=True)

# Optional field (can be omitted)
fields.String(required=False)  # or just omit required

# Nullable field (can be null)
fields.String(allow_none=True)

# Default value if not provided
fields.String(load_default='default_value')

# Dump only (response only, not accepted in requests)
fields.DateTime(dump_only=True)

# Load only (request only, not in responses)
fields.String(load_only=True)
```

## 6. Error Handling

Always use consistent error responses:

```python
# Validation errors - 422
try:
    data = schema.load(request.get_json())
except ValidationError as err:
    return jsonify({
        'error': 'Validation failed',
        'details': err.messages
    }), 422

# Not found - 404
resource = Model.query.get_or_404(id)

# Business logic errors - 400
if not resource.can_perform_action():
    return jsonify({
        'error': 'Cannot perform action',
        'message': 'Resource is in invalid state'
    }), 400

# Success with data - 200
return jsonify(schema.dump(resource)), 200

# Success no content - 204
return '', 204

# Created - 201
return jsonify(schema.dump(new_resource)), 201
```

## 7. Testing Schema Validation

Always test schema validation:

```python
def test_schema_validates_required_fields():
    schema = MySchema()
    
    # Test missing required field
    with pytest.raises(ValidationError) as exc_info:
        schema.load({'other_field': 'value'})
    
    assert 'required_field' in exc_info.value.messages

def test_schema_validates_enum():
    schema = MySchema()
    
    # Test invalid enum value
    with pytest.raises(ValidationError):
        schema.load({'status': 'invalid_status'})
    
    # Test valid enum value
    data = schema.load({'status': 'active'})
    assert data['status'] == 'active'
```

## 8. Migration Checklist

When adding a new endpoint or updating an existing one:

- [ ] Define or update schema in `schemas.py`
- [ ] Import schema in endpoint file
- [ ] Instantiate schema at module level
- [ ] Use `schema.load()` with try-catch for requests
- [ ] Use `schema.dump()` for responses
- [ ] Add 422 to `@other_responses` decorator
- [ ] Document schema in endpoint docstring
- [ ] Remove any manual validation code
- [ ] Test schema validation
- [ ] Update API documentation

## 9. Benefits of This Approach

1. **Type Safety**: Validated data has correct types
2. **Consistency**: All endpoints validate the same way
3. **Documentation**: Schemas serve as API documentation
4. **Reusability**: Schemas can be nested and reused
5. **Testing**: Easy to test validation in isolation
6. **Maintainability**: Changes in one place
7. **Error Messages**: Automatic, consistent error messages
8. **Less Code**: No manual validation boilerplate

## 10. Anti-Patterns to Avoid

### ❌ Don't manually check for None
```python
# Bad
if data.get('field') is None:
    return error
```
Use `required=True` or `allow_none=False` in schema instead.

### ❌ Don't manually validate types
```python
# Bad
if not isinstance(data['field'], int):
    return error
```
Use `fields.Integer()` in schema instead.

### ❌ Don't manually validate choices
```python
# Bad
if data['status'] not in ['open', 'closed']:
    return error
```
Use `validate.OneOf()` in schema instead.

### ❌ Don't manually validate nested objects
```python
# Bad
if 'activity' in data:
    if 'status' not in data['activity']:
        return error
```
Use `fields.Nested()` in schema instead.

### ❌ Don't return inconsistent error formats
```python
# Bad - different error formats
return {'error': 'message'}, 400
return {'message': 'error'}, 400
return {'errors': ['error1']}, 400
```
Always use the ValidationError format with 422 status.

## Summary

**The golden rule**: If you're writing `if`, `get()`, `isinstance()`, or `in` checks for request validation, you're doing it wrong. Use Marshmallow schemas instead.

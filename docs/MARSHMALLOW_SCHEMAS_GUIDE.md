# Phase 1 Marshmallow Schema Quick Reference

## Import Schemas

```python
from app.api.schemas import (
    CommercialDocumentTemplateSchema,
    ComponentLibrarySchema,
    ApplicationSectionSchema,
    SectionComponentSchema,
    CoverageTypeSchema,
    ApplicationTypeSchema,
    # List wrappers
    ApplicationTypeListSchema,
    ComponentLibraryListSchema,
    # etc.
)
```

## Basic Usage

### Serialize (Dump) - Object to JSON

```python
# Single object
app_type = ApplicationType.query.get(1)
schema = ApplicationTypeSchema()
result = schema.dump(app_type)
# result is a dict ready for JSON response

# Multiple objects
app_types = ApplicationType.query.all()
schema = ApplicationTypeSchema(many=True)
results = schema.dump(app_types)
# results is a list of dicts

# In Flask view
return jsonify(results)
```

### Deserialize (Load) - JSON to Object

```python
# From request JSON
data = request.get_json()
schema = ComponentLibrarySchema()
component = schema.load(data)  # Returns ComponentLibrary instance

# Save to database
db.session.add(component)
db.session.commit()

# Validation happens automatically
# ValidationError raised if data is invalid
```

### Partial Serialization

```python
# Only specific fields
schema = ApplicationTypeSchema(only=['id', 'code', 'name', 'wizard_summary'])
result = schema.dump(app_type)
# Returns: {'id': 1, 'code': '...', 'name': '...', 'wizard_summary': {...}}

# Exclude specific fields
schema = ApplicationTypeSchema(exclude=['template', 'section_details'])
result = schema.dump(app_type)
```

## Calculated Fields

### ComponentLibrarySchema.reusability_info

```python
schema = ComponentLibrarySchema()
result = schema.dump(component)

# result['reusability_info'] = {
#     'usage_count': 2,
#     'is_reusable': True,
#     'used_in_sections': ['business_info', 'location']
# }
```

### ApplicationSectionSchema.component_count

```python
schema = ApplicationSectionSchema()
result = schema.dump(section)

# result['component_count'] = 3
# result['has_required_components'] = True
```

### ApplicationTypeSchema.wizard_summary

```python
schema = ApplicationTypeSchema()
result = schema.dump(app_type)

# result['wizard_summary'] = {
#     'total_sections': 8,
#     'required_sections': 3,
#     'optional_sections': 1,
#     'total_coverages': 4,
#     'default_coverages': 2,
#     'has_template': True,
#     'template_name': 'Contractors (With Business Location)'
# }
```

### ApplicationTypeSchema.section_details

```python
schema = ApplicationTypeSchema()
result = schema.dump(app_type)

# result['section_details'] = [
#     {
#         'code': 'business_info',
#         'name': 'Business Information',
#         'is_required': True,
#         'is_optional': False,
#         'order_priority': 1
#     },
#     # ... more sections
# ]
```

## Flask API Example

### GET /api/application-types/:id

```python
from flask import Blueprint, jsonify
from app.api.schemas import ApplicationTypeSchema
from models import ApplicationType

api = Blueprint('api', __name__)

@api.route('/api/application-types/<int:id>')
def get_application_type(id):
    app_type = ApplicationType.query.get_or_404(id)
    schema = ApplicationTypeSchema()
    return jsonify(schema.dump(app_type))
```

### GET /api/application-types (List)

```python
from app.api.schemas import ApplicationTypeListSchema

@api.route('/api/application-types')
def list_application_types():
    page = request.args.get('page', 1, type=int)
    limit = request.args.get('limit', 50, type=int)
    
    query = ApplicationType.query.filter_by(is_active=True)
    total = query.count()
    app_types = query.offset((page - 1) * limit).limit(limit).all()
    
    # Use list wrapper schema
    schema = ApplicationTypeListSchema()
    response = schema.dump({
        'application_types': app_types,
        'total': total,
        'page': page,
        'limit': limit
    })
    
    return jsonify(response)
```

### POST /api/components (Create)

```python
from flask import request
from app.api.schemas import ComponentLibrarySchema
from marshmallow import ValidationError

@api.route('/api/components', methods=['POST'])
def create_component():
    schema = ComponentLibrarySchema()
    
    try:
        # Load and validate
        component = schema.load(request.get_json())
        
        # Save
        db.session.add(component)
        db.session.commit()
        
        # Return created object
        return jsonify(schema.dump(component)), 201
        
    except ValidationError as err:
        return jsonify({'errors': err.messages}), 400
```

### PUT /api/components/:id (Update)

```python
@api.route('/api/components/<int:id>', methods=['PUT'])
def update_component(id):
    component = ComponentLibrary.query.get_or_404(id)
    schema = ComponentLibrarySchema()
    
    try:
        # Load with partial=True to allow partial updates
        data = schema.load(request.get_json(), instance=component, partial=True)
        
        db.session.commit()
        
        return jsonify(schema.dump(component))
        
    except ValidationError as err:
        return jsonify({'errors': err.messages}), 400
```

## Error Handling

### Validation Errors

```python
from marshmallow import ValidationError

try:
    schema = ComponentLibrarySchema()
    component = schema.load(invalid_data)
except ValidationError as err:
    # err.messages = {
    #     'component_type': ['Must be one of: form, table, repeater, conditional.'],
    #     'field_schema': ['Missing data for required field.']
    # }
    print(err.messages)
```

### Custom Error Response

```python
@api.errorhandler(ValidationError)
def handle_validation_error(err):
    return jsonify({
        'error': 'Validation failed',
        'details': err.messages
    }), 400
```

## Nested Relationships

### Including Nested Objects

```python
# ApplicationTypeSchema automatically includes nested template
schema = ApplicationTypeSchema()
result = schema.dump(app_type)

# result['template'] = {
#     'id': 1,
#     'name': 'Contractors (With Business Location)',
#     'file_path': '...',
#     # ... full template object
# }
```

### Excluding Nested Objects

```python
# Exclude template relationship
schema = ApplicationTypeSchema(exclude=['template'])
result = schema.dump(app_type)
```

### Nested Many-to-Many

```python
# ApplicationSectionSchema includes components via junction table
schema = ApplicationSectionSchema()
result = schema.dump(section)

# result['components'] = [
#     {'id': 1, 'code': 'broker_info_form', 'name': '...'},
#     {'id': 2, 'code': 'insured_details_form', 'name': '...'},
#     # ... all components in this section
# ]
```

## Testing

### Unit Test Example

```python
def test_component_serialization():
    component = ComponentLibrary(
        code='test_component',
        name='Test Component',
        component_type='form',
        field_schema={'fields': []},
        is_active=True
    )
    
    schema = ComponentLibrarySchema()
    result = schema.dump(component)
    
    assert result['code'] == 'test_component'
    assert result['component_type'] == 'form'
    assert 'reusability_info' in result
    assert result['reusability_info']['usage_count'] == 0
```

### Integration Test Example

```python
def test_create_component_api(client):
    data = {
        'code': 'new_component',
        'name': 'New Component',
        'component_type': 'form',
        'field_schema': {'fields': [{'name': 'test', 'type': 'text'}]}
    }
    
    response = client.post('/api/components', json=data)
    
    assert response.status_code == 201
    assert response.json['code'] == 'new_component'
    assert 'id' in response.json
```

## Performance Tips

### 1. Use `only` for Large Objects

```python
# Only serialize fields you need
schema = ApplicationTypeSchema(only=['id', 'code', 'name'])
results = schema.dump(app_types, many=True)
# Much faster for large lists
```

### 2. Avoid N+1 Queries

```python
# Bad - causes N+1 queries
app_types = ApplicationType.query.all()
schema = ApplicationTypeSchema()  # Will query template for each app_type

# Good - eager load relationships
from sqlalchemy.orm import joinedload
app_types = ApplicationType.query.options(
    joinedload(ApplicationType.template)
).all()
schema = ApplicationTypeSchema()  # No extra queries
```

### 3. Reuse Schema Instances

```python
# Bad - creates new schema each time
for component in components:
    result = ComponentLibrarySchema().dump(component)

# Good - reuse schema instance
schema = ComponentLibrarySchema()
results = [schema.dump(c) for c in components]

# Best - use many=True
schema = ComponentLibrarySchema(many=True)
results = schema.dump(components)
```

## Common Patterns

### Paginated List Response

```python
def paginated_response(query, page, limit, schema_class):
    total = query.count()
    items = query.offset((page - 1) * limit).limit(limit).all()
    
    schema = schema_class(many=True)
    
    return {
        'items': schema.dump(items),
        'total': total,
        'page': page,
        'limit': limit,
        'pages': (total + limit - 1) // limit
    }
```

### CRUD Helper

```python
def create_item(model_class, schema_class, data):
    """Generic create with validation"""
    schema = schema_class()
    try:
        item = schema.load(data)
        db.session.add(item)
        db.session.commit()
        return schema.dump(item), 201
    except ValidationError as err:
        return {'errors': err.messages}, 400

def update_item(model_class, schema_class, id, data):
    """Generic update with validation"""
    item = model_class.query.get_or_404(id)
    schema = schema_class()
    try:
        schema.load(data, instance=item, partial=True)
        db.session.commit()
        return schema.dump(item), 200
    except ValidationError as err:
        return {'errors': err.messages}, 400
```

---

## Quick Command Reference

```bash
# Test all schemas
python scripts/test_phase1_schemas.py

# Verify Phase 1 data
python scripts/verify_phase1.py

# Python shell testing
python
>>> from app import create_app
>>> from app.api.schemas import *
>>> from models import *
>>> app = create_app()
>>> with app.app_context():
...     schema = ApplicationTypeSchema()
...     result = schema.dump(ApplicationType.query.first())
...     print(result)
```

---

**Remember**: Always use Marshmallow schemas instead of `.to_dict()` methods for Phase 1 models!

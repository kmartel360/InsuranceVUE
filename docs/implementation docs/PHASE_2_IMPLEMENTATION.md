# Phase 2 Implementation Documentation
## Modular Commercial Document System - Backend Services

**Status**: ✅ Complete  
**Date**: February 2026  
**Version**: 1.0

---

## Table of Contents

1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Services Layer](#services-layer)
   - [TemplateEngine](#templateengine)
   - [SectionProcessor](#sectionprocessor)
   - [ApplicationProcessor](#applicationprocessor)
4. [API Layer](#api-layer)
   - [Templates API](#templates-api)
   - [Components API](#components-api)
   - [Sections API](#sections-api)
   - [Coverages API](#coverages-api)
   - [Application Types API](#application-types-api)
   - [Validation API](#validation-api)
5. [Usage Examples](#usage-examples)
6. [Integration Guide](#integration-guide)
7. [Testing](#testing)
8. [Deployment](#deployment)

---

## Overview

Phase 2 delivers the backend infrastructure for the modular document system. It replaces hardcoded document generation methods with a flexible, component-based approach.

### Key Deliverables

- ✅ **TemplateEngine**: Extract placeholders from Word docs, map data, fill templates
- ✅ **SectionProcessor**: Validate sections, process form data, handle conditional logic
- ✅ **ApplicationProcessor**: Orchestrate multi-section validation and processing
- ✅ **REST API**: 30+ endpoints for template management
- ✅ **Integration**: Blueprint registered in Flask app

### Files Created

```
app/
  services/
    template_engine.py         (550+ lines)
    section_processor.py       (450+ lines)
  api/
    template_management.py     (680+ lines)
scripts/
  test_phase2_services.py      (380+ lines)
```

---

## Architecture

### System Design

```
┌─────────────────────────────────────────────────────────────┐
│                        API Layer                             │
│                                                               │
│  /api/template-management                                    │
│  ├── /templates        (6 endpoints)                         │
│  ├── /components       (6 endpoints)                         │
│  ├── /sections         (8 endpoints)                         │
│  ├── /coverages        (5 endpoints)                         │
│  ├── /application-types (6 endpoints)                        │
│  └── /validate         (3 endpoints)                         │
└─────────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────────┐
│                     Services Layer                           │
│                                                               │
│  TemplateEngine                                              │
│  ├── extract_placeholders()                                  │
│  ├── map_data_to_placeholders()                              │
│  ├── fill_template()                                         │
│  └── validate_form_data()                                    │
│                                                               │
│  SectionProcessor                                            │
│  ├── validate_data()                                         │
│  ├── process_data()                                          │
│  └── evaluate_condition()                                    │
│                                                               │
│  ApplicationProcessor                                        │
│  ├── validate_application()                                  │
│  └── process_application()                                   │
└─────────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────────┐
│                     Database Layer                           │
│                                                               │
│  Phase 1 Models (SQLAlchemy)                                 │
│  ├── CommercialDocumentTemplate                              │
│  ├── ComponentLibrary                                        │
│  ├── ApplicationSection                                      │
│  ├── SectionComponent                                        │
│  ├── CoverageType                                            │
│  └── ApplicationType                                         │
└─────────────────────────────────────────────────────────────┘
```

### Layer Responsibilities

**API Layer**:
- HTTP request handling
- Input validation (Marshmallow schemas)
- Response formatting
- Error handling
- File upload management

**Services Layer**:
- Business logic
- Document processing
- Data validation
- Data transformation
- Template management

**Database Layer**:
- Data persistence
- Relationships
- Constraints
- Migrations

---

## Services Layer

### TemplateEngine

**File**: `app/services/template_engine.py`

#### Purpose

Core document processing engine for Word template manipulation. Handles placeholder extraction, data mapping, and document generation.

#### Class: `TemplateEngine`

##### Initialization

```python
from app.services.template_engine import TemplateEngine
from models import CommercialDocumentTemplate

# From database template
template = CommercialDocumentTemplate.query.get(template_id)
engine = TemplateEngine(template=template)

# Or by ID
engine = TemplateEngine(template_id=1)
```

##### Key Methods

###### `extract_placeholders(doc_path=None) -> list`

Extract all `{{placeholder}}` tags from Word document.

```python
placeholders = engine.extract_placeholders()
# Returns: ['broker_info.name', 'insured_info.address', ...]
```

**Features**:
- Searches paragraphs, tables, headers, footers
- Uses regex pattern: `r'\{\{([a-zA-Z0-9_\.]+)\}\}'`
- Handles nested placeholders (e.g., `{{broker_info.name}}`)
- Removes duplicates

**Use Case**: Auto-detect fields when uploading new templates

---

###### `update_template_placeholders() -> int`

Extract placeholders and save to database.

```python
count = engine.update_template_placeholders()
# Returns number of placeholders found
```

**Updates**: `template.placeholders` JSON field in database

---

###### `map_data_to_placeholders(form_data, strict=True) -> dict`

Map form data to placeholder keys.

```python
form_data = {
    'broker_info': {
        'name': 'John Smith',
        'phone': '555-1234'
    },
    'insured_info': {
        'name': 'ABC Corp'
    }
}

mapping = engine.map_data_to_placeholders(form_data, strict=False)
# Returns: {
#   'broker_info.name': 'John Smith',
#   'broker_info.phone': '555-1234',
#   'insured_info.name': 'ABC Corp'
# }
```

**Supports**:
- Nested dictionaries: `broker_info.name`
- Array indexes: `operations.revenue.0.value`
- Boolean formatting: `True` → `"Yes"`, `False` → `"No"`
- None handling: `None` → `""`

**Parameters**:
- `strict=True`: Only map placeholders that exist in template
- `strict=False`: Map all form data

---

###### `fill_template(form_data, output_path, strict=True, preserve_formatting=True) -> str`

Generate final document by replacing placeholders.

```python
output = engine.fill_template(
    form_data=application_data,
    output_path='/path/to/output.docx',
    strict=False,
    preserve_formatting=True
)
# Returns: Path to generated document
```

**Process**:
1. Open template document
2. Map form data to placeholders
3. Replace placeholders in all paragraphs, tables, headers, footers
4. Save to output path

**Features**:
- Preserves Word formatting (bold, italic, fonts, colors)
- Handles tables and headers/footers
- Case-sensitive placeholder matching
- Validates required placeholders

---

###### `validate_form_data(form_data) -> tuple[bool, list]`

Check if all required placeholders have values.

```python
is_valid, missing = engine.validate_form_data(form_data)
if not is_valid:
    print(f"Missing: {missing}")
# Returns: (False, ['broker_info.email', 'coverage.limit'])
```

---

###### `get_placeholder_info() -> dict`

Get statistics about template placeholders.

```python
info = engine.get_placeholder_info()
# Returns: {
#   'total': 42,
#   'sections': ['broker_info', 'insured_info', 'coverage'],
#   'by_section': {
#     'broker_info': ['name', 'phone', 'email'],
#     'insured_info': ['name', 'address']
#   }
# }
```

---

#### Utility Functions

##### `extract_placeholders_from_file(file_path) -> list`

Extract placeholders from a Word file without database template.

```python
from app.services.template_engine import extract_placeholders_from_file

placeholders = extract_placeholders_from_file('/path/to/template.docx')
```

**Use Case**: Analyze uploaded files before saving to database

---

### SectionProcessor

**File**: `app/services/section_processor.py`

#### Purpose

Validate and process individual section data against component schemas.

#### Class: `SectionProcessor`

##### Initialization

```python
from app.services.section_processor import SectionProcessor

processor = SectionProcessor(section_code='broker_information')
```

##### Key Methods

###### `validate_data(data) -> tuple[bool, list]`

Validate section data against component field schemas.

```python
section_data = {
    'name': 'John Smith',
    'phone': '555-1234',
    'email': 'john@example.com',
    'date': '2026-02-03'
}

is_valid, errors = processor.validate_data(section_data)
if not is_valid:
    for error in errors:
        print(error)
# Output: ['Email is required', 'Phone must match pattern [0-9]{3}-[0-9]{4}']
```

**Validation Rules**:
- **Required**: Field must be present
- **Type**: number, email, tel, date, switch, select
- **Min/Max**: Numeric range validation
- **Min/Max Length**: String length validation
- **Pattern**: Regex pattern matching
- **Conditional Logic**: Component visibility based on other fields

---

###### `process_data(data) -> dict`

Transform and prepare data for template engine.

```python
raw_data = {
    'revenue': 1000000,
    'has_equipment': True,
    'start_date': '2026-02-03'
}

processed = processor.process_data(raw_data)
# Returns: {
#   'broker_information.revenue': '$1,000,000.00',
#   'broker_information.has_equipment': 'Yes',
#   'broker_information.start_date': '02/03/2026'
# }
```

**Transformations**:
- **Currency**: `1000000` → `"$1,000,000.00"`
- **Boolean**: `True` → `"Yes"`, `False` → `"No"`
- **Date**: `"2026-02-03"` → `"02/03/2026"`
- **Nested Paths**: Builds dot notation for template placeholders

---

###### `get_required_fields() -> list`

Get all required fields in section.

```python
required = processor.get_required_fields()
# Returns: [
#   {'field': 'name', 'label': 'Broker Name', 'component': 'broker_info'},
#   {'field': 'phone', 'label': 'Phone Number', 'component': 'contact_info'}
# ]
```

---

###### `get_section_schema() -> dict`

Get complete section schema with all components.

```python
schema = processor.get_section_schema()
# Returns: {
#   'code': 'broker_information',
#   'name': 'Broker Information',
#   'description': '...',
#   'category': 'basic_info',
#   'components': [
#     {
#       'code': 'broker_info',
#       'name': 'Broker Details',
#       'component_type': 'form',
#       'order_position': 1,
#       'is_required': True,
#       'conditional_logic': None,
#       'field_schema': { ... }
#     }
#   ]
# }
```

---

#### Conditional Logic

Components can be shown/hidden based on form data.

**Condition Types**:
- `equals`: Field equals value
- `not_equals`: Field not equals value
- `greater_than`: Numeric comparison
- `less_than`: Numeric comparison
- `in`: Value in list
- `not_in`: Value not in list

**Example**:
```python
conditional_logic = {
    'field': 'has_employees',
    'condition': 'equals',
    'value': True
}

# Component only visible if has_employees == True
```

---

### ApplicationProcessor

**File**: `app/services/section_processor.py`

#### Purpose

Orchestrate multi-section validation and processing for complete applications.

#### Class: `ApplicationProcessor`

##### Initialization

```python
from app.services.section_processor import ApplicationProcessor

processor = ApplicationProcessor(application_type_id=1)
```

##### Key Methods

###### `validate_application(form_data) -> tuple[bool, dict]`

Validate complete application across all sections.

```python
form_data = {
    'broker_information': {
        'name': 'John Smith',
        'phone': '555-1234'
    },
    'insured_information': {
        'name': 'ABC Corp'
    }
}

is_valid, errors = processor.validate_application(form_data)
# Returns: (False, {
#   'broker_information': ['Email is required'],
#   'insured_information': ['Address is required']
# })
```

**Checks**:
- All required sections present
- Each section validates individually
- Cross-section dependencies (if configured)

---

###### `process_application(form_data) -> dict`

Process all section data for template engine.

```python
processed = processor.process_application(form_data)
# Returns: {
#   'broker_information.name': 'John Smith',
#   'broker_information.phone': '555-1234',
#   'insured_information.name': 'ABC Corp',
#   ...
# }
```

**Process**:
1. Process each section individually
2. Merge all section data
3. Return flat dictionary ready for template engine

---

## API Layer

**File**: `app/api/template_management.py`  
**Blueprint**: `template_mgmt_bp`  
**Base URL**: `/api/template-management`

### Templates API

#### List Templates

```http
GET /api/template-management/templates
```

**Query Parameters**:
- `category` (string): Filter by category (commercial_application, binder, certificate)
- `is_active` (boolean): Filter by active status
- `page` (int): Page number (default: 1)
- `per_page` (int): Items per page (default: 20)

**Response**:
```json
{
  "templates": [
    {
      "id": 1,
      "name": "Commercial Application Template",
      "description": "Standard commercial insurance application",
      "category": "commercial_application",
      "file_path": "/path/to/template.docx",
      "placeholder_count": 42,
      "placeholders": ["broker_info.name", "..."],
      "is_active": true,
      "created_at": "2026-01-15T10:00:00Z",
      "updated_at": "2026-01-15T10:00:00Z"
    }
  ],
  "pagination": {
    "page": 1,
    "per_page": 20,
    "total": 3,
    "pages": 1
  }
}
```

---

#### Get Single Template

```http
GET /api/template-management/templates/{id}
```

**Response**:
```json
{
  "id": 1,
  "name": "Commercial Application Template",
  "description": "Standard commercial insurance application",
  "category": "commercial_application",
  "file_path": "/path/to/template.docx",
  "placeholder_count": 42,
  "placeholders": ["broker_info.name", "insured_info.name"],
  "placeholder_info": {
    "total": 42,
    "sections": ["broker_info", "insured_info"],
    "by_section": {
      "broker_info": ["name", "phone", "email"]
    }
  },
  "is_active": true,
  "created_at": "2026-01-15T10:00:00Z",
  "updated_at": "2026-01-15T10:00:00Z"
}
```

---

#### Upload Template

```http
POST /api/template-management/templates
Content-Type: multipart/form-data
```

**Form Data**:
- `file` (file): Word document (.docx)
- `name` (string): Template name
- `description` (string, optional): Description
- `category` (string): commercial_application, binder, certificate

**Process**:
1. Validate file (must be .docx)
2. Save to configured TEMPLATE_FOLDER
3. Auto-extract placeholders using TemplateEngine
4. Save to database with placeholder metadata

**Response**:
```json
{
  "id": 1,
  "name": "New Template",
  "file_path": "/path/to/template.docx",
  "placeholder_count": 15,
  "placeholders": ["broker_info.name", "..."],
  "message": "Template uploaded successfully"
}
```

---

#### Update Template

```http
PUT /api/template-management/templates/{id}
Content-Type: application/json
```

**Body**:
```json
{
  "name": "Updated Template Name",
  "description": "Updated description",
  "category": "commercial_application"
}
```

**Response**:
```json
{
  "id": 1,
  "name": "Updated Template Name",
  "message": "Template updated successfully"
}
```

---

#### Re-extract Placeholders

```http
POST /api/template-management/templates/{id}/placeholders
```

**Process**:
1. Load template from file_path
2. Extract placeholders using TemplateEngine
3. Update database

**Use Case**: After manually editing template file

**Response**:
```json
{
  "placeholder_count": 45,
  "placeholders": ["broker_info.name", "..."],
  "message": "Placeholders extracted successfully"
}
```

---

#### Delete Template

```http
DELETE /api/template-management/templates/{id}
```

**Process**: Soft delete (sets `is_active=False`)

**Response**:
```json
{
  "message": "Template deleted successfully"
}
```

---

### Components API

#### List Components

```http
GET /api/template-management/components
```

**Query Parameters**:
- `component_type` (string): form, coverage, table, repeater
- `is_active` (boolean)
- `page` (int)
- `per_page` (int)

**Response**:
```json
{
  "components": [
    {
      "id": 1,
      "code": "broker_info",
      "name": "Broker Information",
      "description": "Broker contact details",
      "component_type": "form",
      "field_schema": {
        "fields": [
          {
            "name": "broker_name",
            "label": "Broker Name",
            "type": "text",
            "required": true
          }
        ]
      },
      "default_config": {},
      "is_active": true
    }
  ],
  "pagination": { ... }
}
```

---

#### Get Single Component

```http
GET /api/template-management/components/{id}
```

---

#### Create Component

```http
POST /api/template-management/components
Content-Type: application/json
```

**Body**:
```json
{
  "code": "broker_info",
  "name": "Broker Information",
  "description": "Broker contact details",
  "component_type": "form",
  "field_schema": {
    "fields": [
      {
        "name": "broker_name",
        "label": "Broker Name",
        "type": "text",
        "required": true,
        "min_length": 2,
        "max_length": 100
      },
      {
        "name": "broker_phone",
        "label": "Phone Number",
        "type": "tel",
        "required": true,
        "pattern": "[0-9]{3}-[0-9]{4}"
      }
    ]
  },
  "default_config": {
    "layout": "two-column"
  }
}
```

**Response**:
```json
{
  "id": 1,
  "code": "broker_info",
  "name": "Broker Information",
  "message": "Component created successfully"
}
```

---

#### Update Component

```http
PUT /api/template-management/components/{id}
Content-Type: application/json
```

---

#### Delete Component

```http
DELETE /api/template-management/components/{id}
```

**Process**: Soft delete (sets `is_active=False`)

---

#### Get Component Usage

```http
GET /api/template-management/components/{id}/usage
```

**Response**:
```json
{
  "component_id": 1,
  "component_code": "broker_info",
  "used_in_sections": [
    {
      "section_id": 1,
      "section_code": "broker_information",
      "section_name": "Broker Information",
      "order_position": 1,
      "is_required": true
    }
  ],
  "total_usage": 1
}
```

---

### Sections API

#### List Sections

```http
GET /api/template-management/sections
```

**Query Parameters**:
- `category` (string): basic_info, coverage_details, claims_history
- `is_active` (boolean)
- `page` (int)
- `per_page` (int)

**Response**:
```json
{
  "sections": [
    {
      "id": 1,
      "code": "broker_information",
      "name": "Broker Information",
      "description": "Insurance broker details",
      "category": "basic_info",
      "placeholder_prefix": "broker_info",
      "validation_rules": {},
      "is_active": true
    }
  ],
  "pagination": { ... }
}
```

---

#### Get Single Section

```http
GET /api/template-management/sections/{id}
```

---

#### Get Section Components

```http
GET /api/template-management/sections/{id}/components
```

**Response**:
```json
{
  "section_id": 1,
  "section_code": "broker_information",
  "components": [
    {
      "component_id": 1,
      "code": "broker_info",
      "name": "Broker Information",
      "component_type": "form",
      "order_position": 1,
      "is_required": true,
      "conditional_logic": null,
      "override_config": {},
      "field_schema": { ... }
    }
  ],
  "total": 1
}
```

---

#### Create Section

```http
POST /api/template-management/sections
Content-Type: application/json
```

**Body**:
```json
{
  "code": "broker_information",
  "name": "Broker Information",
  "description": "Insurance broker details",
  "category": "basic_info",
  "placeholder_prefix": "broker_info",
  "validation_rules": {
    "required_fields": ["broker_name", "broker_phone"]
  }
}
```

---

#### Update Section

```http
PUT /api/template-management/sections/{id}
Content-Type: application/json
```

---

#### Delete Section

```http
DELETE /api/template-management/sections/{id}
```

---

#### Link Component to Section

```http
POST /api/template-management/sections/{section_id}/components/{component_id}
Content-Type: application/json
```

**Body**:
```json
{
  "order_position": 1,
  "is_required": true,
  "conditional_logic": {
    "field": "has_employees",
    "condition": "equals",
    "value": true
  },
  "override_config": {
    "layout": "single-column"
  }
}
```

**Response**:
```json
{
  "message": "Component linked to section successfully",
  "section_component": {
    "section_id": 1,
    "component_id": 1,
    "order_position": 1,
    "is_required": true
  }
}
```

---

#### Unlink Component from Section

```http
DELETE /api/template-management/sections/{section_id}/components/{component_id}
```

---

### Coverages API

#### List Coverages

```http
GET /api/template-management/coverages
```

#### Get Single Coverage

```http
GET /api/template-management/coverages/{id}
```

#### Create Coverage

```http
POST /api/template-management/coverages
Content-Type: application/json
```

**Body**:
```json
{
  "code": "general_liability",
  "name": "General Liability",
  "description": "Commercial general liability coverage",
  "category": "liability",
  "default_limits": {
    "per_occurrence": 1000000,
    "aggregate": 2000000
  },
  "required_fields": ["policy_number", "effective_date"],
  "field_schema": {
    "fields": [
      {
        "name": "policy_number",
        "label": "Policy Number",
        "type": "text",
        "required": true
      }
    ]
  }
}
```

#### Update Coverage

```http
PUT /api/template-management/coverages/{id}
```

#### Delete Coverage

```http
DELETE /api/template-management/coverages/{id}
```

---

### Application Types API

#### List Application Types

```http
GET /api/template-management/application-types
```

**Response**:
```json
{
  "application_types": [
    {
      "id": 1,
      "code": "commercial_general",
      "name": "Commercial General Liability",
      "description": "Standard commercial application",
      "category": "commercial",
      "template_id": 1,
      "enabled_sections": ["broker_information", "insured_information"],
      "required_sections": ["broker_information"],
      "enabled_coverages": ["general_liability"],
      "workflow_config": {},
      "is_active": true
    }
  ]
}
```

---

#### Get Single Application Type

```http
GET /api/template-management/application-types/{id}
```

---

#### Get Application Type by Code

```http
GET /api/template-management/application-types/code/{code}
```

**Example**: `GET /api/template-management/application-types/code/commercial_general`

---

#### Create Application Type

```http
POST /api/template-management/application-types
Content-Type: application/json
```

**Body**:
```json
{
  "code": "commercial_general",
  "name": "Commercial General Liability",
  "description": "Standard commercial application",
  "category": "commercial",
  "template_id": 1,
  "enabled_sections": ["broker_information", "insured_information"],
  "required_sections": ["broker_information"],
  "enabled_coverages": ["general_liability"],
  "workflow_config": {
    "approval_required": true,
    "auto_generate_certificate": false
  }
}
```

---

#### Update Application Type

```http
PUT /api/template-management/application-types/{id}
```

---

#### Delete Application Type

```http
DELETE /api/template-management/application-types/{id}
```

---

### Validation API

#### Validate Section Data

```http
POST /api/template-management/validate/section/{section_code}
Content-Type: application/json
```

**Body**:
```json
{
  "name": "John Smith",
  "phone": "555-1234",
  "email": "john@example.com"
}
```

**Response (Success)**:
```json
{
  "valid": true,
  "errors": []
}
```

**Response (Failure)**:
```json
{
  "valid": false,
  "errors": [
    "Email is required",
    "Phone must match pattern [0-9]{3}-[0-9]{4}"
  ]
}
```

---

#### Validate Application Data

```http
POST /api/template-management/validate/application/{application_type_id}
Content-Type: application/json
```

**Body**:
```json
{
  "broker_information": {
    "name": "John Smith",
    "phone": "555-1234"
  },
  "insured_information": {
    "name": "ABC Corp"
  }
}
```

**Response**:
```json
{
  "valid": false,
  "errors": {
    "broker_information": ["Email is required"],
    "insured_information": ["Address is required"]
  }
}
```

---

#### Get Section Schema

```http
GET /api/template-management/section-schema/{section_code}
```

**Response**:
```json
{
  "code": "broker_information",
  "name": "Broker Information",
  "description": "Insurance broker details",
  "category": "basic_info",
  "components": [
    {
      "code": "broker_info",
      "name": "Broker Details",
      "component_type": "form",
      "order_position": 1,
      "is_required": true,
      "conditional_logic": null,
      "field_schema": {
        "fields": [
          {
            "name": "broker_name",
            "label": "Broker Name",
            "type": "text",
            "required": true
          }
        ]
      }
    }
  ]
}
```

---

## Usage Examples

### Example 1: Upload Template and Extract Placeholders

```python
import requests

# 1. Upload template
with open('template.docx', 'rb') as f:
    files = {'file': f}
    data = {
        'name': 'Commercial Application Template',
        'description': 'Standard commercial insurance application',
        'category': 'commercial_application'
    }
    
    response = requests.post(
        'http://localhost:5000/api/template-management/templates',
        files=files,
        data=data
    )
    
    template = response.json()
    print(f"Uploaded template: {template['name']}")
    print(f"Found {template['placeholder_count']} placeholders")
    print(f"Placeholders: {template['placeholders']}")
```

---

### Example 2: Create Component and Link to Section

```python
# 1. Create component
component_data = {
    'code': 'broker_contact',
    'name': 'Broker Contact Information',
    'component_type': 'form',
    'field_schema': {
        'fields': [
            {
                'name': 'broker_name',
                'label': 'Broker Name',
                'type': 'text',
                'required': True
            },
            {
                'name': 'broker_email',
                'label': 'Email',
                'type': 'email',
                'required': True
            }
        ]
    }
}

response = requests.post(
    'http://localhost:5000/api/template-management/components',
    json=component_data
)
component = response.json()

# 2. Link to section
link_data = {
    'order_position': 1,
    'is_required': True
}

response = requests.post(
    f'http://localhost:5000/api/template-management/sections/1/components/{component["id"]}',
    json=link_data
)
```

---

### Example 3: Validate and Generate Document

```python
from app.services.section_processor import ApplicationProcessor
from app.services.template_engine import TemplateEngine

# 1. Prepare application data
form_data = {
    'broker_information': {
        'name': 'John Smith',
        'phone': '555-1234',
        'email': 'john@example.com'
    },
    'insured_information': {
        'name': 'ABC Corporation',
        'address': '123 Main St'
    }
}

# 2. Validate with ApplicationProcessor
app_processor = ApplicationProcessor(application_type_id=1)
is_valid, errors = app_processor.validate_application(form_data)

if not is_valid:
    print("Validation failed:")
    for section, section_errors in errors.items():
        print(f"  {section}: {section_errors}")
    exit(1)

# 3. Process data
processed_data = app_processor.process_application(form_data)

# 4. Generate document with TemplateEngine
engine = TemplateEngine(template_id=1)
output_path = engine.fill_template(
    form_data=processed_data,
    output_path='/path/to/output.docx',
    strict=False,
    preserve_formatting=True
)

print(f"Document generated: {output_path}")
```

---

### Example 4: Conditional Component Display

```python
# Component with conditional logic
component_link = {
    'order_position': 2,
    'is_required': False,
    'conditional_logic': {
        'field': 'has_employees',
        'condition': 'equals',
        'value': True
    }
}

# Component will only display if has_employees == True
requests.post(
    f'/api/template-management/sections/{section_id}/components/{component_id}',
    json=component_link
)

# Validation automatically handles conditional logic
form_data = {
    'has_employees': True,
    'employee_count': 50  # Required because has_employees is True
}

processor = SectionProcessor('payroll_section')
is_valid, errors = processor.validate_data(form_data)
```

---

## Integration Guide

### Integrating with Existing Document Generator

#### Current System

```python
# app/services/commercial_application_generator.py
class CommercialApplicationGenerator:
    def generate_commercial_application(self, application_id):
        # 477 lines of hardcoded logic
        pass
```

#### Migration Strategy

**Step 1**: Add feature flag

```python
# app/config.py
class Config:
    USE_MODULAR_DOCUMENT_SYSTEM = os.environ.get('USE_MODULAR_DOCUMENT_SYSTEM', 'false').lower() == 'true'
```

**Step 2**: Add new generation method

```python
from app.services.template_engine import TemplateEngine
from app.services.section_processor import ApplicationProcessor

class CommercialApplicationGenerator:
    def generate_commercial_application(self, application_id):
        """Legacy method - keep for backward compatibility."""
        # Existing 477 lines
        pass
    
    def generate_commercial_application_modular(self, application_id):
        """New modular generation method."""
        # 1. Load application data
        application = self._load_application(application_id)
        
        # 2. Get application type
        app_type = ApplicationType.query.filter_by(
            code='commercial_general'
        ).first()
        
        # 3. Prepare form data
        form_data = self._prepare_form_data(application)
        
        # 4. Validate with ApplicationProcessor
        processor = ApplicationProcessor(app_type.id)
        is_valid, errors = processor.validate_application(form_data)
        
        if not is_valid:
            raise ValidationError(errors)
        
        # 5. Process data
        processed_data = processor.process_application(form_data)
        
        # 6. Generate document with TemplateEngine
        engine = TemplateEngine(template_id=app_type.template_id)
        output_path = self._get_output_path(application_id)
        
        document_path = engine.fill_template(
            form_data=processed_data,
            output_path=output_path,
            strict=False,
            preserve_formatting=True
        )
        
        return document_path
    
    def _prepare_form_data(self, application):
        """Convert application model to form_data dict."""
        return {
            'broker_information': {
                'name': application.broker_name,
                'phone': application.broker_phone,
                'email': application.broker_email
            },
            'insured_information': {
                'name': application.insured_name,
                'address': application.insured_address
            }
            # ... map all sections
        }
```

**Step 3**: Use feature flag in routes

```python
# app/views.py or app/api/documents.py
from app.config import Config

@app.route('/generate-document/<int:application_id>')
def generate_document(application_id):
    generator = CommercialApplicationGenerator()
    
    if Config.USE_MODULAR_DOCUMENT_SYSTEM:
        path = generator.generate_commercial_application_modular(application_id)
    else:
        path = generator.generate_commercial_application(application_id)
    
    return send_file(path)
```

---

### Testing Both Systems

```python
# Compare outputs
def test_backward_compatibility():
    application_id = 1
    generator = CommercialApplicationGenerator()
    
    # Generate with old system
    old_output = generator.generate_commercial_application(application_id)
    
    # Generate with new system
    new_output = generator.generate_commercial_application_modular(application_id)
    
    # Compare documents (manual inspection)
    print(f"Old: {old_output}")
    print(f"New: {new_output}")
```

---

## Testing

### Running Service Tests

```bash
# Run Phase 2 service tests
python scripts/test_phase2_services.py
```

**Tests**:
- TemplateEngine initialization
- Placeholder extraction
- Data mapping
- Form data validation
- SectionProcessor initialization
- Section validation
- Data processing
- ApplicationProcessor validation
- Integrated workflow

---

### Manual Testing Checklist

#### Templates

- [ ] Upload Word template
- [ ] Verify placeholders extracted
- [ ] Update template metadata
- [ ] Re-extract placeholders after editing file
- [ ] List templates with filters
- [ ] Delete template (soft delete)

#### Components

- [ ] Create form component
- [ ] Create coverage component
- [ ] Create table component
- [ ] Update component field schema
- [ ] Check component usage
- [ ] Delete component

#### Sections

- [ ] Create section
- [ ] Link component to section
- [ ] Set component order
- [ ] Configure conditional logic
- [ ] Unlink component
- [ ] Get section schema
- [ ] Delete section

#### Validation

- [ ] Validate section with valid data
- [ ] Validate section with invalid data
- [ ] Validate application with multiple sections
- [ ] Test conditional logic
- [ ] Test required field validation
- [ ] Test type validation (email, phone, number)

#### Document Generation

- [ ] Generate document from template
- [ ] Verify placeholders replaced
- [ ] Check formatting preserved
- [ ] Test with nested data
- [ ] Test with array data
- [ ] Test with missing data (strict=False)

---

### API Testing with cURL

#### Upload Template

```bash
curl -X POST http://localhost:5000/api/template-management/templates \
  -F "file=@template.docx" \
  -F "name=Test Template" \
  -F "category=commercial_application"
```

#### Create Component

```bash
curl -X POST http://localhost:5000/api/template-management/components \
  -H "Content-Type: application/json" \
  -d '{
    "code": "test_component",
    "name": "Test Component",
    "component_type": "form",
    "field_schema": {
      "fields": [
        {
          "name": "test_field",
          "label": "Test Field",
          "type": "text",
          "required": true
        }
      ]
    }
  }'
```

#### Validate Section

```bash
curl -X POST http://localhost:5000/api/template-management/validate/section/broker_information \
  -H "Content-Type: application/json" \
  -d '{
    "name": "John Smith",
    "email": "john@example.com"
  }'
```

---

## Deployment

### Environment Variables

```bash
# Feature flag
USE_MODULAR_DOCUMENT_SYSTEM=true

# Template storage
TEMPLATE_FOLDER=/path/to/templates
GENERATED_DOCUMENTS_FOLDER=/path/to/generated

# Database (already configured)
SQLALCHEMY_DATABASE_URI=sqlite:///instance/data.db
```

---

### Database Migration

```bash
# Phase 1 already created tables
# No additional migrations needed for Phase 2

# Verify tables exist
flask shell
>>> from models import CommercialDocumentTemplate, ComponentLibrary
>>> CommercialDocumentTemplate.query.count()
3
>>> ComponentLibrary.query.count()
15
```

---

### Deployment Steps

1. **Backup Database**
   ```bash
   cp instance/data.db instance/data.db.backup
   ```

2. **Deploy Code**
   ```bash
   git pull origin main
   ```

3. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   # python-docx should already be installed
   ```

4. **Restart Application**
   ```bash
   # Docker
   docker-compose restart

   # Systemd
   sudo systemctl restart insurance-app
   ```

5. **Verify Services**
   ```bash
   python scripts/test_phase2_services.py
   ```

6. **Enable Feature Flag** (optional)
   ```bash
   export USE_MODULAR_DOCUMENT_SYSTEM=true
   ```

---

### Rollback Plan

If issues occur:

1. **Disable Feature Flag**
   ```bash
   export USE_MODULAR_DOCUMENT_SYSTEM=false
   ```

2. **Restore Database** (if needed)
   ```bash
   cp instance/data.db.backup instance/data.db
   ```

3. **Restart Application**
   ```bash
   docker-compose restart
   ```

---

## Next Steps (Phase 3)

Phase 3 will implement the frontend:

- **DynamicWizard**: Vue component for multi-step applications
- **FormRenderer**: Render components dynamically
- **ValidationDisplay**: Show validation errors
- **ProgressTracking**: Multi-step progress indicator
- **Preview**: Show processed data before generation

**Preparation**:
1. Test Phase 2 thoroughly
2. Document any API changes
3. Create sample templates for testing
4. Prepare component library

---

## Support

### Common Issues

**Issue**: Placeholders not extracted from template

**Solution**: 
- Verify file is .docx format
- Check file path is correct
- Ensure placeholders use `{{placeholder}}` format
- Re-extract using `POST /templates/{id}/placeholders`

---

**Issue**: Validation fails with correct data

**Solution**:
- Check component field_schema
- Verify required fields are present
- Check data types match schema
- Review conditional logic

---

**Issue**: Document generation fails

**Solution**:
- Verify template file exists
- Check all required placeholders have data
- Use `strict=False` to allow missing data
- Review validation errors

---

### Contact

For questions or issues:
- Review design document: `docs/MODULAR_DOCUMENT_SYSTEM_DESIGN.md`
- Run tests: `python scripts/test_phase2_services.py`
- Check API documentation above
- Review memory-bank: `memory-bank/TEMPLATE_SYSTEM_SUMMARY.md`

---

## Appendix

### File Structure

```
app/
  services/
    template_engine.py          # TemplateEngine class
    section_processor.py        # SectionProcessor, ApplicationProcessor
  api/
    template_management.py      # REST API endpoints
    schemas.py                  # Marshmallow schemas (Phase 1)

models.py                       # SQLAlchemy models (Phase 1)

docs/
  MODULAR_DOCUMENT_SYSTEM_DESIGN.md    # Design document
  PHASE_1_IMPLEMENTATION.md            # Phase 1 docs
  PHASE_2_IMPLEMENTATION.md            # This document

scripts/
  test_phase2_services.py             # Service tests
  seed_modular_system.py              # Seed data (Phase 1)

instance/
  document_templates/                  # Uploaded templates
  generated_documents/                 # Generated documents
```

---

### Dependencies

**Python Packages**:
- `python-docx==0.8.11`: Word document manipulation
- `Flask>=2.3.0`: Web framework
- `SQLAlchemy>=2.0.0`: ORM
- `marshmallow>=3.20.0`: Schema validation

**Installed**: All dependencies already in `requirements.txt`

---

### Versioning

- **Phase 1**: v1.0 (Database schema, models, Marshmallow schemas)
- **Phase 2**: v1.0 (Services, API endpoints)
- **Phase 3**: TBD (Frontend components)

---

**Document Version**: 1.0  
**Last Updated**: February 2026  
**Status**: ✅ Complete

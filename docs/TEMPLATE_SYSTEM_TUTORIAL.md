# Document Template System Tutorial

## Overview

The Document Template System allows you to create Word (.docx) templates with dynamic fields that automatically populate with data from your database. This is perfect for generating insurance certificates, binders, policy documents, and other standardized documents.

---

## Table of Contents

1. [Quick Start](#quick-start)
2. [How It Works](#how-it-works)
3. [Creating a Template](#creating-a-template)
4. [Available Fields](#available-fields)
5. [Mapping Fields](#mapping-fields)
6. [Generating Documents](#generating-documents)
7. [Advanced Features](#advanced-features)
8. [Troubleshooting](#troubleshooting)

---

## Quick Start

### Step 1: Create Your Word Template

1. Open Microsoft Word
2. Create your document layout (e.g., certificate, binder, quote)
3. Insert variables using Jinja2 syntax: `{{ variable_name }}`
4. Save as `.docx` file

**Example Certificate Template:**

```
CERTIFICATE OF LIABILITY INSURANCE

Policy Number: {{ policy_number }}
Insured: {{ client_name }}
Address: {{ client_address }}

Coverage Period: {{ effective_date }} to {{ expiry_date }}

Insurance Company: {{ insurance_company_name }}
Premium: ${{ premium_amount }}
```

### Step 2: Upload Template

- Go to Admin → Templates
- Click "Upload Template"
- Choose your `.docx` file
- Fill in template details:
  - **Name**: "Auto Certificate" (required)
  - **Description**: "Standard auto insurance certificate"
  - **Category**: Select appropriate category
  - **Requires Policy**: Check if this template needs a policy selected
- Click Upload

### Step 3: Map Fields

After upload, the system automatically extracts all `{{ variables }}` from your template. Now map them to database fields:

1. Click "Configure" on your template
2. For each variable, choose:
   - **Source Table**: Where the data comes from (Client, Policy, etc.)
   - **Source Field**: Which field to use (name, policy_number, etc.)
3. For custom fields (like dates you'll enter each time), leave unmapped
4. Save mappings

### Step 4: Generate Documents

1. Go to a client or policy
2. Click "Generate Document"
3. Select your template
4. Fill in any custom fields (unmapped variables)
5. Click Generate

Your document is created with all database fields automatically populated!

---

## How It Works

### Architecture

```
Word Template (.docx)
    ↓
Variables Extracted ({{ field_name }})
    ↓
Field Mappings Configured
    ↓
Generation Request
    ↓
Database Query (fetch mapped fields)
    ↓
Context Built (combine DB + custom values)
    ↓
Template Rendered
    ↓
Document Created (.docx)
```

### Variable Syntax

Templates use **Jinja2 template syntax**:

```jinja2
{{ variable_name }}           - Simple variable
{{ client.first_name }}       - Nested property
{{ premium_amount | round }}  - With filter
```

**Important:** Use simple variable names without dots for database-mapped fields. Dots are for JSON field paths.

---

## Creating a Template

### Best Practices

1. **Keep it Simple**: Start with basic fields, add complexity later
2. **Name Variables Clearly**: Use `client_name` not `cn` or `name`
3. **Test Early**: Generate a test document after mapping 2-3 fields
4. **Use Placeholders**: For optional fields, provide defaults:
   ```jinja2
   {{ optional_field | default('N/A') }}
   ```

### Example Templates

#### Auto Certificate Template

```
═══════════════════════════════════════════════════════════
                AUTOMOBILE INSURANCE CERTIFICATE
═══════════════════════════════════════════════════════════

Certificate Number: {{ policy_number }}
Issue Date: {{ current_date }}

INSURED INFORMATION
Name: {{ client_name }}
Address: {{ client_street_address }}
         {{ client_city }}, {{ client_province }} {{ client_postal_code }}
Phone: {{ client_phone }}

POLICY DETAILS
Policy Number: {{ policy_number }}
Insurance Company: {{ insurance_company_name }}
Effective Date: {{ effective_date }}
Expiry Date: {{ expiry_date }}

COVERAGE
Liability: {{ liability_limit }}
Collision: {{ collision_deductible }}
Comprehensive: {{ comprehensive_deductible }}

Premium: ${{ premium_amount }}

BROKER INFORMATION
{{ broker_name }}
{{ broker_phone }}
```

#### Commercial Certificate Template

```
COMMERCIAL GENERAL LIABILITY CERTIFICATE

Certificate Holder: {{ certificate_holder }}

Producer: {{ producer_name }}
Address: {{ producer_address }}

Insured: {{ client_name }}
         {{ client_address_line1 }}
         {{ client_city }}, {{ client_province }}

Policy #: {{ policy_number }}
Effective: {{ effective_date }}
Expires: {{ expiry_date }}
Issue Date: {{ current_date }}

GENERAL LIABILITY
    General Aggregate: {{ general_aggregate }}
    Products/Completed Operations: {{ products_aggregate }}
    Personal & Advertising Injury: {{ personal_injury_limit }}
    Each Occurrence: {{ each_occurrence }}
    Fire Damage: {{ fire_damage_limit }}
    Medical Expense: {{ medical_expense }}

Description of Operations: {{ operations_description }}
```

---

## Available Fields

### Database Tables

The system can pull data from these tables:

| Table                   | Description                                         | Requires    |
| ----------------------- | --------------------------------------------------- | ----------- |
| **client**              | Client information (name, address, contact details) | client_code |
| **policy**              | Policy details (number, dates, premium)             | policy_id   |
| **contact**             | Primary contact information                         | policy_id   |
| **insurance_company**   | Insurer details                                     | policy_id   |
| **commercial_coverage** | Commercial insurance coverage                       | policy_id   |
| **policy_type**         | Type/line of business                               | policy_id   |

### Common Fields by Table

#### Client Fields

```
customer_code
first_name
last_name
company_name
street_address
city
province
postal_code
phone_number
email
date_of_birth
sin
preferred_contact_method
notes
created_at
updated_at
```

#### Policy Fields

```
policy_number
effective_date
expiry_date
renewal_date
status
premium_amount
commission_amount
commission_percentage
payment_frequency
notes
is_renewal
previous_policy_number
line_of_business_id (policy type)
insurance_company_id
contact_id
created_at
updated_at
```

#### Insurance Company Fields

```
name
code
phone_number
email
address
city
province
postal_code
is_active
notes
```

#### Commercial Coverage Fields (JSON)

These are nested JSON fields - use dot notation:

```
commercial_coverage.liability_data.general_aggregate
commercial_coverage.liability_data.products_aggregate
commercial_coverage.liability_data.personal_injury_limit
commercial_coverage.liability_data.each_occurrence
commercial_coverage.liability_data.fire_damage_limit
commercial_coverage.liability_data.medical_expense

commercial_coverage.property_data.building_limit
commercial_coverage.property_data.contents_limit
commercial_coverage.property_data.deductible
```

### Custom Fields

You can use ANY variable name in your template. Unmapped variables become **custom fields** that you fill in during generation:

```
{{ certificate_number }}      - You'll enter this each time
{{ issue_date }}              - You'll enter this each time
{{ special_notes }}           - You'll enter this each time
{{ additional_insured }}      - You'll enter this each time
```

### Automatic System Fields

These fields are **always available** in every template without mapping or manual entry:

```
{{ current_date }}       - Today's date (2026-01-17)
{{ today }}              - Same as current_date (2026-01-17)
{{ current_datetime }}   - Current date and time (2026-01-17 12:45:30)
{{ current_year }}       - Current year (2026)
```

**Example usage:**

```
Issue Date: {{ current_date }}
Certificate issued on {{ today }}
Copyright © {{ current_year }} Your Insurance Agency
```

These automatically populate when you generate a document - no setup needed!

---

## Mapping Fields

### Via Admin Interface

1. **Go to Templates**: Admin → Templates
2. **Click Configure** on your template
3. **Map Each Variable**:
   - Variable shows on left (extracted from template)
   - Select Source Table (dropdown)
   - Select Source Field (dropdown)
   - Click "Add Mapping"
4. **Leave Unmapped** for custom fields
5. **Save Mappings**

### Field Mapping Structure

Behind the scenes, mappings are stored as JSON:

```json
{
  "database_fields": [
    {
      "variable_name": "client_name",
      "source_table": "client",
      "source_field": "first_name"
    },
    {
      "variable_name": "policy_number",
      "source_table": "policy",
      "source_field": "policy_number"
    },
    {
      "variable_name": "general_aggregate",
      "source_table": "commercial_coverage",
      "source_field": "liability_data.general_aggregate"
    }
  ],
  "extracted_variables": [
    "client_name",
    "policy_number",
    "general_aggregate",
    "issue_date",
    "certificate_number"
  ]
}
```

### Nested Field Paths (JSON)

For JSON columns like `commercial_coverage.liability_data`, use dot notation:

**Template Variable:**

```
{{ general_aggregate }}
```

**Field Mapping:**

- Source Table: `commercial_coverage`
- Source Field: `liability_data.general_aggregate`

The system automatically:

1. Queries the commercial_coverage table
2. Gets the `liability_data` column (JSON)
3. Extracts the `general_aggregate` value
4. Populates `{{ general_aggregate }}`

---

## Generating Documents

### From Policy Screen

1. **Navigate**: Go to client → Select policy
2. **Click**: "Generate Document" button
3. **Select Template**: Choose from dropdown
4. **Fill Custom Fields**: Enter values for unmapped variables
5. **Generate**: Click "Generate Document"

### From API

```javascript
POST /api/document-templates/{template_id}/generate

{
  "client_code": "C123456",
  "policy_id": 280,
  "custom_values": {
    "certificate_number": "CERT-2026-001",
    "issue_date": "2026-01-17",
    "special_notes": "Additional insured: ABC Corp"
  }
}

Response:
{
  "success": true,
  "document": {
    "id": 1234,
    "filename": "Auto_Certificate_C123456_20260117.docx",
    "download_url": "/api/documents/1234/download"
  }
}
```

### Generation Process

```
1. Validate template is active
2. Check requirements (policy required?)
3. Load field mappings
4. Query database for mapped fields
5. Merge with custom values
6. Render template with all values
7. Save generated document
8. Create generation log
9. Return document
```

---

## Advanced Features

### Conditional Content

Use Jinja2 conditionals:

```jinja2
{% if collision_coverage %}
Collision Coverage: Included
Deductible: ${{ collision_deductible }}
{% else %}
Collision Coverage: Not Included
{% endif %}
```

### Loops

For multiple items:

```jinja2
Drivers:
{% for driver in drivers %}
  - {{ driver.name }}, License: {{ driver.license }}
{% endfor %}
```

_Note: Loops require custom data passed as arrays_

### Filters

Format values:

```jinja2
{{ premium_amount | round(2) }}           - Round to 2 decimals
{{ effective_date | date('%Y-%m-%d') }}   - Format date
{{ client_name | upper }}                 - Uppercase
{{ notes | default('N/A') }}              - Default value
```

### Date Formatting

```jinja2
{{ effective_date }}                      - Raw: 2026-01-17T00:00:00
{{ effective_date[:10] }}                 - 2026-01-17
{{ expiry_date.split('T')[0] }}          - 2026-12-31
```

### Multiple Pages

Your template can have multiple pages - the system handles it automatically. Just design in Word as usual.

### Tables

Word tables work perfectly:

```
| Policy # | Premium | Status |
|----------|---------|--------|
| {{ policy_number }} | ${{ premium }} | {{ status }} |
```

---

## Troubleshooting

### Variable Not Populating

**Problem**: `{{ client_name }}` shows as empty or error

**Solutions**:

1. Check field mapping - is it mapped to correct table/field?
2. Check data exists - does the client have a first_name in DB?
3. Check spelling - variable name must match exactly
4. Check requirements - does template require policy but none selected?

### "Template requires policy_id" Error

**Problem**: Can't generate document

**Solutions**:

1. Check template settings - "Requires Policy" enabled?
2. Select a policy before generating
3. Or uncheck "Requires Policy" in template settings

### JSON Field Returns Empty

**Problem**: `{{ general_aggregate }}` is empty but data exists

**Solutions**:

1. Check field path uses dot notation: `liability_data.general_aggregate`
2. Verify JSON structure in database matches path
3. Check JSON is valid (not corrupted)

### Generated Document Looks Wrong

**Problem**: Formatting broken in generated document

**Solutions**:

1. Don't use Word's "Track Changes" in template
2. Avoid complex nested tables
3. Test with simple template first
4. Make sure template saved as `.docx` not `.doc`

### Upload Fails

**Problem**: Can't upload template file

**Solutions**:

1. Check file size < 10MB
2. Verify `.docx` format (not `.doc` or `.pdf`)
3. Close file in Word before uploading
4. Check file isn't corrupted

### Variables Not Extracted

**Problem**: No variables shown after upload

**Solutions**:

1. Check syntax: `{{ variable }}` not `{variable}` or `{{variable}}`
2. Variables must be in document body (not header/footer)
3. No spaces: `{{variable}}` works, `{{ variable }}` better
4. Re-save template and try again

---

## Best Practices Summary

### ✅ DO

- ✅ Use clear, descriptive variable names: `client_full_name` not `cfn`
- ✅ Test with sample data after mapping first few fields
- ✅ Provide default values for optional fields: `{{ notes | default('N/A') }}`
- ✅ Keep templates simple initially, add complexity later
- ✅ Document what each custom field is for (in description)
- ✅ Use Word's styles for consistent formatting
- ✅ Version your templates (use template.version)

### ❌ DON'T

- ❌ Use dots in variable names: `client.name` (unless accessing JSON)
- ❌ Create huge templates with 100+ fields
- ❌ Forget to map required fields
- ❌ Use Track Changes in template Word file
- ❌ Mix database fields and custom fields with same name
- ❌ Skip testing before production use

---

## Complete Example Walkthrough

Let's create an Auto Binder from scratch:

### 1. Create Word Template

**File: Auto_Binder_Template.docx**

```
═════════════════════════════════════════════
          AUTOMOBILE INSURANCE BINDER
═════════════════════════════════════════════

Binder Number: currentnder_number }}
Issue Date: {{ issue_date }}

INSURED:
{{ client_name }}
{{ client_address }}
{{ client_city }}, {{ client_province }} {{ client_postal_code }}
Phone: {{ client_phone }}

VEHICLE:
Year/Make/Model: {{ vehicle_description }}
VIN: {{ vin }}

COVERAGE PERIOD:
Effective: {{ effective_date }}
Expires: {{ expiry_date }}

INSURANCE COMPANY:
{{ insurance_company_name }}
Policy #: {{ policy_number }}

COVERAGE:
Third Party Liability: $1,000,000
Collision: ${{ collision_deductible }} Deductible
Comprehensive: ${{ comprehensive_deductible }} Deductible

PREMIUM: ${{ premium_amount }}

This binder is subject to insurer underwriting approval.

Agent: {{currentt_name }}
Date: {{ issue_date }}
```

### 2. Upload Template

- Name: "Auto Binder"
- Description: "Standard auto insurance binder"
- Category: "AUTO BINDER"
- Requires Policy: ✓ Yes

### 3. Configure Field Mappings

**Database-Mapped Fields:**

| Variable               | Source Table      | Source Field   |
| ---------------------- | ----------------- | -------------- |
| client_name            | client            | first_name     |
| client_address         | client            | street_address |
| client_city            | client            | city           |
| client_province        | client            | province       |
| client_postal_code     | client            | postal_code    |
| client_phone           | client            | phone_number   |
| effective_date         | policy            | effective_date |
| expiry_date            | policy            | expiry_date    |
| policy_number          | policy            | policy_number  |
| premium_amount         | policy            | premium_amount |
| insurance_company_name | insurance_company | name           |

**Custom Fields (Unmapped):**

- vehicle_description (user enters each time)
- vin (user enters each time)
- collision_deductible (user enters each time)
- comprehensive_deductible (user enters each time)
- agent_name (user enters each time)

**Automatic Fields (always available):**

- current_date (auto-populated with today's datnters each time)
- agent_name (user enters each time)

### 4. Generate Test Document

1. Go to client "John Smith" (C123456)
2. Select policy #AUTO-2026-001
3. Click "Generate Document" → Select "Auto Binder"
4. Fill in custom fields:
   vehicle_description: 2023 Honda Civic
   vin: 1HGBH41JXMN109186
   collision_deductible: 500
   comprehensive_deductible: 300
   agent_name: Sarah Johnson
   ```
   (Note: current_date fills automatically with today's date)prehensive_deductible: 300
   agent_name: Sarah Johnson
   ```
5. Click Generate

### 5. Result

Generated document automatically includes:

- ✅ Client name from database
- ✅ Client address from database
- ✅ Policy dates from database
- ✅ Insurance company from database
- ✅ Current date automatically inserted
- ✅ Premium from database
- ✅ All custom fields you entered

Perfect binder ready to send to client!

---

## Quick Reference

### Common Variable Names

```
Client:
  {{ client_name }}, {{ client_phone }}, {{ client_email }}
  {{ client_address }}, {{ client_city }}, {{ client_province }}

Policy:
  {{ policy_number }}, {{ effective_date }}, {{ expiry_date }}
  {{ premium_amount }}, {{ status }}

Insurance Company:
  {{ insurance_company_name }}, {{ company_phone }}

Commercial:
  {{ general_aggregate }}, {{ products_aggregate }}
  {{ each_occurrence }}, {{ fire_damage_limit }}

Automatic (always available):
  {{ current_date }}, {{ today }}, {{ current_datetime }}, {{ current_year }}

Custom (when unmapped):
  {{ certificate_number }}, {{ special_notes }}
  {{ prepared_by }}, {{ additional_insured }}
```

### API Endpoints

```
GET    /api/document-templates              - List templates
POST   /api/document-templates/upload       - Upload template
GET    /api/document-templates/{id}         - Get template details
PUT    /api/document-templates/{id}         - Update template
DELETE /api/document-templates/{id}         - Delete template
PUT    /api/document-templates/{id}/mappings - Update field mappings
POST   /api/document-templates/{id}/generate - Generate document
GET    /api/document-templates/available-fields - List all fields
```

---

## Need Help?

1. **Check the template service code**: `app/utils/template_service.py`
2. **Check field resolver**: `app/utils/field_resolver.py`
3. **View API docs**: `app/api/template.py`
4. **Test templates**: Use the admin interface to test step-by-step

---

**Happy Template Creating! 🎉**

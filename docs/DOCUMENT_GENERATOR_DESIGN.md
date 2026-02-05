# Document Generator Design

## Overview
The CommercialApplicationGenerator takes a CommercialApplication record and generates a filled Word document by replacing placeholders in a template with actual data.

## Data Flow

```
CommercialApplication (ID: 5)
├── application_type_id: 6
├── client_customer_code: "436718"
└── form_data: {
      "broker_name": "Kevin Martel",
      "broker_branch": "Milton",
      "city": "Cambridge",
      "province": "ON",
      ...
    }
    
ApplicationType (ID: 6)
├── name: "Contractor With Location"
├── template_id: 4
└── wizard_config: {
      "steps": [
        {
          "step_id": 1,
          "name": "Business Information",
          "components": [133, 134, 135, ...]
        },
        ...
      ]
    }

SectionLibrary (ID: 133)
├── code: "commercial_broker_info_basic"
├── name: "Brokerage Information Basic"
└── field_schema: {
      "fields": [
        {"name": "app_date", "type": "date", "label": "Application Date"},
        {"name": "broker_branch", "type": "text", "label": "Branch"},
        {"name": "broker_name", "type": "text", "label": "Broker Name"},
        {"name": "broker_phone", "type": "text", "label": "Phone"}
      ]
    }

SectionLibrary (ID: 161)
├── code: "commercial_location_details"
└── field_schema: {
      "fields": [
        {"name": "location.same_as_business", "type": "checkbox", ...},
        {"name": "location.physical_address", "type": "text", ...},
        {"name": "location.city", "type": "text", ...},
        ...
      ]
    }

CommercialDocumentTemplate (ID: 4)
├── name: "APPLICATION_-_Contractors_With_Business_Location_TEMPLATE"
└── file_path: "instance/document_templates/APPLICATION_-_Contractors_With_Business_Location_TEMPLATE.docx"
```

## Field Name Mapping Problem

### Database Field Names (from SectionLibrary)
- Clean: `broker_name`, `app_date`, `city`, `province`
- Single prefix: `location.city`, `location.province`
- Nested prefix: `location.construction.year_built`, `location.fire_protection.has_sprinkler`

### Form Data Keys (from CommercialApplication.form_data)
- **FLAT structure** with **CLEAN names** (no prefixes)
- Examples: `{"broker_name": "Kevin", "city": "Cambridge", "year_built": "2009"}`

### Template Placeholders (in Word document)
- Simple format: `{{broker_name}}`, `{{city}}`, `{{year_built}}`
- Checkbox format: `{{chk_same_as_business}}`, `{{chk_broker_visited_yes}}`
- Radio format: `{{chk_subcontractors_hired_yes}}`, `{{chk_subcontractors_hired_no}}`
- Repeater format: `{{operation_1}}`, `{{revenue_2}}`, `{{claim_date_3}}`

### The Mapping Solution
For every field in the schema:
1. Extract **clean_name** = last part after final dot
   - `location.construction.year_built` → `year_built`
   - `broker_name` → `broker_name`
2. Look up value in form_data using **clean_name**
   - `form_data["year_built"]` → `"2009"`
3. Generate placeholder based on **field type**:
   - Text/number/date: `{{clean_name}}`
   - Checkbox: `{{chk_clean_name}}` → ☑ or ☐
   - Radio: `{{chk_clean_name_option}}` for each option

## Replacement Algorithm

### Step 1: Build Replacements Dictionary

```python
replacements = {}

# For each section in wizard_config
for section_id in section_ids:
    section = SectionLibrary.query.get(section_id)
    fields = section.field_schema['fields']
    
    # Handle repeater sections specially
    if section.section_type == 'repeater':
        # Repeater data is list of row objects
        rows = form_data.get(section.code, [])
        for field in fields:
            clean_name = field['name'].split('.')[-1]
            for i, row in enumerate(rows, start=1):
                placeholder = f"{{{{{clean_name}_{i}}}}}"
                value = row.get(clean_name, '')
                replacements[placeholder] = str(value)
        continue
    
    # Regular fields
    for field in fields:
        field_name = field['name']  # e.g., "location.construction.year_built"
        field_type = field['type']   # e.g., "text", "checkbox", "radio"
        
        # Extract clean name (last part after dots)
        clean_name = field_name.split('.')[-1]  # "year_built"
        
        # Look up value in form_data using clean name
        value = form_data.get(clean_name, '')
        
        # Generate placeholder(s) based on type
        if field_type == 'checkbox':
            placeholder = f"{{{{chk_{clean_name}}}}}"
            replacements[placeholder] = "☑" if value else "☐"
            
        elif field_type == 'radio':
            options = field.get('options', [])
            for option in options:
                option_key = option.lower().replace(' ', '_')
                placeholder = f"{{{{chk_{clean_name}_{option_key}}}}}"
                is_selected = str(value).lower() == option.lower()
                replacements[placeholder] = "☑" if is_selected else "☐"
                
        else:  # text, number, date, select
            placeholder = f"{{{{{clean_name}}}}}"
            replacements[placeholder] = str(value) if value else ''
```

### Step 2: Replace in Document

Search ALL Word document locations:
1. **Main document paragraphs** - body text
2. **Tables** - all cells in all tables
3. **Headers** - all header sections (first, default, even)
4. **Footers** - all footer sections
5. **Text boxes** - (python-docx limitation - may not work)

For each location:
```python
for paragraph in paragraphs:
    for placeholder, value in replacements.items():
        if placeholder in paragraph.text:
            replace_text_in_paragraph(paragraph, placeholder, value)
```

### Step 3: Text Replacement in Paragraph

Handle text split across runs (Word formatting):
```python
def replace_text_in_paragraph(paragraph, search, replace):
    """Replace text that may be split across multiple runs"""
    full_text = paragraph.text
    if search not in full_text:
        return False
    
    # Find position of search text
    start_pos = full_text.index(search)
    end_pos = start_pos + len(search)
    
    # Clear all run text and rebuild with replacement
    current_pos = 0
    for run in paragraph.runs:
        run_length = len(run.text)
        run_start = current_pos
        run_end = current_pos + run_length
        
        if run_end <= start_pos or run_start >= end_pos:
            # Run is completely outside search text - keep as is
            pass
        elif run_start >= start_pos and run_end <= end_pos:
            # Run is completely inside search text - clear it
            run.text = ''
        else:
            # Run overlaps search text - handle overlap
            if run_start < start_pos:
                # Keep text before search
                run.text = run.text[:start_pos - run_start]
            else:
                # Keep text after search
                run.text = run.text[end_pos - run_start:]
        
        # If this is the run where search starts, insert replacement
        if run_start <= start_pos < run_end:
            run.text = run.text[:start_pos - run_start] + replace + run.text
        
        current_pos += run_length
    
    return True
```

## Special Field Types

### Checkboxes
- **Schema field**: `{"name": "location.broker_visited", "type": "checkbox"}`
- **Form data**: `{"broker_visited": true}` or `{"broker_visited": false}`
- **Placeholder in template**: `{{chk_broker_visited}}`
- **Replacement**: `"☑"` if true, `"☐"` if false

### Radio Buttons
- **Schema field**: `{"name": "subcontractors_hired", "type": "radio", "options": ["Yes", "No"]}`
- **Form data**: `{"subcontractors_hired": "Yes"}`
- **Placeholders**: `{{chk_subcontractors_hired_yes}}`, `{{chk_subcontractors_hired_no}}`
- **Replacement**: `"☑"` for selected, `"☐"` for unselected

### Repeater Sections (Tables)
- **Schema**: Section with `section_type: "repeater"`
- **Form data**: Array of row objects
  ```json
  {
    "revenue_breakdown": [
      {"operation": "Plumbing", "revenue": "50000"},
      {"operation": "HVAC", "revenue": "30000"}
    ]
  }
  ```
- **Placeholders**: `{{operation_1}}`, `{{revenue_1}}`, `{{operation_2}}`, `{{revenue_2}}`, ...
- **Max rows**: Use field's `max_rows` property (default 10)

### Date Fields
- **Form data format**: ISO string `"2025-02-22"` or formatted `"02-22-2025"`
- **Keep as is** - template creator formats dates in Word

## Current Issues & Solutions

### Issue 1: Only 54/320 placeholders being replaced
**Cause**: Field names in database don't match template placeholders exactly

**Solution**: 
1. Extract clean name (last part after dots): `location.city` → `city`
2. Look up in form_data using clean name
3. This is already implemented but may have bugs

### Issue 2: Text boxes not being searched
**Cause**: python-docx can't easily access text box content

**Solution**: 
1. Try XML traversal (partially implemented but has import error)
2. Accept limitation and document it
3. Recommend template creators avoid text boxes

### Issue 3: Form data keys don't match schema field names
**Cause**: Frontend saves with clean names, database has prefixed names

**Solution**: Always use clean name for lookup:
```python
clean_name = field['name'].split('.')[-1]
value = form_data.get(clean_name, '')
```

## Testing Strategy

### Test with minimal data:
```json
{
  "broker_name": "Kevin Martel",
  "broker_branch": "Milton", 
  "city": "Cambridge",
  "province": "ON"
}
```

Expected replacements:
- `{{broker_name}}` → `"Kevin Martel"`
- `{{broker_branch}}` → `"Milton"`
- `{{city}}` → `"Cambridge"`
- `{{province}}` → `"ON"`

### Debug output needed:
1. List all schema field names (with prefixes)
2. Show clean names extracted
3. Show placeholders generated
4. Show values found in form_data
5. Show which replacements succeeded/failed

### Validation:
1. Count placeholders in template BEFORE replacement
2. Count placeholders in template AFTER replacement
3. Report: "Replaced X of Y placeholders"

## Implementation Checklist

- [x] Extract section IDs from wizard_config
- [x] Load all sections from database
- [x] Handle repeater sections
- [x] Strip prefixes from field names
- [x] Build replacements dictionary
- [x] Search main document paragraphs
- [x] Search tables
- [x] Search headers/footers
- [ ] Fix text box searching (import error)
- [ ] Add comprehensive debug logging
- [ ] Validate all placeholders found
- [ ] Handle edge cases (null values, empty strings)
- [ ] Performance optimization (reduce string operations)

## Recommended Next Steps

1. **Add detailed debug logging**:
   - Show first 50 replacements built
   - Show which form_data keys were used
   - Show which placeholders weren't found in template

2. **Extract template placeholders**:
   - Scan template and list all `{{...}}` patterns
   - Compare with replacements dict
   - Report mismatches

3. **Verify form_data structure**:
   - Print ALL form_data keys
   - Confirm they match clean field names
   - Check for any nested structures

4. **Test incrementally**:
   - Start with 10 fields
   - Verify they all replace correctly
   - Add more fields gradually

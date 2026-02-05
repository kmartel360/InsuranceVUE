"""Trace broker_name specifically through the entire pipeline"""
import re
from docx import Document
from run import app
from models import CommercialApplication, SectionLibrary

# 1. Check template for broker_name
print("="*80)
print("STEP 1: TEMPLATE CHECK")
print("="*80)
template_path = r"D:\Insurance Client Management\instance\document_templates\APPLICATION_-_Contractors_With_Business_Location_TEMPLATE.docx"
doc = Document(template_path)

# Look for broker_name in template
found_in_template = False
locations = []

for i, para in enumerate(doc.paragraphs):
    if 'broker_name' in para.text:
        found_in_template = True
        locations.append(f"Paragraph {i}: {para.text[:100]}")

for table_idx, table in enumerate(doc.tables):
    for row_idx, row in enumerate(table.rows):
        for cell_idx, cell in enumerate(row.cells):
            for para_idx, para in enumerate(cell.paragraphs):
                if 'broker_name' in para.text:
                    found_in_template = True
                    locations.append(f"Table {table_idx}, Row {row_idx}, Cell {cell_idx}: {para.text[:100]}")

print(f"broker_name found in template: {found_in_template}")
if locations:
    print("Locations:")
    for loc in locations[:5]:
        print(f"  - {loc}")

# 2. Check section schema
print("\n" + "="*80)
print("STEP 2: SECTION SCHEMA CHECK")
print("="*80)
with app.app_context():
    section = SectionLibrary.query.get(133)
    print(f"Section: {section.name} (code: {section.code})")
    
    if isinstance(section.field_schema, dict):
        fields = section.field_schema.get('fields', [])
    else:
        fields = section.field_schema
    
    broker_name_field = None
    for field in fields:
        if field.get('name') == 'broker_name':
            broker_name_field = field
            break
    
    if broker_name_field:
        print(f"✓ broker_name found in schema")
        print(f"  Type: {broker_name_field.get('type')}")
        print(f"  Label: {broker_name_field.get('label')}")
    else:
        print("✗ broker_name NOT found in schema")

# 3. Check form_data
    print("\n" + "="*80)
    print("STEP 3: FORM DATA CHECK")
    print("="*80)
    app_record = CommercialApplication.query.get(5)
    form_data = app_record.form_data
    
    if 'broker_name' in form_data:
        print(f"✓ broker_name in form_data: '{form_data['broker_name']}'")
    else:
        print("✗ broker_name NOT in form_data")
        print(f"Keys in form_data: {sorted(form_data.keys())}")

# 4. Simulate what generator builds
    print("\n" + "="*80)
    print("STEP 4: GENERATOR SIMULATION")
    print("="*80)
    
    # Simulate the generator logic
    section_code = section.code
    section_data = form_data.get(section_code, {})
    
    print(f"Looking for form_data['{section_code}']: {section_data}")
    print(f"Is dict? {isinstance(section_data, dict)}")
    print(f"Is empty? {not section_data}")
    
    if not isinstance(section_data, dict) or not section_data:
        print("→ Fallback triggered: using form_data root")
        section_data = form_data
    
    # Get value
    value = section_data.get('broker_name', '')
    print(f"\nValue retrieved: '{value}'")
    
    # Build placeholder
    placeholder = f'{{{{broker_name}}}}'
    print(f"Placeholder built: '{placeholder}'")
    print(f"Would create replacement: {placeholder} → {value}")

# 5. Check actual placeholder format in template
    print("\n" + "="*80)
    print("STEP 5: EXACT PLACEHOLDER FORMAT IN TEMPLATE")
    print("="*80)
    
    # Re-check template with more detail
    pattern = re.compile(r'\{+\s*broker_name\s*\}+')
    
    for i, para in enumerate(doc.paragraphs):
        matches = pattern.findall(para.text)
        if matches:
            print(f"Paragraph {i}:")
            print(f"  Full text: {repr(para.text[:200])}")
            print(f"  Matches: {matches}")
            
            # Check character by character around broker_name
            idx = para.text.find('broker_name')
            if idx >= 0:
                snippet = para.text[max(0, idx-5):idx+15]
                print(f"  Character codes: {[ord(c) for c in snippet]}")
                print(f"  Snippet repr: {repr(snippet)}")

# 6. Check exact runs in paragraph with broker_name
    print("\n" + "="*80)
    print("STEP 6: PARAGRAPH RUNS ANALYSIS")
    print("="*80)
    
    for i, para in enumerate(doc.paragraphs):
        if 'broker_name' in para.text:
            print(f"\nParagraph {i} (first match only):")
            print(f"  Combined text: {repr(para.text[:100])}")
            print(f"  Number of runs: {len(para.runs)}")
            print(f"  Individual runs:")
            for j, run in enumerate(para.runs):
                print(f"    Run {j}: {repr(run.text)}")
            break  # Just show first match

"""Master comparison: form_data keys vs field names vs template placeholders"""
import re
import json
from docx import Document
from run import app
from models import CommercialApplication, SectionLibrary, ApplicationType

# Extract template placeholders
template_path = r"D:\Insurance Client Management\instance\document_templates\APPLICATION_-_Contractors_With_Business_Location_TEMPLATE.docx"
doc = Document(template_path)
placeholder_pattern = re.compile(r'\{\{([^}]+)\}\}')

template_placeholders = set()
for para in doc.paragraphs:
    matches = placeholder_pattern.findall(para.text)
    template_placeholders.update(matches)
for table in doc.tables:
    for row in table.rows:
        for cell in row.cells:
            for para in cell.paragraphs:
                matches = placeholder_pattern.findall(para.text)
                template_placeholders.update(matches)

print(f"Found {len(template_placeholders)} placeholders in template")

# Get form_data from application 5
with app.app_context():
    app_record = CommercialApplication.query.get(5)
    form_data = app_record.form_data
    
    print(f"Found {len(form_data.keys())} keys in form_data")
    
    # Get application type and sections
    app_type = ApplicationType.query.get(app_record.application_type_id)
    wizard_config = app_type.wizard_config
    
    # Collect all section IDs
    section_ids = []
    for step in wizard_config.get('steps', []):
        section_ids.extend(step.get('components', []))
    
    # Get all sections
    sections = SectionLibrary.query.filter(SectionLibrary.id.in_(section_ids)).all()
    print(f"Found {len(sections)} sections in wizard config")
    
    # Collect all field names from schemas
    all_field_names = set()
    for section in sections:
        if isinstance(section.field_schema, dict):
            fields = section.field_schema.get('fields', [])
        else:
            fields = section.field_schema
        
        for field in fields:
            field_name = field.get('name')
            if field_name:
                all_field_names.add(field_name)
    
    print(f"Found {len(all_field_names)} unique field names in section schemas")
    
    print("\n" + "="*80)
    print("ANALYSIS")
    print("="*80)
    
    # Compare sets
    print("\n1. Placeholders in template but NOT in field schemas:")
    missing_from_schema = template_placeholders - all_field_names
    # Filter out checkbox variants
    base_missing = [p for p in missing_from_schema if not p.startswith('chk_')]
    print(f"   Count: {len(base_missing)}")
    for item in sorted(base_missing)[:20]:
        print(f"   - {item}")
    
    print("\n2. Field names in schemas but NOT in template:")
    missing_from_template = all_field_names - template_placeholders
    print(f"   Count: {len(missing_from_template)}")
    for item in sorted(missing_from_template)[:20]:
        print(f"   - {item}")
    
    print("\n3. Field names in schemas that ARE in form_data:")
    in_form_data = all_field_names & set(form_data.keys())
    print(f"   Count: {len(in_form_data)}")
    for item in sorted(in_form_data)[:20]:
        print(f"   - {item}: {form_data[item]}")
    
    print("\n4. Placeholders in template that ARE in form_data:")
    template_in_form = template_placeholders & set(form_data.keys())
    print(f"   Count: {len(template_in_form)}")
    for item in sorted(template_in_form)[:20]:
        value = form_data[item]
        display = value if len(str(value)) < 30 else str(value)[:30] + "..."
        print(f"   - {item}: {display}")
    
    print("\n5. Keys in form_data that are NOT in any field schema:")
    orphan_data = set(form_data.keys()) - all_field_names
    print(f"   Count: {len(orphan_data)}")
    for item in sorted(orphan_data):
        print(f"   - {item}")

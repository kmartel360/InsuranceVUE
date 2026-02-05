"""Deep debug script to trace placeholder replacement issue"""
import json
from run import app
from models import CommercialApplication, SectionLibrary, ApplicationType

with app.app_context():
    # Get Application 5
    app_record = CommercialApplication.query.get(5)
    
    print("="*80)
    print("APPLICATION 5 - FORM DATA KEYS")
    print("="*80)
    form_data = app_record.form_data
    print(f"Total keys in form_data: {len(form_data.keys())}")
    print("\nAll keys:")
    for key in sorted(form_data.keys()):
        value = form_data[key]
        if isinstance(value, str) and len(value) > 50:
            print(f"  {key}: {value[:50]}...")
        elif isinstance(value, list):
            print(f"  {key}: [list with {len(value)} items]")
        else:
            print(f"  {key}: {value}")
    
    print("\n" + "="*80)
    print("SECTION: commercial_broker_info_basic (ID: 133)")
    print("="*80)
    section = SectionLibrary.query.get(133)
    print(f"Section Name: {section.name}")
    print(f"Section Code: {section.code}")
    
    # Get field schema
    if isinstance(section.field_schema, dict):
        fields = section.field_schema.get('fields', [])
    else:
        fields = section.field_schema
    
    print(f"\nFields in schema ({len(fields)}):")
    for field in fields:
        field_name = field.get('name')
        field_type = field.get('type')
        field_label = field.get('label', 'N/A')
        
        # Check if this field exists in form_data
        exists = field_name in form_data
        value = form_data.get(field_name, 'NOT FOUND')
        
        print(f"  - {field_name} ({field_type}): {field_label}")
        print(f"    In form_data? {exists} | Value: {value}")
    
    print("\n" + "="*80)
    print("CHECKING MULTIPLE SECTIONS")
    print("="*80)
    
    # Check a few key sections
    check_sections = [133, 134, 135, 130, 128]
    for section_id in check_sections:
        section = SectionLibrary.query.get(section_id)
        if isinstance(section.field_schema, dict):
            fields = section.field_schema.get('fields', [])
        else:
            fields = section.field_schema
        
        print(f"\n{section.name} (code: {section.code}):")
        for field in fields[:3]:  # Just first 3 fields
            field_name = field.get('name')
            exists = field_name in form_data
            print(f"  {field_name}: {'✓' if exists else '✗'}")

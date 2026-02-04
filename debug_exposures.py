from app import create_app, db
from models import SectionLibrary
import json

app = create_app()

with app.app_context():
    print("Searching for checkbox_group sections...")
    sections = SectionLibrary.query.filter(
        (SectionLibrary.section_type == 'checkbox_group') | 
        (SectionLibrary.name.ilike('%High-Hazard%'))
    ).all()
    
    for section in sections:
        print(f"\n--- Section: {section.name} (Code: {section.code}, Type: {section.section_type}) ---")
        if section.field_schema:
            print(json.dumps(section.field_schema, indent=2))
        else:
            print("field_schema is None or Empty")

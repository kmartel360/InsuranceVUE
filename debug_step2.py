from app import create_app, db
from models import SectionLibrary
import json

app = create_app()

with app.app_context():
    print("Searching for Step 2 sections...")
    # Search by name or code pattern
    sections = SectionLibrary.query.filter(
        (SectionLibrary.name.ilike('%Operations Description%')) | 
        (SectionLibrary.name.ilike('%Revenue Breakdown%'))
    ).all()
    
    for section in sections:
        print(f"\n--- Section: {section.name} (Code: {section.code}) ---")
        print(f"Type: {section.section_type}")
        if section.field_schema:
            print(json.dumps(section.field_schema, indent=2))
        else:
            print("field_schema is None or Empty")

from app import create_app, db
from models import SectionLibrary
import json

app = create_app()

with app.app_context():
    print("Searching for Broker sections...")
    sections = SectionLibrary.query.filter(SectionLibrary.name.ilike('%Broker%')).all()
    
    found = False
    for section in sections:
        found = True
        print(f"\n--- Section: {section.name} (Code: {section.code}, Type: {section.section_type}) ---")
        if section.field_schema:
            print(json.dumps(section.field_schema, indent=2))
        else:
            print("field_schema is None or Empty")

    if not found:
        print("No Broker sections found. Dumping all sections:")
        all_sections = SectionLibrary.query.all()
        for s in all_sections:
            print(f"- {s.name} ({s.code})")

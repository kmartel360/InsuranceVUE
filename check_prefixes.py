from run import app
from models import SectionLibrary, ApplicationType
import json

app.app_context().push()

app_type = ApplicationType.query.get(6)
section_ids = []
for step in app_type.wizard_config.get('steps', []):
    section_ids.extend(step.get('components', []))

sections = SectionLibrary.query.filter(SectionLibrary.id.in_(section_ids)).all()

# Find all fields with prefixes
print("\n=== Sections with prefixed field names ===\n")
for s in sections:
    fields = s.field_schema.get('fields', [])
    prefixed_fields = [f.get('name') for f in fields if '.' in f.get('name', '')]
    if prefixed_fields:
        print(f"{s.name} ({s.code}):")
        for field in prefixed_fields[:5]:
            print(f"  - {field}")
        if len(prefixed_fields) > 5:
            print(f"  ... and {len(prefixed_fields) - 5} more")
        print()

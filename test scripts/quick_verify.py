"""Quick verification of Marshmallow schemas"""
import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import create_app
from app.api.schemas import ApplicationTypeSchema
from models import ApplicationType

app = create_app()

with app.app_context():
    schema = ApplicationTypeSchema()
    app_type = ApplicationType.query.first()
    result = schema.dump(app_type)
    
    print("\n✓ Marshmallow schemas working correctly!\n")
    print(f"App Type: {result['name']}")
    print(f"Sections: {len(result['section_details'])}")
    print(f"Wizard Summary: {result['wizard_summary']}")
    print(f"Template: {result['template']['name']}")
    print("\n✓ Phase 1 ready for Phase 2 development!\n")

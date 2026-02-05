from run import app
from app.services.document_generator import CommercialApplicationGenerator
from models import CommercialApplication

app.app_context().push()

# Get application 5
app_obj = CommercialApplication.query.get(5)

# Add some radio field values for testing
test_data = app_obj.form_data.copy()
test_data['subcontractors_hired'] = 'Yes'
test_data['subcontractor_insurance'] = 'No'

# Build replacements
gen = CommercialApplicationGenerator()
replacements = gen._build_replacements_from_database(app_obj.application_type_id, test_data)

# Show radio field placeholders
print("\nRadio field placeholders generated:")
print("=" * 60)

radio_placeholders = {k: v for k, v in replacements.items() 
                     if 'subcontractors_hired' in k or 'subcontractor_insurance' in k}

for placeholder, value in sorted(radio_placeholders.items()):
    print(f"{placeholder} = {value}")

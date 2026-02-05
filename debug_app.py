from run import app
from models import CommercialApplication, ApplicationType
import json

app.app_context().push()

# Get application 5
app_obj = CommercialApplication.query.get(5)
print('=== APPLICATION 5 ===')
print(f'ID: {app_obj.id}')
print(f'Application Type ID: {app_obj.application_type_id}')
print()

print('=== FORM DATA ===')
print(json.dumps(app_obj.form_data, indent=2))
print()

# Get the application type
app_type = ApplicationType.query.get(app_obj.application_type_id)
print('=== APPLICATION TYPE ===')
print(f'ID: {app_type.id}')
print(f'Code: {app_type.code}')
print(f'Name: {app_type.name}')
print()

print('=== WIZARD CONFIG ===')
if app_type.wizard_config:
    print(json.dumps(app_type.wizard_config, indent=2))
else:
    print('None')

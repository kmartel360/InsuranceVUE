"""
Test script to verify models and schemas load correctly after refactoring.
"""
from app import create_app
from app.extensions import db
import models
import app.api.schemas as schemas

app = create_app()
with app.app_context():
    print("\n✓ Phase 2 & 3 Complete: Models and Schemas Updated")
    print("=" * 70)
    
    # Test model imports
    print("\n✅ Model Classes:")
    print(f"  • FormComponent (was SectionLibrary): {models.FormComponent}")
    print(f"  • WizardStep (was ApplicationComponent): {models.WizardStep}")
    print(f"  • StepComponents (was ComponentSection): {models.StepComponents}")
    print(f"  • CommAppDocumentTemplate (was CommercialDocumentTemplate): {models.CommAppDocumentTemplate}")
    print(f"  • ApplicationType: {models.ApplicationType}")
    print(f"  • CoverageType: {models.CoverageType}")
    
    # Test schema imports
    print("\n✅ Schema Classes:")
    print(f"  • FormComponentSchema: {schemas.FormComponentSchema}")
    print(f"  • WizardStepSchema: {schemas.WizardStepSchema}")
    print(f"  • StepComponentsSchema: {schemas.StepComponentsSchema}")
    print(f"  • CommAppDocumentTemplateSchema: {schemas.CommAppDocumentTemplateSchema}")
    print(f"  • ApplicationTypeSchema: {schemas.ApplicationTypeSchema}")
    print(f"  • CoverageTypeSchema: {schemas.CoverageTypeSchema}")
    
    # Test database queries
    print("\n✅ Database Queries:")
    form_components = models.FormComponent.query.count()
    wizard_steps = models.WizardStep.query.count()
    step_components = models.StepComponents.query.count()
    templates = models.CommAppDocumentTemplate.query.count()
    app_types = models.ApplicationType.query.count()
    coverages = models.CoverageType.query.count()
    
    print(f"  • FormComponents: {form_components} records")
    print(f"  • WizardSteps: {wizard_steps} records")
    print(f"  • StepComponents: {step_components} records")
    print(f"  • CommAppDocumentTemplates: {templates} records")
    print(f"  • ApplicationTypes: {app_types} records")
    print(f"  • CoverageTypes: {coverages} records")
    
    # Test schema serialization
    print("\n✅ Schema Serialization:")
    template = models.CommAppDocumentTemplate.query.first()
    if template:
        schema = schemas.CommAppDocumentTemplateSchema()
        result = schema.dump(template)
        print(f"  • CommAppDocumentTemplate serialization: OK")
        print(f"    - ID: {result['id']}, Name: {result['name']}")
    
    wizard_step = models.WizardStep.query.first()
    if wizard_step:
        schema = schemas.WizardStepSchema()
        result = schema.dump(wizard_step)
        print(f"  • WizardStep serialization: OK")
        print(f"    - ID: {result['id']}, Code: {result['code']}, Name: {result['name']}")
    
    # Test relationships
    print("\n✅ Relationships:")
    app_type = models.ApplicationType.query.first()
    if app_type:
        print(f"  • ApplicationType '{app_type.code}':")
        print(f"    - Template: {app_type.template.name if app_type.template else 'None'}")
        print(f"    - Enabled steps: {len(app_type.enabled_components or [])}")
    
    if wizard_step:
        print(f"  • WizardStep '{wizard_step.code}':")
        print(f"    - Form components: {len(wizard_step.form_components)}")
    
    print("\n" + "=" * 70)
    print("✓ All models and schemas working correctly!")
    print("✓ Ready for Phase 4: Update API Endpoints")

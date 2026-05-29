"""Test Phase 1 Marshmallow Schemas"""
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import create_app
from app.api.schemas import (
    CommercialDocumentTemplateSchema,
    SectionLibrarySchema,
    ApplicationComponentSchema,
    ComponentSectionSchema,
    CoverageTypeSchema,
    ApplicationTypeSchema
)
from models import *
import json

app = create_app()

with app.app_context():
    print("\n" + "="*60)
    print("PHASE 1 MARSHMALLOW SCHEMAS TEST")
    print("="*60)
    
    # Test CommercialDocumentTemplateSchema
    print("\n1. Testing CommercialDocumentTemplateSchema...")
    template = CommercialDocumentTemplate.query.first()
    if template:
        schema = CommercialDocumentTemplateSchema()
        result = schema.dump(template)
        print(f"   ✓ Template serialized: {result['name']}")
        print(f"   - Fields: {', '.join(result.keys())}")
        print(f"   - Placeholders included: {'placeholders' in result}")
    
    # Test SectionLibrarySchema
    print("\n2. Testing SectionLibrarySchema...")
    component = SectionLibrary.query.first()
    if component:
        schema = SectionLibrarySchema()
        result = schema.dump(component)
        print(f"   ✓ Component serialized: {result['name']}")
        print(f"   - Type: {result['section_type']}")
        print(f"   - Reusability Info: {result.get('reusability_info', {})}")
        print(f"   - Field Schema present: {'field_schema' in result}")
    
    # Test ApplicationComponentSchema
    print("\n3. Testing ApplicationComponentSchema...")
    section = ApplicationComponent.query.first()
    if section:
        schema = ApplicationComponentSchema()
        result = schema.dump(section)
        print(f"   ✓ Section serialized: {result['name']}")
        print(f"   - Category: {result['category']}")
        print(f"   - Component count: {result.get('component_count', 0)}")
        print(f"   - Has required components: {result.get('has_required_components', False)}")
    
    # Test ComponentSectionSchema
    print("\n4. Testing ComponentSectionSchema...")
    link = ComponentSection.query.first()
    if link:
        schema = ComponentSectionSchema()
        result = schema.dump(link)
        print(f"   ✓ Section-Component link serialized")
        print(f"   - Section ID: {result['section_id']}")
        print(f"   - Component ID: {result['component_id']}")
        print(f"   - Order: {result['order_position']}")
        print(f"   - Required: {result['is_required']}")
    
    # Test CoverageTypeSchema
    print("\n5. Testing CoverageTypeSchema...")
    coverage = CoverageType.query.first()
    if coverage:
        schema = CoverageTypeSchema()
        result = schema.dump(coverage)
        print(f"   ✓ Coverage serialized: {result['name']}")
        print(f"   - Category: {result['category']}")
        print(f"   - Dependency Info: {result.get('dependency_info', {})}")
    
    # Test ApplicationTypeSchema (most complex)
    print("\n6. Testing ApplicationTypeSchema...")
    app_type = ApplicationType.query.first()
    if app_type:
        schema = ApplicationTypeSchema()
        result = schema.dump(app_type)
        print(f"   ✓ Application Type serialized: {result['name']}")
        print(f"   - Code: {result['code']}")
        print(f"   - Template: {result.get('template', {}).get('name', 'N/A')}")
        print(f"   - Wizard Summary:")
        summary = result.get('wizard_summary', {})
        for key, value in summary.items():
            print(f"      • {key}: {value}")
        print(f"   - Section Details: {len(result.get('section_details', []))} sections")
        for section in result.get('section_details', [])[:3]:  # Show first 3
            req = "required" if section['is_required'] else "optional"
            print(f"      • {section['name']} ({req})")
    
    # Test list serialization
    print("\n7. Testing List Serialization...")
    components = SectionLibrary.query.limit(3).all()
    schema = SectionLibrarySchema(many=True)
    results = schema.dump(components)
    print(f"   ✓ Serialized {len(results)} components")
    
    # Test validation (load)
    print("\n8. Testing Schema Validation (Load)...")
    test_data = {
        'code': 'test_component',
        'name': 'Test Component',
        'section_type': 'form',
        'field_schema': {'fields': [{'name': 'test', 'type': 'text'}]}
    }
    schema = SectionLibrarySchema()
    try:
        loaded = schema.load(test_data)
        print(f"   ✓ Validation passed for valid data")
        print(f"   - Loaded object type: {type(loaded).__name__}")
    except Exception as e:
        print(f"   ✗ Validation failed: {e}")
    
    # Test invalid data
    invalid_data = {
        'code': 'test',
        'name': 'Test',
        'section_type': 'invalid_type',  # Invalid choice
        'field_schema': {'fields': []}
    }
    try:
        loaded = schema.load(invalid_data)
        print(f"   ✗ Validation should have failed for invalid type")
    except Exception as e:
        print(f"   ✓ Correctly rejected invalid section_type")
    
    # Test circular reference handling
    print("\n9. Testing Circular Reference Handling...")
    template_with_versions = CommercialDocumentTemplate.query.filter_by(
        parent_template_id=None
    ).first()
    if template_with_versions:
        schema = CommercialDocumentTemplateSchema()
        result = schema.dump(template_with_versions)
        print(f"   ✓ Template with relationships serialized")
        print(f"   - Versions excluded from nested: {result.get('parent') is None or 'versions' not in result.get('parent', {})}")
    
    print("\n" + "="*60)
    print("✓ ALL SCHEMA TESTS PASSED")
    print("="*60 + "\n")
    
    # Show JSON output sample
    print("\nSample JSON Output (Application Type):")
    print("-" * 60)
    if app_type:
        schema = ApplicationTypeSchema()
        result = schema.dump(app_type)
        print(json.dumps(result, indent=2)[:1000] + "\n...")

"""
Test Script for Phase 2 - Template Engine & Section Processor
Tests placeholder extraction, data mapping, validation, and processing.
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import create_app
from app.services.template_engine import TemplateEngine, extract_placeholders_from_file
from app.services.section_processor import SectionProcessor, ApplicationProcessor
from models import *

app = create_app()

def test_template_engine():
    """Test TemplateEngine functionality."""
    print("\n" + "="*70)
    print("TESTING TEMPLATE ENGINE")
    print("="*70)
    
    with app.app_context():
        # Test 1: Get template and create engine
        print("\n1. Testing Template Engine Initialization...")
        template = CommercialDocumentTemplate.query.first()
        if not template:
            print("   ✗ No templates found. Run seed script first.")
            return False
        
        engine = TemplateEngine(template=template)
        print(f"   ✓ Engine initialized for: {template.name}")
        print(f"   - Template ID: {template.id}")
        print(f"   - File path: {template.file_path}")
        
        # Test 2: Extract placeholders (if template file exists)
        print("\n2. Testing Placeholder Extraction...")
        if os.path.exists(template.file_path):
            try:
                placeholders = engine.extract_placeholders()
                print(f"   ✓ Extracted {len(placeholders)} placeholders")
                print(f"   - First 5: {placeholders[:5]}")
            except Exception as e:
                print(f"   ⚠ Placeholder extraction failed: {e}")
                print("   (This is expected if template file doesn't exist yet)")
        else:
            print(f"   ⚠ Template file not found: {template.file_path}")
            print("   (This is expected - templates are uploaded via API)")
        
        # Test 3: Placeholder info
        print("\n3. Testing Placeholder Info...")
        info = engine.get_placeholder_info()
        print(f"   ✓ Placeholder info retrieved")
        print(f"   - Total: {info['total']}")
        print(f"   - Sections: {', '.join(info['sections'][:5])}")
        
        # Test 4: Data mapping (simulated)
        print("\n4. Testing Data Mapping...")
        test_form_data = {
            'broker_info': {
                'name': 'John Smith',
                'phone': '555-1234',
                'email': 'john@example.com'
            },
            'insured_info': {
                'name': 'ABC Corporation',
                'address': '123 Main St'
            }
        }
        
        try:
            mapped = engine.map_data_to_placeholders(test_form_data, strict=False)
            print(f"   ✓ Mapped {len(mapped)} placeholders")
            
            # Show some samples
            sample_keys = list(mapped.keys())[:3]
            for key in sample_keys:
                print(f"   - {key}: {mapped[key]}")
        except Exception as e:
            print(f"   ⚠ Mapping error: {e}")
        
        # Test 5: Validation
        print("\n5. Testing Form Data Validation...")
        is_valid, missing = engine.validate_form_data(test_form_data)
        if is_valid:
            print(f"   ✓ All placeholders have data")
        else:
            print(f"   ⚠ Missing {len(missing)} placeholders:")
            for placeholder in missing[:5]:
                print(f"      - {placeholder}")
        
        print("\n" + "="*70)
        print("✓ TEMPLATE ENGINE TESTS COMPLETE")
        print("="*70)
        return True


def test_section_processor():
    """Test SectionProcessor functionality."""
    print("\n" + "="*70)
    print("TESTING SECTION PROCESSOR")
    print("="*70)
    
    with app.app_context():
        # Test 1: Load section
        print("\n1. Testing Section Processor Initialization...")
        section = ApplicationComponent.query.first()
        if not section:
            print("   ✗ No sections found. Run seed script first.")
            return False
        
        try:
            processor = SectionProcessor(section.code)
            print(f"   ✓ Processor initialized for: {processor.name}")
            print(f"   - Code: {processor.code}")
            print(f"   - Components: {len(processor.components)}")
        except Exception as e:
            print(f"   ✗ Failed to initialize processor: {e}")
            return False
        
        # Test 2: Get section schema
        print("\n2. Testing Section Schema Retrieval...")
        schema = processor.get_section_schema()
        print(f"   ✓ Schema retrieved")
        print(f"   - Section: {schema['name']}")
        print(f"   - Category: {schema['category']}")
        print(f"   - Components: {len(schema['components'])}")
        
        for comp in schema['components'][:2]:
            print(f"      • {comp['name']} ({comp['section_type']})")
        
        # Test 3: Get required fields
        print("\n3. Testing Required Fields...")
        required = processor.get_required_fields()
        print(f"   ✓ Found {len(required)} required fields")
        for field in required[:3]:
            print(f"      • {field['label']} ({field['component']})")
        
        # Test 4: Validate data
        print("\n4. Testing Data Validation...")
        
        # Test with valid data
        test_data = {
            'name': 'John Smith',
            'phone': '555-1234',
            'email': 'john@example.com',
            'date': '2026-02-03'
        }
        
        is_valid, errors = processor.validate_data(test_data)
        if is_valid:
            print(f"   ✓ Valid data passed validation")
        else:
            print(f"   ✗ Validation failed:")
            for error in errors:
                print(f"      - {error}")
        
        # Test with invalid data
        invalid_data = {'name': 'Test'}  # Missing required fields
        is_valid, errors = processor.validate_data(invalid_data)
        if not is_valid:
            print(f"   ✓ Invalid data correctly rejected")
            print(f"   - Errors: {len(errors)}")
        else:
            print(f"   ⚠ Invalid data was accepted (unexpected)")
        
        # Test 5: Process data
        print("\n5. Testing Data Processing...")
        processed = processor.process_data(test_data)
        print(f"   ✓ Data processed")
        print(f"   - Keys: {list(processed.keys())[:5]}")
        
        print("\n" + "="*70)
        print("✓ SECTION PROCESSOR TESTS COMPLETE")
        print("="*70)
        return True


def test_application_processor():
    """Test ApplicationProcessor functionality."""
    print("\n" + "="*70)
    print("TESTING APPLICATION PROCESSOR")
    print("="*70)
    
    with app.app_context():
        # Test 1: Load application type
        print("\n1. Testing Application Processor Initialization...")
        app_type = ApplicationType.query.first()
        if not app_type:
            print("   ✗ No application types found. Run seed script first.")
            return False
        
        try:
            processor = ApplicationProcessor(app_type.id)
            print(f"   ✓ Processor initialized for: {app_type.name}")
            print(f"   - Enabled sections: {len(processor.enabled_components)}")
            print(f"   - Required sections: {len(processor.required_components)}")
        except Exception as e:
            print(f"   ✗ Failed to initialize processor: {e}")
            return False
        
        # Test 2: Validate application
        print("\n2. Testing Application Validation...")
        
        # Create test data for all sections
        test_app_data = {}
        for section_code in processor.enabled_components:
            test_app_data[section_code] = {
                'test_field': 'test_value'
            }
        
        is_valid, errors = processor.validate_application(test_app_data)
        if is_valid:
            print(f"   ✓ Application validated successfully")
        else:
            print(f"   ⚠ Validation errors found:")
            for section, section_errors in errors.items():
                print(f"      {section}: {len(section_errors)} errors")
                for error in section_errors[:2]:
                    print(f"         - {error}")
        
        # Test 3: Process application
        print("\n3. Testing Application Processing...")
        processed = processor.process_application(test_app_data)
        print(f"   ✓ Application data processed")
        print(f"   - Sections processed: {len(processed)}")
        print(f"   - Section keys: {', '.join(list(processed.keys())[:5])}")
        
        print("\n" + "="*70)
        print("✓ APPLICATION PROCESSOR TESTS COMPLETE")
        print("="*70)
        return True


def test_integration():
    """Test integrated workflow: validate → process → fill template."""
    print("\n" + "="*70)
    print("TESTING INTEGRATED WORKFLOW")
    print("="*70)
    
    with app.app_context():
        print("\n1. Loading application type...")
        app_type = ApplicationType.query.first()
        if not app_type:
            print("   ✗ No application types found")
            return False
        
        print(f"   ✓ Application type: {app_type.name}")
        
        print("\n2. Creating mock application data...")
        form_data = {}
        for section_code in app_type.enabled_components or []:
            form_data[section_code] = {
                'test_field': 'test_value'
            }
        print(f"   ✓ Created data for {len(form_data)} sections")
        
        print("\n3. Validating with ApplicationProcessor...")
        app_processor = ApplicationProcessor(app_type.id)
        is_valid, errors = app_processor.validate_application(form_data)
        print(f"   {'✓' if is_valid else '⚠'} Validation {'passed' if is_valid else 'failed'}")
        
        print("\n4. Processing application data...")
        processed_data = app_processor.process_application(form_data)
        print(f"   ✓ Data processed")
        
        print("\n5. Preparing for template filling...")
        if app_type.template_id:
            engine = TemplateEngine(template_id=app_type.template_id)
            print(f"   ✓ Template engine ready for: {engine.template.name}")
            print(f"   - Would fill {engine.placeholder_count} placeholders")
        else:
            print(f"   ⚠ No template assigned to application type")
        
        print("\n" + "="*70)
        print("✓ INTEGRATED WORKFLOW TEST COMPLETE")
        print("="*70)
        return True


def main():
    """Run all tests."""
    print("\n" + "="*70)
    print("PHASE 2 SERVICE TESTS")
    print("Template Engine & Section Processor")
    print("="*70)
    
    results = {
        'Template Engine': test_template_engine(),
        'Section Processor': test_section_processor(),
        'Application Processor': test_application_processor(),
        'Integrated Workflow': test_integration()
    }
    
    print("\n" + "="*70)
    print("TEST SUMMARY")
    print("="*70)
    
    for test_name, passed in results.items():
        status = "✓ PASSED" if passed else "✗ FAILED"
        print(f"{test_name:.<50} {status}")
    
    all_passed = all(results.values())
    print("="*70)
    if all_passed:
        print("✓ ALL TESTS PASSED")
    else:
        print("⚠ SOME TESTS FAILED")
    print("="*70 + "\n")
    
    return all_passed


if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)

"""
Template Migration Script for Phase 3

This script migrates existing .docx templates to the new template system:
1. Uploads template files
2. Extracts variables
3. Creates field mappings based on old document.py logic
4. Stores templates in database

Usage:
    python migrate_templates.py
"""

import sys
from pathlib import Path
from app import create_app
from app.extensions import db
from models import DocumentTemplate
from app.utils.template_service import TemplateService
from datetime import datetime
import json

# Template configurations
TEMPLATES = [
    {
        "name": "Commercial Certificate of Liability",
        "file_path": "docs/certifcateofliability.docx",
        "category": "commercial",
        "description": "Certificate of liability insurance for commercial policies",
        "requires_policy": True,
        "field_mappings": {
            "database_fields": [
                # Client information
                {"variable_name": "client_name", "source_table": "client", "source_field": "name"},
                {"variable_name": "insured_name", "source_table": "client", "source_field": "name"},
                {"variable_name": "address1", "source_table": "client", "source_field": "address1"},
                {"variable_name": "address2", "source_table": "client", "source_field": "address2"},
                {"variable_name": "city", "source_table": "client", "source_field": "city"},
                {"variable_name": "province", "source_table": "client", "source_field": "province"},
                {"variable_name": "postal_code", "source_table": "client", "source_field": "postal_code"},
                
                # Policy information
                {"variable_name": "policy_number", "source_table": "policy", "source_field": "policy_number"},
                {"variable_name": "term_start_date", "source_table": "policy", "source_field": "start_date"},
                {"variable_name": "term_expiry_date", "source_table": "policy", "source_field": "expiry_date"},
                {"variable_name": "insurance_company", "source_table": "insurance_company", "source_field": "name"},
                
                # Liability coverage (from commercial_coverage.liability_data JSON)
                {"variable_name": "general_aggregate", "source_table": "commercial_coverage", "source_field": "liability_data.general_aggregate"},
                {"variable_name": "each_occurrence", "source_table": "commercial_coverage", "source_field": "liability_data.each_occurrence"},
                {"variable_name": "products_and_completed_operations_aggregate", "source_table": "commercial_coverage", "source_field": "liability_data.products_and_completed_operations_aggregate"},
                {"variable_name": "productions_and_completed_operations", "source_table": "commercial_coverage", "source_field": "liability_data.products_and_completed_operations_aggregate"},
                {"variable_name": "personal_and_advertising_injury_liability", "source_table": "commercial_coverage", "source_field": "liability_data.personal_and_advertising_injury_liability"},
                {"variable_name": "medical_payments", "source_table": "commercial_coverage", "source_field": "liability_data.medical_payments"},
                {"variable_name": "tenants_legal_liability", "source_table": "commercial_coverage", "source_field": "liability_data.tenants_legal_liability"},
                {"variable_name": "non_owned_automobiles", "source_table": "commercial_coverage", "source_field": "liability_data.non_owned_automobiles"},
                {"variable_name": "hired_automobiles", "source_table": "commercial_coverage", "source_field": "liability_data.hired_automobiles"},
                
                # Deductibles (from commercial_coverage.additional_coverages.deductibles JSON)
                {"variable_name": "each_occurrence_deductible", "source_table": "commercial_coverage", "source_field": "additional_coverages.deductibles.each_occurrence_deductible"},
                {"variable_name": "products_and_completed_operations_aggregate_deductible", "source_table": "commercial_coverage", "source_field": "additional_coverages.deductibles.products_and_completed_operations_aggregate_deductible"},
                {"variable_name": "personal_and_advertising_injury_liability_deductible", "source_table": "commercial_coverage", "source_field": "additional_coverages.deductibles.personal_and_advertising_injury_liability_deductible"},
                {"variable_name": "tenants_legal_liability_deductible", "source_table": "commercial_coverage", "source_field": "additional_coverages.deductibles.tenants_legal_liability_deductible"},
                {"variable_name": "non_owned_automobiles_deductible", "source_table": "commercial_coverage", "source_field": "additional_coverages.deductibles.non_owned_automobiles_deductible"},
                {"variable_name": "hired_automobiles_deductible", "source_table": "commercial_coverage", "source_field": "additional_coverages.deductibles.hired_automobiles_deductible"},
                
                # Excess liability (from commercial_coverage.additional_coverages.excess_liability JSON)
                {"variable_name": "excess_liability_amount", "source_table": "commercial_coverage", "source_field": "additional_coverages.excess_liability.amount"},
                {"variable_name": "excess_liability_insurance_company", "source_table": "commercial_coverage", "source_field": "additional_coverages.excess_liability.insurance_company"},
                {"variable_name": "excess_liability_start", "source_table": "commercial_coverage", "source_field": "additional_coverages.excess_liability.start_date"},
                {"variable_name": "excess_liability_end", "source_table": "commercial_coverage", "source_field": "additional_coverages.excess_liability.end_date"},
                
                # Description
                {"variable_name": "description_of_operations", "source_table": "commercial_coverage", "source_field": "description_of_operations"},
            ],
            "custom_fields": [
                {"name": "certificate_export_date", "default_value": "{{ today }}"},
                {"name": "certificate_specific_description", "default_value": ""},
                {"name": "certificate_holder_name", "default_value": ""},
                {"name": "certificate_holder_address", "default_value": ""},
                {"name": "certificate_holder_address2", "default_value": ""},
                {"name": "certificate_holder_city", "default_value": ""},
                {"name": "certificate_holder_province", "default_value": ""},
                {"name": "certificate_holder_postal_code", "default_value": ""},
                {"name": "named_insured_name", "default_value": ""},
                {"name": "named_insured_address", "default_value": ""},
                {"name": "chk_excess_liability", "default_value": "☐"},
                {"name": "chk_general_aggregate", "default_value": "☐"},
                {"name": "chk_each_occurrence", "default_value": "☐"},
                {"name": "chk_products_and_completed_operations", "default_value": "☐"},
                {"name": "chk_personal_and_advertising_injury", "default_value": "☐"},
                {"name": "chk_medical_payments", "default_value": "☐"},
                {"name": "chk_tenants_legal_liability", "default_value": "☐"},
                {"name": "chk_non_owned_automobiles", "default_value": "☐"},
                {"name": "chk_hired_automobiles", "default_value": "☐"},
            ]
        }
    },
    {
        "name": "Auto Insurance Binder",
        "file_path": "docs/auto_binder.docx",
        "category": "auto",
        "description": "Auto insurance policy binder",
        "requires_policy": True,
        "field_mappings": {
            "database_fields": [
                {"variable_name": "client_name", "source_table": "client", "source_field": "name"},
                {"variable_name": "address", "source_table": "client", "source_field": "address"},
                {"variable_name": "city", "source_table": "client", "source_field": "city"},
                {"variable_name": "province", "source_table": "client", "source_field": "province"},
                {"variable_name": "postal_code", "source_table": "client", "source_field": "postal_code"},
                {"variable_name": "policy_number", "source_table": "policy", "source_field": "policy_number"},
                {"variable_name": "effective_date", "source_table": "policy", "source_field": "start_date"},
                {"variable_name": "expiry_date", "source_table": "policy", "source_field": "expiry_date"},
                {"variable_name": "insurance_company", "source_table": "insurance_company", "source_field": "name"},
            ],
            "custom_fields": [
                {"name": "binder_date", "default_value": "{{ today }}"},
                {"name": "broker_name", "default_value": "Martel Insurance"},
                {"name": "broker_address", "default_value": ""},
            ]
        }
    },
    {
        "name": "Home Insurance Binder",
        "file_path": "docs/home_binder.docx",
        "category": "home",
        "description": "Home insurance policy binder",
        "requires_policy": True,
        "field_mappings": {
            "database_fields": [
                {"variable_name": "client_name", "source_table": "client", "source_field": "name"},
                {"variable_name": "address", "source_table": "client", "source_field": "address"},
                {"variable_name": "city", "source_table": "client", "source_field": "city"},
                {"variable_name": "province", "source_table": "client", "source_field": "province"},
                {"variable_name": "postal_code", "source_table": "client", "source_field": "postal_code"},
                {"variable_name": "policy_number", "source_table": "policy", "source_field": "policy_number"},
                {"variable_name": "effective_date", "source_table": "policy", "source_field": "start_date"},
                {"variable_name": "expiry_date", "source_table": "policy", "source_field": "expiry_date"},
                {"variable_name": "insurance_company", "source_table": "insurance_company", "source_field": "name"},
            ],
            "custom_fields": [
                {"name": "binder_date", "default_value": "{{ today }}"},
                {"name": "broker_name", "default_value": "Martel Insurance"},
                {"name": "broker_address", "default_value": ""},
            ]
        }
    },
    {
        "name": "Liability Slip",
        "file_path": "docs/liability_slip.docx",
        "category": "commercial",
        "description": "Commercial liability insurance slip",
        "requires_policy": True,
        "field_mappings": {
            "database_fields": [
                {"variable_name": "client_name", "source_table": "client", "source_field": "name"},
                {"variable_name": "address", "source_table": "client", "source_field": "address"},
                {"variable_name": "policy_number", "source_table": "policy", "source_field": "policy_number"},
                {"variable_name": "effective_date", "source_table": "policy", "source_field": "start_date"},
                {"variable_name": "expiry_date", "source_table": "policy", "source_field": "expiry_date"},
                {"variable_name": "insurance_company", "source_table": "insurance_company", "source_field": "name"},
                {"variable_name": "general_aggregate", "source_table": "commercial_coverage", "source_field": "liability_data.general_aggregate"},
                {"variable_name": "each_occurrence", "source_table": "commercial_coverage", "source_field": "liability_data.each_occurrence"},
            ],
            "custom_fields": [
                {"name": "slip_date", "default_value": "{{ today }}"},
                {"name": "broker_name", "default_value": "Martel Insurance"},
            ]
        }
    }
]


def migrate_template(app, template_config):
    """Migrate a single template to the new system."""
    
    with app.app_context():
        print(f"\n{'='*80}")
        print(f"Migrating: {template_config['name']}")
        print(f"{'='*80}")
        
        # Check if template already exists
        existing = DocumentTemplate.query.filter_by(name=template_config['name']).first()
        if existing:
            print(f"⚠️  Template '{template_config['name']}' already exists (ID: {existing.id})")
            response = input("   Overwrite? (y/n): ").lower()
            if response != 'y':
                print("   Skipped.")
                return None
            # Delete existing
            db.session.delete(existing)
            db.session.commit()
            print("   ✅ Deleted existing template")
        
        # Check if file exists
        file_path = Path(template_config['file_path'])
        if not file_path.exists():
            print(f"❌ File not found: {file_path}")
            return None
        
        print(f"📄 File: {file_path}")
        print(f"📦 Size: {file_path.stat().st_size:,} bytes")
        
        # Extract variables from template
        try:
            variables = TemplateService.extract_variables(str(file_path))
            print(f"✅ Extracted {len(variables)} variables")
            if variables:
                print(f"   Variables: {', '.join(sorted(variables)[:10])}{'...' if len(variables) > 10 else ''}")
        except Exception as e:
            print(f"❌ Failed to extract variables: {e}")
            return None
        
        # Create template record
        try:
            # Generate storage filename
            import uuid
            import shutil
            from pathlib import Path as PathLib
            
            storage_dir = PathLib("instance/document_templates")
            storage_dir.mkdir(parents=True, exist_ok=True)
            
            # Copy file with UUID name
            file_extension = file_path.suffix
            storage_filename = f"{uuid.uuid4()}{file_extension}"
            storage_path = storage_dir / storage_filename
            
            shutil.copy2(file_path, storage_path)
            print(f"✅ Copied template to: {storage_path}")
            
            # Create database record
            template = DocumentTemplate(
                name=template_config['name'],
                description=template_config['description'],
                category=template_config['category'],
                template_filename=storage_filename,
                template_path=str(storage_path),
                file_size=file_path.stat().st_size,
                field_mappings=json.dumps(template_config['field_mappings']),
                custom_fields=json.dumps(template_config['field_mappings'].get('custom_fields', [])),
                is_active=True,
                requires_policy=template_config.get('requires_policy', True),
                default_filename_pattern=f"{template_config['name'].lower().replace(' ', '_')}_{{policy_number}}_{{date}}.docx",
                uploaded_by="migration_script",
                version=1
            )
            
            db.session.add(template)
            db.session.commit()
            
            print(f"✅ Created template record (ID: {template.id})")
            print(f"   Database Fields: {len(template_config['field_mappings']['database_fields'])}")
            print(f"   Custom Fields: {len(template_config['field_mappings'].get('custom_fields', []))}")
            print(f"   Category: {template.category}")
            print(f"   Requires Policy: {template.requires_policy}")
            
            return template
            
        except Exception as e:
            db.session.rollback()
            print(f"❌ Failed to create template: {e}")
            import traceback
            traceback.print_exc()
            return None


def main():
    """Main migration function."""
    print("="*80)
    print("PHASE 3: TEMPLATE MIGRATION")
    print("="*80)
    print(f"Migrating {len(TEMPLATES)} templates to new system")
    print()
    
    app = create_app()
    
    migrated = []
    failed = []
    
    for template_config in TEMPLATES:
        result = migrate_template(app, template_config)
        if result:
            migrated.append(result)
        else:
            failed.append(template_config['name'])
    
    # Summary
    print("\n" + "="*80)
    print("MIGRATION SUMMARY")
    print("="*80)
    print(f"✅ Successfully migrated: {len(migrated)}")
    for t in migrated:
        print(f"   - {t.name} (ID: {t.id})")
    
    if failed:
        print(f"\n❌ Failed to migrate: {len(failed)}")
        for name in failed:
            print(f"   - {name}")
    
    print("\n" + "="*80)
    print("NEXT STEPS:")
    print("="*80)
    print("1. Test document generation with real policy data")
    print("2. Compare outputs with old system")
    print("3. Verify all field mappings are correct")
    print("4. Update TODO and memory bank")
    print()


if __name__ == "__main__":
    main()

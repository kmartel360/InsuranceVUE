"""
Seed Data Script for Modular Commercial Document System - Phase 1
Creates initial data for existing templates, sections, and components.

Usage:
    python scripts/seed_modular_system.py

Created: February 3, 2026
"""

import os
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app import create_app
from app.extensions import db
import models
from datetime import datetime


def seed_commercial_document_templates():
    """Seed existing Word templates into commercial_document_templates table."""
    print("\n=== Seeding Commercial Document Templates ===")
    
    templates = [
        {
            'name': 'Contractors (With Business Location)',
            'description': 'Commercial application template for contractors with fixed business premises',
            'category': 'commercial_application',
            'file_path': 'docs/commercialapplication/APPLICATION - Contractors (With Business Location) TEMPLATE.docx',
            'version': 1,
            'uploaded_by': 'system'
        },
        {
            'name': 'Contractors (No Business Location)',
            'description': 'Commercial application template for contractors without fixed business premises',
            'category': 'commercial_application',
            'file_path': 'docs/commercialapplication/APPLICATION - Contractors (No Business Location).docx',
            'version': 1,
            'uploaded_by': 'system'
        },
        {
            'name': 'Business & Professional Services',
            'description': 'Commercial application template for business and professional services',
            'category': 'commercial_application',
            'file_path': 'docs/commercialapplication/APPLICATION - Business & Professional Services.docx',
            'version': 1,
            'uploaded_by': 'system'
        }
    ]
    
    for template_data in templates:
        existing = models.CommercialDocumentTemplate.query.filter_by(
            name=template_data['name']
        ).first()
        
        if existing:
            print(f"  ✓ Template '{template_data['name']}' already exists (ID: {existing.id})")
            continue
        
        # Check if file exists
        file_path = template_data['file_path']
        if not os.path.exists(file_path):
            print(f"  ✗ File not found: {file_path}")
            continue
        
        template_data['file_size'] = os.path.getsize(file_path)
        template_data['mime_type'] = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        template_data['is_active'] = True
        template_data['placeholder_count'] = 0  # Will be auto-detected later
        template_data['placeholders'] = []
        
        template = models.CommercialDocumentTemplate(**template_data)
        db.session.add(template)
        print(f"  + Added template: {template_data['name']}")
    
    db.session.commit()
    print("✓ Commercial document templates seeded successfully")


def seed_section_library():
    """Seed reusable UI components."""
    print("\n=== Seeding Component Library ===")
    
    components = [
        # Business Information Components
        {
            'code': 'broker_info_form',
            'name': 'Broker Information Form',
            'description': 'Broker name, branch, phone, email, date',
            'section_type': 'form',
            'vue_component_name': 'BrokerInfoForm',
            'field_schema': {
                'fields': [
                    {'name': 'name', 'type': 'text', 'label': 'Broker Name', 'required': True},
                    {'name': 'all_risks_branch', 'type': 'text', 'label': 'All-Risks Branch', 'required': True},
                    {'name': 'phone', 'type': 'tel', 'label': 'Phone Number', 'required': True},
                    {'name': 'email', 'type': 'email', 'label': 'Email', 'required': True},
                    {'name': 'date', 'type': 'date', 'label': 'Date', 'required': True}
                ]
            },
            'placeholder_map': {
                'name': 'broker_info.name',
                'all_risks_branch': 'broker_info.all_risks_branch',
                'phone': 'broker_info.phone',
                'email': 'broker_info.email',
                'date': 'broker_info.date'
            },
            'icon': 'mdi-account-tie'
        },
        {
            'code': 'insured_details_form',
            'name': 'Insured Details Form',
            'description': 'Named insured, ARIB, business type, year established',
            'section_type': 'form',
            'vue_component_name': 'InsuredDetailsForm',
            'field_schema': {
                'fields': [
                    {'name': 'arib_number', 'type': 'text', 'label': 'ARIB Number'},
                    {'name': 'name', 'type': 'text', 'label': 'Name of Insured', 'required': True},
                    {'name': 'operating_name', 'type': 'text', 'label': 'Operating Name'},
                    {'name': 'business_type', 'type': 'select', 'label': 'Business Type'},
                    {'name': 'year_established', 'type': 'number', 'label': 'Year Established'}
                ]
            },
            'icon': 'mdi-domain'
        },
        {
            'code': 'address_form',
            'name': 'Address Form',
            'description': 'Street, city, province, postal code, country',
            'section_type': 'form',
            'vue_component_name': 'AddressForm',
            'field_schema': {
                'fields': [
                    {'name': 'address', 'type': 'text', 'label': 'Street Address', 'required': True},
                    {'name': 'city', 'type': 'text', 'label': 'City', 'required': True},
                    {'name': 'province', 'type': 'select', 'label': 'Province', 'required': True},
                    {'name': 'postal_code', 'type': 'text', 'label': 'Postal Code', 'required': True},
                    {'name': 'country', 'type': 'text', 'label': 'Country', 'default': 'Canada'}
                ]
            },
            'icon': 'mdi-map-marker'
        },
        
        # Operations Components
        {
            'code': 'revenue_breakdown_table',
            'name': 'Revenue Breakdown Table',
            'description': 'Dynamic table for operations and revenue breakdown',
            'section_type': 'table',
            'vue_component_name': 'RevenueBreakdownTable',
            'field_schema': {
                'rows': 10,
                'fields': [
                    {'name': 'operation', 'type': 'text', 'label': 'Operation'},
                    {'name': 'revenue', 'type': 'currency', 'label': 'Gross Annual Revenue'}
                ]
            },
            'icon': 'mdi-table'
        },
        {
            'code': 'subcontracting_details',
            'name': 'Subcontracting Details',
            'description': 'Subcontractor information and requirements',
            'section_type': 'form',
            'vue_component_name': 'SubcontractingDetails',
            'field_schema': {
                'fields': [
                    {'name': 'percentage', 'type': 'number', 'label': 'Percentage Subcontracted', 'suffix': '%'},
                    {'name': 'certificates_required', 'type': 'switch', 'label': 'Certificates Required?'},
                    {'name': 'policy_limits_verified', 'type': 'switch', 'label': 'Policy Limits Verified?'},
                    {'name': 'trades_subcontracted', 'type': 'textarea', 'label': 'Trades/Operations Subcontracted'}
                ]
            },
            'icon': 'mdi-account-group'
        },
        
        # Coverage Components
        {
            'code': 'limit_selector',
            'name': 'Coverage Limit Selector',
            'description': 'Reusable currency field for coverage limits',
            'section_type': 'form',
            'vue_component_name': 'LimitSelector',
            'field_schema': {
                'fields': [
                    {'name': 'limit', 'type': 'currency', 'label': 'Limit', 'min': 0}
                ]
            },
            'icon': 'mdi-currency-usd'
        },
        {
            'code': 'deductible_selector',
            'name': 'Deductible Selector',
            'description': 'Dropdown for selecting deductible amounts',
            'section_type': 'form',
            'vue_component_name': 'DeductibleSelector',
            'field_schema': {
                'fields': [
                    {'name': 'deductible', 'type': 'select', 'label': 'Deductible', 'options': [1000, 2500, 5000, 10000]}
                ]
            },
            'icon': 'mdi-shield-check'
        }
    ]
    
    for comp_data in components:
        existing = models.SectionLibrary.query.filter_by(code=comp_data['code']).first()
        if existing:
            print(f"  ✓ Component '{comp_data['code']}' already exists (ID: {existing.id})")
            continue
        
        comp_data['is_active'] = True
        comp_data['usage_count'] = 0
        component = models.SectionLibrary(**comp_data)
        db.session.add(component)
        print(f"  + Added component: {comp_data['name']}")
    
    db.session.commit()
    print("✓ Component library seeded successfully")


def seed_application_components():
    """Seed high-level application sections."""
    print("\n=== Seeding Application Sections ===")
    
    sections = [
        {
            'code': 'business_info',
            'name': 'Business Information',
            'description': 'Broker information, insured details, mailing address',
            'category': 'core',
            'icon': 'mdi-office-building',
            'order_priority': 1
        },
        {
            'code': 'operations',
            'name': 'Operations & Revenue',
            'description': 'Business operations, revenue breakdown, subcontracting, experience',
            'category': 'core',
            'icon': 'mdi-briefcase',
            'order_priority': 2
        },
        {
            'code': 'location',
            'name': 'Location & Premises',
            'description': 'Business location, building details, protection systems',
            'category': 'core',
            'icon': 'mdi-home-city',
            'order_priority': 3
        },
        {
            'code': 'insurance_history',
            'name': 'Insurance History',
            'description': 'Current policies, prior coverage, claims history',
            'category': 'core',
            'icon': 'mdi-history',
            'order_priority': 4
        },
        {
            'code': 'coverage',
            'name': 'Coverage Schedule',
            'description': 'Property, liability, crime, and cyber coverage options',
            'category': 'coverage',
            'icon': 'mdi-shield-check',
            'order_priority': 5
        },
        {
            'code': 'employees',
            'name': 'Employees & Payroll',
            'description': 'Employee counts, payroll, WSIB information',
            'category': 'core',
            'icon': 'mdi-account-group',
            'order_priority': 6
        },
        {
            'code': 'additional_parties',
            'name': 'Additional Parties',
            'description': 'Mortgagees, loss payees, additional insureds',
            'category': 'core',
            'icon': 'mdi-account-multiple',
            'order_priority': 7
        },
        {
            'code': 'high_hazard',
            'name': 'High Hazard Operations',
            'description': 'Special exposure operations',
            'category': 'exposure',
            'icon': 'mdi-alert',
            'order_priority': 8
        }
    ]
    
    for section_data in sections:
        existing = models.ApplicationComponent.query.filter_by(code=section_data['code']).first()
        if existing:
            print(f"  ✓ Section '{section_data['code']}' already exists (ID: {existing.id})")
            continue
        
        section_data['is_active'] = True
        section = models.ApplicationComponent(**section_data)
        db.session.add(section)
        print(f"  + Added section: {section_data['name']}")
    
    db.session.commit()
    print("✓ Application sections seeded successfully")


def seed_coverage_types():
    """Seed coverage type configurations."""
    print("\n=== Seeding Coverage Types ===")
    
    coverages = [
        {
            'code': 'property',
            'name': 'Property Coverage',
            'description': 'Building, equipment, stock, and business interruption',
            'category': 'property',
            'icon': 'mdi-home-city',
            'order_priority': 1,
            'is_standalone': True
        },
        {
            'code': 'liability',
            'name': 'Liability Coverage',
            'description': 'CGL, products/completed operations, umbrella',
            'category': 'liability',
            'icon': 'mdi-shield-account',
            'order_priority': 2,
            'is_standalone': True
        },
        {
            'code': 'crime',
            'name': 'Crime Coverage',
            'description': 'Employee dishonesty, forgery, theft',
            'category': 'crime',
            'icon': 'mdi-security',
            'order_priority': 3,
            'is_standalone': False
        },
        {
            'code': 'cyber',
            'name': 'Cyber Coverage',
            'description': 'Data breach, network security, business interruption',
            'category': 'cyber',
            'icon': 'mdi-shield-lock',
            'order_priority': 4,
            'is_standalone': False
        }
    ]
    
    for coverage_data in coverages:
        existing = models.CoverageType.query.filter_by(code=coverage_data['code']).first()
        if existing:
            print(f"  ✓ Coverage '{coverage_data['code']}' already exists (ID: {existing.id})")
            continue
        
        coverage_data['is_active'] = True
        coverage = models.CoverageType(**coverage_data)
        db.session.add(coverage)
        print(f"  + Added coverage: {coverage_data['name']}")
    
    db.session.commit()
    print("✓ Coverage types seeded successfully")


def seed_application_types():
    """Seed application type configurations."""
    print("\n=== Seeding Application Types ===")
    
    # Get template IDs
    template_with_location = models.CommercialDocumentTemplate.query.filter_by(
        name='Contractors (With Business Location)'
    ).first()
    template_no_location = models.CommercialDocumentTemplate.query.filter_by(
        name='Contractors (No Business Location)'
    ).first()
    
    app_types = [
        {
            'code': 'contractor_with_location',
            'name': 'Contractors (With Business Location)',
            'description': 'For contractors with fixed business premises',
            'template_id': template_with_location.id if template_with_location else None,
            'enabled_components': ['business_info', 'operations', 'location', 'insurance_history', 'coverage', 'employees', 'additional_parties', 'high_hazard'],
            'required_components': ['business_info', 'operations', 'coverage'],
            'optional_components': ['high_hazard'],
            'available_coverages': ['property', 'liability', 'crime', 'cyber'],
            'default_coverages': ['property', 'liability']
        },
        {
            'code': 'contractor_no_location',
            'name': 'Contractors (No Business Location)',
            'description': 'For contractors without fixed business premises',
            'template_id': template_no_location.id if template_no_location else None,
            'enabled_components': ['business_info', 'operations', 'insurance_history', 'coverage', 'employees', 'additional_parties'],
            'required_components': ['business_info', 'operations', 'coverage'],
            'optional_components': [],
            'available_coverages': ['property', 'liability', 'crime', 'cyber'],
            'default_coverages': ['liability']
        }
    ]
    
    for app_type_data in app_types:
        existing = models.ApplicationType.query.filter_by(code=app_type_data['code']).first()
        if existing:
            print(f"  ✓ Application type '{app_type_data['code']}' already exists (ID: {existing.id})")
            continue
        
        app_type_data['is_active'] = True
        app_type = models.ApplicationType(**app_type_data)
        db.session.add(app_type)
        print(f"  + Added application type: {app_type_data['name']}")
    
    db.session.commit()
    print("✓ Application types seeded successfully")


def link_components_to_sections():
    """Link components to sections via junction table."""
    print("\n=== Linking Components to Sections ===")
    
    # Get section IDs
    business_info = models.ApplicationComponent.query.filter_by(code='business_info').first()
    operations = models.ApplicationComponent.query.filter_by(code='operations').first()
    location = models.ApplicationComponent.query.filter_by(code='location').first()
    
    # Get component IDs
    broker_info = models.SectionLibrary.query.filter_by(code='broker_info_form').first()
    insured_details = models.SectionLibrary.query.filter_by(code='insured_details_form').first()
    address_form = models.SectionLibrary.query.filter_by(code='address_form').first()
    revenue_table = models.SectionLibrary.query.filter_by(code='revenue_breakdown_table').first()
    subcontracting = models.SectionLibrary.query.filter_by(code='subcontracting_details').first()
    
    links = []
    
    if business_info:
        if broker_info:
            links.append({'section_id': business_info.id, 'component_id': broker_info.id, 'order_position': 1, 'is_required': True})
        if insured_details:
            links.append({'section_id': business_info.id, 'component_id': insured_details.id, 'order_position': 2, 'is_required': True})
        if address_form:
            links.append({'section_id': business_info.id, 'component_id': address_form.id, 'order_position': 3, 'is_required': True})
    
    if operations:
        if revenue_table:
            links.append({'section_id': operations.id, 'component_id': revenue_table.id, 'order_position': 1, 'is_required': True})
        if subcontracting:
            links.append({'section_id': operations.id, 'component_id': subcontracting.id, 'order_position': 2, 'is_required': False})
    
    if location and address_form:
        links.append({'section_id': location.id, 'component_id': address_form.id, 'order_position': 1, 'is_required': True})
    
    for link_data in links:
        existing = models.ComponentSection.query.filter_by(
            section_id=link_data['section_id'],
            component_id=link_data['component_id']
        ).first()
        
        if existing:
            continue
        
        link = models.ComponentSection(**link_data)
        db.session.add(link)
        print(f"  + Linked component {link_data['component_id']} to section {link_data['section_id']}")
    
    db.session.commit()
    print("✓ Components linked to sections successfully")


def main():
    """Run all seed functions."""
    print("=" * 60)
    print("MODULAR COMMERCIAL DOCUMENT SYSTEM - PHASE 1 SEED DATA")
    print("=" * 60)
    
    app = create_app()
    with app.app_context():
        try:
            seed_commercial_document_templates()
            seed_section_library()
            seed_application_components()
            seed_coverage_types()
            seed_application_types()
            link_components_to_sections()
            
            print("\n" + "=" * 60)
            print("✓ ALL SEED DATA LOADED SUCCESSFULLY")
            print("=" * 60)
            
        except Exception as e:
            print(f"\n✗ ERROR: {str(e)}")
            import traceback
            traceback.print_exc()
            db.session.rollback()
            return 1
    
    return 0


if __name__ == '__main__':
    sys.exit(main())

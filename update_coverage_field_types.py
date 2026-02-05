"""
Update Schedule of Coverage section to include proper field types for document generation.

This ensures the document generator knows which fields are checkboxes, text fields, etc.
and can properly create the correct placeholder format (e.g., {{chk_field_name}} for checkboxes).
"""
from app import create_app
from models import db, SectionLibrary

app = create_app()

with app.app_context():
    # Get the Schedule of Coverage section
    section = SectionLibrary.query.filter_by(code='commercial_coverage_schedule').first()
    
    if not section:
        print("❌ Schedule of Coverage section not found!")
        exit(1)
    
    # Define field types for all 155 fields
    # Format: {field_name: field_type}
    field_types = {
        # PROPERTY COVERAGE (39 fields)
        # Coverage Options - Checkboxes
        'broad_form_all_risk': 'checkbox',
        'named_perils': 'checkbox',
        'actual_cash_value': 'checkbox',
        'replacement_cost': 'checkbox',
        'delete_same_site_clause': 'checkbox',
        'sewer_backup': 'checkbox',
        'flood': 'checkbox',
        'earthquake': 'checkbox',
        'blanket_coverage': 'checkbox',
        'stated_amount_waiver': 'checkbox',
        'bylaws': 'checkbox',
        'extension_endorsement': 'checkbox',
        
        # Building
        'building_coverage': 'checkbox',
        'building_deductible': 'text',
        'building_coinsurance': 'text',
        'building_limit': 'text',
        
        # Contents
        'contents_coverage': 'checkbox',
        'contents_deductible': 'text',
        'equipment_limit': 'text',
        'tenants_improvements_limit': 'text',
        'stock_acv_limit': 'text',
        'customers_goods_limit': 'text',
        'contents_total': 'text',
        
        # Condo
        'condo_coverage': 'checkbox',
        'condo_a_deductible': 'text',
        'condo_a_limit': 'text',
        'condo_b_deductible': 'text',
        'condo_b_limit': 'text',
        'condo_c_deductible': 'text',
        'condo_c_limit': 'text',
        
        # EDP
        'edp_coverage': 'checkbox',
        'edp_deductible': 'text',
        'edp_limit': 'text',
        'off_premises_laptops': 'checkbox',
        'number_of_laptops': 'text',
        'laptop_value': 'text',
        
        # Sign Floater
        'sign_floater': 'checkbox',
        'sign_floater_deductible': 'text',
        'sign_floater_limit': 'text',
        
        # MULTI-PERIL COVERAGE (21 fields)
        'cef_coverage': 'checkbox',
        'cef_rc': 'checkbox',
        'cef_deductible': 'text',
        'cef_limit': 'text',
        'rented_borrowed_equipment': 'checkbox',
        'rented_borrowed_equipment_limit': 'text',
        'rental_charge_reimbursement': 'checkbox',
        'rental_charge_reimbursement_limit': 'text',
        'contractors_loss_income': 'checkbox',
        'contractors_loss_income_limit': 'text',
        'permission_rent_loan': 'checkbox',
        'tool_floater': 'checkbox',
        'tf_under_deductible': 'text',
        'tf_under_limit': 'text',
        'tf_over_deductible': 'text',
        'tf_over_limit': 'text',
        'installation_floater': 'checkbox',
        'installation_project_deductible': 'text',
        'installation_project_limit': 'text',
        'installation_transit_limit': 'text',
        'installation_other_limit': 'text',
        
        # BUSINESS INTERRUPTION (31 fields)
        # ALS
        'als_profits': 'checkbox',
        'als_12_months': 'checkbox',
        'als_18_months': 'checkbox',
        'als_24_months': 'checkbox',
        'als_include_ordinary_payroll': 'checkbox',
        'als_payroll_90_days': 'checkbox',
        'als_payroll_180_days': 'checkbox',
        'als_off_premises_utilities': 'checkbox',
        'als_off_premises_utilities_limit': 'text',
        'als_contingent_recipient': 'checkbox',
        'als_contingent_recipient_limit': 'text',
        'als_contingent_contributing': 'checkbox',
        'als_contingent_contributing_limit': 'text',
        
        # Specified
        'specified_profits': 'checkbox',
        'specified_12_months': 'checkbox',
        'specified_18_months': 'checkbox',
        'specified_24_months': 'checkbox',
        'specified_limit': 'text',
        'specified_include_ordinary_payroll': 'checkbox',
        'specified_payroll_90_days': 'checkbox',
        'specified_payroll_90_days_limit': 'text',
        'specified_payroll_180_days': 'checkbox',
        'specified_payroll_180_days_limit': 'text',
        'specified_off_premises_utilities': 'checkbox',
        'specified_off_premises_utilities_limit': 'text',
        'specified_contingent_contributing': 'checkbox',
        'specified_contingent_contributing_limit': 'text',
        'specified_gross_rent': 'checkbox',
        'specified_gross_rent_limit': 'text',
        'specified_extra_expense': 'checkbox',
        'specified_extra_expense_limit': 'text',
        
        # EQUIPMENT BREAKDOWN (5 fields)
        'equipment_breakdown_quote_broadest': 'checkbox',
        'equipment_breakdown_production_machinery': 'checkbox',
        'equipment_breakdown_bi_follow_forms': 'checkbox',
        'equipment_breakdown_deductible': 'text',
        'equipment_breakdown_limit': 'text',
        
        # CRIME COVERAGE (16 fields)
        'crime_comprehensive_3d': 'checkbox',
        'crime_form_a': 'checkbox',
        'crime_form_b': 'checkbox',
        'crime_third_party_client': 'checkbox',
        'crime_section1_deductible': 'text',
        'crime_section1_limit': 'text',
        'crime_section2_deductible': 'text',
        'crime_section2_limit': 'text',
        'crime_section3_deductible': 'text',
        'crime_section3_limit': 'text',
        'crime_section4_deductible': 'text',
        'crime_section4_limit': 'text',
        'crime_section5_deductible': 'text',
        'crime_section5_limit': 'text',
        'social_engineering_deductible': 'text',
        'social_engineering_limit': 'text',
        
        # LIABILITY COVERAGE (38 fields)
        'cgl_occurrence_form': 'checkbox',
        'property_damage_only': 'checkbox',
        'combined_pd_bi': 'checkbox',
        'cgl_deductible': 'text',
        'cgl_limit': 'text',
        'tenants_legal_sq_footage': 'text',
        'tenants_legal_deductible': 'text',
        'tenants_legal_limit': 'text',
        'notice_30_days': 'checkbox',
        'notice_60_days': 'checkbox',
        'hold_harmless_clause': 'checkbox',
        'hold_harmless_in_favour_of': 'text',
        'waiver_of_subrogation': 'checkbox',
        'waiver_subrogation_in_favour_of': 'text',
        'employers_bodily_injury': 'checkbox',
        'voluntary_compensation': 'checkbox',
        'employee_benefits_eo': 'checkbox',
        'crane_hoist_liability': 'checkbox',
        'crane_expected_jobs': 'text',
        'crane_average_lift': 'text',
        'crane_maximum_lift': 'text',
        'crane_required_limit': 'text',
        'xcu_removal': 'checkbox',
        'rip_and_tear': 'checkbox',
        'broad_form_completed_ops': 'checkbox',
        'limited_pollution': 'checkbox',
        'non_owned_auto': 'checkbox',
        'noa_deductible': 'text',
        'noa_limit': 'text',
        'sef94': 'checkbox',
        'sef94_deductible': 'text',
        'sef94_limit': 'text',
        'contractors_pollution': 'checkbox',
        'cpl_deductible': 'text',
        'cpl_limit': 'text',
        'umbrella_liability': 'checkbox',
        'umbrella_sir': 'text',
        'umbrella_limit': 'text',
        
        # CYBER COVERAGE (2 fields)
        'cyber_coverage': 'checkbox',
        'cyber_limit': 'text',
        
        # LEGAL EXPENSE COVERAGE (3 fields)
        'legal_expense_coverage': 'checkbox',
        'legal_expense_deductible': 'text',
        'legal_expense_limit': 'text',
    }
    
    # Update the field_schema to include field types
    if 'subsection_fields' in section.field_schema:
        subsection_fields = section.field_schema['subsection_fields']
        
        # Create fields array with proper types
        fields_array = []
        for subsection, field_names in subsection_fields.items():
            for field_name in field_names:
                field_type = field_types.get(field_name, 'text')  # Default to text if not found
                fields_array.append({
                    'name': field_name,
                    'type': field_type,
                    'subsection': subsection
                })
        
        # Update the field_schema
        section.field_schema['fields'] = fields_array
        
        # Mark as modified
        from sqlalchemy.orm.attributes import flag_modified
        flag_modified(section, 'field_schema')
        
        db.session.commit()
        
        print(f"✅ Updated Schedule of Coverage section (ID {section.id})")
        print(f"   Added {len(fields_array)} fields with proper types")
        
        # Count field types
        type_counts = {}
        for field in fields_array:
            field_type = field['type']
            type_counts[field_type] = type_counts.get(field_type, 0) + 1
        
        print(f"\n   Field type distribution:")
        for field_type, count in type_counts.items():
            print(f"   - {field_type}: {count} fields")
        
    else:
        print("❌ subsection_fields not found in field_schema!")
        exit(1)

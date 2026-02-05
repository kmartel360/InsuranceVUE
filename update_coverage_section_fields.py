"""
Update the Schedule of Coverage section to document all fields in each subsection
"""
from run import app
from models import SectionLibrary, db

def update_coverage_section():
    with app.app_context():
        section = SectionLibrary.query.filter_by(code='commercial_coverage_schedule').first()
        if not section:
            print("❌ Section not found!")
            return
        
        # Update field_schema to document all fields in each subsection
        section.field_schema = {
            'version': '1.0',
            'type': 'hardcoded_coverage',
            'enabled_subsections': [
                'property',
                'multi_peril',
                'business_interruption',
                'equipment_breakdown',
                'crime',
                'liability',
                'cyber',
                'legal'
            ],
            'subsection_fields': {
                'property': [
                    # Coverage Options
                    'broad_form_all_risk', 'named_perils', 'actual_cash_value', 'replacement_cost',
                    'delete_same_site_clause', 'sewer_backup', 'flood', 'earthquake',
                    'blanket_coverage', 'stated_amount_waiver', 'bylaws', 'extension_endorsement',
                    # Building
                    'building_coverage', 'building_deductible', 'building_coinsurance', 'building_limit',
                    # Contents
                    'contents_coverage', 'contents_deductible', 'equipment_limit',
                    'tenants_improvements_limit', 'stock_acv_limit', 'customers_goods_limit', 'contents_total',
                    # Condo
                    'condo_coverage', 'condo_a_deductible', 'condo_a_limit',
                    'condo_b_deductible', 'condo_b_limit', 'condo_c_deductible', 'condo_c_limit',
                    # EDP
                    'edp_coverage', 'edp_deductible', 'edp_limit',
                    'off_premises_laptops', 'number_of_laptops', 'laptop_value',
                    # Sign Floater
                    'sign_floater', 'sign_floater_deductible', 'sign_floater_limit'
                ],
                'multi_peril': [
                    # CEF
                    'cef_coverage', 'cef_rc', 'cef_deductible', 'cef_limit',
                    'rented_borrowed_equipment', 'rented_borrowed_equipment_limit',
                    'rental_charge_reimbursement', 'rental_charge_reimbursement_limit',
                    'contractors_loss_income', 'contractors_loss_income_limit',
                    'permission_rent_loan',
                    # Tool Floater
                    'tool_floater', 'tf_under_deductible', 'tf_under_limit',
                    'tf_over_deductible', 'tf_over_limit',
                    # Installation Floater
                    'installation_floater', 'installation_project_deductible',
                    'installation_project_limit', 'installation_transit_limit', 'installation_other_limit'
                ],
                'business_interruption': [
                    # ALS
                    'als_profits', 'als_12_months', 'als_18_months', 'als_24_months',
                    'als_include_ordinary_payroll', 'als_payroll_90_days', 'als_payroll_180_days',
                    'als_off_premises_utilities', 'als_off_premises_utilities_limit',
                    'als_contingent_recipient', 'als_contingent_recipient_limit',
                    'als_contingent_contributing', 'als_contingent_contributing_limit',
                    # Specified
                    'specified_profits', 'specified_12_months', 'specified_18_months', 'specified_24_months',
                    'specified_limit', 'specified_include_ordinary_payroll',
                    'specified_payroll_90_days', 'specified_payroll_90_days_limit',
                    'specified_payroll_180_days', 'specified_payroll_180_days_limit',
                    'specified_off_premises_utilities', 'specified_off_premises_utilities_limit',
                    'specified_contingent_contributing', 'specified_contingent_contributing_limit',
                    'specified_gross_rent', 'specified_gross_rent_limit',
                    'specified_extra_expense', 'specified_extra_expense_limit'
                ],
                'equipment_breakdown': [
                    'equipment_breakdown_quote_broadest', 'equipment_breakdown_production_machinery',
                    'equipment_breakdown_bi_follow_forms', 'equipment_breakdown_deductible',
                    'equipment_breakdown_limit'
                ],
                'crime': [
                    'crime_comprehensive_3d', 'crime_form_a', 'crime_form_b', 'crime_third_party_client',
                    'crime_section1_deductible', 'crime_section1_limit',
                    'crime_section2_deductible', 'crime_section2_limit',
                    'crime_section3_deductible', 'crime_section3_limit',
                    'crime_section4_deductible', 'crime_section4_limit',
                    'crime_section5_deductible', 'crime_section5_limit',
                    'social_engineering_deductible', 'social_engineering_limit'
                ],
                'liability': [
                    # CGL
                    'cgl_occurrence_form', 'property_damage_only', 'combined_pd_bi',
                    'cgl_deductible', 'cgl_limit',
                    'tenants_legal_sq_footage', 'tenants_legal_deductible', 'tenants_legal_limit',
                    'notice_30_days', 'notice_60_days',
                    'hold_harmless_clause', 'hold_harmless_in_favour_of',
                    'waiver_of_subrogation', 'waiver_subrogation_in_favour_of',
                    'employers_bodily_injury', 'voluntary_compensation', 'employee_benefits_eo',
                    'crane_hoist_liability', 'crane_expected_jobs', 'crane_average_lift',
                    'crane_maximum_lift', 'crane_required_limit',
                    'xcu_removal', 'rip_and_tear', 'broad_form_completed_ops', 'limited_pollution',
                    # Additional
                    'non_owned_auto', 'noa_deductible', 'noa_limit',
                    'sef94', 'sef94_deductible', 'sef94_limit',
                    'contractors_pollution', 'cpl_deductible', 'cpl_limit',
                    'umbrella_liability', 'umbrella_sir', 'umbrella_limit'
                ],
                'cyber': [
                    'cyber_quote_requested', 'cyber_requirements'
                ],
                'legal': [
                    'legal_advice', 'legal_expense', 'legal_requirements'
                ]
            },
            'subsection_info': {
                'property': {
                    'label': 'Property Coverage',
                    'description': 'Building, contents, equipment, and property-related coverages',
                    'field_count': 36
                },
                'multi_peril': {
                    'label': 'Multi-Peril Coverage',
                    'description': 'CEF, tool floater, and installation floater coverages',
                    'field_count': 20
                },
                'business_interruption': {
                    'label': 'Business Interruption',
                    'description': 'ALS and specified limit business income protection',
                    'field_count': 29
                },
                'equipment_breakdown': {
                    'label': 'Equipment Breakdown',
                    'description': 'Coverage for mechanical and electrical equipment failures',
                    'field_count': 5
                },
                'crime': {
                    'label': 'Crime Coverage',
                    'description': 'Employee dishonesty and crime-related coverages',
                    'field_count': 16
                },
                'liability': {
                    'label': 'Liability Coverage',
                    'description': 'CGL, umbrella, and additional liability coverages',
                    'field_count': 42
                },
                'cyber': {
                    'label': 'Cyber Coverage',
                    'description': 'Cyber liability and data breach coverage',
                    'field_count': 2
                },
                'legal': {
                    'label': 'Legal Expense Coverage',
                    'description': 'Legal advice and expense coverage',
                    'field_count': 3
                }
            },
            'fields': []  # No dynamic fields - all hardcoded in component
        }
        
        db.session.commit()
        
        print(f"✅ Updated Schedule of Coverage section (ID {section.id})")
        print(f"   Total subsections: {len(section.field_schema['enabled_subsections'])}")
        print(f"\n   Field counts per subsection:")
        for subsection, info in section.field_schema['subsection_info'].items():
            field_count = len(section.field_schema['subsection_fields'][subsection])
            print(f"   - {info['label']}: {field_count} fields")

if __name__ == '__main__':
    update_coverage_section()

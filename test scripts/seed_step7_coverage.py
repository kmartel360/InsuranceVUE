"""
Seed script for Step 7: Coverage Schedule
Creates all 8 coverage sections with their field schemas
"""
import sys
import os
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Change to the parent directory
os.chdir(Path(__file__).parent.parent)

from app import create_app, db
from models import SectionLibrary, ApplicationComponent, ComponentSection

def seed_step7():
    app = create_app()
    with app.app_context():
        print("Seeding Step 7: Coverage Schedule...")

        # First, create or get the ApplicationComponent for Step 7
        step7 = ApplicationComponent.query.filter_by(code="commercial_step_7_coverage").first()
        if not step7:
            step7 = ApplicationComponent(
                code="commercial_step_7_coverage",
                name="Coverage Schedule",
                description="Complete coverage schedule including property, liability, and specialty coverages",
                category="coverage",
                is_active=True,
                order_priority=7
            )
            db.session.add(step7)
            db.session.commit()
            print(f"✓ Created ApplicationComponent: {step7.name} (ID: {step7.id})")

        # =================================================================
        # SECTION 1: PROPERTY COVERAGE
        # =================================================================
        property_coverage = {
            "code": "coverage_property",
            "name": "Property Coverage",
            "description": "Property coverage options, building, contents, and specialized property coverages",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "section_key": "coverage.property",
                "fields": [
                    # Property Coverage Options
                    {"name": "broad_form_all_risk", "type": "checkbox", "label": "Broad Form All Risk", "md": 3},
                    {"name": "named_perils", "type": "checkbox", "label": "Named Perils", "md": 3},
                    {"name": "actual_cash_value", "type": "checkbox", "label": "Actual Cash Value", "md": 3},
                    {"name": "replacement_cost", "type": "checkbox", "label": "Replacement Cost", "md": 3},
                    {"name": "delete_same_site_clause", "type": "checkbox", "label": "Delete Same Site Clause", "md": 3},
                    {"name": "sewer_backup", "type": "checkbox", "label": "Sewer Backup", "md": 3},
                    {"name": "flood", "type": "checkbox", "label": "Flood", "md": 3},
                    {"name": "earthquake", "type": "checkbox", "label": "Earthquake", "md": 3},
                    {"name": "blanket_coverage", "type": "checkbox", "label": "Blanket Coverage", "md": 3},
                    {"name": "stated_amount_waiver", "type": "checkbox", "label": "Stated Amount Waiver", "md": 3},
                    {"name": "bylaws", "type": "checkbox", "label": "Bylaws Coverage", "md": 3},
                    {"name": "extension_endorsement", "type": "checkbox", "label": "Extension Endorsement", "md": 3},
                    
                    # Building Coverage
                    {"name": "building_coverage", "type": "checkbox", "label": "Building Coverage", "cols": 12},
                    {"name": "building_deductible", "type": "currency", "label": "Building Deductible", "md": 4},
                    {"name": "building_coinsurance", "type": "text", "label": "Coinsurance %", "md": 4},
                    {"name": "building_limit", "type": "currency", "label": "Building Limit", "md": 4},
                    
                    # Contents Coverage
                    {"name": "contents_coverage", "type": "checkbox", "label": "Contents Coverage", "cols": 12},
                    {"name": "contents_deductible", "type": "currency", "label": "Contents Deductible", "md": 4},
                    {"name": "contents_total", "type": "currency", "label": "Total Contents Value", "md": 4},
                    {"name": "equipment_limit", "type": "currency", "label": "Equipment", "md": 3},
                    {"name": "tenants_improvements_limit", "type": "currency", "label": "Tenant's Improvements", "md": 3},
                    {"name": "stock_acv_limit", "type": "currency", "label": "Stock (ACV)", "md": 3},
                    {"name": "customers_goods_limit", "type": "currency", "label": "Customer's Goods", "md": 3},
                    
                    # Commercial Condominium
                    {"name": "condo_coverage", "type": "checkbox", "label": "Commercial Condominium Unit Owners", "cols": 12},
                    {"name": "condo_a_deductible", "type": "currency", "label": "Coverage A Deductible", "md": 6},
                    {"name": "condo_a_limit", "type": "currency", "label": "Coverage A Limit", "md": 6},
                    {"name": "condo_b_deductible", "type": "currency", "label": "Coverage B Deductible", "md": 6},
                    {"name": "condo_b_limit", "type": "currency", "label": "Coverage B Limit", "md": 6},
                    {"name": "condo_c_deductible", "type": "currency", "label": "Coverage C Deductible", "md": 6},
                    {"name": "condo_c_limit", "type": "currency", "label": "Coverage C Limit", "md": 6},
                    
                    # EDP Systems
                    {"name": "edp_coverage", "type": "checkbox", "label": "Electronic Data Processing Systems", "cols": 12},
                    {"name": "edp_deductible", "type": "currency", "label": "EDP Deductible", "md": 6},
                    {"name": "edp_limit", "type": "currency", "label": "EDP Limit", "md": 6},
                    {"name": "off_premises_laptops", "type": "checkbox", "label": "Off-Premises Laptops Coverage", "md": 6},
                    {"name": "number_of_laptops", "type": "number", "label": "Number of Laptops", "md": 3},
                    {"name": "laptop_value", "type": "currency", "label": "Value per Laptop", "md": 3},
                    
                    # Sign Floater
                    {"name": "sign_floater", "type": "checkbox", "label": "Sign Floater", "cols": 12},
                    {"name": "sign_floater_deductible", "type": "currency", "label": "Sign Floater Deductible", "md": 6},
                    {"name": "sign_floater_limit", "type": "currency", "label": "Sign Floater Limit", "md": 6}
                ]
            }
        }

        # =================================================================
        # SECTION 2: MULTI-PERIL COVERAGE
        # =================================================================
        multi_peril = {
            "code": "coverage_multi_peril",
            "name": "Multi-Peril Coverage",
            "description": "Contractor's equipment, tools, and installation floaters",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "section_key": "coverage.multi_peril",
                "fields": [
                    # Contractor's Equipment Floater
                    {"name": "cef_coverage", "type": "checkbox", "label": "Contractor's Equipment Floater (CEF)", "cols": 12},
                    {"name": "cef_rc", "type": "checkbox", "label": "Replacement Cost", "md": 4},
                    {"name": "cef_deductible", "type": "currency", "label": "CEF Deductible", "md": 4},
                    {"name": "cef_limit", "type": "currency", "label": "CEF Limit", "md": 4},
                    {"name": "cef_rc_deductible", "type": "currency", "label": "RC Deductible", "md": 4},
                    {"name": "cef_rc_limit", "type": "currency", "label": "RC Limit", "md": 4},
                    
                    # CEF Extensions
                    {"name": "rented_borrowed_equipment", "type": "checkbox", "label": "Rented or Borrowed Equipment", "md": 6},
                    {"name": "rented_borrowed_equipment_limit", "type": "currency", "label": "Limit", "md": 6},
                    {"name": "rental_charge_reimbursement", "type": "checkbox", "label": "Rental Charge Reimbursement", "md": 6},
                    {"name": "rental_charge_reimbursement_limit", "type": "currency", "label": "Limit", "md": 6},
                    {"name": "contractors_loss_income", "type": "checkbox", "label": "Contractor's Loss of Income", "md": 6},
                    {"name": "contractors_loss_income_limit", "type": "currency", "label": "Limit", "md": 6},
                    {"name": "permission_rent_loan", "type": "checkbox", "label": "Permission to Rent or Loan Equipment", "cols": 12},
                    
                    # Tool Floater
                    {"name": "tool_floater", "type": "checkbox", "label": "Tool Floater", "cols": 12},
                    {"name": "tf_under_deductible", "type": "currency", "label": "Tools Under $2,500 - Deductible", "md": 6},
                    {"name": "tf_under_limit", "type": "currency", "label": "Tools Under $2,500 - Limit", "md": 6},
                    {"name": "tf_over_deductible", "type": "currency", "label": "Tools Over $2,500 - Deductible", "md": 6},
                    {"name": "tf_over_limit", "type": "currency", "label": "Tools Over $2,500 - Limit", "md": 6},
                    
                    # Installation Floater
                    {"name": "installation_floater", "type": "checkbox", "label": "Installation Floater", "cols": 12},
                    {"name": "installation_project_deductible", "type": "currency", "label": "At Project Site - Deductible", "md": 6},
                    {"name": "installation_project_limit", "type": "currency", "label": "At Project Site - Limit", "md": 6},
                    {"name": "installation_transit_limit", "type": "currency", "label": "In Transit - Limit", "md": 4},
                    {"name": "installation_other_limit", "type": "currency", "label": "Other Locations - Limit", "md": 4}
                ]
            }
        }

        # =================================================================
        # SECTION 3: BUSINESS INTERRUPTION
        # =================================================================
        business_interruption = {
            "code": "coverage_business_interruption",
            "name": "Business Interruption",
            "description": "Actual Loss Sustained and Specified Limit business interruption coverages",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "section_key": "coverage.business_interruption",
                "fields": [
                    # ALS Section
                    {"name": "als_profits", "type": "checkbox", "label": "ALS - Profits (Actual Loss Sustained)", "cols": 12},
                    {"name": "als_12_months", "type": "checkbox", "label": "12 Months", "md": 2},
                    {"name": "als_18_months", "type": "checkbox", "label": "18 Months", "md": 2},
                    {"name": "als_24_months", "type": "checkbox", "label": "24 Months", "md": 2},
                    {"name": "als_include_ordinary_payroll", "type": "checkbox", "label": "Include Ordinary Payroll", "md": 3},
                    {"name": "als_payroll_90_days", "type": "checkbox", "label": "Ordinary Payroll 90 Days", "md": 2},
                    {"name": "als_payroll_180_days", "type": "checkbox", "label": "Ordinary Payroll 180 Days", "md": 2},
                    {"name": "als_off_premises_utilities", "type": "checkbox", "label": "Off-Premises Utilities", "md": 6},
                    {"name": "als_off_premises_utilities_limit", "type": "currency", "label": "Limit", "md": 6},
                    {"name": "als_contingent_recipient", "type": "checkbox", "label": "Contingent-Recipient", "md": 6},
                    {"name": "als_contingent_recipient_limit", "type": "currency", "label": "Limit", "md": 6},
                    {"name": "als_contingent_contributing", "type": "checkbox", "label": "Contingent-Contributing", "md": 6},
                    {"name": "als_contingent_contributing_limit", "type": "currency", "label": "Limit", "md": 6},
                    
                    # Specified Limit Section
                    {"name": "specified_profits", "type": "checkbox", "label": "Profits - Specified Limit", "cols": 12},
                    {"name": "specified_12_months", "type": "checkbox", "label": "12 Months", "md": 2},
                    {"name": "specified_18_months", "type": "checkbox", "label": "18 Months", "md": 2},
                    {"name": "specified_24_months", "type": "checkbox", "label": "24 Months", "md": 2},
                    {"name": "specified_limit", "type": "currency", "label": "Specified Limit", "md": 6},
                    {"name": "specified_include_ordinary_payroll", "type": "checkbox", "label": "Include Ordinary Payroll", "md": 3},
                    {"name": "specified_payroll_90_days", "type": "checkbox", "label": "Ordinary Payroll 90 Days", "md": 2},
                    {"name": "specified_payroll_90_days_limit", "type": "currency", "label": "90 Days Limit", "md": 4},
                    {"name": "specified_payroll_180_days", "type": "checkbox", "label": "Ordinary Payroll 180 Days", "md": 2},
                    {"name": "specified_payroll_180_days_limit", "type": "currency", "label": "180 Days Limit", "md": 4},
                    {"name": "specified_off_premises_utilities", "type": "checkbox", "label": "Off-Premises Utilities", "md": 6},
                    {"name": "specified_off_premises_utilities_limit", "type": "currency", "label": "Limit", "md": 6},
                    {"name": "specified_contingent_contributing", "type": "checkbox", "label": "Contingent-Contributing", "md": 6},
                    {"name": "specified_contingent_contributing_limit", "type": "currency", "label": "Limit", "md": 6},
                    {"name": "specified_gross_rent", "type": "checkbox", "label": "Gross Rent or Rental Value", "md": 6},
                    {"name": "specified_gross_rent_limit", "type": "currency", "label": "Limit", "md": 6},
                    {"name": "specified_extra_expense", "type": "checkbox", "label": "Extra Expense (100% in 1st Month)", "md": 6},
                    {"name": "specified_extra_expense_limit", "type": "currency", "label": "Limit", "md": 6},
                    
                    # Additional BI Coverages
                    {"name": "gross_rent_limit", "type": "currency", "label": "Gross Rent or Rental Value (100% Co-Insurance)", "md": 6},
                    {"name": "extra_expense_limit", "type": "currency", "label": "Extra Expense (100% in 1st Month)", "md": 6}
                ]
            }
        }

        # =================================================================
        # SECTION 4: EQUIPMENT BREAKDOWN
        # =================================================================
        equipment_breakdown = {
            "code": "coverage_equipment_breakdown",
            "name": "Equipment Breakdown (Boiler & Machinery)",
            "description": "Coverage for equipment breakdown perils",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "section_key": "coverage.equipment_breakdown",
                "fields": [
                    {"name": "quote_broadest_coverage", "type": "checkbox", "label": "Equipment Breakdown - Quote Broadest Coverage", "md": 4},
                    {"name": "include_production_machinery", "type": "checkbox", "label": "Include Production Machinery", "md": 4},
                    {"name": "bi_follow_forms", "type": "checkbox", "label": "Business Interruption Follow Forms", "md": 4},
                    {"name": "deductible", "type": "currency", "label": "Deductible", "md": 6},
                    {"name": "limit", "type": "currency", "label": "Limit (Must match property limits)", "md": 6}
                ]
            }
        }

        # =================================================================
        # SECTION 5: CRIME COVERAGE
        # =================================================================
        crime_coverage = {
            "code": "coverage_crime",
            "name": "Crime Coverage (Comprehensive 3D)",
            "description": "Employee dishonesty and theft coverage",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "section_key": "coverage.crime",
                "fields": [
                    # Comprehensive 3D
                    {"name": "comprehensive_3d", "type": "checkbox", "label": "Comprehensive 3D - Includes:", "cols": 12},
                    {"name": "form_a", "type": "checkbox", "label": "Form A - One limit applies per loss, regardless of number of employees involved", "md": 6},
                    {"name": "form_b", "type": "checkbox", "label": "Form B - Limit is per Employee", "md": 6},
                    {"name": "third_party_client_extension", "type": "checkbox", "label": "Third Party/Client Extension", "cols": 12},
                    
                    # Section 1: Employee Dishonesty
                    {"name": "employee_dishonesty_form", "type": "select", "label": "Employee Dishonesty Form Type", "options": ["A", "B"], "md": 4},
                    {"name": "section_1_deductible", "type": "currency", "label": "Section #1 Deductible", "md": 4},
                    {"name": "section_1_employee_dishonesty", "type": "currency", "label": "Section #1 Limit", "md": 4},
                    
                    # Section 2: Loss Inside
                    {"name": "section_2_deductible", "type": "currency", "label": "Section #2 Deductible (Loss Inside)", "md": 6},
                    {"name": "section_2_loss_inside", "type": "currency", "label": "Section #2 Limit", "md": 6},
                    
                    # Section 3: Loss Outside
                    {"name": "section_3_deductible", "type": "currency", "label": "Section #3 Deductible (Loss Outside)", "md": 6},
                    {"name": "section_3_loss_outside", "type": "currency", "label": "Section #3 Limit", "md": 6},
                    
                    # Section 4: Money Orders
                    {"name": "section_4_deductible", "type": "currency", "label": "Section #4 Deductible (Money Orders)", "md": 6},
                    {"name": "section_4_money_orders", "type": "currency", "label": "Section #4 Limit", "md": 6},
                    
                    # Section 5: Forgery
                    {"name": "section_5_deductible", "type": "currency", "label": "Section #5 Deductible (Depositor's Forgery)", "md": 6},
                    {"name": "section_5_depositors_forgery", "type": "currency", "label": "Section #5 Limit", "md": 6},
                    
                    # Social Engineering
                    {"name": "social_engineering_deductible", "type": "currency", "label": "Social Engineering Deductible", "md": 6},
                    {"name": "social_engineering_fraud", "type": "currency", "label": "Social Engineering Limit", "md": 6}
                ]
            }
        }

        # =================================================================
        # SECTION 6: LIABILITY COVERAGE
        # =================================================================
        liability_coverage = {
            "code": "coverage_liability",
            "name": "Liability Coverage",
            "description": "Commercial general liability and specialty liability coverages",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "section_key": "coverage.liability",
                "fields": [
                    # CGL
                    {"name": "cgl_occurrence_form", "type": "checkbox", "label": "Commercial General Liability (Occurrence Form)", "cols": 12},
                    {"name": "property_damage_only", "type": "checkbox", "label": "Property Damage Only", "md": 4},
                    {"name": "combined_pd_bi", "type": "checkbox", "label": "Combined Property Damage & Bodily Injury", "md": 4},
                    {"name": "cgl_deductible", "type": "currency", "label": "CGL Deductible", "md": 6},
                    {"name": "cgl_limit", "type": "currency", "label": "CGL Limit", "md": 6},
                    
                    # Tenant's Legal Liability
                    {"name": "tenants_legal_sq_footage", "type": "number", "label": "Square Footage Occupied by Insured as Tenant", "md": 6},
                    {"name": "tenants_legal_deductible", "type": "currency", "label": "Tenant's Legal Liability Deductible", "md": 6},
                    {"name": "tenants_legal_limit", "type": "currency", "label": "Tenant's Legal Liability Limit", "md": 6},
                    
                    # Extensions to Request
                    {"name": "notice_30_days", "type": "checkbox", "label": "30 Days Notice of Cancellation by Insurer", "md": 4},
                    {"name": "notice_60_days", "type": "checkbox", "label": "60 Days Notice of Cancellation by Insurer", "md": 4},
                    {"name": "hold_harmless_clause", "type": "checkbox", "label": "Hold Harmless Clause", "md": 6},
                    {"name": "hold_harmless_in_favour_of", "type": "text", "label": "Hold Harmless - In Favour Of", "md": 6},
                    {"name": "waiver_of_subrogation", "type": "checkbox", "label": "Waiver of Subrogation", "md": 6},
                    {"name": "waiver_subrogation_in_favour_of", "type": "text", "label": "Waiver of Subrogation - In Favour Of", "md": 6},
                    {"name": "employers_bodily_injury", "type": "checkbox", "label": "Employers' Bodily Injury", "md": 4},
                    {"name": "voluntary_compensation", "type": "checkbox", "label": "Voluntary Compensation for Employees", "md": 4},
                    {"name": "employee_benefits_eo", "type": "checkbox", "label": "Employee Benefits E&O", "md": 4},
                    
                    # Crane/Hoist
                    {"name": "crane_hoist_liability", "type": "checkbox", "label": "Crane/Hoist Operators Liability", "cols": 12},
                    {"name": "crane_expected_jobs", "type": "number", "label": "Expected Jobs per Year", "md": 3},
                    {"name": "crane_average_lift", "type": "currency", "label": "Average Amount of Lift", "md": 3},
                    {"name": "crane_maximum_lift", "type": "currency", "label": "Maximum Amount of Lift", "md": 3},
                    {"name": "crane_required_limit", "type": "currency", "label": "Required Limit", "md": 3},
                    
                    # Additional Extensions
                    {"name": "xcu_removal", "type": "checkbox", "label": "Removal of XCU Exclusion", "cols": 12},
                    {"name": "xcu_removal_deductible", "type": "currency", "label": "XCU Removal - Deductible", "md": 6},
                    {"name": "xcu_removal_limit", "type": "currency", "label": "XCU Removal - Limit", "md": 6},
                    {"name": "rip_and_tear", "type": "checkbox", "label": "Rip & Tear", "cols": 12},
                    {"name": "broad_form_completed_ops", "type": "checkbox", "label": "Broad Form Completed Operations", "cols": 12},
                    {"name": "limited_pollution", "type": "checkbox", "label": "Limited Pollution Liability/Sudden & Accidental", "cols": 12},
                    
                    # Non-Owned Auto
                    {"name": "non_owned_auto", "type": "checkbox", "label": "Non-Owned Automobile Liability (SPF 6)", "cols": 12},
                    {"name": "noa_deductible", "type": "currency", "label": "NOA Deductible", "md": 6},
                    {"name": "noa_limit", "type": "currency", "label": "NOA Limit", "md": 6},
                    {"name": "sef94", "type": "checkbox", "label": "SEF #94 - All Perils - Damage to Hired Autos", "md": 4},
                    {"name": "sef94_deductible", "type": "currency", "label": "SEF94 Deductible", "md": 4},
                    {"name": "sef94_limit", "type": "currency", "label": "SEF94 Limit", "md": 4},
                    
                    # Contractor's Pollution
                    {"name": "contractors_pollution", "type": "checkbox", "label": "Contractor's Pollution Liability (CPL)", "cols": 12},
                    {"name": "cpl_deductible", "type": "currency", "label": "CPL Deductible", "md": 6},
                    {"name": "cpl_limit", "type": "currency", "label": "CPL Limit", "md": 6},
                    
                    # Umbrella
                    {"name": "umbrella_liability", "type": "checkbox", "label": "Umbrella Liability", "cols": 12},
                    {"name": "umbrella_sir", "type": "currency", "label": "Umbrella SIR (Self Insured Retention)", "md": 4},
                    {"name": "umbrella_limit", "type": "currency", "label": "Umbrella Limit", "md": 8},
                    {"name": "umbrella_underlying_cgl", "type": "currency", "label": "Underlying CGL Limit", "md": 4},
                    {"name": "umbrella_underlying_noa", "type": "currency", "label": "Underlying NOA Limit", "md": 4},
                    {"name": "umbrella_underlying_auto", "type": "currency", "label": "Underlying Owned Auto TPL Limit", "md": 4}
                ]
            }
        }

        # =================================================================
        # SECTION 7: CYBER/PRIVACY BREACH
        # =================================================================
        cyber_coverage = {
            "code": "coverage_cyber",
            "name": "Cyber/Privacy Breach",
            "description": "Cyber liability and privacy breach coverage",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "section_key": "coverage.cyber",
                "fields": [
                    {"name": "quote_requested", "type": "checkbox", "label": "Request Cyber/Privacy Breach Quote", "cols": 12},
                    {"name": "requirements", "type": "textarea", "label": "Special Requirements or Details", "cols": 12, "rows": 3}
                ]
            }
        }

        # =================================================================
        # SECTION 8: LEGAL ADVICE & LEGAL EXPENSE
        # =================================================================
        legal_coverage = {
            "code": "coverage_legal",
            "name": "Legal Advice & Legal Expense",
            "description": "Legal expense coverage",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "section_key": "coverage.legal",
                "fields": [
                    {"name": "legal_advice", "type": "checkbox", "label": "Legal Advice Coverage", "md": 6},
                    {"name": "legal_expense", "type": "checkbox", "label": "Legal Expense Coverage", "md": 6},
                    {"name": "requirements", "type": "textarea", "label": "Requirements", "cols": 12, "rows": 3}
                ]
            }
        }

        # List of all sections to create
        sections = [
            property_coverage,
            multi_peril,
            business_interruption,
            equipment_breakdown,
            crime_coverage,
            liability_coverage,
            cyber_coverage,
            legal_coverage
        ]

        # Create or update each section
        for idx, section_data in enumerate(sections, start=1):
            section = SectionLibrary.query.filter_by(code=section_data["code"]).first()
            
            if section:
                # Update existing
                section.name = section_data["name"]
                section.description = section_data["description"]
                section.field_schema = section_data["field_schema"]
                section.is_active = section_data["is_active"]
                print(f"  ↻ Updated: {section.name}")
            else:
                # Create new
                section = SectionLibrary(**section_data)
                db.session.add(section)
                db.session.flush()  # Get the ID
                print(f"  ✓ Created: {section.name} (ID: {section.id})")
            
            # Link to Step 7 component
            link = ComponentSection.query.filter_by(
                component_id=step7.id,
                section_id=section.id
            ).first()
            
            if not link:
                link = ComponentSection(
                    component_id=step7.id,
                    section_id=section.id,
                    order_position=idx,
                    is_required=False
                )
                db.session.add(link)
                print(f"    → Linked to Step 7 (order_position: {idx})")

        db.session.commit()
        print(f"\n✓ Successfully seeded {len(sections)} coverage sections for Step 7")
        print(f"✓ All sections linked to ApplicationComponent: {step7.name} (ID: {step7.id})")

if __name__ == "__main__":
    seed_step7()

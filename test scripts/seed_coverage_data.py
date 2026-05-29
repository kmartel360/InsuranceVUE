"""
Seed Coverage Schedule Data
Populates the 'Coverage Schedule' component with specific sections based on Step7Coverage.vue
and document_generator.py logic.
"""

from app import create_app, db
from models import SectionLibrary, ApplicationComponent, ComponentSection
import json

def create_coverage_sections():
    print("Creating Coverage Schedule sections...")
    
    sections = [
        # 1. Property Coverage Options
        {
            "code": "commercial_property_options",
            "name": "Property Coverage Options",
            "description": "General property coverage checkboxes",
            "section_type": "form",
            "field_schema": {
                "fields": [
                    {"key": "coverage.property.broad_form_all_risk", "type": "checkbox", "label": "Building, Equipment and Stock - Broad Form/All Risk"},
                    {"key": "coverage.property.named_perils", "type": "checkbox", "label": "Building, Equipment and Stock - Named Perils/Fire & EC"},
                    {"key": "coverage.property.actual_cash_value", "type": "checkbox", "label": "Actual Cash Value"},
                    {"key": "coverage.property.replacement_cost", "type": "checkbox", "label": "Replacement Cost (Excluding Stock)"},
                    {"key": "coverage.property.delete_same_site_clause", "type": "checkbox", "label": "Delete Same Site/Adjacent Site Clause"},
                    {"key": "coverage.property.sewer_backup", "type": "checkbox", "label": "Sewer Back-Up"},
                    {"key": "coverage.property.flood", "type": "checkbox", "label": "Flood"},
                    {"key": "coverage.property.earthquake", "type": "checkbox", "label": "Earthquake"},
                    {"key": "coverage.property.blanket_coverage", "type": "checkbox", "label": "Blanket Coverage Required"},
                    {"key": "coverage.property.stated_amount_waiver", "type": "checkbox", "label": "Stated Amount/Waiver of Co-Insurance"},
                    {"key": "coverage.property.bylaws", "type": "checkbox", "label": "By-Laws (Building)"},
                    {"key": "coverage.property.extension_endorsement", "type": "checkbox", "label": "Extension Endorsement"}
                ]
            },
            "placeholder_map": {
                "coverage.property.broad_form_all_risk": "chk_broad_form_all_risk",
                "coverage.property.named_perils": "chk_named_perils",
                "coverage.property.actual_cash_value": "chk_actual_cash_value",
                "coverage.property.replacement_cost": "chk_replacement_cost",
                "coverage.property.delete_same_site_clause": "chk_delete_same_site_clause",
                "coverage.property.sewer_backup": "chk_sewer_backup",
                "coverage.property.flood": "chk_flood",
                "coverage.property.earthquake": "chk_earthquake",
                "coverage.property.blanket_coverage": "chk_blanket_coverage",
                "coverage.property.stated_amount_waiver": "chk_stated_amount_waiver",
                "coverage.property.bylaws": "chk_bylaws",
                "coverage.property.extension_endorsement": "chk_extension_endorsement"
            }
        },
        # 2. Building Coverage
        {
            "code": "commercial_building_coverage",
            "name": "Building Coverage",
            "description": "Specific building coverage details",
            "section_type": "form",
            "field_schema": {
                "fields": [
                    {"key": "coverage.property.building_coverage", "type": "checkbox", "label": "Building Coverage Required"},
                    {"key": "coverage.property.building_limit", "type": "text", "label": "Limit ($)"},
                    {"key": "coverage.property.building_deductible", "type": "text", "label": "Deductible ($)"},
                    {"key": "coverage.property.building_coinsurance", "type": "text", "label": "Co-Insurance (%)"}
                ]
            },
            "placeholder_map": {
                "coverage.property.building_coverage": "chk_building_coverage",
                "coverage.property.building_limit": "building_limit",
                "coverage.property.building_deductible": "building_deductible",
                "coverage.property.building_coinsurance": "building_coinsurance"
            }
        },
        # 3. Contents Coverage
        {
            "code": "commercial_contents_coverage",
            "name": "Contents Coverage",
            "description": "Equipment, Stock, and Tenant Improvements",
            "section_type": "form",
            "field_schema": {
                "fields": [
                    {"key": "coverage.property.contents_coverage", "type": "checkbox", "label": "Contents Coverage Required"},
                    {"key": "coverage.property.contents_deductible", "type": "text", "label": "Deductible ($)"},
                    {"key": "coverage.property.equipment_limit", "type": "text", "label": "Equipment Limit ($)"},
                    {"key": "coverage.property.tenants_improvements_limit", "type": "text", "label": "Tenants Improvements Limit ($)"},
                    {"key": "coverage.property.stock_acv_limit", "type": "text", "label": "Stock (ACV) Limit ($)"},
                    {"key": "coverage.property.customers_goods_limit", "type": "text", "label": "Customers Goods Limit ($)"},
                    {"key": "coverage.property.contents_total", "type": "text", "label": "Total Contents ($)"}
                ]
            },
            "placeholder_map": {
                "coverage.property.contents_coverage": "chk_contents_coverage",
                "coverage.property.contents_deductible": "contents_deductible",
                "coverage.property.equipment_limit": "equipment_limit",
                "coverage.property.tenants_improvements_limit": "tenants_improvements_limit",
                "coverage.property.stock_acv_limit": "stock_acv_limit",
                "coverage.property.customers_goods_limit": "customers_goods_limit",
                "coverage.property.contents_total": "contents_total"
            }
        },
        # 4. Condo Coverage
        {
            "code": "commercial_condo_coverage",
            "name": "Condominium Coverage",
            "description": "Condo Unit Owners Coverage",
            "section_type": "form",
            "field_schema": {
                "fields": [
                    {"key": "coverage.property.condo_coverage", "type": "checkbox", "label": "Condo Coverage Required"},
                    {"key": "coverage.property.condo_a_limit", "type": "text", "label": "Unit Improvements (A) Limit"},
                    {"key": "coverage.property.condo_a_deductible", "type": "text", "label": "Unit Improvements Deductible"},
                    {"key": "coverage.property.condo_b_limit", "type": "text", "label": "Assessments (B) Limit"},
                    {"key": "coverage.property.condo_b_deductible", "type": "text", "label": "Assessments Deductible"},
                    {"key": "coverage.property.condo_c_limit", "type": "text", "label": "Unit Contingent (C) Limit"},
                    {"key": "coverage.property.condo_c_deductible", "type": "text", "label": "Unit Contingent Deductible"}
                ]
            },
            "placeholder_map": {
                "coverage.property.condo_coverage": "chk_condo_coverage",
                "coverage.property.condo_a_limit": "condo_a_limit",
                "coverage.property.condo_a_deductible": "condo_a_deductible",
                "coverage.property.condo_b_limit": "condo_b_limit",
                "coverage.property.condo_b_deductible": "condo_b_deductible",
                "coverage.property.condo_c_limit": "condo_c_limit",
                "coverage.property.condo_c_deductible": "condo_c_deductible"
            }
        },
        # 5. EDP & Laptops
        {
            "code": "commercial_edp_coverage",
            "name": "EDP & Laptops",
            "description": "Electronic Data Processing and Laptops",
            "section_type": "form",
            "field_schema": {
                "fields": [
                    {"key": "coverage.property.edp_coverage", "type": "checkbox", "label": "EDP Coverage Required"},
                    {"key": "coverage.property.edp_limit", "type": "text", "label": "Hardware/Software Limit"},
                    {"key": "coverage.property.edp_deductible", "type": "text", "label": "Deductible"},
                    {"key": "coverage.property.off_premises_laptops", "type": "checkbox", "label": "Off-Premises Laptops"},
                    {"key": "coverage.property.number_of_laptops", "type": "number", "label": "Number of Laptops"},
                    {"key": "coverage.property.laptop_value", "type": "text", "label": "Value per Laptop"}
                ]
            },
            "placeholder_map": {
                "coverage.property.edp_coverage": "chk_edp_coverage",
                "coverage.property.edp_limit": "edp_limit",
                "coverage.property.edp_deductible": "edp_deductible",
                "coverage.property.off_premises_laptops": "chk_off_premises_laptops",
                "coverage.property.number_of_laptops": "number_of_laptops",
                "coverage.property.laptop_value": "laptop_value"
            }
        },
        # 6. Sign Floater
        {
            "code": "commercial_sign_floater",
            "name": "Sign Floater",
            "description": "Exterior signs coverage",
            "section_type": "form",
            "field_schema": {
                "fields": [
                    {"key": "coverage.property.sign_floater", "type": "checkbox", "label": "Sign Floater Required"},
                    {"key": "coverage.property.sign_floater_limit", "type": "text", "label": "Limit"},
                    {"key": "coverage.property.sign_floater_deductible", "type": "text", "label": "Deductible"}
                ]
            },
            "placeholder_map": {
                "coverage.property.sign_floater": "chk_sign_floater",
                "coverage.property.sign_floater_limit": "sign_floater_limit",
                "coverage.property.sign_floater_deductible": "sign_floater_deductible"
            }
        }
    ]

    # Create sections
    for sect_data in sections:
        existing = SectionLibrary.query.filter_by(code=sect_data['code']).first()
        if existing:
            print(f"Update: {sect_data['name']}")
            existing.field_schema = sect_data['field_schema']
            existing.placeholder_map = sect_data['placeholder_map']
        else:
            print(f"Create: {sect_data['name']}")
            new_sect = SectionLibrary(**sect_data)
            db.session.add(new_sect)
    
    db.session.commit()
    print("Sections created/updated.")

    # Link to Coverage Schedule Component
    print("Linking to 'Coverage Schedule'...")
    comp = ApplicationComponent.query.filter(ApplicationComponent.code.like('%coverage_schedule%')).first()
    
    if not comp:
        print("ERROR: Coverage Schedule component not found. Run seed_commercial_wizard.py first.")
        return

    # Clear existing links for cleanliness
    ComponentSection.query.filter_by(component_id=comp.id).delete()
    
    # Add new links
    for i, sect_data in enumerate(sections):
        form = SectionLibrary.query.filter_by(code=sect_data['code']).first()
        link = ComponentSection(
            component_id=comp.id,
            section_id=form.id,
            order_position=i + 1,
            is_required=False
        )
        db.session.add(link)
    
    db.session.commit()
    print(f"Linked {len(sections)} sections to Coverage Schedule.")

if __name__ == '__main__':
    app = create_app()
    with app.app_context():
        create_coverage_sections()

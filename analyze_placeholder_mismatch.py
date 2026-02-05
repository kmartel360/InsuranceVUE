from run import app
from models import SectionLibrary, ApplicationType
import json

app.app_context().push()

# Template placeholders (from user)
template_placeholders = ["applicant_name", "applicant_title", "broker_visited", "building_coinsurance", "building_deductible", "building_limit", "burglar_alarm_type", "cef_deductible", "cef_limit", "cgl_deductible", "cgl_limit", "chk_actual_cash_value", "chk_blanket_coverage", "chk_broad_form_all_risk", "chk_bylaws", "chk_different_name_no", "chk_different_name_yes", "chk_earthquake", "chk_extension_endorsement", "chk_flood", "chk_hazard_airport", "chk_hazard_alarm_system", "chk_hazard_asbestos", "chk_hazard_blasting", "chk_hazard_bridge_dam", "chk_hazard_caisson", "chk_hazard_cranes", "chk_hazard_demolition", "chk_hazard_dock", "chk_hazard_excavation", "chk_hazard_explosives", "chk_hazard_fire_restoration", "chk_hazard_gas_oil", "chk_hazard_hot_tarring", "chk_hazard_land_clearing", "chk_hazard_mould", "chk_hazard_pesticides", "chk_hazard_pile_driving", "chk_hazard_raising_moving", "chk_hazard_shoring", "chk_hazard_snow_removal", "chk_hazard_sprinkler_system", "chk_hazard_tunneling", "chk_hazard_underpinning", "chk_hazard_welding", "chk_named_perils", "chk_replacement_cost", "chk_sewer_backup", "chk_stated_amount_waiver", "chk_subcontractor_insurance_no", "chk_subcontractor_insurance_yes", "chk_subcontractors_hired_no", "chk_subcontractors_hired_yes", "chk_website_no", "chk_website_yes", "city", "construction_basement", "construction_floors", "construction_roof", "construction_walls", "contents_coinsurance", "contents_deductible", "contents_limit", "cpl_deductible", "cpl_limit", "crime_section1_deductible", "crime_section1_limit", "crime_section2_deductible", "crime_section2_limit", "crime_section3_deductible", "crime_section3_limit", "crime_section4_deductible", "crime_section4_limit", "crime_section5_deductible", "crime_section5_limit", "distance_to_fire_hall", "distance_to_hydrant", "edp_deductible", "edp_limit", "electrical_type", "equipment_breakdown_deductible", "equipment_breakdown_limit", "fax", "fire_alarm_type", "has_usa_work", "heating_fuel", "heating_type", "installation_other_limit", "installation_project_deductible", "installation_project_limit", "installation_transit_limit", "known_since_month", "known_since_year", "mailing_address", "new_to_office", "noa_limit", "operation_1", "operation_2", "operation_3", "operation_4", "operation_5", "operation_6", "percentage_subcontracted", "phone", "plumbing_type", "postal_code", "premises_address", "premises_city", "premises_postal", "premises_province", "prior_expiry_date", "prior_insurer", "prior_premium", "province", "revenue_1", "revenue_2", "revenue_3", "revenue_4", "revenue_5", "revenue_6", "roof_covering", "sef94_limit", "sign_floater_limit", "signature_date", "social_engineering_deductible", "social_engineering_limit", "sprinkler_coverage", "subcontractor_min_limit", "subcontractor_work_type", "umbrella_limit", "umbrella_sir", "usa_work_description", "website", "xcu_details", "xcu_exposure", "years_experience", "years_in_business"]

# Get all field names from database
app_type = ApplicationType.query.get(6)
section_ids = []
for step in app_type.wizard_config.get('steps', []):
    section_ids.extend(step.get('components', []))

sections = SectionLibrary.query.filter(SectionLibrary.id.in_(section_ids)).all()

# Extract all database field names (with clean names)
db_fields = {}
for s in sections:
    fields = s.field_schema.get('fields', [])
    for f in fields:
        field_name = f.get('name')
        if field_name:
            clean_name = field_name.split('.')[-1]
            db_fields[clean_name] = {
                'original': field_name,
                'section': s.name,
                'type': f.get('type')
            }

print("=" * 80)
print(f"TEMPLATE has {len(template_placeholders)} placeholders")
print(f"DATABASE has {len(db_fields)} unique clean field names")
print("=" * 80)

# Find matches and mismatches
template_set = set(p.replace('chk_', '') for p in template_placeholders)
db_set = set(db_fields.keys())

matched = template_set & db_set
only_in_template = template_set - db_set
only_in_db = db_set - template_set

print(f"\n✅ MATCHED: {len(matched)} fields")
print(f"❌ Only in TEMPLATE: {len(only_in_template)} fields")
print(f"⚠️  Only in DATABASE: {len(only_in_db)} fields")

print("\n" + "=" * 80)
print("❌ PLACEHOLDERS IN TEMPLATE BUT NOT IN DATABASE:")
print("=" * 80)
for field in sorted(only_in_template):
    print(f"  {{{{ {field} }}}}")

print("\n" + "=" * 80)
print("⚠️  FIELDS IN DATABASE BUT NOT IN TEMPLATE:")
print("=" * 80)
for field in sorted(list(only_in_db)[:30]):  # Show first 30
    orig = db_fields[field]['original']
    section = db_fields[field]['section']
    print(f"  {field:40} (from: {orig:50} in '{section}')")
if len(only_in_db) > 30:
    print(f"  ... and {len(only_in_db) - 30} more")

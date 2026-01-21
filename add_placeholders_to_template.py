"""
Add placeholder fields to Word document template
"""
from docx import Document
from pathlib import Path
import shutil

# Backup the original
doc_path = Path('docs/APPLICATION - Contractors (With Business Location)exported.docx')
backup_path = Path('docs/APPLICATION - Contractors (With Business Location)exported_backup.docx')
shutil.copy(doc_path, backup_path)
print(f"Backup created: {backup_path}")

# Open the document
doc = Document(doc_path)

def add_placeholder_to_cell(cell, placeholder_text, after_text=""):
    """Add placeholder after specific text in a cell"""
    for paragraph in cell.paragraphs:
        if after_text in paragraph.text:
            # Add placeholder after the existing text
            run = paragraph.add_run(f" {placeholder_text}")
            run.font.color.rgb = None  # Keep default color
            return True
    return False

def replace_in_cell(cell, search_text, replacement):
    """Replace text in cell"""
    for paragraph in cell.paragraphs:
        if search_text in paragraph.text:
            paragraph.text = paragraph.text.replace(search_text, replacement)
            return True
    return False

print("\nAdding placeholders to document...")

# Process Tables
for table_idx, table in enumerate(doc.tables):
    
    # TABLE 0: Broker Info
    if table_idx == 0:
        if len(table.rows) >= 2:
            # Known applicant since (month and year)
            cell = table.rows[0].cells[2]
            for p in cell.paragraphs:
                if "(month)" in p.text or "(year)" in p.text:
                    p.text = "Month: {{known_since_month}} Year: {{known_since_year}}"
            
            # New to office
            cell = table.rows[1].cells[0]
            for p in cell.paragraphs:
                p.text += " {{new_to_office}}"
    
    # TABLE 1: Address
    if table_idx == 1:
        replace_in_cell(table.rows[0].cells[0], "Address:", "Address: {{mailing_address}}")
        replace_in_cell(table.rows[1].cells[0], "City:", "City: {{city}}")
        replace_in_cell(table.rows[1].cells[2], "Province:", "Province: {{province}}")
        replace_in_cell(table.rows[2].cells[2], "Postal Code:", "Postal Code: {{postal_code}}")
        replace_in_cell(table.rows[3].cells[0], "Phone:", "Phone: {{phone}}")
        replace_in_cell(table.rows[3].cells[2], "Fax:", "Fax: {{fax}}")
    
    # TABLE 3: Website
    if table_idx == 3:
        replace_in_cell(table.rows[0].cells[0], "Website Address", "Website Address: {{website}}")
        replace_in_cell(table.rows[1].cells[0], "Have you reviewed the website?", "Have you reviewed the website? Yes: {{chk_website_yes}} No: {{chk_website_no}}")
    
    # TABLE 4: Revenue Breakdown
    if table_idx == 4:
        for row_idx in range(1, 7):
            if row_idx < len(table.rows):
                # Operation description in first column
                if len(table.rows[row_idx].cells) > 0:
                    table.rows[row_idx].cells[0].text = f"{{{{operation_{row_idx}}}}}"
                # Revenue in second column
                if len(table.rows[row_idx].cells) > 1:
                    table.rows[row_idx].cells[1].text = f"$ {{{{revenue_{row_idx}}}}}"
    
    # TABLE 5: Subcontractors
    if table_idx == 5:
        if len(table.rows) >= 5:
            replace_in_cell(table.rows[1].cells[1], "formed by sub-contractors?", "formed by sub-contractors? {{percentage_subcontracted}}%")
            replace_in_cell(table.rows[3].cells[1], "for what minimum limit?", "for what minimum limit? {{subcontractor_min_limit}}")
            replace_in_cell(table.rows[4].cells[0], "Type of work performed by sub-contractors?", "Type of work performed by sub-contractors? {{subcontractor_work_type}}")
    
    # TABLE 6: Experience
    if table_idx == 6:
        if len(table.rows) >= 2:
            replace_in_cell(table.rows[0].cells[0], "name listed above?", "name listed above? {{years_in_business}}")
            replace_in_cell(table.rows[1].cells[0], "does the Insur", "does the Insured have? {{years_experience}}")
    
    # TABLE 15: Employees
    if table_idx == 15:
        # WSIB section - we'll handle this in the main section
        pass
    
    # TABLE 17: High Hazard Operations (checkboxes)
    if table_idx == 17:
        hazard_fields = [
            ("Airport", "chk_hazard_airport"),
            ("Alarm System", "chk_hazard_alarm_system"),
            ("Asbestos Removal", "chk_hazard_asbestos"),
            ("Blasting", "chk_hazard_blasting"),
            ("Bridge or Dam", "chk_hazard_bridge_dam"),
            ("Caisson", "chk_hazard_caisson"),
            ("Cranes", "chk_hazard_cranes"),
            ("Demolition", "chk_hazard_demolition"),
            ("Dock, Breakwater", "chk_hazard_dock"),
            ("Excavation", "chk_hazard_excavation"),
            ("Explosives", "chk_hazard_explosives"),
            ("Fire Restoration", "chk_hazard_fire_restoration"),
            ("Gas or Oil", "chk_hazard_gas_oil"),
            ("Hot Tarring", "chk_hazard_hot_tarring"),
            ("Land Clearing", "chk_hazard_land_clearing"),
            ("Mould Remediation", "chk_hazard_mould"),
            ("Pesticides", "chk_hazard_pesticides"),
            ("Pile Driving", "chk_hazard_pile_driving"),
            ("Raising or Moving", "chk_hazard_raising_moving"),
            ("Shoring", "chk_hazard_shoring"),
            ("Snow Removal", "chk_hazard_snow_removal"),
            ("Sprinkler System", "chk_hazard_sprinkler_system"),
            ("Tunneling", "chk_hazard_tunneling"),
            ("Underpinning", "chk_hazard_underpinning"),
            ("Welding", "chk_hazard_welding")
        ]
        
        for row_idx, (search_text, field_name) in enumerate(hazard_fields, start=2):
            if row_idx < len(table.rows):
                cell = table.rows[row_idx].cells[0]
                for p in cell.paragraphs:
                    if search_text in p.text:
                        p.text += f" {{{{{field_name}}}}}"
    
    # TABLE 22: Location Address
    if table_idx == 22:
        replace_in_cell(table.rows[0].cells[0], "Address:", "Address: {{premises_address}}")
        replace_in_cell(table.rows[1].cells[0], "City:", "City: {{premises_city}}")
        replace_in_cell(table.rows[1].cells[2], "Province:", "Province: {{premises_province}}")
        replace_in_cell(table.rows[2].cells[2], "Postal Code:", "Postal Code: {{premises_postal}}")
    
    # TABLE 27: Construction Details
    if table_idx == 27:
        replace_in_cell(table.rows[0].cells[0], "Exterior Walls:", "Exterior Walls: {{construction_walls}}")
        replace_in_cell(table.rows[2].cells[0], "Floors:", "Floors: {{construction_floors}}")
        replace_in_cell(table.rows[4].cells[0], "Basement:", "Basement: {{construction_basement}}")
        replace_in_cell(table.rows[6].cells[0], "Roof Const.:", "Roof Const.: {{construction_roof}}")
        replace_in_cell(table.rows[8].cells[0], "Roof Covering:", "Roof Covering: {{roof_covering}}")
        replace_in_cell(table.rows[10].cells[0], "Electrical:", "Electrical: {{electrical_type}}")
    
    # TABLE 28: Updates
    if table_idx == 28:
        replace_in_cell(table.rows[0].cells[0], "Plumbing:", "Plumbing: {{plumbing_type}}")
        replace_in_cell(table.rows[2].cells[0], "Heating:", "Heating: {{heating_type}}")
        replace_in_cell(table.rows[4].cells[0], "Fuel for Heating:", "Fuel for Heating: {{heating_fuel}}")
    
    # TABLE 29: Fire Protection Distance
    if table_idx == 29:
        replace_in_cell(table.rows[0].cells[0], "Hydrants:", "Hydrants: {{distance_to_hydrant}}")
        replace_in_cell(table.rows[1].cells[0], "Fire Department:", "Fire Department: {{distance_to_fire_hall}}")
    
    # TABLE 30: Fire Protection
    if table_idx == 30:
        replace_in_cell(table.rows[2].cells[0], "Coverage %", "Coverage % {{sprinkler_coverage}}")
    
    # TABLE 32: Fire Alarm
    if table_idx == 32:
        replace_in_cell(table.rows[0].cells[0], "Fire Alarm:", "Fire Alarm: {{fire_alarm_type}}")
    
    # TABLE 33: Burglar Alarm  
    if table_idx == 33:
        replace_in_cell(table.rows[0].cells[0], "Burglar Alarm:", "Burglar Alarm: {{burglar_alarm_type}}")
    
    # TABLE 39: Property Coverage - Building
    if table_idx == 39:
        if len(table.rows) >= 6:
            # Building deductible, coinsurance, limit
            replace_in_cell(table.rows[4].cells[1], "$", "$ {{building_deductible}}")
            replace_in_cell(table.rows[4].cells[2], "90%", "{{building_coinsurance}}%")
            replace_in_cell(table.rows[4].cells[3], "$", "$ {{building_limit}}")
            
            # Contents deductible, coinsurance, limit
            replace_in_cell(table.rows[5].cells[1], "$", "$ {{contents_deductible}}")
            replace_in_cell(table.rows[5].cells[2], "90%", "{{contents_coinsurance}}%")
            replace_in_cell(table.rows[5].cells[3], "$", "$ {{contents_limit}}")
    
    # TABLE 40: EDP and Floaters
    if table_idx == 40:
        if len(table.rows) >= 3:
            # EDP
            replace_in_cell(table.rows[0].cells[1], "$", "$ {{edp_deductible}}")
            replace_in_cell(table.rows[0].cells[3], "$", "$ {{edp_limit}}")
            
            # Sign Floater
            replace_in_cell(table.rows[2].cells[3], "$", "$ {{sign_floater_limit}}")
    
    # TABLE 41: Multi-Peril (CEF, Tools, Installation)
    if table_idx == 41:
        if len(table.rows) >= 11:
            # CEF
            replace_in_cell(table.rows[1].cells[1], "$", "$ {{cef_deductible}}")
            replace_in_cell(table.rows[1].cells[3], "$", "$ {{cef_limit}}")
            
            # Installation Floater
            replace_in_cell(table.rows[8].cells[1], "$", "$ {{installation_project_deductible}}")
            replace_in_cell(table.rows[8].cells[3], "$", "$ {{installation_project_limit}}")
            replace_in_cell(table.rows[9].cells[3], "$", "$ {{installation_transit_limit}}")
            replace_in_cell(table.rows[10].cells[3], "$", "$ {{installation_other_limit}}")
    
    # TABLE 44: Equipment Breakdown
    if table_idx == 44:
        if len(table.rows) >= 2:
            replace_in_cell(table.rows[1].cells[1], "$", "$ {{equipment_breakdown_deductible}}")
            replace_in_cell(table.rows[1].cells[2], "$", "$ {{equipment_breakdown_limit}}")
    
    # TABLE 45: Crime Coverage
    if table_idx == 45:
        if len(table.rows) >= 9:
            replace_in_cell(table.rows[2].cells[1], "$", "$ {{crime_section1_deductible}}")
            replace_in_cell(table.rows[2].cells[2], "$", "$ {{crime_section1_limit}}")
            replace_in_cell(table.rows[4].cells[1], "$", "$ {{crime_section2_deductible}}")
            replace_in_cell(table.rows[4].cells[2], "$", "$ {{crime_section2_limit}}")
            replace_in_cell(table.rows[5].cells[1], "$", "$ {{crime_section3_deductible}}")
            replace_in_cell(table.rows[5].cells[2], "$", "$ {{crime_section3_limit}}")
            replace_in_cell(table.rows[6].cells[1], "$", "$ {{crime_section4_deductible}}")
            replace_in_cell(table.rows[6].cells[2], "$", "$ {{crime_section4_limit}}")
            replace_in_cell(table.rows[7].cells[1], "$", "$ {{crime_section5_deductible}}")
            replace_in_cell(table.rows[7].cells[2], "$", "$ {{crime_section5_limit}}")
            replace_in_cell(table.rows[8].cells[1], "$", "$ {{social_engineering_deductible}}")
            replace_in_cell(table.rows[8].cells[2], "$", "$ {{social_engineering_limit}}")
    
    # TABLE 46: CGL Liability
    if table_idx == 46:
        if len(table.rows) >= 3:
            replace_in_cell(table.rows[1].cells[1], "$", "$ {{cgl_deductible}}")
            replace_in_cell(table.rows[1].cells[2], "$", "$ {{cgl_limit}}")
    
    # TABLE 47: Other Liability
    if table_idx == 47:
        if len(table.rows) >= 6:
            # NOA
            replace_in_cell(table.rows[1].cells[2], "$", "$ {{noa_limit}}")
            # SEF 94
            replace_in_cell(table.rows[2].cells[2], "$", "$ {{sef94_limit}}")
            # CPL
            replace_in_cell(table.rows[3].cells[1], "$", "$ {{cpl_deductible}}")
            replace_in_cell(table.rows[3].cells[2], "$", "$ {{cpl_limit}}")
            # Umbrella
            replace_in_cell(table.rows[4].cells[1], "$", "$ {{umbrella_sir}}")
            replace_in_cell(table.rows[4].cells[2], "$", "$ {{umbrella_limit}}")

# Add placeholders to specific paragraphs
for i, para in enumerate(doc.paragraphs):
    # Broker name in early paragraphs
    if i < 20:
        if "Broker Name" in para.text and "Insured" not in para.text:
            para.text += " {{broker_name}}"
    
    # Customer Number and ARIB Number (these appear early in document)
    if i < 20:  # Early paragraphs
        if "ARIB Number" in para.text:
            para.text += " {{arib_number}}"
        if "Name of Insured" in para.text and "Insured?" not in para.text:
            para.text += " {{insured_name}}"
        if "Year business established" in para.text or "Year Established" in para.text:
            para.text += " {{year_established}}"
        if "CRA Business Number" in para.text:
            para.text += " {{cra_number}}"
        if "Effective Date" in para.text and "EFFECTIVE" not in para.text.upper():
            para.text += " {{effective_date}}"
        if "Expiry Date" in para.text:
            para.text += " {{expiry_date}}"
    
    # Employees section
    if "Number of Employees" in para.text and "other than Insured" in para.text:
        para.text += " Full-Time: {{full_time}} Part-Time: {{part_time}} Seasonal: {{seasonal}}"
    
    # WCB/WSIB
    if "WSIB Account Number" in para.text or "WCB Account Number" in para.text:
        para.text += " {{wcb_account}}"
    
    # High Hazard - performed by others
    if "INSURED?" in para.text and "Yes  No" in para.text and "OTHERS ON BEHALF" in para.text:
        para.text += " {{performed_by_others}} Details: {{performed_by_others_details}}"
    
    # Crane capacity
    if "crane capacity" in para.text.lower():
        para.text += " {{crane_capacity}}"
    
    # Roofing pitch
    if "roofing pitch" in para.text.lower() or "pitch of roof" in para.text.lower():
        para.text += " {{roofing_pitch}}"
    
    # Design services
    if "provide any design services" in para.text:
        para.text += " {{provides_design_services}}"
    
    # XCU
    if "XCU EXCLUSION" in para.text and "Yes   No" in para.text:
        para.text += " {{xcu_exposure}} Details: {{xcu_details}}"
    
    # USA and Foreign operations removed - not needed
    
    # Broker visited
    if "BROKER VISITED THIS BUILDING" in para.text.upper():
        para.text += " {{broker_visited}}"
    
    # Operational on effective date (two checkboxes: yes/no)
    if "OPERATIONAL IN THIS BUILDING ON THE EFFECTIVE DATE" in para.text.upper():
        para.text += " Yes: {{chk_operational_yes}} No: {{chk_operational_no}}"
    
    # Renovations
    if "RENOVATIONS BE UNDERTAKEN" in para.text.upper() and "Yes   No" in para.text:
        para.text += " {{renovations_planned}}"
    
    # Year built
    if "Year Built" in para.text and "Construction" not in para.text:
        para.text += " {{year_built}}"
    
    # Square footage
    if "Square Footage" in para.text and "Occupied by" not in para.text:
        para.text += " {{square_footage}}"
    
    # Declaration signature fields
    if "Print Name and Title" in para.text and i > 150:
        para.text += " {{applicant_name}} / {{applicant_title}}"
    
    if para.text.strip() == "Date" and i > 150:
        para.text += " {{signature_date}}"

# Save the modified document
output_path = Path('docs/APPLICATION - Contractors (With Business Location) TEMPLATE v3.docx')
doc.save(output_path)

print(f"\n✓ Document saved with placeholders: {output_path}")
print(f"✓ Original backed up to: {backup_path}")
print("\nPlaceholders added to:")
print("  - Broker information")
print("  - Customer/Insured information")
print("  - Address fields")
print("  - Operations & Revenue")
print("  - Subcontractor details")
print("  - Employee counts")
print("  - High Hazard Operations (all checkboxes)")
print("  - Location/Premises details")
print("  - Construction details")
print("  - Fire protection")
print("  - Property coverage limits")
print("  - Equipment Breakdown")
print("  - Crime coverage")
print("  - Liability coverage")
print("  - Declaration fields")

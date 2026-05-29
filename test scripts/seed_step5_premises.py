"""
Seed script for Step 5: Location & Premises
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

def seed_step5():
    app = create_app()
    with app.app_context():
        print("Seeding Step 5: Location & Premises...")

        # 1. Physical Address & Broker Visit
        address_visit = {
            "code": "commercial_location_details",
            "name": "Location Details & Broker Visit",
            "description": "Physical address, operational status, and broker visit info",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "fields": [
                    # Physical Address
                    {"name": "location.same_as_business", "type": "checkbox", "label": "Same as business address", "cols": 12},
                    {"name": "location.physical_address", "type": "text", "label": "Street Address", "required": True, "cols": 12},
                    {"name": "location.city", "type": "text", "label": "City", "required": True, "md": 4},
                    {"name": "location.province", "type": "select", "label": "Province", "required": True, "md": 4, 
                     "options": ["AB", "BC", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT"]},
                    {"name": "location.postal_code", "type": "text", "label": "Postal Code", "required": True, "md": 4},
                    
                    # Broker Visit
                    {"name": "location.broker_visited", "type": "radio", "label": "Has the broker visited this building?", "options": ["Yes", "No"], "cols": 12},
                    {"name": "location.broker_inside", "type": "checkbox", "label": "Inside", "md": 4, 
                     "conditional": {"field": "location.broker_visited", "value": "Yes"}},
                    {"name": "location.broker_outside", "type": "checkbox", "label": "Outside", "md": 4, 
                     "conditional": {"field": "location.broker_visited", "value": "Yes"}},
                    {"name": "location.broker_visit_date", "type": "date", "label": "Date of Visit", "md": 4, 
                     "conditional": {"field": "location.broker_visited", "value": "Yes"}},
                    {"name": "location.broker_assessment", "type": "select", "label": "Broker's Assessment", "cols": 12, 
                     "options": ["Excellent", "Very Good", "Good", "Average", "Fair", "Poor"],
                     "conditional": {"field": "location.broker_visited", "value": "Yes"}},

                     # Operational Status
                     {"name": "location.is_operational", "type": "radio", "label": "Will the insured be operational in this building on the effective date?", "options": ["Yes", "No"], "cols": 12},
                     {"name": "location.not_operational_reason", "type": "textarea", "label": "If no, explain", "required": True, "cols": 12,
                      "conditional": {"field": "location.is_operational", "value": "No"}}
                ]
            }
        }

        # 2. Construction Details
        construction = {
            "code": "commercial_location_construction",
            "name": "Construction Details",
            "description": "Building construction information",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "fields": [
                    {"name": "location.construction.year_built", "type": "number", "label": "Year Built", "md": 4},
                    {"name": "location.construction.total_sq_ft", "type": "number", "label": "Total Sq. Ft.", "md": 4},
                    {"name": "location.construction.stories", "type": "number", "label": "Number of Stories", "md": 4},
                    {"name": "location.construction.exterior_walls", "type": "select", "label": "Exterior Walls", "md": 6,
                     "options": ["Wood Frame", "Brick Veneer", "Concrete Block", "Solid Brick", "Stone", "Metal Clad", "Glass", "Log", "Other"]},
                    {"name": "location.construction.floors", "type": "select", "label": "Floors", "md": 6,
                     "options": ["Wood", "Concrete", "Earth", "Other"]},
                    {"name": "location.construction.basement", "type": "select", "label": "Basement", "md": 6,
                     "options": ["None", "Finished", "Unfinished", "Crawl Space"]},
                    {"name": "location.construction.roof_construction", "type": "select", "label": "Roof Construction", "md": 6,
                     "options": ["Wood Truss", "Steel Truss", "Concrete", "Other"]},
                    {"name": "location.construction.roof_covering", "type": "select", "label": "Roof Covering", "md": 6,
                     "options": ["Asphalt Shingles", "Tar & Gravel", "Metal", "Wood Shake", "Slate/Tile", "Rubber Membrane", "Other"]},
                    {"name": "location.construction.electrical", "type": "select", "label": "Electrical System", "md": 6,
                     "options": ["Breakers", "Fuses", "Knob & Tube", "Aluminum Wiring"]},
                    {"name": "location.construction.plumbing_type", "type": "select", "label": "Plumbing", "md": 6,
                     "options": ["Copper", "PVC/Plastic", "Galvanized Steel", "Lead", "PEX"]},
                    {"name": "location.construction.heating_type", "type": "select", "label": "Primary Heating", "md": 6,
                     "options": ["Forced Air", "Hot Water", "Electric Baseboard", "Radiant", "Steam", "Geothermal", "Wood Stove"]},
                     {"name": "location.construction.fuel", "type": "select", "label": "Heating Fuel", "md": 6,
                     "options": ["Natural Gas", "Electric", "Oil", "Propane", "Wood", "Other"]}
                ]
            }
        }

        # 3. Building Updates
        updates = {
            "code": "commercial_location_updates",
            "name": "Building Updates",
            "description": "Details on recent renovations",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "fields": [
                    {"name": "location.updates.electrical_year", "type": "number", "label": "Electrical Update Year", "md": 4},
                    {"name": "location.updates.electrical_extent", "type": "text", "label": "Extent of Update", "md": 8},
                    
                    {"name": "location.updates.plumbing_year", "type": "number", "label": "Plumbing Update Year", "md": 4},
                    {"name": "location.updates.plumbing_extent", "type": "text", "label": "Extent of Update", "md": 8},
                    
                    {"name": "location.updates.heating_year", "type": "number", "label": "Heating Update Year", "md": 4},
                    {"name": "location.updates.heating_extent", "type": "text", "label": "Extent of Update", "md": 8},
                    
                    {"name": "location.updates.roof_year", "type": "number", "label": "Roof Update Year", "md": 4},
                    {"name": "location.updates.roof_extent", "type": "text", "label": "Extent of Update", "md": 8},
                ]
            }
        }

        # 4. Renovations (Planned)
        renovations = {
            "code": "commercial_location_renovations",
            "name": "Planned Renovations",
            "description": "Details on any planned renovations",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "fields": [
                    {"name": "location.renovations.will_renovate", "type": "radio", "label": "Will any renovations be undertaken?", "options": ["Yes", "No"], "cols": 12},
                    
                    {"name": "location.renovations.start_date", "type": "date", "label": "Start Date", "md": 6, 
                     "conditional": {"field": "location.renovations.will_renovate", "value": "Yes"}},
                    {"name": "location.renovations.completion_date", "type": "date", "label": "Completion Date", "md": 6,
                     "conditional": {"field": "location.renovations.will_renovate", "value": "Yes"}},
                    {"name": "location.renovations.description", "type": "textarea", "label": "Specific renovations description", "cols": 12,
                     "conditional": {"field": "location.renovations.will_renovate", "value": "Yes"}},
                    
                    {"name": "location.renovations.structural_work", "type": "radio", "label": "Will there be any structural work?", "options": ["Yes", "No"], "cols": 12,
                     "conditional": {"field": "location.renovations.will_renovate", "value": "Yes"}},
                    {"name": "location.renovations.structural_details", "type": "textarea", "label": "Details of structural work", "cols": 12,
                     "conditional": {"field": "location.renovations.structural_work", "value": "Yes"}},
                    {"name": "location.renovations.renovation_value", "type": "currency", "label": "Value of renovation", "md": 6,
                     "conditional": {"field": "location.renovations.will_renovate", "value": "Yes"}}
                ]
            }
        }

         # 5. Fire & Crime Protection
        protection = {
            "code": "commercial_location_protection",
            "name": "Fire & Crime Protection",
            "description": "Fire/Burglar alarms and protection details",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "fields": [
                    # Fire
                    {"name": "location.fire_protection.hydrants_distance", "type": "text", "label": "Distance to Fire Hydrant", "md": 6},
                    {"name": "location.fire_protection.fire_dept_distance", "type": "text", "label": "Distance to Fire Hall", "md": 6},
                    
                    {"name": "location.fire_protection.portable_extinguishers", "type": "radio", "label": "Portable Extinguishers?", "options": ["Yes", "No"], "md": 6},
                    {"name": "location.fire_protection.extinguishing_agent", "type": "text", "label": "Extinguishing Agent", "md": 6},
                    
                    {"name": "location.fire_protection.has_sprinkler", "type": "radio", "label": "Sprinkler System?", "options": ["Yes", "No"], "md": 6},
                    {"name": "location.fire_protection.sprinkler_percentage", "type": "number", "label": "% Area Sprinklered", "md": 3,
                     "conditional": {"field": "location.fire_protection.has_sprinkler", "value": "Yes"}},
                     
                    {"name": "location.fire_protection.standpipe_and_hose", "type": "radio", "label": "Standpipe & Hose?", "options": ["Yes", "No"], "md": 6},
                    {"name": "location.fire_protection.fire_alarm_type", "type": "select", "label": "Fire Alarm Type", "md": 6,
                     "options": ["None", "Local", "Monitored"]},

                     # Crime
                    {"name": "location.crime_protection.burglar_alarm_type", "type": "select", "label": "Burglar Alarm Type", "md": 6,
                     "options": ["None", "Local", "Monitored"]},
                    {"name": "location.crime_protection.safe_type", "type": "text", "label": "Safe Type", "md": 4},
                    {"name": "location.crime_protection.safe_class", "type": "text", "label": "Safe Class/Rating", "md": 4},
                    {"name": "location.crime_protection.other_protection", "type": "text", "label": "Other Protection (Bars, Cameras)", "md": 4},
                ]
            }
        }

        # 6. Occupancy & Exposures
        occupancy = {
            "code": "commercial_location_occupancy",
            "name": "Occupancy & Exposures",
            "description": "Building occupancy and surrounding exposures",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "fields": [
                    {"name": "location.occupancy.sq_ft_by_insured", "type": "number", "label": "Sq. Ft. Occupied by Insured", "md": 4},
                    {"name": "location.occupancy.occupied_as", "type": "text", "label": "Occupied As", "md": 4},
                    {"name": "location.occupancy.sq_ft_by_others", "type": "number", "label": "Sq. Ft. Occupied by Others", "md": 4},
                    
                    {"name": "location.occupancy.portion_vacant", "type": "radio", "label": "Any portion vacant?", "options": ["Yes", "No"], "cols": 12},
                    {"name": "location.occupancy.vacant_sq_ft", "type": "number", "label": "Vacant Sq. Ft.", "md": 4,
                     "conditional": {"field": "location.occupancy.portion_vacant", "value": "Yes"}},
                    {"name": "location.occupancy.vacancy_reason", "type": "text", "label": "Reason for vacancy", "md": 4,
                     "conditional": {"field": "location.occupancy.portion_vacant", "value": "Yes"}},
                     
                     # Exposures
                     {"name": "location.exposures.left_distance", "type": "text", "label": "Distance Left (ft)", "md": 3},
                     {"name": "location.exposures.left_occupancy", "type": "text", "label": "Occupancy Left", "md": 9},
                     {"name": "location.exposures.right_distance", "type": "text", "label": "Distance Right (ft)", "md": 3},
                     {"name": "location.exposures.right_occupancy", "type": "text", "label": "Occupancy Right", "md": 9},
                     {"name": "location.exposures.front_distance", "type": "text", "label": "Distance Front (ft)", "md": 3},
                     {"name": "location.exposures.front_occupancy", "type": "search", "label": "Occupancy Front", "md": 9}, # Using search as placeholder for text
                     {"name": "location.exposures.behind_distance", "type": "text", "label": "Distance Behind (ft)", "md": 3},
                     {"name": "location.exposures.behind_occupancy", "type": "text", "label": "Occupancy Behind", "md": 9},
                ]
            }
        }
        
        # 7. Other Occupants Repeater
        other_occupants = {
             "code": "commercial_location_other_occupants",
            "name": "Other Occupants Table",
            "description": "List of other building occupants",
            "section_type": "repeater",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "repeater",
                "add_button_text": "Add Occupant",
                "fields": [
                    {"name": "occupant", "type": "text", "label": "Occupant Name/Business"},
                ]
            }
        }

        sections_to_add = [address_visit, construction, updates, renovations, protection, occupancy, other_occupants]
        
        for section_data in sections_to_add:
            # Upsert
            existing = SectionLibrary.query.filter_by(code=section_data['code']).first()
            if existing:
                print(f"Updating {section_data['name']}")
                existing.name = section_data['name']
                existing.description = section_data['description']
                existing.section_type = section_data['section_type']
                existing.field_schema = section_data['field_schema']
            else:
                print(f"Creating {section_data['name']}")
                new_section = SectionLibrary(**section_data)
                db.session.add(new_section)
        
        db.session.commit()
        
        # Link to Step 5 (ApplicationComponent)
        # Assuming Step 5 ID is known or we look it up by code/name
        step5_code = "commercial_step_5_premises"
        step5 = ApplicationComponent.query.filter_by(code=step5_code).first()
        if not step5:
             # Try finding by name patterns or creating it
             print("Step 5 component not found by code, creating...")
             step5 = ApplicationComponent(
                 code=step5_code,
                 name="Location & Premises",
                 description="Building details, construction, protection, and occupancy",
                 category="core",
                 is_active=True
             )
             db.session.add(step5)
             db.session.commit()
             
        # Link sections
        print(f"Linking sections to Step 5 (ID: {step5.id})")
        
        # Clear existing links for this step to ensure clean order
        ComponentSection.query.filter_by(component_id=step5.id).delete()
        
        for idx, section_data in enumerate(sections_to_add):
            section = SectionLibrary.query.filter_by(code=section_data['code']).first()
            link = ComponentSection(
                component_id=step5.id,
                section_id=section.id,
                order_position=idx + 1,
                is_required=False
            )
            db.session.add(link)
            
        db.session.commit()
        print("Success!")

if __name__ == "__main__":
    seed_step5()

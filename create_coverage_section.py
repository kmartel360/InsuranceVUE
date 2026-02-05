"""
Create SectionLibrary entry for hardcoded Schedule of Coverage component
"""
from run import app
from models import SectionLibrary, db

def create_coverage_section():
    with app.app_context():
        # Check if it already exists
        existing = SectionLibrary.query.filter_by(code='commercial_coverage_schedule').first()
        if existing:
            print(f"Section already exists with ID {existing.id}")
            print(f"Name: {existing.name}")
            print(f"Type: {existing.section_type}")
            return
        
        # Create new hardcoded coverage section
        coverage_section = SectionLibrary(
            name='Schedule of Coverage',
            code='commercial_coverage_schedule',
            section_type='hardcoded_coverage',  # NEW TYPE
            description='Complete coverage schedule including Property, Multi-Peril, Business Interruption, Equipment Breakdown, Crime, and Liability coverage options',
            vue_component_name='Step7Coverage',
            is_active=True,
            icon='ri-shield-check-line',
            field_schema={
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
                'subsection_info': {
                    'property': {
                        'label': 'Property Coverage',
                        'description': 'Building, contents, equipment, and property-related coverages'
                    },
                    'multi_peril': {
                        'label': 'Multi-Peril Coverage',
                        'description': 'CEF, tool floater, and installation floater coverages'
                    },
                    'business_interruption': {
                        'label': 'Business Interruption',
                        'description': 'ALS and specified limit business income protection'
                    },
                    'equipment_breakdown': {
                        'label': 'Equipment Breakdown',
                        'description': 'Coverage for mechanical and electrical equipment failures'
                    },
                    'crime': {
                        'label': 'Crime Coverage',
                        'description': 'Employee dishonesty and crime-related coverages'
                    },
                    'liability': {
                        'label': 'Liability Coverage',
                        'description': 'CGL, umbrella, and additional liability coverages'
                    },
                    'cyber': {
                        'label': 'Cyber Coverage',
                        'description': 'Cyber liability and data breach coverage'
                    },
                    'legal': {
                        'label': 'Legal Expense Coverage',
                        'description': 'Legal advice and expense coverage'
                    }
                },
                'fields': []  # No dynamic fields - all hardcoded in component
            },
            placeholder_map={},  # Placeholders are managed by document generator based on field names
            default_props={}
        )
        
        db.session.add(coverage_section)
        db.session.commit()
        
        print(f"✅ Created Schedule of Coverage section with ID {coverage_section.id}")
        print(f"   Code: {coverage_section.code}")
        print(f"   Type: {coverage_section.section_type}")
        print(f"   Vue Component: {coverage_section.vue_component_name}")
        print(f"   Enabled subsections: {len(coverage_section.field_schema['enabled_subsections'])}")

if __name__ == '__main__':
    create_coverage_section()


from app import create_app, db
from models import SectionLibrary
import json

app = create_app()

def seed_address_form():
    with app.app_context():
        # Define the schema exactly as requested
        # Note: Added 'md' cols to match Step1Business layout as per "How would you render this" interpretation
        # Address: Full Width (12)
        # City: 5
        # Province: 3
        # Country: 2  <-- Swapped to match Step1Business order usually (City -> Prov -> Country -> Postal)
        # Postal: 2
        
        # Original Schema from prompt (Enriched with Layout)
        field_schema = {
            "version": "1.0",
            "type": "form_group",
            "fields": [
                {
                    "name": "mailing_address",
                    "type": "text",
                    "label": "Address",
                    "required": True,
                    "placeholder": "Street address",
                    "validation": {"min_length": 5},
                    "md": 12 # Explicit layout override
                },
                {
                    "name": "city",
                    "type": "text",
                    "label": "City",
                    "required": True,
                    "md": 5
                },
                {
                    "name": "province",
                    "type": "select",
                    "label": "Province",
                    "required": True,
                    "options": ["AB", "BC", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT"],
                    "md": 3
                },
                {
                    "name": "country",
                    "type": "text",
                    "label": "Country",
                    "required": True,
                    "default": "Canada",
                    "md": 2
                },
                {
                    "name": "postal_code",
                    "type": "text",
                    "label": "Postal Code",
                    "required": True,
                    "placeholder": "A1A 1A1",
                    "validation": {"pattern": "^[A-Z]\\d[A-Z] \\d[A-Z]\\d$"},
                    "md": 2
                }
            ]
        }

        placeholder_map = {
            "mailing_address": "{{mailing_address}}",
            "city": "{{city}}",
            "province": "{{province}}",
            "postal_code": "{{postal_code}}",
            "country": "{{country}}"
        }

        # Check existing
        existing = SectionLibrary.query.filter_by(code='commercial_mailing_address_form').first()
        
        if existing:
            print("Updating existing Mailing Address Form...")
            existing.field_schema = field_schema
            existing.placeholder_map = placeholder_map
            existing.description = "Standard mailing address capture with Canadian address validation"
            existing.name = "Mailing Address Form"
            existing.section_type = "form_group"
            existing.is_active = True
        else:
            print("Creating new Mailing Address Form...")
            new_section = SectionLibrary(
                code='commercial_mailing_address_form',
                name='Mailing Address Form',
                description='Standard mailing address capture with Canadian address validation',
                section_type='form_group',
                field_schema=field_schema,
                placeholder_map=placeholder_map,
                is_active=True
            )
            db.session.add(new_section)
        
        db.session.commit()
        print("Success! Mailing Address Form available in Component Library.")

if __name__ == '__main__':
    seed_address_form()

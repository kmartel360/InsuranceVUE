"""
Seed script to populate section_library and application_components tables
with the complete Commercial Application Wizard structure.

Based on analysis in: docs/WIZARD_STRUCTURE_ANALYSIS.md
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
from sqlalchemy import text
import json

def clear_existing_data():
    """Clear existing commercial wizard data"""
    print("Clearing existing commercial wizard data...")
    
    # Delete in order due to foreign keys
    db.session.execute(text("DELETE FROM component_sections WHERE component_id IN (SELECT id FROM application_components WHERE code LIKE 'commercial_%')"))
    db.session.execute(text("DELETE FROM application_components WHERE code LIKE 'commercial_%'"))
    db.session.execute(text("DELETE FROM section_library WHERE code LIKE 'commercial_%'"))
    
    db.session.commit()
    print("[OK] Cleared existing data")


def create_sections():
    """Create all section library entries"""
    print("\nCreating section library entries...")
    
    sections = [
        # ===== HIGH REUSABILITY SECTIONS =====
        {
            "code": "commercial_mailing_address_form",
            "name": "Mailing Address Form",
            "description": "Standard mailing address capture with Canadian address validation",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "fields": [
                    {
                        "name": "mailing_address",
                        "type": "text",
                        "label": "Address",
                        "required": True,
                        "placeholder": "Street address",
                        "validation": {"min_length": 5}
                    },
                    {
                        "name": "city",
                        "type": "text",
                        "label": "City",
                        "required": True
                    },
                    {
                        "name": "province",
                        "type": "select",
                        "label": "Province",
                        "required": True,
                        "options": ["AB", "BC", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT"]
                    },
                    {
                        "name": "postal_code",
                        "type": "text",
                        "label": "Postal Code",
                        "required": True,
                        "placeholder": "A1A 1A1",
                        "validation": {"pattern": "^[A-Z]\\d[A-Z] \\d[A-Z]\\d$"}
                    },
                    {
                        "name": "country",
                        "type": "text",
                        "label": "Country",
                        "required": True,
                        "default": "Canada"
                    }
                ]
            },
            "placeholder_map": {
                "mailing_address": "{{mailing_address}}",
                "city": "{{city}}",
                "province": "{{province}}",
                "postal_code": "{{postal_code}}",
                "country": "{{country}}"
            }
        },
        {
            "code": "commercial_physical_address_form",
            "name": "Physical Address Form",
            "description": "Physical location address for premises",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "fields": [
                    {
                        "name": "physical_address",
                        "type": "text",
                        "label": "Physical Address",
                        "required": True,
                        "placeholder": "Street address"
                    },
                    {
                        "name": "city",
                        "type": "text",
                        "label": "City",
                        "required": True
                    },
                    {
                        "name": "province",
                        "type": "select",
                        "label": "Province",
                        "required": True,
                        "options": ["AB", "BC", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT"]
                    },
                    {
                        "name": "postal_code",
                        "type": "text",
                        "label": "Postal Code",
                        "required": True,
                        "placeholder": "A1A 1A1"
                    }
                ]
            },
            "placeholder_map": {
                "physical_address": "{{location_physical_address}}",
                "city": "{{location_city}}",
                "province": "{{location_province}}",
                "postal_code": "{{location_postal_code}}"
            }
        },
        {
            "code": "commercial_contact_info",
            "name": "Contact Information",
            "description": "Phone, fax, email, website",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "fields": [
                    {
                        "name": "phone",
                        "type": "tel",
                        "label": "Phone",
                        "required": True,
                        "placeholder": "(555) 555-5555",
                        "validation": {"pattern": "^\\(\\d{3}\\) \\d{3}-\\d{4}$"}
                    },
                    {
                        "name": "fax",
                        "type": "tel",
                        "label": "Fax",
                        "required": False
                    },
                    {
                        "name": "email",
                        "type": "email",
                        "label": "Email",
                        "required": False,
                        "validation": {"format": "email"}
                    },
                    {
                        "name": "website",
                        "type": "url",
                        "label": "Website",
                        "required": False
                    }
                ]
            },
            "placeholder_map": {
                "phone": "{{phone}}",
                "fax": "{{fax}}",
                "email": "{{email}}",
                "website": "{{website}}"
            }
        },
        {
            "code": "commercial_revenue_breakdown_table",
            "name": "Revenue Breakdown Table",
            "description": "Table for entering operation types and corresponding revenue amounts",
            "section_type": "repeater",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "repeater",
                "min_rows": 1,
                "max_rows": 10,
                "default_rows": 3,
                "add_button_text": "Add Revenue Line",
                "remove_button_text": "Remove",
                "fields": [
                    {
                        "name": "operation",
                        "type": "text",
                        "label": "Operation/Classification",
                        "required": True,
                        "placeholder": "e.g., General Contracting"
                    },
                    {
                        "name": "revenue",
                        "type": "currency",
                        "label": "Annual Revenue",
                        "required": True,
                        "validation": {"min": 0},
                        "prefix": "$"
                    }
                ]
            },
            "placeholder_map": {
                "revenue_breakdown[{index}].operation": "{{revenue_line_{index}_operation}}",
                "revenue_breakdown[{index}].revenue": "{{revenue_line_{index}_amount}}"
            }
        },
        {
            "code": "commercial_claims_history",
            "name": "Claims History",
            "description": "List of previous insurance claims with date, type, amount",
            "section_type": "repeater",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "repeater",
                "min_rows": 0,
                "fields": [
                    {
                        "name": "claim_date",
                        "type": "date",
                        "label": "Date of Loss",
                        "required": True
                    },
                    {
                        "name": "claim_type",
                        "type": "select",
                        "label": "Type of Claim",
                        "required": True,
                        "options": ["Property", "Liability", "Auto", "Other"]
                    },
                    {
                        "name": "claim_amount",
                        "type": "currency",
                        "label": "Claim Amount",
                        "required": True
                    },
                    {
                        "name": "claim_description",
                        "type": "textarea",
                        "label": "Description",
                        "required": False,
                        "rows": 2
                    },
                    {
                        "name": "claim_status",
                        "type": "select",
                        "label": "Status",
                        "options": ["Open", "Closed", "Pending"]
                    }
                ]
            },
            "placeholder_map": {
                "claims[{index}].claim_date": "{{claim_{index}_date}}",
                "claims[{index}].claim_type": "{{claim_{index}_type}}",
                "claims[{index}].claim_amount": "{{claim_{index}_amount}}"
            }
        },
        
        # ===== BUSINESS INFORMATION SECTIONS =====
        {
            "code": "commercial_broker_info_basic",
            "name": "Brokerage Information Basic",
            "description": "Broker details for application header",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "fields": [
                    {
                        "name": "date",
                        "type": "date",
                        "label": "Date",
                        "required": True,
                        "default": "{{current_date}}"
                    },
                    {
                        "name": "all_risks_branch",
                        "type": "text",
                        "label": "All-Risks Branch",
                        "required": True
                    },
                    {
                        "name": "name",
                        "type": "text",
                        "label": "Broker Name",
                        "required": True
                    },
                    {
                        "name": "phone",
                        "type": "tel",
                        "label": "Phone Number",
                        "required": True
                    }
                ]
            },
            "placeholder_map": {
                "date": "{{broker_date}}",
                "all_risks_branch": "{{broker_branch}}",
                "name": "{{broker_name}}",
                "phone": "{{broker_phone}}"
            }
        },
        {
            "code": "commercial_broker_declaration",
            "name": "Broker Declaration",
            "description": "Broker attestation about knowing the applicant",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "fields": [
                    {
                        "name": "known_since_month",
                        "type": "number",
                        "label": "Known Applicant Since (Month)",
                        "required": False,
                        "validation": {"min": 1, "max": 12},
                        "placeholder": "MM"
                    },
                    {
                        "name": "known_since_year",
                        "type": "number",
                        "label": "Known Applicant Since (Year)",
                        "required": False,
                        "placeholder": "YYYY"
                    },
                    {
                        "name": "new_to_office",
                        "type": "radio",
                        "label": "New to Office?",
                        "required": False,
                        "options": ["Yes", "No"]
                    },
                    {
                        "name": "reviewed_website",
                        "type": "switch",
                        "label": "Reviewed Company Website",
                        "required": False
                    }
                ]
            },
            "placeholder_map": {
                "known_since_month": "{{broker_known_since_month}}",
                "known_since_year": "{{broker_known_since_year}}",
                "new_to_office": "{{broker_new_to_office}}",
                "reviewed_website": "{{broker_reviewed_website_checkbox}}"
            }
        },
        {
            "code": "commercial_customer_info",
            "name": "Customer Information",
            "description": "ARIB number and customer identification",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "fields": [
                    {
                        "name": "arib_number",
                        "type": "text",
                        "label": "ARIB Number",
                        "required": False
                    }
                ]
            },
            "placeholder_map": {
                "arib_number": "{{arib_number}}"
            }
        },
        {
            "code": "commercial_insured_name",
            "name": "Named Insured",
            "description": "Legal name of insured party",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "fields": [
                    {
                        "name": "name",
                        "type": "text",
                        "label": "Name of Insured",
                        "required": True,
                        "hint": "From client record"
                    }
                ]
            },
            "placeholder_map": {
                "name": "{{insured_name}}"
            }
        },
        {
            "code": "commercial_business_details",
            "name": "Business Details",
            "description": "Business name, type, establishment year, tax numbers",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "fields": [
                    {
                        "name": "operating_name",
                        "type": "text",
                        "label": "Operating Name (if different)",
                        "required": False
                    },
                    {
                        "name": "business_type",
                        "type": "select",
                        "label": "Business Type",
                        "required": True,
                        "options": ["Sole Proprietorship", "Partnership", "Corporation", "Limited Liability Company"]
                    },
                    {
                        "name": "year_established",
                        "type": "number",
                        "label": "Year Established",
                        "required": True,
                        "validation": {"min": 1800, "max": 2030}
                    },
                    {
                        "name": "cra_business_number",
                        "type": "text",
                        "label": "CRA Business Number",
                        "required": False,
                        "placeholder": "123456789RC0001"
                    }
                ]
            },
            "placeholder_map": {
                "operating_name": "{{operating_name}}",
                "business_type": "{{business_type}}",
                "year_established": "{{year_established}}",
                "cra_business_number": "{{cra_business_number}}"
            }
        },
        {
            "code": "commercial_credit_consent",
            "name": "Credit Score Consent",
            "description": "Voluntary consent to check personal credit score",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "fields": [
                    {
                        "name": "credit_score_consent",
                        "type": "switch",
                        "label": "I authorize the insurer to check my personal credit score",
                        "required": False,
                        "hint": "Select insurers offer premium discounts based on credit score"
                    }
                ]
            },
            "placeholder_map": {
                "credit_score_consent": "{{credit_score_consent_checkbox}}"
            }
        },
        {
            "code": "commercial_policy_term",
            "name": "Policy Term",
            "description": "Required policy effective and expiry dates",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "fields": [
                    {
                        "name": "effective_date",
                        "type": "date",
                        "label": "Effective Date",
                        "required": True
                    },
                    {
                        "name": "expiry_date",
                        "type": "date",
                        "label": "Expiry Date",
                        "required": True
                    }
                ]
            },
            "placeholder_map": {
                "effective_date": "{{policy_effective_date}}",
                "expiry_date": "{{policy_expiry_date}}"
            }
        },
        
        # ===== OPERATIONS SECTIONS =====
        {
            "code": "commercial_operations_description",
            "name": "Operations Description",
            "description": "Narrative description of business operations",
            "section_type": "textarea",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "fields": [
                    {
                        "name": "description",
                        "type": "textarea",
                        "label": "Describe your business operations in detail",
                        "required": True,
                        "rows": 6,
                        "hint": "Include types of work performed, typical project size, geographic area"
                    }
                ]
            },
            "placeholder_map": {
                "description": "{{operations_description}}"
            }
        },
        {
            "code": "commercial_work_distribution",
            "name": "Work Distribution",
            "description": "Percentage breakdown of new vs repair work, subcontracting",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "fields": [
                    {
                        "name": "percentage_new_work",
                        "type": "number",
                        "label": "% New Work",
                        "required": True,
                        "validation": {"min": 0, "max": 100},
                        "suffix": "%"
                    },
                    {
                        "name": "percentage_repair",
                        "type": "number",
                        "label": "% Repair/Renovation Work",
                        "required": True,
                        "validation": {"min": 0, "max": 100},
                        "suffix": "%"
                    },
                    {
                        "name": "percentage_subcontracted",
                        "type": "number",
                        "label": "% Work Subcontracted",
                        "required": True,
                        "validation": {"min": 0, "max": 100},
                        "suffix": "%"
                    }
                ]
            },
            "placeholder_map": {
                "percentage_new_work": "{{percentage_new_work}}",
                "percentage_repair": "{{percentage_repair}}",
                "percentage_subcontracted": "{{percentage_subcontracted}}"
            }
        },
        {
            "code": "commercial_subcontracting_details",
            "name": "Subcontracting Details",
            "description": "Subcontractor requirements and management",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "fields": [
                    {
                        "name": "subcontractors_certificates",
                        "type": "radio",
                        "label": "Do you obtain certificates of insurance from subcontractors?",
                        "required": True,
                        "options": ["Yes", "No"]
                    },
                    {
                        "name": "subcontractor_minimum_limit",
                        "type": "currency",
                        "label": "Minimum Liability Limit Required",
                        "required": False,
                        "conditional": {
                            "field": "subcontractors_certificates",
                            "value": "Yes"
                        }
                    },
                    {
                        "name": "subcontractor_work_type",
                        "type": "textarea",
                        "label": "What type of work do subcontractors perform?",
                        "required": False,
                        "rows": 3
                    }
                ]
            },
            "placeholder_map": {
                "subcontractors_certificates": "{{subcontractors_certificates}}",
                "subcontractor_minimum_limit": "{{subcontractor_minimum_limit}}",
                "subcontractor_work_type": "{{subcontractor_work_type}}"
            }
        },
        {
            "code": "commercial_business_experience",
            "name": "Business Experience",
            "description": "Years in business, experience in operations",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "fields": [
                    {
                        "name": "years_in_business_under_current_name",
                        "type": "number",
                        "label": "Years in Business Under Current Name",
                        "required": True,
                        "validation": {"min": 0}
                    },
                    {
                        "name": "years_experience_in_operations",
                        "type": "number",
                        "label": "Principal's Years of Experience in These Operations",
                        "required": True,
                        "validation": {"min": 0}
                    },
                    {
                        "name": "operated_under_different_name",
                        "type": "radio",
                        "label": "Have you operated under a different name?",
                        "required": False,
                        "options": ["Yes", "No"]
                    }
                ]
            },
            "placeholder_map": {
                "years_in_business_under_current_name": "{{years_in_business}}",
                "years_experience_in_operations": "{{years_experience}}",
                "operated_under_different_name": "{{operated_under_different_name}}"
            }
        },
        {
            "code": "commercial_employee_info",
            "name": "Employee Information",
            "description": "Number of employees and WSIB account",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "fields": [
                    {
                        "name": "full_time",
                        "type": "number",
                        "label": "Full-Time Employees",
                        "required": True,
                        "validation": {"min": 0}
                    },
                    {
                        "name": "part_time",
                        "type": "number",
                        "label": "Part-Time Employees",
                        "required": False,
                        "validation": {"min": 0}
                    },
                    {
                        "name": "seasonal",
                        "type": "number",
                        "label": "Seasonal Employees",
                        "required": False,
                        "validation": {"min": 0}
                    },
                    {
                        "name": "wsib_account_number",
                        "type": "text",
                        "label": "WSIB Account Number",
                        "required": False
                    }
                ]
            },
            "placeholder_map": {
                "full_time": "{{employees_full_time}}",
                "part_time": "{{employees_part_time}}",
                "seasonal": "{{employees_seasonal}}",
                "wsib_account_number": "{{wsib_account_number}}"
            }
        },
        
        # ===== INSURANCE HISTORY SECTIONS =====
        {
            "code": "commercial_current_policy",
            "name": "Current/Expiring Policy",
            "description": "Details of existing insurance policy",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "fields": [
                    {
                        "name": "policy_type",
                        "type": "select",
                        "label": "Policy Type",
                        "required": False,
                        "options": ["Commercial Property", "General Liability", "Package Policy", "Other"]
                    },
                    {
                        "name": "broker",
                        "type": "text",
                        "label": "Current Broker",
                        "required": False
                    },
                    {
                        "name": "insurer",
                        "type": "text",
                        "label": "Current Insurer",
                        "required": False
                    },
                    {
                        "name": "expiry_date",
                        "type": "date",
                        "label": "Expiry Date",
                        "required": False
                    },
                    {
                        "name": "expiring_premium",
                        "type": "currency",
                        "label": "Current Premium",
                        "required": False
                    },
                    {
                        "name": "target_premium",
                        "type": "currency",
                        "label": "Target Premium",
                        "required": False
                    },
                    {
                        "name": "renewal_offered",
                        "type": "radio",
                        "label": "Renewal Offered?",
                        "required": False,
                        "options": ["Yes", "No"]
                    }
                ]
            },
            "placeholder_map": {
                "policy_type": "{{current_policy_type}}",
                "broker": "{{current_broker}}",
                "insurer": "{{current_insurer}}",
                "expiry_date": "{{current_expiry_date}}",
                "expiring_premium": "{{expiring_premium}}",
                "target_premium": "{{target_premium}}",
                "renewal_offered": "{{renewal_offered}}"
            }
        },
        {
            "code": "commercial_insurance_status",
            "name": "Insurance Status",
            "description": "New venture, without insurance, cancellation status",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "fields": [
                    {
                        "name": "is_new_venture",
                        "type": "switch",
                        "label": "Is this a new business venture?",
                        "required": False
                    },
                    {
                        "name": "currently_without_insurance",
                        "type": "switch",
                        "label": "Currently without insurance?",
                        "required": False
                    },
                    {
                        "name": "insurance_cancelled",
                        "type": "switch",
                        "label": "Has insurance ever been cancelled or non-renewed?",
                        "required": False
                    },
                    {
                        "name": "cancellation_reason",
                        "type": "textarea",
                        "label": "If yes, please explain",
                        "required": False,
                        "rows": 3,
                        "conditional": {
                            "field": "insurance_cancelled",
                            "value": True
                        }
                    }
                ]
            },
            "placeholder_map": {
                "is_new_venture": "{{is_new_venture_checkbox}}",
                "currently_without_insurance": "{{without_insurance_checkbox}}",
                "insurance_cancelled": "{{insurance_cancelled_checkbox}}",
                "cancellation_reason": "{{cancellation_reason}}"
            }
        },
        
        # ===== OTHER EXPOSURES SECTIONS =====
        {
            "code": "commercial_high_hazard_operations",
            "name": "High-Hazard Operations Checklist",
            "description": "25+ specialized operation types requiring additional underwriting",
            "section_type": "checkbox_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "checkbox_group",
                "fields": [
                    {"name": "airport", "label": "Airport work"},
                    {"name": "alarm_system", "label": "Alarm System installation"},
                    {"name": "asbestos", "label": "Asbestos abatement"},
                    {"name": "blasting", "label": "Blasting operations"},
                    {"name": "bridge_dam", "label": "Bridge or dam construction"},
                    {"name": "caisson", "label": "Caisson work"},
                    {"name": "cranes", "label": "Cranes over 5 tons"},
                    {"name": "demolition", "label": "Demolition work"},
                    {"name": "dock", "label": "Dock/marine work"},
                    {"name": "excavation", "label": "Excavation over 15 feet"},
                    {"name": "explosives", "label": "Explosives handling"},
                    {"name": "fire_restoration", "label": "Fire/smoke restoration"},
                    {"name": "gas_oil", "label": "Gas/Oil facilities"},
                    {"name": "hot_tarring", "label": "Hot tar roofing"},
                    {"name": "land_clearing", "label": "Land clearing"},
                    {"name": "mould", "label": "Mould remediation"},
                    {"name": "pesticides", "label": "Pesticide application"},
                    {"name": "pile_driving", "label": "Pile driving"},
                    {"name": "raising_moving", "label": "Raising/moving buildings"},
                    {"name": "shoring", "label": "Shoring/underpinning"},
                    {"name": "snow_removal", "label": "Snow removal (commercial)"},
                    {"name": "sprinkler_system", "label": "Sprinkler system installation"},
                    {"name": "tunneling", "label": "Tunneling work"},
                    {"name": "underpinning", "label": "Underpinning"},
                    {"name": "welding", "label": "Welding/cutting"}
                ]
            },
            "placeholder_map": {
                "airport": "{{high_hazard_airport_checkbox}}",
                "alarm_system": "{{high_hazard_alarm_checkbox}}",
                "asbestos": "{{high_hazard_asbestos_checkbox}}",
                "blasting": "{{high_hazard_blasting_checkbox}}"
                # ... etc (all 25 operations would have checkbox mappings)
            }
        },
        {
            "code": "commercial_cross_border_work",
            "name": "Cross-Border Work",
            "description": "USA and foreign work exposure questions",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "fields": [
                    {
                        "name": "has_usa_work",
                        "type": "switch",
                        "label": "Do you perform work in the USA?",
                        "required": False
                    },
                    {
                        "name": "usa_work_percentage",
                        "type": "number",
                        "label": "% of Revenue from USA Work",
                        "required": False,
                        "suffix": "%",
                        "conditional": {"field": "has_usa_work", "value": True}
                    },
                    {
                        "name": "has_foreign_work",
                        "type": "switch",
                        "label": "Do you perform work outside USA/Canada?",
                        "required": False
                    }
                ]
            },
            "placeholder_map": {
                "has_usa_work": "{{has_usa_work_checkbox}}",
                "usa_work_percentage": "{{usa_work_percentage}}",
                "has_foreign_work": "{{has_foreign_work_checkbox}}"
            }
        },
        
        # ===== ADDITIONAL PARTIES SECTIONS =====
        {
            "code": "commercial_mortgagees_list",
            "name": "Mortgagees List",
            "description": "List of mortgage holders with interest in property",
            "section_type": "repeater",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "repeater",
                "min_rows": 0,
                "fields": [
                    {
                        "name": "name",
                        "type": "text",
                        "label": "Mortgagee Name",
                        "required": True
                    },
                    {
                        "name": "address",
                        "type": "text",
                        "label": "Address",
                        "required": True
                    },
                    {
                        "name": "account_number",
                        "type": "text",
                        "label": "Account/Loan Number",
                        "required": False
                    }
                ]
            },
            "placeholder_map": {
                "mortgagees[{index}].name": "{{mortgagee_{index}_name}}",
                "mortgagees[{index}].address": "{{mortgagee_{index}_address}}",
                "mortgagees[{index}].account_number": "{{mortgagee_{index}_account}}"
            }
        },
        
        # ===== DECLARATIONS SECTIONS =====
        {
            "code": "commercial_applicant_declarations",
            "name": "Applicant Declarations",
            "description": "Signature and attestation fields",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "fields": [
                    {
                        "name": "applicant_name_position",
                        "type": "text",
                        "label": "Applicant Name & Position",
                        "required": True,
                        "hint": "Full name and title (e.g., John Smith, President)"
                    },
                    {
                        "name": "signature_date",
                        "type": "date",
                        "label": "Date",
                        "required": True,
                        "default": "{{current_date}}"
                    }
                ]
            },
            "placeholder_map": {
                "applicant_name_position": "{{applicant_name_position}}",
                "signature_date": "{{signature_date}}"
            }
        },
        {
            "code": "commercial_broker_recommendation",
            "name": "Broker Recommendation",
            "description": "Broker's recommendation to bind or decline risk",
            "section_type": "form_group",
            "is_active": True,
            "field_schema": {
                "version": "1.0",
                "type": "form_group",
                "fields": [
                    {
                        "name": "recommend_risk",
                        "type": "radio",
                        "label": "Broker Recommendation",
                        "required": True,
                        "options": ["Recommend Risk", "Do Not Recommend Risk"]
                    },
                    {
                        "name": "recommendation_notes",
                        "type": "textarea",
                        "label": "Notes/Comments",
                        "required": False,
                        "rows": 4
                    }
                ]
            },
            "placeholder_map": {
                "recommend_risk": "{{broker_recommendation}}",
                "recommendation_notes": "{{recommendation_notes}}"
            }
        }
    ]
    
    created_sections = {}
    for section_data in sections:
        section = SectionLibrary(**section_data)
        db.session.add(section)
        db.session.flush()  # Get the ID
        created_sections[section_data['code']] = section
        print(f"  [OK] Created section: {section_data['name']}")
    
    db.session.commit()
    print(f"[OK] Created {len(sections)} sections")
    return created_sections


def create_components(sections):
    """Create all application component entries"""
    print("\nCreating application components...")
    
    components = [
        {
            "code": "commercial_business_information",
            "name": "Business Information",
            "description": "Captures broker details, insured party information, and policy term requirements",
            "order_priority": 1,
            "category": "core",
            "icon": "mdi-domain",
            "sections": [
                ("commercial_broker_info_basic", 1, True),
                ("commercial_broker_declaration", 2, False),
                ("commercial_customer_info", 3, False),
                ("commercial_insured_name", 4, True),
                ("commercial_mailing_address_form", 5, True),
                ("commercial_contact_info", 6, True),
                ("commercial_business_details", 7, True),
                ("commercial_credit_consent", 8, False),
                ("commercial_policy_term", 9, True)
            ]
        },
        {
            "code": "commercial_operations_revenue",
            "name": "Operations & Revenue",
            "description": "Captures business operations, revenue breakdown, subcontracting details, and experience",
            "order_priority": 2,
            "icon": "mdi-briefcase",
            "sections": [
                ("commercial_operations_description", 1, True),
                ("commercial_revenue_breakdown_table", 2, True),
                ("commercial_work_distribution", 3, True),
                ("commercial_subcontracting_details", 4, True),
                ("commercial_business_experience", 5, True),
                ("commercial_employee_info", 6, True)
            ]
        },
        {
            "code": "commercial_insurance_history",
            "name": "Insurance History",
            "description": "Captures current policy details, other insurance, claims history, and insurance status",
            "order_priority": 3,
            "icon": "mdi-history",
            "sections": [
                ("commercial_current_policy", 1, False),
                ("commercial_claims_history", 2, True),
                ("commercial_insurance_status", 3, True)
            ]
        },
        {
            "code": "commercial_other_exposures",
            "name": "Other Exposures",
            "description": "Captures high-hazard operations, cross-border work, design exposure, and XCU work",
            "order_priority": 4,
            "icon": "mdi-alert",
            "sections": [
                ("commercial_high_hazard_operations", 1, True),
                ("commercial_cross_border_work", 2, True)
            ]
        },
        {
            "code": "commercial_location_premises",
            "name": "Location & Premises",
            "description": "Captures property location, construction details, fire/crime protection, occupancy, and renovations",
            "order_priority": 5,
            "icon": "mdi-home-city",
            "sections": [
                ("commercial_physical_address_form", 1, True)
                # Note: Construction details, fire protection, etc. would be added here
                # Keeping it simple for now to match the existing structure
            ]
        },
        {
            "code": "commercial_additional_parties",
            "name": "Additional Parties",
            "description": "Captures mortgagees, loss payees, additional insureds, and tenancy information",
            "order_priority": 6,
            "icon": "mdi-account-multiple",
            "sections": [
                ("commercial_mortgagees_list", 1, False)
                # Other party lists would be added here
            ]
        },
        {
            "code": "commercial_coverage_schedule",
            "name": "Coverage Schedule",
            "description": "Captures detailed coverage selections across property, liability, crime, and specialty coverages",
            "order_priority": 7,
            "icon": "mdi-shield-check",
            "sections": [
                # Coverage sections would be added here
                # For now, placeholder to maintain structure
            ]
        },
        {
            "code": "commercial_review_declarations",
            "name": "Review & Declarations",
            "description": "Final review of all entered data and applicant signature/declarations",
            "order_priority": 8,
            "icon": "mdi-check-circle",
            "sections": [
                ("commercial_applicant_declarations", 1, True),
                ("commercial_broker_recommendation", 2, True)
            ]
        }
    ]
    
    created_components = []
    for comp_data in components:
        section_links = comp_data.pop('sections')
        
        component = ApplicationComponent(**comp_data)
        db.session.add(component)
        db.session.flush()  # Get the ID
        created_components.append(component)
        
        # Create section links
        for section_code, order_pos, is_required in section_links:
            section = sections.get(section_code)
            if section:
                link = ComponentSection(
                    component_id=component.id,
                    section_id=section.id,
                    order_position=order_pos,
                    is_required=is_required
                )
                db.session.add(link)
        
        print(f"  [OK] Created component: {comp_data['name']} with {len(section_links)} sections")
    
    db.session.commit()
    print(f"[OK] Created {len(components)} components")
    return created_components


def print_summary():
    """Print summary of created records"""
    print("\n" + "="*60)
    print("SEED SUMMARY")
    print("="*60)
    
    section_count = db.session.query(SectionLibrary).filter(
        SectionLibrary.code.like('commercial_%')
    ).count()
    
    component_count = db.session.query(ApplicationComponent).filter(
        ApplicationComponent.code.like('commercial_%')
    ).count()
    
    link_count = db.session.query(ComponentSection).join(ApplicationComponent).filter(
        ApplicationComponent.code.like('commercial_%')
    ).count()
    
    print(f"Sections Created: {section_count}")
    print(f"Components Created: {component_count}")
    print(f"Section Links Created: {link_count}")
    print("="*60)
    
    print("\nComponents and their sections:")
    components = db.session.query(ApplicationComponent).filter(
        ApplicationComponent.code.like('commercial_%')
    ).order_by(ApplicationComponent.order_priority).all()
    
    for comp in components:
        print(f"\n{comp.order_priority}. {comp.name}")
        links = db.session.query(ComponentSection).filter_by(
            component_id=comp.id
        ).order_by(ComponentSection.order_position).all()
        
        for link in links:
            section = db.session.query(SectionLibrary).get(link.section_id)
            req_marker = "*" if link.is_required else " "
            print(f"   {req_marker} {link.order_position}. {section.name} ({section.section_type})")


def main():
    """Main seed execution"""
    print("="*60)
    print("COMMERCIAL APPLICATION WIZARD SEED SCRIPT")
    print("="*60)
    
    app = create_app()
    
    with app.app_context():
        try:
            # Clear existing data
            clear_existing_data()
            
            # Create sections
            sections = create_sections()
            
            # Create components and link sections
            components = create_components(sections)
            
            # Print summary
            print_summary()
            
            print("\n[SUCCESS] Seed completed successfully!")
            
        except Exception as e:
            print(f"\n[ERROR] Error during seed: {e}")
            db.session.rollback()
            raise


if __name__ == "__main__":
    main()

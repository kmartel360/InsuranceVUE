"""Reference seed data and helper routines."""

from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import CheckConstraint
from sqlalchemy.orm import backref as sa_backref, declared_attr, validates

from app.extensions import db
from .finance import TaxCategory
from .policies import AdditionalInterest, InsuranceCompany, LineOfBusiness


# Seed data for TaxCategory
TAX_CATEGORIES_SEED = [
    {'value': '', 'label': 'None', 'category_group': None, 'display_order': 0},
    {'value': 'advertising', 'label': 'T2125 - Advertising', 'category_group': 'T2125', 'display_order': 1},
    {'value': 'meals', 'label': 'T2125 - Meals & Entertainment', 'category_group': 'T2125', 'display_order': 2},
    {'value': 'insurance', 'label': 'T2125 - Business Insurance', 'category_group': 'T2125', 'display_order': 3},
    {'value': 'interest', 'label': 'T2125 - Interest & Bank Charges', 'category_group': 'T2125', 'display_order': 4},
    {'value': 'office', 'label': 'T2125 - Office Expenses', 'category_group': 'T2125', 'display_order': 5},
    {'value': 'supplies', 'label': 'T2125 - Supplies', 'category_group': 'T2125', 'display_order': 6},
    {'value': 'telephone', 'label': 'T2125 - Telephone & Internet', 'category_group': 'T2125', 'display_order': 7},
    {'value': 'travel', 'label': 'T2125 - Travel', 'category_group': 'T2125', 'display_order': 8},
    {'value': 'utilities', 'label': 'T2125 - Utilities', 'category_group': 'T2125', 'display_order': 9},
    {'value': 'professional', 'label': 'T2125 - Professional Fees', 'category_group': 'T2125', 'display_order': 10},
    {'value': 'rent', 'label': 'T2125 - Rent', 'category_group': 'T2125', 'display_order': 11},
    {'value': 'other', 'label': 'T2125 - Other Business Expense', 'category_group': 'T2125', 'display_order': 12},
    {'value': 'vehicle_fuel', 'label': 'Business Vehicle - Fuel (Gasoline, Oil)', 'category_group': 'vehicle', 'display_order': 13},
    {'value': 'vehicle_insurance', 'label': 'Business Vehicle - Insurance', 'category_group': 'vehicle', 'display_order': 14},
    {'value': 'vehicle_license', 'label': 'Business Vehicle - License & Registration', 'category_group': 'vehicle', 'display_order': 15},
    {'value': 'vehicle_maintenance', 'label': 'Business Vehicle - Maintenance & Repairs', 'category_group': 'vehicle', 'display_order': 16},
    {'value': 'vehicle_interest', 'label': 'Business Vehicle - Interest on Vehicle Loan', 'category_group': 'vehicle', 'display_order': 17},
    {'value': 'vehicle_lease', 'label': 'Business Vehicle - Lease Payments', 'category_group': 'vehicle', 'display_order': 18},
    {'value': 'home_heat', 'label': 'Business Use of Home - Heat', 'category_group': 'home', 'display_order': 19},
    {'value': 'home_electricity', 'label': 'Business Use of Home - Electricity', 'category_group': 'home', 'display_order': 20},
    {'value': 'home_insurance', 'label': 'Business Use of Home - Insurance', 'category_group': 'home', 'display_order': 21},
    {'value': 'home_maintenance', 'label': 'Business Use of Home - Maintenance', 'category_group': 'home', 'display_order': 22},
    {'value': 'home_mortgage_interest', 'label': 'Business Use of Home - Mortgage Interest', 'category_group': 'home', 'display_order': 23},
    {'value': 'home_property_tax', 'label': 'Business Use of Home - Property Tax', 'category_group': 'home', 'display_order': 24},
    {'value': 'home_rent', 'label': 'Business Use of Home - Rent', 'category_group': 'home', 'display_order': 25},
    {'value': 'home_other', 'label': 'Business Use of Home - Other', 'category_group': 'home', 'display_order': 26},
]


def seed_tax_categories():
    """Seed tax categories if not already present."""
    if TaxCategory.query.count() == 0:
        for cat_data in TAX_CATEGORIES_SEED:
            cat = TaxCategory(**cat_data)
            db.session.add(cat)
        db.session.commit()


# Insurance companies seed list
INSURANCE_COMPANIES_SEED = [
    "Aviva",
    "Heartland",
    "Intact",
    "SGI",
    "Coachman",
    "CAA",
    "Gore Mutual",
    "Pembridge",
    "Economical Insurance",
    "Echelon",
    "Pafco",
    "Wawanesa",
    "Totten",
    "Unique Underwriting",
    "Max Insurance",
    "SWG Insurance",
    "Wynward Insurance",
    "SRIM Insurance Managers",
    "Forward Insurance",
    "Premier Marine",
    "Chutter",
    "PMU Speciality",
    "Excess Underwriting",
    "Vailo",
]


def seed_insurance_companies():
    """Insert missing insurance companies from INSURANCE_COMPANIES_SEED."""
    existing = {row.name for row in InsuranceCompany.query.with_entities(InsuranceCompany.name).all()}
    to_add = [InsuranceCompany(name=name) for name in INSURANCE_COMPANIES_SEED if name not in existing]
    if to_add:
        db.session.add_all(to_add)
        db.session.commit()


CONTACTS_SEED = [
    {
        "name": "Honda Canada Finance",
        "address1": "600-175 Commerce Valley Drive West",
        "address2": None,
        "city": "Thornhill",
        "province": "ON",
        "postal_code": "L3T7P6",
    },
    {
        "name": "Hyundai Captial Lease",
        "address1": "600-175 Commerce Valley Dr West",
        "address2": None,
        "city": "Thornhill",
        "province": "ON",
        "postal_code": "L3T7P6",
    },
    {
        "name": "Royal Bank of Canada",
        "address1": "10 York Mills Road",
        "address2": None,
        "city": "Toronto",
        "province": "ON",
        "postal_code": "M2P0A2",
    },
    {
        "name": "The Bank of Nova Scotia",
        "address1": "4715 Tahoe Blvd",
        "address2": None,
        "city": "Mississauga",
        "province": "ON",
        "postal_code": "L4W0B4",
    },
    {
        "name": "HYUNDAI CAPITAL CANADA INC",
        "address1": "601-175 COMMERCE VALLEY DR. W",
        "address2": None,
        "city": "Thornhill",
        "province": "ON",
        "postal_code": "L3T7P6",
    },
    {
        "name": "Vault Credit Corporation",
        "address1": "41 Scarsdale Road Unit 5",
        "address2": None,
        "city": "Toronto",
        "province": "ON",
        "postal_code": "M3B2R2",
    },
    {
        "name": "CIBC Auto Finance",
        "address1": "PO BOX 700 STN A",
        "address2": None,
        "city": "Toronto",
        "province": "ON",
        "postal_code": "M5W1G2",
    },
    {
        "name": "Mercedes-Benz Financial Services",
        "address1": "2680 Matheson Blvd East Suite 500",
        "address2": None,
        "city": "Mississauga",
        "province": "ON",
        "postal_code": "L4W0A5",
    },
    {
        "name": "GM Financial Canada Leasing Ltd.",
        "address1": "Box 9550 STN T CSC",
        "address2": None,
        "city": "Ottawa",
        "province": "ON",
        "postal_code": "K1G3V2",
    },
    {
        "name": "TD Auto Finance",
        "address1": "PO BOX 4086 STN A",
        "address2": None,
        "city": "Toronto",
        "province": "ON",
        "postal_code": "M5W5K3",
    },
]


def seed_contacts():
    """Insert missing contacts from CONTACTS_SEED into contacts table."""
    existing = {row.name for row in AdditionalInterest.query.with_entities(AdditionalInterest.name).all()}
    to_add = [
        AdditionalInterest(
            name=item["name"],
            address1=item["address1"],
            address2=item.get("address2"),
            city=item["city"],
            province=item["province"],
            postal_code=item["postal_code"],
        )
        for item in CONTACTS_SEED
        if item["name"] not in existing
    ]
    if to_add:
        db.session.add_all(to_add)
        db.session.commit()


LINE_OF_BUSINESS_SEED = [
    {"name": "Commercial",  "business_segment": "commercial"},
    {"name": "Auto",        "business_segment": "personal"},
    {"name": "Home",        "business_segment": "personal"},
    {"name": "Fleet",       "business_segment": "commercial"},
    {"name": "Boat",        "business_segment": "personal"},
    {"name": "Rental",      "business_segment": "personal"},
    {"name": "Garage",      "business_segment": "commercial"},
]


def seed_lines_of_business():
    """Insert missing lines of business from LINE_OF_BUSINESS_SEED.
    Also back-fills business_segment for any existing rows whose segment is NULL,
    using exact name matching first then substring fallback.
    """
    existing = {
        row.name: row
        for row in LineOfBusiness.query.all()
    }
    to_add = []
    for item in LINE_OF_BUSINESS_SEED:
        if item["name"] not in existing:
            to_add.append(LineOfBusiness(
                name=item["name"],
                business_segment=item.get("business_segment"),
            ))
        else:
            # Back-fill segment on existing rows if not yet set
            lob = existing[item["name"]]
            if lob.business_segment is None and item.get("business_segment"):
                lob.business_segment = item["business_segment"]

    # Substring fallback for any non-standard LOB names still unclassified
    _commercial_subs = ('commercial', 'fleet', 'garage', 'cgl', 'bop')
    _personal_subs = ('auto', 'home', 'boat', 'rental', 'tenant', 'life', 'travel')
    for lob in existing.values():
        if lob.business_segment is None:
            n = lob.name.lower()
            if any(s in n for s in _commercial_subs):
                lob.business_segment = 'commercial'
            elif any(s in n for s in _personal_subs):
                lob.business_segment = 'personal'

    if to_add:
        db.session.add_all(to_add)
    db.session.commit()


# Keep old name for any code that hasn't been updated yet
seed_policy_types = seed_lines_of_business

"""
Field Resolver for Template System

Dynamically resolves database fields for template rendering.
Maps template variable names to database table fields with support for nested JSON paths.
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional
from sqlalchemy import inspect
from sqlalchemy.orm import class_mapper

from app.extensions import db
from models import (
    Client, Policy, AdditionalInterest, InsuranceCompany,
    CommercialCoverage, LineOfBusiness, User,
    AutoCoverage, HomeCoverage, AccountMember, AccountMemberLink,
    AutoPolicy, AutoVehicle,
)

# Maximum number of vehicle slots exposed to templates
_MAX_VEHICLES = 8

# ── JSON field catalog (loaded once from field_catalog.json) ─────────────────
_catalog_cache: Optional[Dict[str, List[Dict[str, str]]]] = None


def _load_catalog() -> Dict[str, List[Dict[str, str]]]:
    """Load and cache the curated field catalog for JSON-backed source tables."""
    global _catalog_cache
    if _catalog_cache is None:
        catalog_path = Path(__file__).parent / 'field_catalog.json'
        with open(catalog_path, 'r', encoding='utf-8') as fh:
            data = json.load(fh)
        # Strip the comment key if present
        _catalog_cache = {k: v for k, v in data.items() if not k.startswith('_')}
    return _catalog_cache


# ── ORM field filter ─────────────────────────────────────────────────────────
# Columns that are never useful in document templates
_ORM_FIELD_BLOCKLIST: frozenset = frozenset({
    'id', 'version',
    # Timestamps
    'created_at', 'updated_at', 'deleted_at',
    'last_login', 'last_seen', 'last_activity',
    # Security / internal
    'password_hash', 'password', 'token', 'api_key',
    'session_token', 'reset_token', 'refresh_token',
    # Coverage raw JSON blobs (already expanded via catalog)
    'coverage_data', 'vehicles', 'coverages', 'endorsements', 'drivers',
    'form_data',
})


def _is_orm_field_visible(col_name: str) -> bool:
    """Return True if a column should appear in the template field picker."""
    if col_name in _ORM_FIELD_BLOCKLIST:
        return False
    # Drop all FK reference columns (e.g. client_id, policy_id)
    if col_name.endswith('_id'):
        return False
    return True


def _vehicle_row_to_legacy_dict(v) -> dict:
    """Convert an AutoVehicle row (+ its AutoVehicleCoverage rows) to the legacy
    OntarioVehicle dict shape that templates and computed fields expect."""
    covs = {c.coverage_code: c for c in v.coverages if not c.is_waived and c.superseded_in_change_log_id is None}

    def _amt(code):
        c = covs.get(code)
        return float(c.limit_amount) if c and c.limit_amount is not None else None

    def _ded(code):
        c = covs.get(code)
        return float(c.deductible) if c and c.deductible is not None else None

    if 'all_perils' in covs:
        cap_type, cap_ded = 'all_perils', _ded('all_perils')
    elif 'collision' in covs:
        cap_type, cap_ded = 'collision', _ded('collision')
    else:
        cap_type, cap_ded = 'none', None

    if 'comprehensive' in covs:
        cs_type, cs_ded = 'comprehensive', _ded('comprehensive')
    elif 'specified_perils' in covs:
        cs_type, cs_ded = 'specified_perils', _ded('specified_perils')
    else:
        cs_type, cs_ded = 'none', None

    return {
        'year': v.year,
        'make': v.make,
        'model': v.model,
        'trim': v.trim,
        'vin': v.vin,
        'plate': v.plate,
        'ownership': v.ownership,
        'purchase_date': v.purchase_date.isoformat() if v.purchase_date else '',
        'purchase_condition': v.purchase_condition,
        'km_at_purchase': v.km_at_purchase,
        'lienholder_name': v.lienholder_name,
        'lienholder_address1': v.lienholder_address,
        'lienholder_city': v.lienholder_city,
        'lienholder_province': v.lienholder_province,
        'lienholder_postal_code': v.lienholder_postal,
        'liability_limit': _amt('tpl'),
        'dcpd_deductible': _ded('dcpd'),
        'collision_all_perils_type': cap_type,
        'collision_all_perils_deductible': cap_ded,
        'comp_specified_type': cs_type,
        'comp_specified_deductible': cs_ded,
        'opcf_5a': 'opcf_5a' in covs,
        'opcf_20': 'loss_of_use' in covs,
        'opcf_20_limit': _amt('loss_of_use'),
        'opcf_23a': 'opcf_23a' in covs,
        'opcf_43': 'opcf_43' in covs,
        'opcf_43_months': _amt('opcf_43'),
        'opcf_44': 'opcf_44' in covs,
        'accident_waiver': 'accident_forgiveness' in covs,
        'minor_conviction_protection': 'conviction_protection' in covs,
    }


def vehicles_for_policy(policy_id: int) -> List[dict]:
    """Return vehicle dicts in the legacy OntarioVehicle shape for a policy.

    If the policy is linked to a new-module AutoPolicy, the relational
    AutoVehicle/AutoVehicleCoverage tables are authoritative. Otherwise fall back
    to the legacy AutoCoverage.vehicles JSON blob.
    """
    ap = AutoPolicy.query.filter_by(linked_policy_id=policy_id).first()
    if ap:
        rows = (
            ap.vehicles.filter_by(removed_date=None)
            .order_by(AutoVehicle.id)
            .all()
        )
        return [_vehicle_row_to_legacy_dict(v) for v in rows]

    ac = AutoCoverage.query.filter_by(policy_id=policy_id).first()
    return (ac.vehicles or []) if ac else []


class FieldResolver:
    """Resolves database field values for template variables."""
    
    # Map table names to SQLAlchemy models
    TABLE_MODEL_MAP = {
        'client': Client,
        'policy': Policy,
        'account_member': AccountMember,
        'contact': AdditionalInterest,
        'named_insured_contact': AdditionalInterest,
        'insurance_company': InsuranceCompany,
        'commercial_coverage': CommercialCoverage,
        'policy_type': LineOfBusiness,
        'user': User,
        'home_coverage': HomeCoverage,
        'auto_coverage': AutoCoverage,
        # Vehicle slot pseudo-tables (auto_vehicle_1 … auto_vehicle_8)
        **{f'auto_vehicle_{n}': AutoCoverage for n in range(1, _MAX_VEHICLES + 1)},
        # User-selected vehicle slots — index resolved at generation time
        **{f'auto_vehicle_selected_{n}': AutoCoverage for n in range(1, _MAX_VEHICLES + 1)},
    }

    # NOTE: JSON field lists have moved to field_catalog.json — edit that file
    # to add/remove fields without touching Python code.
    #
    # Legacy class references kept as properties for backwards compatibility.

    @classmethod
    def _catalog_fields(cls, key: str) -> List[Dict[str, str]]:
        return _load_catalog().get(key, [])

    # ── Shim kept so any code that referenced these directly still works ──
    @classmethod
    def _commercial_coverage_fields(cls) -> List[Dict[str, str]]:
        return cls._catalog_fields('commercial_coverage')

    # ─────────────────────────────────────────────────────────────────────
    # TEMPORARY: keep old attribute name for validate_mapping compat
    COMMERCIAL_COVERAGE_FIELDS = [  # will be overwritten at class-load time
        # ── Top-level ──────────────────────────────────────────────────
        {'name': 'description_of_operations', 'label': 'Description of Operations', 'type': 'String'},

        # ── Liability ──────────────────────────────────────────────────
        {'name': 'liability_data.general_aggregate',                          'label': 'Liability — General Aggregate',                           'type': 'String'},
        {'name': 'liability_data.each_occurrence',                            'label': 'Liability — Each Occurrence',                             'type': 'String'},
        {'name': 'liability_data.products_and_completed_operations_aggregate','label': 'Liability — Products & Completed Ops Aggregate',          'type': 'String'},
        {'name': 'liability_data.personal_and_advertising_injury_liability',  'label': 'Liability — Personal & Advertising Injury',               'type': 'String'},
        {'name': 'liability_data.medical_payments',                           'label': 'Liability — Medical Payments',                            'type': 'String'},
        {'name': 'liability_data.tenants_legal_liability',                    'label': 'Liability — Tenants Legal Liability',                     'type': 'String'},
        {'name': 'liability_data.non_owned_automobiles',                      'label': 'Liability — Non-Owned Automobiles',                       'type': 'String'},
        {'name': 'liability_data.hired_automobiles',                          'label': 'Liability — Hired Automobiles',                           'type': 'String'},
        {'name': 'liability_data.pollution_liability',                        'label': 'Liability — Pollution Liability Extension',               'type': 'String'},

        # ── Liability deductibles ──────────────────────────────────────
        {'name': 'additional_coverages.deductibles.each_occurrence_deductible',                               'label': 'Deductible — Each Occurrence',                                    'type': 'String'},
        {'name': 'additional_coverages.deductibles.products_and_completed_operations_aggregate_deductible',   'label': 'Deductible — Products & Completed Ops',                          'type': 'String'},
        {'name': 'additional_coverages.deductibles.personal_and_advertising_injury_liability_deductible',     'label': 'Deductible — Personal & Advertising Injury',                     'type': 'String'},
        {'name': 'additional_coverages.deductibles.tenants_legal_liability_deductible',                       'label': 'Deductible — Tenants Legal Liability',                           'type': 'String'},
        {'name': 'additional_coverages.deductibles.non_owned_automobiles_deductible',                         'label': 'Deductible — Non-Owned Automobiles',                             'type': 'String'},
        {'name': 'additional_coverages.deductibles.hired_automobiles_deductible',                             'label': 'Deductible — Hired Automobiles',                                 'type': 'String'},
        {'name': 'additional_coverages.deductibles.pollution_liability_deductible',                           'label': 'Deductible — Pollution Liability Extension',                     'type': 'String'},

        # ── Liability checkboxes ───────────────────────────────────────
        {'name': 'additional_coverages.checkboxes.chk_claims_made',                               'label': 'Checkbox — Claims Made',                                         'type': 'Boolean'},
        {'name': 'additional_coverages.checkboxes.chk_occurrence',                                'label': 'Checkbox — Occurrence',                                          'type': 'Boolean'},
        {'name': 'additional_coverages.checkboxes.chk_products_and_completed_operations_aggregate','label': 'Checkbox — Products & Completed Ops Aggregate',                 'type': 'Boolean'},
        {'name': 'additional_coverages.checkboxes.chk_personal_and_advertising_injury_liability', 'label': 'Checkbox — Personal & Advertising Injury',                      'type': 'Boolean'},
        {'name': 'additional_coverages.checkboxes.chk_medical_payments',                          'label': 'Checkbox — Medical Payments',                                   'type': 'Boolean'},
        {'name': 'additional_coverages.checkboxes.chk_tenants_legal_liability',                   'label': 'Checkbox — Tenants Legal Liability',                            'type': 'Boolean'},
        {'name': 'additional_coverages.checkboxes.chk_non_owned_automobiles',                     'label': 'Checkbox — Non-Owned Automobiles',                              'type': 'Boolean'},
        {'name': 'additional_coverages.checkboxes.chk_hired_automobiles',                         'label': 'Checkbox — Hired Automobiles',                                  'type': 'Boolean'},
        {'name': 'additional_coverages.checkboxes.chk_employers_liability',                       'label': 'Checkbox — Employers\' Liability',                              'type': 'Boolean'},
        {'name': 'additional_coverages.checkboxes.chk_cross_liability',                           'label': 'Checkbox — Cross Liability',                                    'type': 'Boolean'},
        {'name': 'additional_coverages.checkboxes.chk_waiver_of_subrogation',                     'label': 'Checkbox — Waiver of Subrogation',                              'type': 'Boolean'},
        {'name': 'additional_coverages.checkboxes.chk_productions_and_completed_operations',      'label': 'Checkbox — Productions & Completed Operations',                 'type': 'Boolean'},
        {'name': 'additional_coverages.checkboxes.chk_excess_liability',                          'label': 'Checkbox — Excess Liability',                                   'type': 'Boolean'},
        {'name': 'additional_coverages.checkboxes.chk_pollution_liability',                       'label': 'Checkbox — Pollution Liability Extension',                      'type': 'Boolean'},

        # ── Excess liability ───────────────────────────────────────────
        {'name': 'additional_coverages.excess_liability.amount',            'label': 'Excess Liability — Amount',             'type': 'String'},
        {'name': 'additional_coverages.excess_liability.policy_number',     'label': 'Excess Liability — Policy Number',      'type': 'String'},
        {'name': 'additional_coverages.excess_liability.insurance_company', 'label': 'Excess Liability — Insurance Company',  'type': 'String'},
        {'name': 'additional_coverages.excess_liability.start_date',        'label': 'Excess Liability — Effective Date',     'type': 'String'},
        {'name': 'additional_coverages.excess_liability.end_date',          'label': 'Excess Liability — Expiry Date',        'type': 'String'},

        # ── Automobile liability ───────────────────────────────────────
        {'name': 'automobile_liability_data.chk_described_automobiles',  'label': 'Auto Liability — Checkbox: Described Automobiles',   'type': 'Boolean'},
        {'name': 'automobile_liability_data.chk_all_owned_automobiles',  'label': 'Auto Liability — Checkbox: All Owned Automobiles',   'type': 'Boolean'},
        {'name': 'automobile_liability_data.chk_leased_automobiles',     'label': 'Auto Liability — Checkbox: Leased Automobiles',      'type': 'Boolean'},
        {'name': 'automobile_liability_data.insurance_company',          'label': 'Auto Liability — Insurance Company',                 'type': 'String'},
        {'name': 'automobile_liability_data.policy_number',              'label': 'Auto Liability — Policy Number',                    'type': 'String'},
        {'name': 'automobile_liability_data.effective_date',             'label': 'Auto Liability — Effective Date',                   'type': 'String'},
        {'name': 'automobile_liability_data.expiry_date',                'label': 'Auto Liability — Expiry Date',                      'type': 'String'},
        {'name': 'automobile_liability_data.bi_pd_deductible',           'label': 'Auto Liability — BI & PD Deductible',               'type': 'String'},
        {'name': 'automobile_liability_data.bi_pd_limit',                'label': 'Auto Liability — BI & PD Limit',                    'type': 'String'},

        # ── Property ───────────────────────────────────────────────────
        {'name': 'property_data.building_limit',            'label': 'Property — Building Limit',                'type': 'String'},
        {'name': 'property_data.building_deductible',       'label': 'Property — Building Deductible',           'type': 'String'},
        {'name': 'property_data.business_personal_property','label': 'Property — Business Personal Property',    'type': 'String'},
        {'name': 'property_data.bpp_deductible',            'label': 'Property — BPP Deductible',                'type': 'String'},
    ]

    # ── Home Coverage fields (see field_catalog.json) ──────────────────────
    HOME_COVERAGE_FIELDS = [  # kept for validate_mapping; populated at class-load time
        {'name': 'policy_type',                    'label': 'Policy Type (Homeowners/Tenants/Condo)',  'type': 'String'},
        {'name': 'location',                       'label': 'Risk Address / Location',                'type': 'String'},
        {'name': 'insured_name',                   'label': 'Named Insured',                          'type': 'String'},
        {'name': 'insured_dob',                    'label': 'Insured — Date of Birth',                'type': 'String'},
        {'name': 'insured_gender',                 'label': 'Insured — Gender',                       'type': 'String'},
        {'name': 'insured_occupation',             'label': 'Insured — Occupation',                   'type': 'String'},
        {'name': 'insured_retired',                'label': 'Insured — Retired (Yes/No)',              'type': 'Boolean'},
        {'name': 'co_insured_name',                'label': 'Co-Insured Name',                        'type': 'String'},
        {'name': 'co_insured_dob',                 'label': 'Co-Insured — Date of Birth',             'type': 'String'},
        {'name': 'co_insured_gender',              'label': 'Co-Insured — Gender',                    'type': 'String'},
        {'name': 'current_property_insurer',       'label': 'Current Property Insurer',               'type': 'String'},
        {'name': 'property_insured_since',         'label': 'Property Insured Since',                 'type': 'String'},
        # Coverage
        {'name': 'coverage_type',                  'label': 'Coverage Type',                          'type': 'String'},
        {'name': 'dwelling_amount',                'label': 'Dwelling Amount',                        'type': 'Numeric'},
        {'name': 'contents_amount',                'label': 'Contents Amount',                        'type': 'Numeric'},
        {'name': 'deductible',                     'label': 'Deductible',                             'type': 'Numeric'},
        {'name': 'liability_amount',               'label': 'Liability',                              'type': 'Numeric'},
        {'name': 'single_limit',                   'label': 'Single Limit (Yes/No)',                  'type': 'Boolean'},
        {'name': 'rccc_included',                  'label': 'RCCC Included (Yes/No)',                 'type': 'Boolean'},
        {'name': 'claim_free_protection',          'label': 'Claim Free Protection (Yes/No)',         'type': 'Boolean'},
        # Dwelling
        {'name': 'year_built',                     'label': 'Year Built',                             'type': 'Numeric'},
        {'name': 'structure_type',                 'label': 'Structure Type',                         'type': 'String'},
        {'name': 'construction',                   'label': 'Construction',                           'type': 'String'},
        {'name': 'total_living_area_sqft',         'label': 'Total Living Area (sq ft)',              'type': 'Numeric'},
        {'name': 'num_storeys',                    'label': 'Number of Storeys',                      'type': 'Numeric'},
        {'name': 'num_full_baths',                 'label': 'Full Baths',                             'type': 'Numeric'},
        {'name': 'num_half_baths',                 'label': 'Half Baths',                             'type': 'Numeric'},
        # Security
        {'name': 'burglar_alarm',                  'label': 'Burglar Alarm',                          'type': 'String'},
        {'name': 'fire_alarm',                     'label': 'Fire Alarm',                             'type': 'String'},
        {'name': 'dead_bolt_locks',                'label': 'Dead Bolt Locks (Yes/No)',               'type': 'Boolean'},
        {'name': 'sump_pump',                      'label': 'Sump Pump (Yes/No)',                     'type': 'Boolean'},
        {'name': 'backflow_valve',                 'label': 'Backflow Valve',                         'type': 'String'},
        # Water coverages
        {'name': 'sewer_backup_amount',            'label': 'Sewer Backup — Amount',                 'type': 'Numeric'},
        {'name': 'sewer_backup_deductible',        'label': 'Sewer Backup — Deductible',             'type': 'Numeric'},
        {'name': 'overland_water_amount',          'label': 'Overland Water — Amount',               'type': 'Numeric'},
        {'name': 'overland_water_deductible',      'label': 'Overland Water — Deductible',           'type': 'Numeric'},
        {'name': 'ground_water_amount',            'label': 'Ground Water — Amount',                 'type': 'Numeric'},
        {'name': 'ground_water_deductible',        'label': 'Ground Water — Deductible',             'type': 'Numeric'},
        {'name': 'above_ground_water_amount',      'label': 'Above-Ground Water — Amount',           'type': 'Numeric'},
        {'name': 'above_ground_water_deductible',  'label': 'Above-Ground Water — Deductible',       'type': 'Numeric'},
        # Carrier quote
        {'name': 'quoted_carrier',                 'label': 'Quoted Carrier',                        'type': 'String'},
        {'name': 'quoted_annual_premium',          'label': 'Quoted Annual Premium',                 'type': 'Numeric'},
        {'name': 'quoted_tax_amount',              'label': 'Quoted Tax',                            'type': 'Numeric'},
        {'name': 'quoted_total_premium',           'label': 'Quoted Total Premium',                  'type': 'Numeric'},
    ]

    # ── Auto Vehicle fields (see field_catalog.json) ──────────────────────────
    AUTO_VEHICLE_FIELDS = [  # kept for validate_mapping; populated at class-load time
        {'name': 'year',                              'label': 'Vehicle — Year',                          'type': 'Numeric'},
        {'name': 'make',                              'label': 'Vehicle — Make',                          'type': 'String'},
        {'name': 'model',                             'label': 'Vehicle — Model',                         'type': 'String'},
        {'name': 'vin',                               'label': 'Vehicle — VIN',                           'type': 'String'},
        {'name': 'year_make_model',                   'label': 'Vehicle — Year Make Model',               'type': 'String'},
        {'name': 'ownership',                         'label': 'Vehicle — Ownership',                     'type': 'String'},
        {'name': 'purchase_date',                     'label': 'Vehicle — Purchase Date',                 'type': 'String'},
        {'name': 'purchase_condition',                'label': 'Vehicle — Purchase Condition',            'type': 'String'},
        {'name': 'km_at_purchase',                    'label': 'Vehicle — KM at Purchase',                'type': 'Numeric'},
        {'name': 'lienholder_name',                   'label': 'Vehicle — Lienholder Name',               'type': 'String'},
        {'name': 'lienholder_address1',               'label': 'Vehicle — Lienholder Address',            'type': 'String'},
        {'name': 'lienholder_city',                   'label': 'Vehicle — Lienholder City',               'type': 'String'},
        {'name': 'lienholder_province',               'label': 'Vehicle — Lienholder Province',           'type': 'String'},
        {'name': 'lienholder_postal_code',            'label': 'Vehicle — Lienholder Postal Code',        'type': 'String'},
        # Coverages
        {'name': 'liability_limit',                   'label': 'Vehicle — Liability Limit',               'type': 'Numeric'},
        {'name': 'dcpd_deductible',                   'label': 'Vehicle — DCPD Deductible',               'type': 'String'},
        {'name': 'collision_all_perils_type',         'label': 'Vehicle — Collision/All Perils Type',     'type': 'String'},
        {'name': 'collision_all_perils_deductible',   'label': 'Vehicle — Collision Deductible',          'type': 'Numeric'},
        {'name': 'comp_specified_type',               'label': 'Vehicle — Comp/Specified Type',           'type': 'String'},
        {'name': 'comp_specified_deductible',         'label': 'Vehicle — Comp Deductible',               'type': 'Numeric'},
        # Endorsements
        {'name': 'opcf_5a',                           'label': 'Vehicle — OPCF 5a',                       'type': 'Boolean'},
        {'name': 'opcf_20',                           'label': 'Vehicle — OPCF 20',                       'type': 'Boolean'},
        {'name': 'opcf_20_limit',                     'label': 'Vehicle — OPCF 20 Limit',                 'type': 'Numeric'},
        {'name': 'opcf_23a',                          'label': 'Vehicle — OPCF 23a',                      'type': 'Boolean'},
        {'name': 'opcf_43',                           'label': 'Vehicle — OPCF 43',                       'type': 'Boolean'},
        {'name': 'opcf_43_months',                    'label': 'Vehicle — OPCF 43 Months',                'type': 'Numeric'},
        {'name': 'opcf_44',                           'label': 'Vehicle — OPCF 44',                       'type': 'Boolean'},
        {'name': 'accident_waiver',                   'label': 'Vehicle — Accident Waiver',               'type': 'Boolean'},
        {'name': 'minor_conviction_protection',       'label': 'Vehicle — Minor Conviction Protection',   'type': 'Boolean'},
    ]

    @staticmethod
    def resolve(table_name: str, 
                field_path: str, 
                client_code: Optional[str] = None,
                policy_id: Optional[int] = None,
                certificate_holder_id: Optional[int] = None,
                named_insured_id: Optional[int] = None,
                selected_vehicle_indices: Optional[List[int]] = None) -> Any:
        """
        Resolve a database field value.
        
        Args:
            table_name: Name of the database table/model
            field_path: Field name or JSON path (e.g., "name" or "liability_data.general_aggregate")
            client_code: Client customer code for querying
            policy_id: Policy ID for querying
            certificate_holder_id: Contact ID for certificate holder (optional)
            named_insured_id: Contact ID for named insured (optional)
            
        Returns:
            Field value or empty string if not found
            
        Raises:
            ValueError: If table/field invalid or required params missing
        """
        # Validate table exists
        if table_name not in FieldResolver.TABLE_MODEL_MAP:
            raise ValueError(f"Unknown table: {table_name}")
        
        model = FieldResolver.TABLE_MODEL_MAP[table_name]
        
        # Build query based on table
        query = None
        
        if table_name == 'client':
            if not client_code:
                raise ValueError("client_code required to resolve client fields")
            query = model.query.filter_by(customer_code=client_code).first()
            
        elif table_name == 'policy':
            if not policy_id:
                raise ValueError("policy_id required to resolve policy fields")
            query = model.query.get(policy_id)

        # --- Virtual computed fields (not SQLAlchemy columns) ---
        if table_name == 'policy' and field_path == 'named_insureds_display' and query:
            insureds = getattr(query, 'policy_insureds', None) or []
            names = []
            for pi in insureds:
                m = pi.member
                if not m:
                    continue
                if m.company_name:
                    name = (m.company_name or '').strip()
                else:
                    first = (m.first_name or '').strip()
                    last  = (m.last_name  or '').strip()
                    name  = f"{first}{' ' + last if last else ''}".strip()
                if name:
                    names.append(name)
            return ' & '.join(names)
            
        elif table_name == 'account_member':
            # Resolve from an AccountMember (named insured or entity member).
            # named_insured_id is the AccountMember.id to use.
            # For address fields: prefer the member's own primary address; fall back
            # to the entity member's address on the same account; finally use Client.
            member = AccountMember.query.get(named_insured_id) if named_insured_id else None
            if not member and client_code:
                # No explicit member — use primary member for personal, entity for commercial
                # (account/member associations now live in AccountMemberLink; a
                # member is an "entity" based on having a company_name, which is
                # a member-identity fact, not an account-scoped role).
                links = (
                    AccountMemberLink.query
                    .filter_by(customer_code=client_code)
                    .filter(AccountMemberLink.end_date.is_(None))
                    .order_by(AccountMemberLink.is_primary.desc(), AccountMemberLink.created_at)
                    .all()
                )
                members = [AccountMember.query.get(l.member_id) for l in links]
                members = [m for m in members if m]
                member = next((m for m in members if m.company_name), None) \
                         or next((m for m, l in zip(members, links) if l.is_primary), None) \
                         or (members[0] if members else None)
            if not member:
                return ''

            # Compute a primary address dict from the member's addresses JSON
            def _primary_addr(m):
                addrs = m.addresses or []
                return next((a for a in addrs if a.get('is_primary')), addrs[0] if addrs else None)

            addr = _primary_addr(member)

            # For commercial accounts: if member has no address, fall back to entity member
            if not addr and client_code:
                entity_link = (
                    AccountMemberLink.query
                    .filter_by(customer_code=client_code, member_type='entity')
                    .filter(AccountMemberLink.end_date.is_(None))
                    .first()
                )
                entity = AccountMember.query.get(entity_link.member_id) if entity_link else None
                if entity and entity.id != member.id:
                    addr = _primary_addr(entity)

            # Final fallback: Client flat address columns
            client_obj = Client.query.filter_by(customer_code=client_code).first() if client_code else None

            # Computed convenience fields for address
            if field_path == 'full_name':
                if member.company_name:
                    return (member.company_name or '').strip()
                fn = (member.first_name or '').strip()
                ln = (member.last_name or '').strip()
                return f"{fn} {ln}".strip() if ln else fn
            if field_path == 'mailing_address':
                if addr:
                    return addr.get('address1') or addr.get('address2') or ''
                return (client_obj.address1 or client_obj.address or '') if client_obj else ''
            if field_path == 'city':
                if addr:
                    return addr.get('city', '')
                return (client_obj.city or '') if client_obj else ''
            if field_path == 'province':
                if addr:
                    return addr.get('province', '')
                return (client_obj.province or '') if client_obj else ''
            if field_path == 'postal_code':
                if addr:
                    return addr.get('postal_code', '')
                return (client_obj.postal_code or '') if client_obj else ''
            if field_path == 'address2':
                return (addr.get('address2') or '') if addr else ''

            # Plain model fields (first_name, last_name, company_name, dob, notes, etc.)
            return getattr(member, field_path, '') or ''

        elif table_name == 'contact':
            # Certificate holder contact: use certificate_holder_id if provided,
            # otherwise fall back to the policy's primary contact.
            if certificate_holder_id:
                query = model.query.get(certificate_holder_id)
            elif policy_id:
                policy = Policy.query.get(policy_id)
                if policy and policy.contact_id:
                    query = model.query.get(policy.contact_id)
            else:
                raise ValueError("Either certificate_holder_id or policy_id required to resolve contact fields")

        elif table_name == 'named_insured_contact':
            # Named insured contact: use named_insured_id if provided,
            # otherwise fall back to the policy's primary contact.
            if named_insured_id:
                query = model.query.get(named_insured_id)
            elif policy_id:
                policy = Policy.query.get(policy_id)
                if policy and policy.contact_id:
                    query = model.query.get(policy.contact_id)
            else:
                raise ValueError("Either named_insured_id or policy_id required to resolve named insured fields")
                
        elif table_name == 'insurance_company':
            if not policy_id:
                raise ValueError("policy_id required to resolve insurance_company fields")
            # Get insurance company through policy
            policy = Policy.query.get(policy_id)
            if policy and policy.insurance_company_id:
                query = model.query.get(policy.insurance_company_id)
                
        elif table_name == 'commercial_coverage':
            if not policy_id:
                raise ValueError("policy_id required to resolve commercial_coverage fields")
            query = model.query.filter_by(policy_id=policy_id).first()
            
        elif table_name == 'policy_type':
            if not policy_id:
                raise ValueError("policy_id required to resolve policy_type fields")
            policy = Policy.query.get(policy_id)
            if policy and policy.line_of_business_id:
                query = model.query.get(policy.line_of_business_id)

        elif table_name == 'home_coverage':
            if not policy_id:
                raise ValueError("policy_id required to resolve home_coverage fields")
            hc = HomeCoverage.query.filter_by(policy_id=policy_id).first()
            if not hc or not hc.coverage_data:
                return ""
            # Resolve directly from the coverage_data JSON dict
            return FieldResolver._resolve_from_dict(hc.coverage_data, field_path)

        elif table_name == 'auto_coverage':
            if not policy_id:
                raise ValueError("policy_id required to resolve auto_coverage fields")
            ac = AutoCoverage.query.filter_by(policy_id=policy_id).first()
            if not ac:
                return ""
            return FieldResolver._get_nested_value(ac, field_path)

        elif table_name.startswith('auto_vehicle_selected_'):
            # Slot is the user's selection order (1-based), resolved via selected_vehicle_indices
            if not policy_id:
                raise ValueError("policy_id required to resolve auto_vehicle_selected fields")
            slot = int(table_name.split('_')[-1]) - 1   # 0-based selection slot
            indices = selected_vehicle_indices or []
            if slot >= len(indices):
                return ""
            vehicle_idx = indices[slot]              # actual 0-based index into vehicles array
            vehicles = vehicles_for_policy(policy_id)
            if vehicle_idx >= len(vehicles):
                return ""
            v = vehicles[vehicle_idx]
            if field_path == 'year_make_model':
                return ' '.join(str(x) for x in [v.get('year', ''), v.get('make', ''), v.get('model', '')] if x)
            if field_path == 'endorsements_summary':
                return FieldResolver._compute_endorsements_summary(v)
            if field_path == 'loss_damage_summary':
                return FieldResolver._compute_loss_damage_summary(v)
            if field_path == 'loss_or_damage':
                return FieldResolver._compute_loss_or_damage(v)
            if field_path.endswith('_display'):
                return FieldResolver._compute_endorsement_display(v, field_path[:-8])
            if field_path.endswith('_formatted'):
                return FieldResolver._compute_vehicle_formatted(v, field_path)
            if field_path.startswith('flag_'):
                return FieldResolver._compute_vehicle_flag(v, field_path)
            return FieldResolver._resolve_from_dict(v, field_path)

        elif table_name.startswith('auto_vehicle_'):
            if not policy_id:
                raise ValueError("policy_id required to resolve auto_vehicle fields")
            slot = int(table_name.split('_')[-1]) - 1   # 0-based index
            vehicles = vehicles_for_policy(policy_id)
            if slot >= len(vehicles):
                return ""
            v = vehicles[slot]
            # Computed convenience field
            if field_path == 'year_make_model':
                return ' '.join(str(x) for x in [v.get('year', ''), v.get('make', ''), v.get('model', '')] if x)
            if field_path == 'endorsements_summary':
                return FieldResolver._compute_endorsements_summary(v)
            if field_path == 'loss_damage_summary':
                return FieldResolver._compute_loss_damage_summary(v)
            if field_path == 'loss_or_damage':
                return FieldResolver._compute_loss_or_damage(v)
            if field_path.endswith('_display'):
                return FieldResolver._compute_endorsement_display(v, field_path[:-8])
            if field_path.endswith('_formatted'):
                return FieldResolver._compute_vehicle_formatted(v, field_path)
            if field_path.startswith('flag_'):
                return FieldResolver._compute_vehicle_flag(v, field_path)
            return FieldResolver._resolve_from_dict(v, field_path)

        # If no object found, return empty string
        if not query:
            return ""
        
        # Resolve field (supports nested JSON paths)
        return FieldResolver._get_nested_value(query, field_path)
    
    @staticmethod
    def _resolve_from_dict(data: dict, field_path: str) -> Any:
        """Resolve a dot-path from a plain dict (e.g. coverage_data JSON)."""
        parts = field_path.split('.')
        value = data
        for part in parts:
            if not isinstance(value, dict):
                return ""
            value = value.get(part)
            if value is None:
                return ""
        if isinstance(value, bool):
            return 'Yes' if value else 'No'
        if value is None:
            return ""
        return value

    @staticmethod
    def _compute_endorsements_summary(v: dict) -> str:
        """Return a newline-separated list of all selected endorsements with formatted values.

        Template usage: map a variable to ``endorsements_summary`` — the resolved value
        is a multi-line string ready to drop into a Word paragraph placeholder.

        Example output (vehicle with OPCF 20 at $1,500 and OPCF 43 for 36 months)::

            OPCF 20 \u2013 Loss of Use ($1,500)
            OPCF 43 \u2013 Limited Waiver of Depreciation (36 months)
        """
        lines = []
        if v.get('opcf_5a'):
            lines.append('OPCF 5A \u2013 Permission to Rent or Lease')
        if v.get('opcf_23a'):
            lines.append('OPCF 23A \u2013 Lienholder Protection')
        if v.get('opcf_43'):
            months = v.get('opcf_43_months')
            suffix = f' ({int(months)} months)' if months else ''
            lines.append(f'OPCF 43 \u2013 Limited Waiver of Depreciation{suffix}')
        if v.get('opcf_44'):
            lines.append('OPCF 44 \u2013 Family Protection Coverage')
        return '\n'.join(lines)

    @staticmethod
    def _compute_endorsement_display(v: dict, key: str) -> str:
        """Return a formatted display string for one endorsement, or '' if not selected.

        ``key`` is the raw field name without the ``_display`` suffix, e.g. ``opcf_20``.
        Unknown keys return an empty string so unrecognised ``*_display`` lookups are safe.
        """
        if key == 'opcf_5a':
            return 'OPCF 5A \u2013 Permission to Rent or Lease' if v.get('opcf_5a') else ''
        if key == 'opcf_20':
            if not v.get('opcf_20'):
                return ''
            limit = v.get('opcf_20_limit')
            return (f'OPCF 20 \u2013 Loss of Use (${int(limit):,})'
                    if limit else 'OPCF 20 \u2013 Loss of Use')
        if key == 'opcf_23a':
            return ('OPCF 23A \u2013 Lienholder Protection'
                    if v.get('opcf_23a') else '')
        if key == 'opcf_43':
            if not v.get('opcf_43'):
                return ''
            months = v.get('opcf_43_months')
            return (f'OPCF 43 \u2013 Limited Waiver of Depreciation ({int(months)} months)'
                    if months else 'OPCF 43 \u2013 Limited Waiver of Depreciation')
        if key == 'opcf_44':
            return 'OPCF 44 \u2013 Family Protection Coverage' if v.get('opcf_44') else ''
        if key == 'accident_waiver':
            return 'Accident Waiver / Forgiveness' if v.get('accident_waiver') else ''
        if key == 'minor_conviction_protection':
            return 'Minor Conviction Protection' if v.get('minor_conviction_protection') else ''
        # Coverage display fields
        if key == 'collision':
            ctype = v.get('collision_all_perils_type')
            ded = v.get('collision_all_perils_deductible')
            if ctype == 'all_perils':
                return f'All Perils \u2014 ${int(ded):,} deductible' if ded else 'All Perils'
            if ctype == 'collision':
                return f'Collision \u2014 ${int(ded):,} deductible' if ded else 'Collision'
            if ctype == 'none':
                return 'Declined'
            return ''
        if key == 'comp':
            ctype = v.get('collision_all_perils_type')
            stype = v.get('comp_specified_type')
            sded = v.get('comp_specified_deductible')
            if ctype == 'all_perils':
                return 'Included with All Perils'
            if stype == 'comprehensive':
                return f'Comprehensive \u2014 ${int(sded):,} deductible' if sded else 'Comprehensive'
            if stype == 'specified_perils':
                return f'Specified Perils \u2014 ${int(sded):,} deductible' if sded else 'Specified Perils'
            if stype == 'none':
                return 'Declined'
            return ''
        return ''

    @staticmethod
    def _compute_loss_or_damage(v: dict) -> str:
        """Return a newline-separated Loss or Damage description for a template placeholder.

        Examples::

            All Perils \u2014 $1,000 Deductible

            Collision \u2014 $500 Deductible
            Comprehensive \u2014 $500 Deductible

            Collision \u2014 $500 Deductible
            Specified Perils \u2014 $1,000 Deductible
        """
        ctype = v.get('collision_all_perils_type')
        ded = v.get('collision_all_perils_deductible')
        stype = v.get('comp_specified_type')
        sded = v.get('comp_specified_deductible')

        if ctype == 'all_perils':
            return f'All Perils \u2014 ${int(ded):,} Deductible' if ded else 'All Perils'

        lines = []
        if ctype == 'collision':
            lines.append(f'Collision \u2014 ${int(ded):,} Deductible' if ded else 'Collision')
        if stype == 'comprehensive':
            lines.append(f'Comprehensive \u2014 ${int(sded):,} Deductible' if sded else 'Comprehensive')
        elif stype == 'specified_perils':
            lines.append(f'Specified Perils \u2014 ${int(sded):,} Deductible' if sded else 'Specified Perils')
        return '\n'.join(lines)

    @staticmethod
    def _compute_loss_damage_summary(v: dict) -> str:
        """Return a one-line Loss & Damage summary combining collision and comp/specified coverage.

        Examples::

            All Perils $500 \u00b7 Comprehensive included
            Collision $1,000 \u00b7 Comprehensive $500
            Collision $500 \u00b7 Specified Perils $1,000
        """
        ctype = v.get('collision_all_perils_type')
        ded = v.get('collision_all_perils_deductible')
        stype = v.get('comp_specified_type')
        sded = v.get('comp_specified_deductible')
        parts = []
        if ctype == 'all_perils':
            parts.append(f'All Perils ${int(ded):,}' if ded else 'All Perils')
            parts.append('Comprehensive included')
        else:
            if ctype == 'collision':
                parts.append(f'Collision ${int(ded):,}' if ded else 'Collision')
            elif ctype == 'none':
                parts.append('Collision declined')
            if stype == 'comprehensive':
                parts.append(f'Comprehensive ${int(sded):,}' if sded else 'Comprehensive')
            elif stype == 'specified_perils':
                parts.append(f'Specified Perils ${int(sded):,}' if sded else 'Specified Perils')
            elif stype == 'none':
                parts.append('Comp. declined')
        return ' \u00b7 '.join(parts)

    @staticmethod
    def _compute_vehicle_formatted(v: dict, field_path: str) -> str:
        """Return a formatted dollar amount for a deductible field, or '' if not applicable.

        Recognised field paths: ``collision_deductible_formatted``, ``comp_deductible_formatted``.
        """
        key = field_path[:-10]  # strip '_formatted' (10 chars)
        if key == 'collision_deductible':
            if v.get('collision_all_perils_type') in ('all_perils', 'collision'):
                ded = v.get('collision_all_perils_deductible')
                return f'${int(ded):,}' if ded else ''
            return ''
        if key == 'comp_deductible':
            if v.get('collision_all_perils_type') == 'all_perils':
                return 'Included'
            stype = v.get('comp_specified_type')
            if stype in ('comprehensive', 'specified_perils'):
                ded = v.get('comp_specified_deductible')
                return f'${int(ded):,}' if ded else ''
            return ''
        return ''

    @staticmethod
    def _compute_vehicle_flag(v: dict, field_path: str) -> bool:
        """Return a boolean flag for a coverage type.

        When mapped to a template variable named ``chk_*`` in a docx template, the
        template service will render the value as \u2612 (checked) or \u2610 (unchecked).

        Recognised paths: ``flag_all_perils``, ``flag_collision``, ``flag_collision_declined``,
        ``flag_comprehensive``, ``flag_specified_perils``, ``flag_comp_declined``.
        """
        ctype = v.get('collision_all_perils_type')
        stype = v.get('comp_specified_type')
        if field_path == 'flag_all_perils':
            return ctype == 'all_perils'
        if field_path == 'flag_collision':
            return ctype == 'collision'
        if field_path == 'flag_collision_declined':
            return ctype == 'none'
        if field_path == 'flag_comprehensive':
            return ctype == 'all_perils' or stype == 'comprehensive'
        if field_path == 'flag_specified_perils':
            return stype == 'specified_perils'
        if field_path == 'flag_comp_declined':
            return ctype != 'all_perils' and stype == 'none'
        return False

    @staticmethod
    def _get_nested_value(obj: Any, field_path: str) -> Any:
        """
        Get value from object supporting nested paths.
        
        Args:
            obj: Database model instance
            field_path: Field name or path (e.g., "name" or "liability_data.general_aggregate")
            
        Returns:
            Field value or empty string if not found
        """
        import json
        
        parts = field_path.split('.')
        value = obj
        
        for part in parts:
            if value is None:
                return ""
            
            # Try to get as object attribute
            if hasattr(value, part):
                value = getattr(value, part)
            # Try to navigate dict (for JSON columns returned as dicts)
            elif isinstance(value, dict):
                value = value.get(part, "")
            # Try to parse as JSON string and navigate
            elif isinstance(value, str):
                try:
                    json_data = json.loads(value)
                    value = json_data.get(part, "")
                except (json.JSONDecodeError, AttributeError):
                    return ""
            else:
                return ""
        
        # Format return value
        if value is None:
            return ""
        elif isinstance(value, (int, float, str)):
            return value
        elif hasattr(value, 'isoformat'):  # Date/datetime
            return value.isoformat()
        else:
            return str(value)
    
    @staticmethod
    def get_available_tables() -> List[Dict[str, str]]:
        """
        Get list of available tables for field mapping.
        
        Returns:
            List of dictionaries with table name and description
        """
        return [
            {
                'name': 'client',
                'label': 'Client',
                'description': 'Client information (name, address, contact details)',
                'requires': ['client_code']
            },
            {
                'name': 'policy',
                'label': 'Policy',
                'description': 'Policy details (number, dates, premium)',
                'requires': ['policy_id']
            },
            {
                'name': 'contact',
                'label': 'Certificate Holder Contact',
                'description': 'Certificate holder contact (or policy primary contact as fallback)',
                'requires': ['policy_id']
            },
            {
                'name': 'named_insured_contact',
                'label': 'Named Insured Contact',
                'description': 'Named insured contact (or policy primary contact as fallback)',
                'requires': ['policy_id']
            },
            {
                'name': 'insurance_company',
                'label': 'Insurance Company',
                'description': 'Insurer details',
                'requires': ['policy_id']
            },
            {
                'name': 'commercial_coverage',
                'label': 'Commercial Coverage',
                'description': 'Commercial insurance coverage details',
                'requires': ['policy_id']
            },
            {
                'name': 'policy_type',
                'label': 'Policy Type / Line of Business',
                'description': 'Type of insurance policy',
                'requires': ['policy_id']
            },
            {
                'name': 'home_coverage',
                'label': 'Home Coverage',
                'description': 'Home / Tenants / Condo coverage details',
                'requires': ['policy_id']
            },
            {
                'name': 'auto_coverage',
                'label': 'Auto Coverage',
                'description': 'Auto policy-level fields (not vehicle-specific)',
                'requires': ['policy_id']
            },
            *[
                {
                    'name': f'auto_vehicle_{n}',
                    'label': f'Auto Vehicle #{n} (position)',
                    'description': f'Vehicle at position {n} in the auto coverage list',
                    'requires': ['policy_id']
                }
                for n in range(1, _MAX_VEHICLES + 1)
            ],
            *[
                {
                    'name': f'auto_vehicle_selected_{n}',
                    'label': f'Selected Vehicle #{n}',
                    'description': f'The {["1st","2nd","3rd","4th","5th","6th","7th","8th"][n-1]} vehicle chosen at generation time',
                    'requires': ['policy_id']
                }
                for n in range(1, _MAX_VEHICLES + 1)
            ],
        ]
    
    @staticmethod
    def get_table_fields(table_name: str) -> List[Dict[str, Any]]:
        """
        Get list of fields for a specific table.
        
        Args:
            table_name: Name of the table
            
        Returns:
            List of dictionaries with field information
            
        Raises:
            ValueError: If table not found
        """
        if table_name not in FieldResolver.TABLE_MODEL_MAP:
            raise ValueError(f"Unknown table: {table_name}")

        catalog = _load_catalog()

        # JSON-backed tables — return curated fields from field_catalog.json
        if table_name == 'commercial_coverage':
            return [{**f, 'nullable': True, 'is_json': True} for f in catalog.get('commercial_coverage', [])]

        if table_name == 'home_coverage':
            return [{**f, 'nullable': True, 'is_json': True} for f in catalog.get('home_coverage', [])]

        if table_name.startswith('auto_vehicle_selected_') or table_name.startswith('auto_vehicle_'):
            return [{**f, 'nullable': True, 'is_json': True} for f in catalog.get('auto_vehicle', [])]

        # ORM-backed tables — introspect columns, filter noise
        model = FieldResolver.TABLE_MODEL_MAP[table_name]
        mapper = class_mapper(model)

        fields = []
        for column in mapper.columns:
            if not _is_orm_field_visible(column.name):
                continue
            fields.append({
                'name': column.name,
                'label': column.name.replace('_', ' ').title(),
                'type': str(column.type),
                'nullable': column.nullable,
                'is_json': False,  # expanded JSON blobs are in the catalog
            })

        # Relationships are never directly usable in templates — omitted.

        # Append virtual/computed fields that aren’t SQLAlchemy columns
        if table_name == 'policy':
            fields.append({
                'name': 'named_insureds_display',
                'label': 'Named Insureds (display string)',
                'type': 'String',
                'nullable': True,
                'is_json': False,
            })

        return sorted(fields, key=lambda x: x['name'])
    
    @staticmethod
    def validate_mapping(table_name: str, field_path: str) -> tuple[bool, Optional[str]]:
        """
        Validate if a field mapping is valid.
        
        Args:
            table_name: Name of the table
            field_path: Field path to validate
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        # Check table exists
        if table_name not in FieldResolver.TABLE_MODEL_MAP:
            return False, f"Unknown table: {table_name}"

        catalog = _load_catalog()

        # JSON-backed tables: validate against the catalog
        if table_name == 'home_coverage':
            known = {f['name'] for f in catalog.get('home_coverage', [])}
            if field_path not in known:
                return False, f"Field '{field_path}' not found for home_coverage"
            return True, None

        if table_name.startswith('auto_vehicle_selected_') or table_name.startswith('auto_vehicle_'):
            known = {f['name'] for f in catalog.get('auto_vehicle', [])}
            if field_path not in known:
                return False, f"Field '{field_path}' not found for '{table_name}'"
            return True, None

        if table_name == 'commercial_coverage':
            known = {f['name'] for f in catalog.get('commercial_coverage', [])}
            if field_path not in known:
                return False, f"Field '{field_path}' not found for commercial_coverage"
            return True, None

        # ORM-backed tables: validate against visible columns + virtuals
        model = FieldResolver.TABLE_MODEL_MAP[table_name]
        mapper = class_mapper(model)

        first_part = field_path.split('.')[0]

        visible_columns = {col.name for col in mapper.columns if _is_orm_field_visible(col.name)}
        virtual_fields = {
            'policy': {'named_insureds_display'},
        }
        virtual_for_table = virtual_fields.get(table_name, set())

        if first_part not in visible_columns and first_part not in virtual_for_table:
            return False, f"Field '{first_part}' not found in table '{table_name}'"

        return True, None

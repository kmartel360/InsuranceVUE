"""
Field Resolver for Template System

Dynamically resolves database fields for template rendering.
Maps template variable names to database table fields with support for nested JSON paths.
"""

from typing import Any, Dict, List, Optional
from sqlalchemy import inspect
from sqlalchemy.orm import class_mapper

from app.extensions import db
from models import (
    Client, Policy, AdditionalInterest, InsuranceCompany, 
    CommercialCoverage, LineOfBusiness, User
)


class FieldResolver:
    """Resolves database field values for template variables."""
    
    # Map table names to SQLAlchemy models
    TABLE_MODEL_MAP = {
        'client': Client,
        'policy': Policy,
        'contact': AdditionalInterest,           # certificate holder / additional interest
        'named_insured_contact': AdditionalInterest,   # named insured (separate resolver path)
        'insurance_company': InsuranceCompany,
        'commercial_coverage': CommercialCoverage,
        'policy_type': LineOfBusiness,
        'user': User,
    }

    # Expanded field list for the commercial_coverage JSON columns.
    # Returned instead of raw SQLAlchemy introspection so the UI shows
    # human-readable labels rather than bare dot-paths.
    COMMERCIAL_COVERAGE_FIELDS = [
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
    
    @staticmethod
    def resolve(table_name: str, 
                field_path: str, 
                client_code: Optional[str] = None,
                policy_id: Optional[int] = None,
                certificate_holder_id: Optional[int] = None,
                named_insured_id: Optional[int] = None) -> Any:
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
                if m.member_type == 'entity':
                    name = (m.company_name or '').strip()
                else:
                    first = (m.first_name or '').strip()
                    last  = (m.last_name  or '').strip()
                    name  = f"{first}{' ' + last if last else ''}".strip()
                if name:
                    names.append(name)
            return ' & '.join(names)
            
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
        
        # If no object found, return empty string
        if not query:
            return ""
        
        # Resolve field (supports nested JSON paths)
        return FieldResolver._get_nested_value(query, field_path)
    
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

        # commercial_coverage uses JSON columns — return the expanded curated list
        # so users see labelled paths instead of bare column names.
        if table_name == 'commercial_coverage':
            return [
                {**f, 'nullable': True, 'is_json': True}
                for f in FieldResolver.COMMERCIAL_COVERAGE_FIELDS
            ]

        model = FieldResolver.TABLE_MODEL_MAP[table_name]
        mapper = class_mapper(model)

        fields = []

        # Get column fields
        for column in mapper.columns:
            field_info = {
                'name': column.name,
                'label': column.name.replace('_', ' ').title(),
                'type': str(column.type),
                'nullable': column.nullable,
                'is_json': 'JSON' in str(column.type) or 'Text' in str(column.type)
            }
            fields.append(field_info)
        
        # Add relationship hints
        for relationship in mapper.relationships:
            field_info = {
                'name': relationship.key,
                'label': f"{relationship.key.replace('_', ' ').title()} (Relationship)",
                'type': 'Relationship',
                'nullable': True,
                'is_json': False
            }
            fields.append(field_info)

        # Append virtual/computed fields that aren't SQLAlchemy columns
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
        
        model = FieldResolver.TABLE_MODEL_MAP[table_name]
        mapper = class_mapper(model)
        
        # Check if simple field exists
        parts = field_path.split('.')
        first_part = parts[0]
        
        # Check columns
        column_names = [col.name for col in mapper.columns]
        relationship_names = [rel.key for rel in mapper.relationships]

        # Virtual/computed fields not in the ORM schema
        virtual_fields = {
            'policy': {'named_insureds_display'},
        }
        virtual_for_table = virtual_fields.get(table_name, set())

        if first_part not in column_names and first_part not in relationship_names and first_part not in virtual_for_table:
            return False, f"Field '{first_part}' not found in table '{table_name}'"
        
        # If nested path, can't validate deeply without sample data
        if len(parts) > 1:
            # Just warn that it's a nested path
            return True, None  # We assume JSON paths are correct
        
        return True, None

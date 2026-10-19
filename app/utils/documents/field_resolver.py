"""
Field Resolver for Template System

Dynamically resolves database fields for template rendering.
Maps template variable names to database table fields with support for nested JSON paths.
"""

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional
from sqlalchemy import inspect
from sqlalchemy.orm import class_mapper

from app.extensions import db
from models import (
    Client, PolicyTerm, AdditionalInterest, InsuranceCompany,
    LineOfBusiness,
    HomePolicy, HomePolicyDetail, AccountMember, AccountMemberLink,
    AutoPolicy, AutoVehicle, AutoDriver,
    CommercialPolicyCoverage, CommercialPolicyCoverageLocation, FormComponent,
    TemplateSection, TemplateSectionComponents, CoverageTemplate,
)

# Maximum number of vehicle slots exposed to templates
_MAX_VEHICLES = 8

# Maximum number of property location slots exposed to templates (v2 commercial coverage) —
# kept small since the uncapped `locations` loop variable (see commercial_locations_for_policy)
# now handles the general case; these numbered slots remain for templates that need to
# reference one specific location by position.
_MAX_COMMERCIAL_LOCATIONS = 3

# Maximum number of repeater rows exposed as fixed-position pseudo-tables, for PDF
# AcroForm templates which have no native loop concept (see _cpc_repeater_row_table_info
# below) — docx templates should prefer the uncapped loop variable instead (see
# cpc_repeater_components / the commercial_coverage_loopvar_<code> reference entries).
_MAX_CPC_REPEATER_ROWS = 6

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
    'form_data', 'attached_specialty_steps',
})


def _is_orm_field_visible(col_name: str) -> bool:
    """Return True if a column should appear in the template field picker."""
    if col_name in _ORM_FIELD_BLOCKLIST:
        return False
    # Drop all FK reference columns (e.g. client_id, policy_id)
    if col_name.endswith('_id'):
        return False
    return True


# ── Fuzzy field-name matching (suggest_mappings) ─────────────────────────────
# Synonym map for insurance/CRM abbreviations that plain string similarity
# won't catch. Kept in sync with the client-side SYNONYMS map in
# frontend-primevue/src/modules/document-templates/utils/fieldMatcher.ts.
_FIELD_SYNONYMS: Dict[str, frozenset] = {
    'cert_holder': frozenset({'contact'}),
    'certificate_holder': frozenset({'contact'}),
    'holder': frozenset({'contact'}),
    'insured': frozenset({'account_member', 'client'}),
    'named_insured': frozenset({'account_member'}),
    'eff_date': frozenset({'effective_date'}),
    'effdate': frozenset({'effective_date'}),
    'exp_date': frozenset({'expiration_date'}),
    'expdate': frozenset({'expiration_date'}),
    'expiry_date': frozenset({'expiration_date'}),
    'expiry': frozenset({'expiration_date'}),
    'policy_no': frozenset({'policy_number'}),
    'policy_num': frozenset({'policy_number'}),
    'dob': frozenset({'date_of_birth'}),
    'birthdate': frozenset({'date_of_birth'}),
    'phone_no': frozenset({'phone'}),
    'tel': frozenset({'phone'}),
    'postal': frozenset({'postal_code'}),
    'zip': frozenset({'postal_code'}),
    'prov': frozenset({'province'}),
    'addr': frozenset({'address'}),
    'insurer': frozenset({'insurance_company'}),
    'carrier': frozenset({'insurance_company'}),
    'lob': frozenset({'line_of_business'}),
    'dba': frozenset({'company_name'}),
    'rc': frozenset({'replacement_cost'}),
    'acv': frozenset({'actual_cash_value'}),
    'ded': frozenset({'deductible'}),
    'recipient': frozenset({'account_member', 'client', 'contact'}),
}


def _tokenize_field_name(name: str) -> frozenset:
    """Split a variable/field/label name into lowercase word tokens (handles
    snake_case, camelCase, spaces and stray surrounding whitespace)."""
    import re
    spaced = re.sub(r'([a-z0-9])([A-Z])', r'\1_\2', name or '')
    return frozenset(t for t in re.split(r'[^a-zA-Z0-9]+', spaced.lower()) if t)


def _expand_synonyms(tokens: frozenset) -> frozenset:
    expanded = set(tokens)
    for t in tokens:
        expanded |= _FIELD_SYNONYMS.get(t, frozenset())
    return frozenset(expanded)


def _normalize_field_name(name: str) -> str:
    """Normalize for direct similarity comparison — strips whitespace/case,
    tolerant of the leading-space and casing quirks found in some templates."""
    return '_'.join(sorted(_tokenize_field_name(name)))


# Human-readable group labels for the JSON-blob prefix each catalog field name
# starts with (e.g. 'property_data.building_coverage' -> 'Property'). Drives the
# grouped Source Field picker for tables with many fields (notably commercial_coverage).
_CATALOG_FIELD_CATEGORY_LABELS: Dict[str, str] = {
    'property_data': 'Property',
    'location_data': 'Location & Premises',
    'liability_data': 'Liability',
    'additional_coverages': 'Liability — Additional Coverages',
    'automobile_liability_data': 'Automobile Liability',
    'multi_peril_data': 'Multi-Peril',
    'business_interruption_data': 'Business Interruption',
    'equipment_breakdown_data': 'Equipment Breakdown',
    'crime_data': 'Crime',
    'cyber_data': 'Cyber',
    'legal_data': 'Legal',
    'business_information_data': 'Business Information',
    'operations_data': 'Operations',
    'insurance_history_data': 'Insurance History',
    'other_exposures_data': 'Other Exposures',
    'location_premises_data': 'Location & Premises',
    'additional_parties_data': 'Additional Parties',
    'declarations_data': 'Declarations',
}

# ── v2 commercial coverage (CommercialPolicyCoverage) dynamic field catalog ──────────────
# FormComponent IDs feeding the flat (non-repeater) fields of each JSON category — repeater
# components (e.g. principal owners, revenue breakdown, claims history, mortgagees) are
# intentionally excluded: their data is a list of row dicts, not addressable as a single
# template value without loop-variable support (see auto vehicles/drivers for the pattern a
# future iteration could extend to these).
_CPC_CATEGORY_COMPONENT_IDS: Dict[str, List[int]] = {
    'liability_data': [358],
    'automobile_liability_data': [],  # hand-coded only, see _CPC_SUPPLEMENTARY_FIELDS
    'multi_peril_data': [356],
    'business_interruption_data': [339],
    'equipment_breakdown_data': [340],
    'crime_data': [341],
    'cyber_data': [343],
    'legal_data': [344],
    'business_information_data': [303, 297, 308, 364, 345, 362],
    'operations_data': [309, 353, 329, 328, 311, 312, 313, 363, 368],
    'insurance_history_data': [314],
    'other_exposures_data': [316, 352, 346, 347],
    'location_premises_data': [330, 333, 331, 332, 334, 335],
    'additional_parties_data': [],  # all 3 components (318/348/349) are repeaters
    'declarations_data': [319],
}

_LAYOUT_ONLY_FIELD_TYPES = frozenset({'label', 'heading', 'divider', 'vdivider', 'break'})

# section_types whose field_schema describes repeated rows, not addressable as a
# single template value — exposed instead as raw loop variables (see cpc_repeater_components).
_CPC_REPEATER_SECTION_TYPES = frozenset({'repeater', 'table'})


def _coverage_template_component_ids(coverage_template) -> set:
    """Every FormComponent id assigned to a CoverageTemplate — the union of
    enabled_components and whatever section_config.steps[].components lists
    (same ids, just organized per-step; unioned in case either drifts)."""
    ids = set(coverage_template.enabled_components or [])
    for step in (coverage_template.section_config or {}).get('steps', []):
        ids.update(step.get('components', []) or [])
    return ids


def _cpc_active_components(coverage_template_id: Optional[int] = None) -> List[FormComponent]:
    """All FormComponents currently wired into an active TemplateSection — the live
    builder graph, walked fresh each call so the catalog never goes stale as admins
    edit components/sections (unlike a hand-maintained component-id list).

    When coverage_template_id is given, STANDARD components are further restricted to
    only what that CoverageTemplate actually wires up — but specialty components
    (TemplateSection.is_specialty=True) are never restricted this way, since any
    CommercialPolicyCoverage record can attach any active specialty step ad hoc,
    regardless of its base CoverageTemplate (see commercial_coverage_v2/specialty.py).
    A document template needs to be able to pull fields from a specialty tab even
    though it isn't part of the template's standard section_config.
    """
    # Select ids only (not full rows) — field_schema is a JSON column, and Postgres
    # can't DISTINCT/compare JSON values directly.
    rows = (
        db.session.query(FormComponent.id, TemplateSection.is_specialty)
        .join(TemplateSectionComponents, TemplateSectionComponents.form_component_id == FormComponent.id)
        .join(TemplateSection, TemplateSection.id == TemplateSectionComponents.wizard_step_id)
        .filter(FormComponent.is_active.is_(True), TemplateSection.is_active.is_(True))
        .distinct()
        .all()
    )
    if not rows:
        return []
    standard_ids = {r[0] for r in rows if not r[1]}
    specialty_ids = {r[0] for r in rows if r[1]}
    component_ids = standard_ids | specialty_ids
    if coverage_template_id:
        coverage_template = CoverageTemplate.query.get(coverage_template_id)
        if not coverage_template:
            return []
        component_ids = (standard_ids & _coverage_template_component_ids(coverage_template)) | specialty_ids
    return FormComponent.query.filter(FormComponent.id.in_(component_ids)).all()


def _cpc_component_group_label(component: FormComponent) -> str:
    """Derive a catalog group label for a component — prefers the component's own
    `category` (e.g. 'Liability') since a component can be wired into multiple
    TemplateSections, including leftover/test ones (e.g. 'Fleet Test'), and which
    section comes back first from the relationship isn't a reliable description
    of what the component actually is. Falls back to the first active linked
    section's name, then the component's own name, when no category is set."""
    if component.category:
        return component.category
    section = next((s for s in (component.wizard_steps or []) if s.is_active), None)
    if section:
        return section.name
    return component.name


def _cpc_component_field_entries(component: FormComponent, bare_keys: bool = False) -> List[Dict[str, Any]]:
    """Flatten one FormComponent's field_schema into catalog entries namespaced by
    the component's code — the code is the real storage key under coverage_data,
    not just a cosmetic label prefix. The picker label is the raw field key
    itself (not a human-written description) since that's what most directly
    matches the placeholder text in the source PDF/Word document; checkbox/radio
    fields get a type suffix since the key alone doesn't convey that.

    bare_keys=True drops the 'component_code.' namespace prefix from 'name' —
    used for the repeater row-slot and loop-variable reference tables, where
    values are resolved from a single flat row dict (e.g. ``row['claim_date']``)
    rather than walked as a dotted path through the whole coverage_data blob."""
    schema = component.field_schema
    if isinstance(schema, str):
        schema = json.loads(schema)
    raw_fields = schema.get('fields', []) if isinstance(schema, dict) else (schema or [])
    category_label = _cpc_component_group_label(component)
    entries = []
    for f in raw_fields:
        key = f.get('name') or f.get('key')
        field_type = f.get('type')
        if not key or field_type in _LAYOUT_ONLY_FIELD_TYPES:
            continue
        label = f'{key} ({field_type})' if field_type in ('checkbox', 'radio') else key
        entries.append({
            'name': key if bare_keys else f'{component.code}.{key}',
            'label': label,
            'type': 'String',
            'category': category_label,
        })
    return entries


def _commercial_policy_coverage_json_fields(coverage_template_id: Optional[int] = None) -> List[Dict[str, Any]]:
    """Dynamically build the catalog of CommercialPolicyCoverage coverage_data fields by
    walking the live FormComponent/TemplateSection builder graph — stays in sync
    automatically as admins edit components/sections, no hand-maintained field list
    to go stale. Scoped to coverage_template_id's assigned components when given.
    """
    fields: List[Dict[str, Any]] = []
    seen = set()
    for component in _cpc_active_components(coverage_template_id):
        if component.section_type in _CPC_REPEATER_SECTION_TYPES:
            continue
        for entry in _cpc_component_field_entries(component):
            if entry['name'] in seen:
                continue
            seen.add(entry['name'])
            fields.append(entry)
    return fields


def cpc_repeater_components() -> List[FormComponent]:
    """Active FormComponents whose rows should be exposed as raw loop variables
    (e.g. claims_history) instead of flat catalog fields."""
    return [c for c in _cpc_active_components() if c.section_type in _CPC_REPEATER_SECTION_TYPES]


def _commercial_policy_coverage_fields(coverage_template_id: Optional[int] = None) -> List[Dict[str, Any]]:
    """Full field list for the 'commercial_policy_coverage' template table: plain
    business-profile scalar columns + dynamically-introspected coverage_data fields.

    Kept for validate_mapping()'s backward-compat check against mappings saved
    before per-component tables existed — the Source Table picker itself no longer
    offers this combined JSON field set (see _commercial_policy_coverage_scalar_fields
    and _commercial_coverage_component_fields, which split it by component)."""
    return _commercial_policy_coverage_scalar_fields() + [
        {**f, 'nullable': True, 'is_json': True}
        for f in _commercial_policy_coverage_json_fields(coverage_template_id)
    ]


def _commercial_policy_coverage_scalar_fields() -> List[Dict[str, Any]]:
    """Just the plain ORM business-profile columns on CommercialPolicyCoverage —
    what the 'commercial_policy_coverage' table offers in the Source Table picker
    now that its coverage_data fields have been split out per-component (below)."""
    mapper = class_mapper(CommercialPolicyCoverage)
    return [
        {'name': c.name, 'label': c.name.replace('_', ' ').title(), 'type': str(c.type), 'nullable': c.nullable, 'is_json': False}
        for c in mapper.columns
        if _is_orm_field_visible(c.name)
    ]


# Table-name prefix for the per-component virtual Source Tables (below) — keeps
# the single giant 'commercial_policy_coverage' JSON field list (hundreds of
# fields once every coverage/application step is wired up) from having to be
# searched as one flat bucket in the field-mapping picker. Component (not step)
# is the unit here because coverage_data is keyed by component.code, and a
# component can legitimately be wired into more than one step — grouping by
# step would make the same field appear under multiple ambiguous tables.
_CPC_COMPONENT_TABLE_PREFIX = 'commercial_coverage_component_'


def _cpc_component_table_name(component: FormComponent) -> str:
    return f'{_CPC_COMPONENT_TABLE_PREFIX}{component.code}'


def _cpc_component_code_from_table_name(table_name: str) -> Optional[str]:
    """None if table_name isn't one of the per-component virtual tables, else the
    FormComponent.code it refers to (not validated against the DB — callers
    that need field data just get an empty list back for a stale/unknown code).
    Excludes the repeater row-slot tables below, which share the same prefix
    but need their own (code, row_number) parsing."""
    if not table_name.startswith(_CPC_COMPONENT_TABLE_PREFIX):
        return None
    if _CPC_REPEATER_ROW_RE.match(table_name):
        return None
    return table_name[len(_CPC_COMPONENT_TABLE_PREFIX):]


# Per-row pseudo-tables for repeater components (commercial_coverage_component_<code>_row_<n>) —
# lets a PDF AcroForm field map to one specific row/field by fixed position, since PDF forms
# have no loop concept (see _MAX_CPC_REPEATER_ROWS above).
_CPC_REPEATER_ROW_RE = re.compile(rf'^{re.escape(_CPC_COMPONENT_TABLE_PREFIX)}(.+)_row_(\d+)$')

# Reference-only entry describing a repeater's docx loop variable (commercial_coverage_loopvar_<code>)
# — browseable in the Source Table picker for discoverability, but never a valid mapping target
# (see validate_mapping, which always rejects it with guidance to use the loop variable directly).
_CPC_REPEATER_LOOPVAR_TABLE_PREFIX = 'commercial_coverage_loopvar_'


def _cpc_repeater_row_table_info(table_name: str) -> Optional[tuple]:
    """(component_code, 1-based row number) if table_name is one of the per-row
    repeater pseudo-tables, else None."""
    m = _CPC_REPEATER_ROW_RE.match(table_name)
    if not m:
        return None
    return m.group(1), int(m.group(2))


def _cpc_repeater_loopvar_table_name(component: FormComponent) -> str:
    return f'{_CPC_REPEATER_LOOPVAR_TABLE_PREFIX}{component.code}'


def _cpc_repeater_component_from_loopvar_table_name(table_name: str) -> Optional[str]:
    """None if table_name isn't the loop-variable reference entry, else the
    FormComponent.code it describes."""
    if not table_name.startswith(_CPC_REPEATER_LOOPVAR_TABLE_PREFIX):
        return None
    return table_name[len(_CPC_REPEATER_LOOPVAR_TABLE_PREFIX):]


def _cpc_repeater_component_catalog() -> List[Dict[str, Any]]:
    """Active repeater/table-type FormComponents, one entry per component — the
    source for both the per-row pseudo-tables (PDF forms) and the loop-variable
    reference entries (docx) in the Source Table picker."""
    entries = []
    for component in cpc_repeater_components():
        active_steps = [s for s in (component.wizard_steps or []) if s.is_active]
        entries.append({'component': component, 'active_steps': active_steps})
    return sorted(entries, key=lambda e: (e['component'].category or '', e['component'].name))


def _commercial_coverage_repeater_row_fields(component_code: str) -> List[Dict[str, Any]]:
    """Field list for one 'commercial_coverage_component_<code>_row_<n>' pseudo-table —
    the row's flat fields, addressed by bare key since each row is resolved as its
    own flat dict (not walked as a dotted path through the whole coverage_data blob)."""
    entry = next(
        (e for e in _cpc_repeater_component_catalog() if e['component'].code == component_code),
        None,
    )
    if not entry:
        return []
    return [
        {**field, 'nullable': True, 'is_json': True}
        for field in _cpc_component_field_entries(entry['component'], bare_keys=True)
    ]


def _commercial_coverage_repeater_loopvar_fields(component_code: str) -> List[Dict[str, Any]]:
    """Informational field list for a repeater's loop-variable reference entry —
    one entry per row key, labeled as it would be written inside the Jinja loop
    (e.g. 'row.claim_date'). Not a real mappable field: validate_mapping always
    rejects this table name, since a loop variable isn't addressable as a single
    scalar Source Field — it exists purely so admins can discover the loop
    variable name and available row keys from the same picker UI."""
    entry = next(
        (e for e in _cpc_repeater_component_catalog() if e['component'].code == component_code),
        None,
    )
    if not entry:
        return []
    return [
        {**field, 'label': f"row.{field['label']}", 'nullable': True, 'is_json': True, 'is_reference': True}
        for field in _cpc_component_field_entries(entry['component'], bare_keys=True)
    ]


def _cpc_component_catalog(coverage_template_id: Optional[int] = None) -> List[Dict[str, Any]]:
    """Active, non-repeater FormComponents, one entry per component, for the
    Source Table picker — each entry also carries the active steps the
    component is wired into, purely for a discoverability hint in the picker's
    description (identity/value is the component, never the step)."""
    entries = []
    for component in _cpc_active_components(coverage_template_id):
        if component.section_type in _CPC_REPEATER_SECTION_TYPES:
            continue
        active_steps = [s for s in (component.wizard_steps or []) if s.is_active]
        entries.append({'component': component, 'active_steps': active_steps})
    return sorted(entries, key=lambda e: (e['component'].category or '', e['component'].name))


def _commercial_coverage_component_fields(component_code: str, coverage_template_id: Optional[int] = None) -> List[Dict[str, Any]]:
    """Field list for one 'commercial_coverage_component_<code>' virtual table —
    just the flat fields of that one component."""
    entry = next(
        (e for e in _cpc_component_catalog(coverage_template_id) if e['component'].code == component_code),
        None,
    )
    if not entry:
        return []
    return [
        {**field, 'nullable': True, 'is_json': True}
        for field in _cpc_component_field_entries(entry['component'])
    ]


def _catalog_field_category(field_name: str) -> str:
    """Derive a group label for a catalog field from its dot-prefix, e.g.
    'property_data.building_coverage' -> 'Property'. Fields with no dot (or an
    unmapped prefix) fall back to a single 'General' group."""
    prefix = field_name.split('.', 1)[0] if '.' in field_name else None
    if prefix is None:
        return 'General'
    return _CATALOG_FIELD_CATEGORY_LABELS.get(prefix, prefix.replace('_', ' ').title())


# Fields hidden from client-facing document templates (CRM pipeline data, internal
# financials, optimistic-locking counters, etc). Not deleted from the model — just
# excluded from the picker when scope='client'. A future internal-reports template
# type can request scope='internal' to see everything.
_INTERNAL_ONLY_FIELDS: Dict[str, frozenset] = {
    'client': frozenset({
        '_version', 'is_prospect', 'do_not_solicit',
        'lifecycle_status', 'prospect_stage', 'source', 'follow_up_date',
        'estimated_annual_premium',
    }),
    'policy': frozenset({
        '_version', 'events_json', 'renewal_status', 'last_statement_date',
        'commission_rate', 'actual_commission',
    }),
    'policy_type': frozenset({'commission_rate', 'raw_lobs'}),
}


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
    """Return vehicle dicts in the legacy OntarioVehicle shape for a policy, from
    the relational AutoVehicle/AutoVehicleCoverage tables when the policy is
    linked to a new-module AutoPolicy. Empty if no AutoPolicy is linked.
    """
    ap = AutoPolicy.query.filter_by(linked_policy_id=policy_id).first()
    if not ap:
        return []
    rows = (
        ap.vehicles.filter_by(removed_date=None)
        .order_by(AutoVehicle.id)
        .all()
    )
    return [_vehicle_row_to_legacy_dict(v) for v in rows]


def vehicles_for_policy_enriched(policy_id: int) -> List[dict]:
    """vehicles_for_policy() dicts enriched with the same computed display fields
    available on the auto_vehicle_N / auto_vehicle_selected_N pseudo-tables.

    Meant to be injected as a raw `vehicles` context list so docx templates can
    use a native Jinja2 row loop (``{%tr for v in vehicles %}...{%tr endfor %}``)
    instead of being capped at the fixed vehicle slots.
    """
    enriched = []
    for v in vehicles_for_policy(policy_id):
        v = dict(v)
        v['year_make_model'] = ' '.join(str(x) for x in [v.get('year', ''), v.get('make', ''), v.get('model', '')] if x)
        v['endorsements_summary'] = FieldResolver._compute_endorsements_summary(v)
        v['loss_or_damage'] = FieldResolver._compute_loss_or_damage(v)
        v['loss_damage_summary'] = FieldResolver._compute_loss_damage_summary(v)
        v['collision_deductible_formatted'] = FieldResolver._compute_vehicle_formatted(v, 'collision_deductible_formatted')
        v['comp_deductible_formatted'] = FieldResolver._compute_vehicle_formatted(v, 'comp_deductible_formatted')
        for key in ('opcf_5a', 'opcf_20', 'opcf_23a', 'opcf_43', 'opcf_44',
                    'accident_waiver', 'minor_conviction_protection', 'collision', 'comp'):
            v[f'{key}_display'] = FieldResolver._compute_endorsement_display(v, key)
        enriched.append(v)
    return enriched


def _driver_row_to_dict(d) -> dict:
    """Convert an AutoDriver row to a flat dict for the `drivers` loop variable."""
    return {
        'first_name': d.first_name,
        'last_name': d.last_name,
        'full_name': f"{d.first_name or ''} {d.last_name or ''}".strip(),
        'date_of_birth': d.date_of_birth.isoformat() if d.date_of_birth else '',
        'gender': d.gender,
        'marital_status': d.marital_status,
        'licence_number': d.licence_number,
        'licence_province': d.licence_province,
        'licence_class': d.licence_class,
        'g1_date': d.g1_date.isoformat() if d.g1_date else '',
        'g2_date': d.g2_date.isoformat() if d.g2_date else '',
        'g_date': d.g_date.isoformat() if d.g_date else '',
        'drivers_training': d.drivers_training,
        'years_licensed': d.years_licensed,
        'role': d.role,
        'occupation': d.occupation,
        'relationship': d.relationship,
        'retired': d.retired,
        'current_carrier': d.current_carrier,
    }


def drivers_for_policy(policy_id: int) -> List[dict]:
    """Return driver dicts for a policy's linked AutoPolicy, for use as a raw
    `drivers` context list (native Jinja2 loop — any driver count, no slot cap).

    Legacy AutoCoverage-backed policies have no structured driver data.
    """
    ap = AutoPolicy.query.filter_by(linked_policy_id=policy_id).first()
    if not ap:
        return []
    rows = ap.drivers.filter_by(removed_date=None).order_by(AutoDriver.id).all()
    return [_driver_row_to_dict(d) for d in rows]


# ── Commercial v2 repeater loop variables ─────────────────────────────────────
# Each repeater FormComponent's rows are exposed as a raw loop variable keyed by
# its component code, so docx templates can use a native Jinja2 row loop
# (``{%tr for c in commercial_claims_history %}...{%tr endfor %}``) — any row
# count, no fixed slot cap, same pattern as vehicles/drivers above.


def commercial_repeater_for_policy(policy_id: int, component_code: str) -> List[dict]:
    """Return one commercial v2 repeater component's rows for a policy."""
    coverage = CommercialPolicyCoverage.query.filter_by(policy_id=policy_id).first()
    if not coverage:
        return []
    rows = (coverage.coverage_data or {}).get(component_code)
    return rows if isinstance(rows, list) else []


def commercial_locations_for_policy(policy_id: int) -> List[dict]:
    """Return every CommercialPolicyCoverageLocation row for a policy as flat dicts,
    for use as the uncapped `locations` loop variable (``{%tr for l in locations %}``) —
    any location count, no fixed slot cap, mirroring vehicles_for_policy_enriched().
    """
    coverage = CommercialPolicyCoverage.query.filter_by(policy_id=policy_id).first()
    if not coverage:
        return []
    mapper = class_mapper(CommercialPolicyCoverageLocation)
    visible_columns = [c.name for c in mapper.columns if _is_orm_field_visible(c.name)]
    locations = sorted(coverage.locations, key=lambda l: l.order_position)
    return [
        {col: FieldResolver._get_nested_value(loc, col) for col in visible_columns}
        for loc in locations
    ]


class FieldResolver:
    """Resolves database field values for template variables."""
    
    # Map table names to SQLAlchemy models
    TABLE_MODEL_MAP = {
        'client': Client,
        # 'policy' resolves against PolicyTerm (the live per-term record — start_date,
        # expiry_date, live insurance_company_id, policy_insureds, etc.), NOT the thin
        # `Policy` identity/cache row — every policy_id flowing through document
        # generation (Document.policy_id, PolicyInsured.policy_id) is a PolicyTerm.id.
        'policy': PolicyTerm,
        'account_member': AccountMember,
        'contact': AdditionalInterest,
        'named_insured_contact': AdditionalInterest,
        'insurance_company': InsuranceCompany,
        'policy_type': LineOfBusiness,
        # Bridges directly to the relational Home module (HomeCoverage, the
        # legacy JSON-blob predecessor, has been removed).
        'home_coverage': HomePolicyDetail,
        # Vehicle slot pseudo-tables (auto_vehicle_1 … auto_vehicle_8)
        **{f'auto_vehicle_{n}': AutoVehicle for n in range(1, _MAX_VEHICLES + 1)},
        # User-selected vehicle slots — index resolved at generation time
        **{f'auto_vehicle_selected_{n}': AutoVehicle for n in range(1, _MAX_VEHICLES + 1)},
        # v2 commercial coverage (standalone module, see COMMERCIAL_COVERAGE_MODULE_PLAN.md)
        'commercial_policy_coverage': CommercialPolicyCoverage,
        # Property location slot pseudo-tables (commercial_coverage_location_1 … _8)
        **{f'commercial_coverage_location_{n}': CommercialPolicyCoverageLocation for n in range(1, _MAX_COMMERCIAL_LOCATIONS + 1)},
    }

    # NOTE: JSON field lists live in field_catalog.json — edit that file to
    # add/remove fields without touching Python code.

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
        # Per-component commercial-coverage pseudo-tables (commercial_coverage_component_<code>)
        # aren't in TABLE_MODEL_MAP since their names are DB-driven, not a fixed set —
        # they resolve exactly like 'commercial_policy_coverage' below.
        cpc_component_code = _cpc_component_code_from_table_name(table_name)
        cpc_repeater_row_info = _cpc_repeater_row_table_info(table_name)
        is_cpc_table = table_name == 'commercial_policy_coverage' or cpc_component_code is not None

        # Validate table exists
        if (table_name not in FieldResolver.TABLE_MODEL_MAP and not is_cpc_table
                and cpc_repeater_row_info is None):
            raise ValueError(f"Unknown table: {table_name}")
        
        model = FieldResolver.TABLE_MODEL_MAP.get(table_name) or (CommercialPolicyCoverage if is_cpc_table else None)
        
        # Build query based on table
        query = None
        
        if table_name == 'client':
            if not client_code:
                raise ValueError("client_code required to resolve client fields")
            query = model.query.filter_by(customer_code=client_code).first()
            # Backward-compat aliases: existing saved template field mappings may
            # still reference the legacy scalar phone/email/address column names,
            # which were dropped from the Account model (see Finding #5,
            # design_docs/accounts/ACCOUNTS_MODULE_AUDIT.md). Transparently redirect
            # them to their JSON-array / expanded-field replacements.
            if query and field_path in ('phone', 'email', 'address'):
                if field_path == 'phone':
                    return query.primary_phone or ''
                if field_path == 'email':
                    return query.primary_email or ''
                return query.address1 or ''
            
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
                return (client_obj.address1 or '') if client_obj else ''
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
            # Certificate holder contact — always picked explicitly at generation
            # time (no policy-level fallback; Policy has no primary-contact column).
            if not certificate_holder_id:
                raise ValueError("certificate_holder_id required to resolve certificate holder fields")
            query = model.query.get(certificate_holder_id)

        elif table_name == 'named_insured_contact':
            # Additional named insured contact — always picked explicitly at
            # generation time (distinct from the policy's actual named insured(s),
            # which live in account_member / policy_insureds).
            if not named_insured_id:
                raise ValueError("named_insured_id required to resolve additional named insured fields")
            query = model.query.get(named_insured_id)
                
        elif table_name == 'insurance_company':
            if not policy_id:
                raise ValueError("policy_id required to resolve insurance_company fields")
            # Get insurance company through policy
            policy = PolicyTerm.query.get(policy_id)
            if policy and policy.insurance_company_id:
                query = model.query.get(policy.insurance_company_id)
                
        elif is_cpc_table:
            if not policy_id:
                raise ValueError("policy_id required to resolve commercial_policy_coverage fields")
            query = model.query.filter_by(policy_id=policy_id).first()
            if query and '.' in field_path:
                # 'component_code.key' catalog paths resolve against the flat coverage_data
                # blob — the component code IS the real storage namespace, so the full path
                # walks straight through with no prefix-stripping needed.
                return FieldResolver._resolve_from_dict(query.coverage_data or {}, field_path)

        elif table_name == 'policy_type':
            if not policy_id:
                raise ValueError("policy_id required to resolve policy_type fields")
            policy = PolicyTerm.query.get(policy_id)
            if policy and policy.line_of_business_id:
                query = model.query.get(policy.line_of_business_id)

        elif table_name == 'home_coverage':
            if not policy_id:
                raise ValueError("policy_id required to resolve home_coverage fields")
            hc = (
                HomePolicyDetail.query
                .join(HomePolicy, HomePolicyDetail.home_policy_id == HomePolicy.id)
                .filter(HomePolicy.linked_policy_id == policy_id)
                .first()
            )
            if not hc:
                return ""
            if field_path == 'endorsements_summary':
                return FieldResolver._compute_home_endorsements_summary(hc)
            return FieldResolver._get_nested_value(hc, field_path)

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

        elif table_name.startswith('commercial_coverage_location_'):
            if not policy_id:
                raise ValueError("policy_id required to resolve commercial_coverage_location fields")
            slot = int(table_name.rsplit('_', 1)[-1]) - 1   # 0-based index
            coverage = CommercialPolicyCoverage.query.filter_by(policy_id=policy_id).first()
            locations = coverage.locations if coverage else []
            if slot >= len(locations):
                return ""
            return FieldResolver._get_nested_value(locations[slot], field_path)

        elif cpc_repeater_row_info is not None:
            # Fixed-position row pseudo-table for a repeater component (PDF forms —
            # no loop concept; see _MAX_CPC_REPEATER_ROWS).
            if not policy_id:
                raise ValueError("policy_id required to resolve commercial coverage repeater row fields")
            component_code, row_number = cpc_repeater_row_info
            rows = commercial_repeater_for_policy(policy_id, component_code)
            slot = row_number - 1   # 0-based index
            if slot >= len(rows):
                return ""
            return FieldResolver._resolve_from_dict(rows[slot], field_path)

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
    def _compute_home_endorsements_summary(hc) -> str:
        """Return a newline-separated list of a HomePolicyDetail's selected
        endorsements with limit/deductible, for the ``endorsements_summary``
        template placeholder (mirrors the auto vehicle equivalent).
        """
        lines = []
        for e in (hc.endorsements or []):
            label = e.get('label') or e.get('code') or ''
            if not label:
                continue
            parts = [label]
            limit = e.get('limit')
            if limit:
                parts.append(f'${int(limit):,}')
            deductible = e.get('deductible')
            if deductible:
                parts.append(f'${int(deductible):,} deductible')
            lines.append(' — '.join(parts) if len(parts) > 1 else label)
        return '\n'.join(lines)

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
    def get_available_tables(coverage_template_id: Optional[int] = None) -> List[Dict[str, str]]:
        """
        Get list of available tables for field mapping, grouped by category.

        Returns:
            List of dictionaries with table name, label, description, category
        """
        tables = [
            {
                'name': 'client',
                'label': 'Client',
                'description': 'Client information (name, address, contact details)',
                'category': 'Client & Contacts',
                'requires': ['client_code']
            },
            {
                'name': 'account_member',
                'label': 'Account Member (Named Insured)',
                'description': 'A named insured / member on the account (person or entity), including computed name and address fields',
                'category': 'Client & Contacts',
                'requires': ['client_code']
            },
            {
                'name': 'contact',
                'label': 'Certificate Holder',
                'description': 'Certificate holder for this document (selected at generation time)',
                'category': 'Client & Contacts',
                'requires': ['policy_id']
            },
            {
                'name': 'named_insured_contact',
                'label': 'Additional Named Insured',
                'description': 'Additional named insured for this document (selected at generation time) — distinct from the policy\'s actual named insured(s)',
                'category': 'Client & Contacts',
                'requires': ['policy_id']
            },
            {
                'name': 'policy',
                'label': 'Policy',
                'description': 'Policy details (number, dates, premium)',
                'category': 'Policy',
                'requires': ['policy_id']
            },
            {
                'name': 'policy_type',
                'label': 'Policy Type / Line of Business',
                'description': 'Type of insurance policy',
                'category': 'Policy',
                'requires': ['policy_id']
            },
            {
                'name': 'insurance_company',
                'label': 'Insurance Company',
                'description': 'Insurer details',
                'category': 'Policy',
                'requires': ['policy_id']
            },
            {
                'name': 'home_coverage',
                'label': 'Home Coverage',
                'description': 'Home / Tenants / Condo coverage details',
                'category': 'Home',
                'requires': ['policy_id']
            },
            {
                'name': 'commercial_policy_coverage',
                'label': 'Commercial Coverage (v2) — Business Profile',
                'description': 'Standalone v2 commercial coverage record — plain business-profile fields (construction type, square footage, etc). Coverage fields are listed per-step below.',
                'category': 'Commercial',
                'requires': ['policy_id']
            },
            *[
                {
                    'name': _cpc_component_table_name(entry['component']),
                    'label': entry['component'].name,
                    'description': (
                        f"Commercial Coverage (v2) — fields from the \"{entry['component'].name}\" component"
                        + (f" (used in: {', '.join(s.name for s in entry['active_steps'])})" if entry['active_steps'] else '')
                    ),
                    'category': 'Commercial',
                    'requires': ['policy_id']
                }
                for entry in _cpc_component_catalog(coverage_template_id)
            ],
            *[
                {
                    'name': f'commercial_coverage_location_{n}',
                    'label': f'Commercial Coverage Location #{n}',
                    'description': f'Property location at position {n} on the linked v2 commercial coverage',
                    'category': 'Commercial',
                    'requires': ['policy_id']
                }
                for n in range(1, _MAX_COMMERCIAL_LOCATIONS + 1)
            ],
            *[
                {
                    'name': _cpc_repeater_loopvar_table_name(entry['component']),
                    'label': f"{entry['component'].name} (Word loop variable — reference only)",
                    'description': (
                        f"Repeating section, not a mappable field. In a .docx template, loop over "
                        f"`{entry['component'].code}` natively (e.g. "
                        f"{{%tr for row in {entry['component'].code} %}}...{{%tr endfor %}}). "
                        f"For PDF forms, map individual rows via the \"{entry['component'].name} — Row #N\" "
                        f"tables below instead."
                    ),
                    'category': 'Commercial — Loop Variables (reference)',
                    'requires': ['policy_id']
                }
                for entry in _cpc_repeater_component_catalog()
            ],
            *[
                {
                    'name': f"{_cpc_component_table_name(entry['component'])}_row_{n}",
                    'label': f"{entry['component'].name} — Row #{n}",
                    'description': (
                        f"Row {n} of the repeating \"{entry['component'].name}\" section, for PDF form fields "
                        f"that need one fixed row/field by position. Word templates should prefer the native "
                        f"loop variable (see \"{entry['component'].name} (Word loop variable)\" above) instead."
                    ),
                    'category': 'Commercial',
                    'requires': ['policy_id']
                }
                for entry in _cpc_repeater_component_catalog()
                for n in range(1, _MAX_CPC_REPEATER_ROWS + 1)
            ],
            *[
                {
                    'name': f'auto_vehicle_{n}',
                    'label': f'Auto Vehicle #{n} (position)',
                    'description': f'Vehicle at position {n} in the auto coverage list',
                    'category': 'Auto',
                    'requires': ['policy_id']
                }
                for n in range(1, _MAX_VEHICLES + 1)
            ],
            *[
                {
                    'name': f'auto_vehicle_selected_{n}',
                    'label': f'Selected Vehicle #{n}',
                    'description': f'The {["1st","2nd","3rd","4th","5th","6th","7th","8th"][n-1]} vehicle chosen at generation time',
                    'category': 'Auto',
                    'requires': ['policy_id']
                }
                for n in range(1, _MAX_VEHICLES + 1)
            ],
        ]
        return tables
    
    @staticmethod
    def get_table_fields(table_name: str, scope: str = 'client', coverage_template_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Get list of fields for a specific table.
        
        Args:
            table_name: Name of the table
            scope: 'client' (default) hides internal-only fields (CRM pipeline data,
                commission figures, optimistic-locking counters, etc). Pass 'internal'
                to see every field, for a future internal-reports template type.
            
        Returns:
            List of dictionaries with field information
            
        Raises:
            ValueError: If table not found
        """
        cpc_component_code = _cpc_component_code_from_table_name(table_name)
        cpc_repeater_row_info = _cpc_repeater_row_table_info(table_name)
        cpc_loopvar_component_code = _cpc_repeater_component_from_loopvar_table_name(table_name)
        if (table_name not in FieldResolver.TABLE_MODEL_MAP and table_name != 'commercial_policy_coverage'
                and cpc_component_code is None and cpc_repeater_row_info is None
                and cpc_loopvar_component_code is None):
            raise ValueError(f"Unknown table: {table_name}")

        catalog = _load_catalog()

        # JSON-backed tables — return curated fields from field_catalog.json,
        # tagged with a 'category' derived from the dot-prefix for the grouped
        # Source Field picker on the frontend.
        if table_name == 'commercial_policy_coverage':
            return _commercial_policy_coverage_scalar_fields()

        if cpc_component_code is not None:
            return _commercial_coverage_component_fields(cpc_component_code, coverage_template_id)

        if cpc_repeater_row_info is not None:
            component_code, _row_number = cpc_repeater_row_info
            return _commercial_coverage_repeater_row_fields(component_code)

        if cpc_loopvar_component_code is not None:
            return _commercial_coverage_repeater_loopvar_fields(cpc_loopvar_component_code)

        if table_name == 'home_coverage':
            return [
                {**f, 'nullable': True, 'is_json': True, 'category': _catalog_field_category(f['name'])}
                for f in catalog.get('home_coverage', [])
            ]

        if table_name.startswith('auto_vehicle_selected_') or table_name.startswith('auto_vehicle_'):
            return [
                {**f, 'nullable': True, 'is_json': True, 'category': _catalog_field_category(f['name'])}
                for f in catalog.get('auto_vehicle', [])
            ]

        # ORM-backed tables — introspect columns, filter noise + (optionally) internal-only fields
        model = FieldResolver.TABLE_MODEL_MAP[table_name]
        mapper = class_mapper(model)
        internal_only = _INTERNAL_ONLY_FIELDS.get(table_name, frozenset()) if scope == 'client' else frozenset()

        fields = []
        for column in mapper.columns:
            if not _is_orm_field_visible(column.name) or column.name in internal_only:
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
        if table_name == 'account_member':
            fields.extend([
                {'name': 'full_name', 'label': 'Full Name', 'type': 'String', 'nullable': True, 'is_json': False},
                {'name': 'mailing_address', 'label': 'Mailing Address', 'type': 'String', 'nullable': True, 'is_json': False},
                {'name': 'city', 'label': 'City', 'type': 'String', 'nullable': True, 'is_json': False},
                {'name': 'province', 'label': 'Province', 'type': 'String', 'nullable': True, 'is_json': False},
                {'name': 'postal_code', 'label': 'Postal Code', 'type': 'String', 'nullable': True, 'is_json': False},
                {'name': 'address2', 'label': 'Address 2', 'type': 'String', 'nullable': True, 'is_json': False},
            ])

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
        cpc_component_code = _cpc_component_code_from_table_name(table_name)
        cpc_repeater_row_info = _cpc_repeater_row_table_info(table_name)
        cpc_loopvar_component_code = _cpc_repeater_component_from_loopvar_table_name(table_name)
        if (table_name not in FieldResolver.TABLE_MODEL_MAP and table_name != 'commercial_policy_coverage'
                and cpc_component_code is None and cpc_repeater_row_info is None
                and cpc_loopvar_component_code is None):
            return False, f"Unknown table: {table_name}"

        catalog = _load_catalog()

        # Reference-only loop-variable entry — never a valid mapping target (see
        # _commercial_coverage_repeater_loopvar_fields).
        if cpc_loopvar_component_code is not None:
            return False, (
                f"'{table_name}' is a reference entry describing a Word (.docx) loop variable, not a "
                f"mappable field. Use a native Jinja2 row loop over `{cpc_loopvar_component_code}` in the "
                f"template instead (e.g. {{%tr for row in {cpc_loopvar_component_code} %}}...{{%tr endfor %}}), "
                f"or map individual rows via the \"... — Row #N\" tables for PDF forms."
            )

        if cpc_repeater_row_info is not None:
            component_code, _row_number = cpc_repeater_row_info
            known = {f['name'] for f in _commercial_coverage_repeater_row_fields(component_code)}
            if field_path not in known:
                return False, f"Field '{field_path}' not found for {table_name}"
            return True, None

        # JSON-backed tables: validate against the catalog
        if table_name.startswith('auto_vehicle_selected_') or table_name.startswith('auto_vehicle_'):
            known = {f['name'] for f in catalog.get('auto_vehicle', [])}
            if field_path not in known:
                return False, f"Field '{field_path}' not found for '{table_name}'"
            return True, None

        if table_name == 'commercial_policy_coverage':
            # Validates against the full historical field set (scalar + every component's
            # JSON fields) so mappings saved before per-component tables existed still pass.
            known = {f['name'] for f in _commercial_policy_coverage_fields()}
            if field_path not in known:
                return False, f"Field '{field_path}' not found for commercial_policy_coverage"
            return True, None

        if cpc_component_code is not None:
            known = {f['name'] for f in _commercial_coverage_component_fields(cpc_component_code)}
            if field_path not in known:
                return False, f"Field '{field_path}' not found for {table_name}"
            return True, None

        if table_name == 'home_coverage':
            known = {f['name'] for f in catalog.get('home_coverage', [])}
            if field_path not in known:
                return False, f"Field '{field_path}' not found for home_coverage"
            return True, None

        # ORM-backed tables: validate against visible columns + virtuals
        model = FieldResolver.TABLE_MODEL_MAP[table_name]
        mapper = class_mapper(model)

        first_part = field_path.split('.')[0]

        visible_columns = {col.name for col in mapper.columns if _is_orm_field_visible(col.name)}
        virtual_fields = {
            'policy': {'named_insureds_display'},
            'account_member': {'full_name', 'mailing_address', 'city', 'province', 'postal_code', 'address2'},
        }
        virtual_for_table = virtual_fields.get(table_name, set())

        if first_part not in visible_columns and first_part not in virtual_for_table:
            return False, f"Field '{first_part}' not found in table '{table_name}'"

        return True, None

    @staticmethod
    def suggest_mappings(variable_name: str, top_n: int = 5, coverage_template_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Suggest candidate (table, field) mappings for an unmapped template
        variable, using rapidfuzz string similarity plus an insurance/CRM
        synonym map for terms plain similarity won't catch (e.g. "eff_date" ->
        "effective_date"). Mirrors the client-side suggester in
        frontend-primevue/src/modules/document-templates/utils/fieldMatcher.ts
        but runs against the full field catalog (including scope='internal'
        fields) so it can be reused outside that one admin page.

        Pass coverage_template_id to scope 'commercial_policy_coverage' candidates to
        the document's assigned CoverageTemplate — otherwise every admin-defined
        component (including unrelated test components) competes for ranking.

        Returns candidates sorted best-first, each with a 0-1 'score'.
        """
        from rapidfuzz import fuzz

        var_norm = _normalize_field_name(variable_name)
        var_tokens = _expand_synonyms(_tokenize_field_name(variable_name))

        candidates: List[Dict[str, Any]] = []
        for table in FieldResolver.get_available_tables(coverage_template_id=coverage_template_id):
            try:
                fields = FieldResolver.get_table_fields(table['name'], scope='internal', coverage_template_id=coverage_template_id)
            except ValueError:
                continue
            for field in fields:
                # Dotted catalog paths are 'category.key' — the bare key (last segment)
                # is what a docx author would actually type, since FormComponent field
                # keys (notably commercial v2's live-introspected catalog) are usually
                # authored to already read like a merge-field name.
                bare_key = field['name'].rsplit('.', 1)[-1]
                field_norm = _normalize_field_name(bare_key)
                label_norm = _normalize_field_name(field.get('label', ''))
                # Include the table's own label tokens (e.g. 'contact' table's label is
                # "Certificate Holder") — a bare attribute name like "name"/"city" is
                # ambiguous across many tables; it's which ENTITY the variable refers to
                # (via these table-identity tokens) that actually disambiguates the match.
                field_tokens = _expand_synonyms(
                    _tokenize_field_name(bare_key) | _tokenize_field_name(field.get('label', ''))
                    | _tokenize_field_name(table.get('label', ''))
                )

                name_score = max(
                    fuzz.ratio(var_norm, field_norm) / 100.0,
                    fuzz.ratio(var_norm, label_norm) / 100.0,
                )
                token_score = (
                    fuzz.token_sort_ratio(" ".join(var_tokens), " ".join(field_tokens)) / 100.0
                    if var_tokens and field_tokens else 0.0
                )
                # Real token containment (e.g. "city" fully contained in "client_city")
                # is a far stronger signal than incidental character overlap — plain
                # char-ratio alone lets unrelated fields like "lienholder_city" outrank
                # "city" for variable "client_city" just because "client" and
                # "lienholder" happen to share the substring "lien".
                shared_tokens = var_tokens & field_tokens
                token_overlap = (
                    len(shared_tokens) / min(len(var_tokens), len(field_tokens))
                    if var_tokens and field_tokens else 0.0
                )
                score = name_score * 0.3 + token_score * 0.2 + token_overlap * 0.5
                # A normalized exact match on the bare key is a certain match, not a fuzzy one.
                if field_norm == var_norm:
                    score = 1.0
                if score > 0:
                    candidates.append({
                        'table': table['name'],
                        'table_label': table['label'],
                        'field': field['name'],
                        'field_label': field.get('label', field['name']),
                        'score': round(score, 4),
                    })

        candidates.sort(key=lambda c: c['score'], reverse=True)

        # Collapse near-duplicate candidates from repeated slot tables
        # (commercial_coverage_location_1..8, auto_vehicle_1..8,
        # auto_vehicle_selected_1..8) down to the lowest-numbered slot, so the
        # top-N isn't flooded with 8 copies of the same field.
        import re
        seen_slot_fields: set = set()
        deduped: List[Dict[str, Any]] = []
        for c in candidates:
            slot_match = re.match(r'^(.*_)(\d+)$', c['table'])
            if slot_match:
                key = (slot_match.group(1), c['field'])
                if key in seen_slot_fields:
                    continue
                seen_slot_fields.add(key)
            deduped.append(c)

        return deduped[:top_n]

    @staticmethod
    def suggest_mappings_bulk(variable_names: List[str], top_n: int = 5, coverage_template_id: Optional[int] = None) -> Dict[str, List[Dict[str, Any]]]:
        """Suggest mappings for many variables in one pass (same field metadata is reused)."""
        return {name: FieldResolver.suggest_mappings(name, top_n=top_n, coverage_template_id=coverage_template_id) for name in variable_names}

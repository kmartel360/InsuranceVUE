"""
CommercialApplicationMappingService — manual, re-runnable "Pull from Application" action.

Maps known CommercialApplication.form_data answers onto a CommercialPolicyCoverage
(+ its primary location row). Never infers data the application didn't actually
ask about — carrier-bundled liability items (personal & advertising injury,
pollution, non-owned/hired auto) are always left at their existing defaults for
staff to confirm manually, per COMMERCIAL_COVERAGE_MODULE_PLAN.md Phase 6.

Field names below were cross-referenced directly against the flat keys found in
real CommercialApplication.form_data rows (the application side never changes —
it's historical wizard data) and against the LIVE FormComponent.field_schema rows
for each CommercialPolicyCoverage JSON category (the target side, which Phase C
renamed extensively). Re-verified 2026-10-10 against components 339/340/341/356/358
directly from the DB — most target field names changed and/or had sub-fields
dropped (e.g. crane/XCU/CPL/umbrella sub-limits no longer exist on component 358),
so Liability, Multi-Peril, Business Interruption, and Equipment Breakdown moved
from CATEGORY_DIRECT_FIELDS to CATEGORY_RENAMED_FIELDS. Automobile Liability and
Cyber's schema-driven field stayed unchanged (components not touched by Phase C).
"""
from datetime import datetime
from typing import Any, Optional

from app.extensions import db
from app.services.commercial_coverage_v2.state_service import _humanize, _category_label
import models

# ── Business profile ─────────────────────────────────────────────────────────
# coverage field -> application form_data key. construction_type has no 1:1
# source field (the application only has granular construction_walls/floors/
# roof answers) so it is intentionally left unmapped.
BUSINESS_PROFILE_FIELD_MAP = {
    "description_of_operations": "description",
    "year_built": "year_built",
    "square_footage": "total_sq_ft",
    "sprinklered": "sprinkler",
    "occupancy_type": "occupied_as",
}
BUSINESS_PROFILE_UNMAPPED = ("construction_type",)

# ── Location (single primary location — legacy apps only ever describe one) ──
LOCATION_ADDRESS_FIELD_MAP = {
    "address_line1": ("premise_address", "location_address", "mailing_address"),
    "city": ("premise_city", "location_city", "city"),
    "province": ("premise_province", "location_province", "province"),
    "postal_code": ("premise_postal", "location_postal_code", "postal_code"),
}
# Exact 1:1 name matches between form_data and CommercialPolicyCoverageLocation.
LOCATION_DIRECT_FIELDS = (
    "broad_form_all_risk", "named_perils", "actual_cash_value", "replacement_cost",
    "delete_same_site_clause", "sewer_backup", "flood", "earthquake",
    "blanket_coverage", "stated_amount_waiver", "bylaws", "extension_endorsement",
    "building_coverage", "building_deductible", "building_coinsurance", "building_limit",
    "contents_coverage", "contents_deductible", "equipment_limit", "tenants_improvements_limit",
    "stock_acv_limit", "customers_goods_limit", "contents_total",
    "condo_coverage", "condo_a_deductible", "condo_a_limit", "condo_b_deductible", "condo_b_limit",
    "condo_c_deductible", "condo_c_limit",
    "edp_coverage", "edp_deductible", "edp_limit", "off_premises_laptops", "number_of_laptops", "laptop_value",
    "sign_floater", "sign_floater_deductible", "sign_floater_limit",
)

# ── Coverage category JSON blobs ─────────────────────────────────────────────
# Fields with exact 1:1 name matches between form_data and the live FormComponent
# schema. Only automobile_liability_data (hand-coded Vue, never touched by Phase
# C) and cyber_data's single schema-driven field remain unchanged/direct.
CATEGORY_DIRECT_FIELDS = {
    "automobile_liability_data": (
        "chk_described_automobiles", "chk_all_owned_automobiles", "chk_leased_automobiles",
        "insurance_company", "policy_number", "effective_date", "expiry_date",
        "bi_pd_deductible", "bi_pd_limit",
    ),
    "cyber_data": (
        "cyber_quote_requested", "cyber_requirements",
    ),
}

# Fields whose application key differs from the CommercialPolicyCoverage field name.
CATEGORY_RENAMED_FIELDS = {
    # Re-verified 2026-10-10 against live FormComponent #358 (commercial_liability_coverage).
    # Sub-fields with no corresponding live field anymore (crane job/lift details, XCU
    # deductible/limit, CPL deductible/limit, umbrella SIR/limit/underlying-CGL/underlying-NOA,
    # and the separate "in favour of" text fields for hold-harmless/waiver-of-subrogation,
    # now merged into a single checkbox each) are intentionally dropped — writing to a JSON
    # key with no live field would never be visible in the UI or exported documents.
    "liability_data": {
        "cgl_occurrence_form": "commercial_general_liability_occurrence_form",
        "property_damage_only": "property_damage_only",
        "combined_pd_bi": "combined_property_damage_amp_bodily_injury",
        "cgl_deductible": "commercial_general_liability_occurrence_form_deductible",
        "cgl_limit": "commercial_general_liability_occurrence_form_limit",
        "tenants_legal_sq_footage": "tenants_legal_sq_ft",
        "tenants_legal_deductible": "tenants_legal_deductible",
        "tenants_legal_limit": "tenants_legal_limit",
        "notice_30_days": "30_days_notice_of_cancellation_by_insurer",
        "notice_60_days": "60_days_notice_of_cancellation_by_insurer",
        "hold_harmless_clause": "hold_harmless_clause_in_favour_of",
        "waiver_of_subrogation": "waiver_of_subrogation_in_favour_of",
        "employers_bodily_injury": "employers_bodily_injury_provides_primary_liability",
        "voluntary_compensation": "voluntary_compensation_for_employees_written_in_addition_to_employers_liability",
        "employee_benefits_eo": "employee_benefits_e_amp_o",
        "crane_hoist_liability": "crane_hoist_operators_liability_also_referred_to_as_rigger_s_hook_liability",
        "xcu_removal": "removal_of_xcu_exclusion_explosion_collapse_underground",
        "rip_and_tear": "rip_and_tear",
        "broad_form_completed_ops": "broad_form_completed_operations",
        "limited_pollution": "limited_pollution_liability_sudden_amp_accidental",
        "non_owned_auto": "non_owned_automobile_liability_spf_6",
        "noa_deductible": "non_owned_automobile_liability_spf_6_deductbile",  # live field name typo, kept verbatim
        "noa_limit": "non_owned_automobile_liability_spf_6_limit",
        "sef94": "damage_to_hired_auto",
        "sef94_deductible": "damage_to_hired_deductible",
        "sef94_limit": "damage_to_hired_auto_limit",
        "contractors_pollution": "contractor_s_pollution_liability_cpl_separate_application_required",
        "umbrella_liability": "umbrella_liability_separate_application_required",
    },
    # Re-verified 2026-10-10 against live FormComponent #356 (commercial_contract_equipment).
    "multi_peril_data": {
        "cef_coverage": "contractors_equipment",
        "cef_rc": "contractors_equipment_replacment_cost",  # live field name typo, kept verbatim
        "cef_deductible": "contractors_equipment_deductible",
        "cef_limit": "contractors_equipment_limit",
        "rented_borrowed_equipment": "rented_borrowed_equipment_extension",
        "rented_borrowed_equipment_limit": "rented_borrowed_equipment_extension_limit",
        "rental_charge_reimbursement": "rental_charge_re_imbursement_for_substitutes",
        "rental_charge_reimbursement_limit": "rental_charge_re_imbursement_for_substitutes_limit",
        "contractors_loss_income": "contractors_loss_of_income",
        "contractors_loss_income_limit": "contractors_loss_of_income_limit",
        "permission_rent_loan": "permission_to_rent_loan_insured_s_equipment_to_other_contractors",
        "tool_floater": "tool_floater",
        "tf_under_deductible": "tools_under_1000_deductible",
        "tf_under_limit": "tools_under_1000_limit",
        "tf_over_deductible": "tools_over_1000_deductible",
        "tf_over_limit": "tools_over_1000_limit",
        "installation_floater": "installation_floater",
        "installation_project_deductible": "installation_floater_any_one_project_deductible",
        "installation_project_limit": "installation_floater_any_one_project_limit",
        "installation_transit_limit": "installation_floater_transit_limit",
        "installation_other_limit": "installation_floater_any_other_limit",
    },
    # Re-verified 2026-10-10 against live FormComponent #339 (coverage_business_interruption).
    "business_interruption_data": {
        "als_profits": "als_profits",
        "als_12_months": "als_12_months",
        "als_18_months": "als_18_months",
        "als_24_months": "als_24_months",
        "als_include_ordinary_payroll": "als_include_ordinary_payroll",
        "als_payroll_90_days": "als_payroll_90_days",
        "als_payroll_180_days": "als_payroll_180_days",
        "als_off_premises_utilities": "als_off_premises_utilities",
        "als_off_premises_utilities_limit": "als_off_premises_utilities_limit",
        "als_contingent_recipient": "als_contingent_recipient",
        "als_contingent_recipient_limit": "als_contingent_recipient_limit",
        "als_contingent_contributing": "als_contingent_contributing",
        "als_contingent_contributing_limit": "als_contingent_contributing_limit",
        "specified_profits": "specified_profits_required",
        "specified_limit": "specified_profits_limit",
        "specified_12_months": "specified_12_months",
        "specified_18_months": "specified_18_months",
        "specified_24_months": "specified_24_months",
        "specified_include_ordinary_payroll": "specified_include_ordinary_payroll",
        "specified_payroll_90_days": "specified_payroll_90_days",
        "specified_payroll_90_days_limit": "specified_payroll_90_days_limit",
        "specified_payroll_180_days": "specified_payroll_180_days",
        "specified_payroll_180_days_limit": "specified_payroll_180_days_limit",
        "specified_off_premises_utilities": "specified_off_premises_utilities",
        "specified_off_premises_utilities_limit": "specified_off_premises_utilities_limit",
        "specified_contingent_contributing": "specified_Contingent_loss_of_income_contributing_properties",
        "specified_contingent_contributing_limit": "specified_Contingent_loss_of_income_contributing_properties_limit",
        "specified_gross_rent": "gross_rent_required",
        "specified_gross_rent_limit": "gross_rent_limit",
        "specified_extra_expense": "extra_expense_required",
        "specified_extra_expense_limit": "extra_expense_limit",
    },
    # Re-verified 2026-10-10 against live FormComponent #340 (coverage_equipment_breakdown).
    "equipment_breakdown_data": {
        "equipment_breakdown_quote_broadest": "equipment_breakdown_quote_broadest_coverage",
        "equipment_breakdown_production_machinery": "include_production_machinery",
        "equipment_breakdown_bi_follow_forms": "bi_follow_forms",
        "equipment_breakdown_deductible": "equipment_breakdown_deductible",
        "equipment_breakdown_limit": "equipment_breakdown_limit",
    },
    # Re-verified 2026-10-10 against live FormComponent #341 (coverage_crime).
    "crime_data": {
        "crime_comprehensive_3d": "comprehensive_3d",
        "crime_form_a": "form_a",
        "crime_form_b": "form_b",
        "crime_third_party_client": "third_party_client_extension",
        "crime_section1_deductible": "section_1_deductible",
        "crime_section2_deductible": "section_2_deductible",
        "crime_section3_deductible": "section_3_deductible",
        "crime_section4_deductible": "section_4_deductible",
        "crime_section5_deductible": "section_5_deductible",
        # Standard Canadian commercial crime form section order: 1=Employee Dishonesty,
        # 2=Loss Inside Premises, 3=Loss Outside Premises, 4=Money Orders & Counterfeit
        # Currency, 5=Depositors' Forgery — the application's generic "sectionN_limit"
        # maps positionally onto that section's named limit field.
        "crime_section1_limit": "section_1_employee_dishonesty_limit",
        "crime_section2_limit": "section_2_loss_inside_limit",
        "crime_section3_limit": "section_3_loss_outside_limit",
        "crime_section4_limit": "section_4_money_orders_limit",
        "crime_section5_limit": "section_5_depositors_forgery_limit",
        "social_engineering_deductible": "social_engineering_deductible",
        "social_engineering_limit": "social_engineering_fraud_limit",
    },
    # Re-verified 2026-10-10 — LegalSection.vue binds these keys directly (no "legal_" prefix
    # doubling as the old mapping assumed); legal_requirements is hand-coded, not schema-driven.
    "legal_data": {
        "legal_advice": "legal_advice",
        "legal_expense": "legal_expense",
        "legal_requirements": "legal_requirements",
    },
}

# Carrier-bundled liability items the application never explicitly asks about —
# always left at their existing (DB-default True) value for staff to confirm.
LIABILITY_BUNDLED_ITEM_LABELS = (
    "Personal & Advertising Injury Included",
    "Pollution Liability Included",
    "Non-Owned Automobile Included",
    "Hired Automobile Included",
)


def _category_field_map(cat_key: str) -> dict:
    direct = CATEGORY_DIRECT_FIELDS.get(cat_key)
    if direct is not None:
        return {k: k for k in direct}
    return CATEGORY_RENAMED_FIELDS.get(cat_key, {})


def _to_int(value: Any) -> Optional[int]:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _to_bool(value: Any) -> Optional[bool]:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        low = value.strip().lower()
        if low in ("true", "1", "yes", "on"):
            return True
        if low in ("false", "0", "no", "off"):
            return False
    return None


class CommercialApplicationMappingService:

    @staticmethod
    def pull_from_application(coverage_id: int, application_id: int) -> dict:
        """Apply mapped application fields onto the coverage + its primary location.

        Re-runnable: only overwrites the specific fields that have a mapped
        source value this time; everything else on the coverage is untouched.
        Returns {"mapped": [...], "left_default": [...]} for the staff-facing
        summary dialog.
        """
        coverage = models.CommercialPolicyCoverage.query.get_or_404(coverage_id)
        application = models.CommercialApplication.query.get_or_404(application_id)
        form_data = application.form_data or {}

        mapped, left_default = [], []

        # ── Business profile ──────────────────────────────────────────────
        for cov_field, app_key in BUSINESS_PROFILE_FIELD_MAP.items():
            raw = form_data.get(app_key)
            if raw in (None, ""):
                left_default.append({"section": "Business Profile", "field": _humanize(cov_field)})
                continue
            value = raw
            if cov_field in ("year_built", "square_footage"):
                value = _to_int(raw)
            elif cov_field == "sprinklered":
                value = _to_bool(raw)
            if value is None:
                left_default.append({"section": "Business Profile", "field": _humanize(cov_field)})
                continue
            setattr(coverage, cov_field, value)
            mapped.append({"section": "Business Profile", "field": _humanize(cov_field), "value": value})

        for cov_field in BUSINESS_PROFILE_UNMAPPED:
            left_default.append({"section": "Business Profile", "field": _humanize(cov_field)})

        full_time, part_time = _to_int(form_data.get("full_time")), _to_int(form_data.get("part_time"))
        if full_time is not None or part_time is not None:
            employees = (full_time or 0) + (part_time or 0)
            coverage.number_of_employees = employees
            mapped.append({"section": "Business Profile", "field": "Number Of Employees", "value": employees})
        else:
            left_default.append({"section": "Business Profile", "field": "Number Of Employees"})

        # ── Coverage category JSON blobs ──────────────────────────────────
        for cat_key in (
            "liability_data", "automobile_liability_data", "multi_peril_data",
            "business_interruption_data", "equipment_breakdown_data", "crime_data",
            "cyber_data", "legal_data",
        ):
            field_map = _category_field_map(cat_key)
            cat_label = _category_label(cat_key)
            existing = dict(getattr(coverage, cat_key) or {})
            changed = False
            for app_key, cov_field in field_map.items():
                raw = form_data.get(app_key)
                if raw in (None, ""):
                    continue
                existing[cov_field] = raw
                mapped.append({"section": cat_label, "field": _humanize(cov_field), "value": raw})
                changed = True
            if changed:
                setattr(coverage, cat_key, existing)
                from sqlalchemy.orm.attributes import flag_modified
                flag_modified(coverage, cat_key)

        for label in LIABILITY_BUNDLED_ITEM_LABELS:
            left_default.append({
                "section": "Liability", "field": label,
                "note": "Carrier-bundled item — application does not ask; confirm manually.",
            })

        # ── Primary location ───────────────────────────────────────────────
        loc = models.CommercialPolicyCoverageLocation.query.filter_by(
            coverage_id=coverage_id
        ).order_by(models.CommercialPolicyCoverageLocation.order_position).first()
        if not loc:
            loc = models.CommercialPolicyCoverageLocation(coverage_id=coverage_id, order_position=0)
            db.session.add(loc)
            db.session.flush()

        for loc_field, candidates in LOCATION_ADDRESS_FIELD_MAP.items():
            value = next((form_data[c] for c in candidates if form_data.get(c)), None)
            if value:
                setattr(loc, loc_field, value)
                mapped.append({"section": "Location", "field": _humanize(loc_field), "value": value})
            else:
                left_default.append({"section": "Location", "field": _humanize(loc_field)})

        for app_key in LOCATION_DIRECT_FIELDS:
            raw = form_data.get(app_key)
            if raw in (None, ""):
                continue
            setattr(loc, app_key, raw)
            mapped.append({"section": "Location", "field": _humanize(app_key), "value": raw})
        loc.updated_at = datetime.utcnow()

        coverage.commercial_application_id = application_id
        coverage.updated_at = datetime.utcnow()
        db.session.commit()

        return {"mapped": mapped, "left_default": left_default}

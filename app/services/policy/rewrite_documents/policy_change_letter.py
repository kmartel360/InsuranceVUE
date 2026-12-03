"""Built-in, on-request All-Risks branded Policy Change Request PDF generator."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import sqlalchemy as sa
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen import canvas as pdfcanvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

import models
from app.extensions import db
from app.services.policy import rewrite_change_service, rewrite_lines
from app.services.policy.rewrite_auto_quote_service import (
    PolicyRewriteQuoteError,
    assigned_office_details,
)
from app.services.policy.rewrite_documents import service
from app.services.policy.rewrite_documents.auto_quote_proposal import (
    _esc,
    _fmt_date,
    _fmt_postal,
    _format_address,
    _to_float,
)
from app.services.policy.rewrite_documents.home_quote_proposal import (
    FRIENDLY_COVERAGE_LABELS as _HOME_COVERAGE_LABELS,
    _risk_address_line,
)
from app.utils.core.settings_service import SettingsService, app_now

# ─── All-Risks Executive Brand Palette (matches auto_binder.py / home_binder.py) ───
BRAND_BLUE = colors.HexColor("#009DDC")
BRAND_BLUE_DARK = colors.HexColor("#007FB3")
BRAND_NAVY = colors.HexColor("#1B2430")
TEXT_PRIMARY = colors.HexColor("#1F2429")
TEXT_SECONDARY = colors.HexColor("#4B5563")
TEXT_MUTED = colors.HexColor("#6B7280")
BORDER_LIGHT = colors.HexColor("#D5DEE7")
BORDER_SUBTLE = colors.HexColor("#E8EDF2")
BG_LIGHT = colors.HexColor("#F5F7F9")
BG_SUBHDR = colors.HexColor("#EDF2F7")
BG_BLUE_TINT = colors.HexColor("#EAF6FC")
BG_GREEN_TINT = colors.HexColor("#E6F6EE")
TEXT_GREEN = colors.HexColor("#0F7A54")
BG_AMBER_TINT = colors.HexColor("#FEF3C7")
TEXT_AMBER = colors.HexColor("#92400E")
BG_RED_TINT = colors.HexColor("#FEE2E2")
TEXT_RED = colors.HexColor("#991B1B")
WHITE = colors.white

PAGE_W, PAGE_H = letter
MARGIN_X = 36
CONTENT_W = PAGE_W - 2 * MARGIN_X

LOGO_PATH = Path(__file__).with_name("assets") / "all-risks-logo.png"
TORONTO = ZoneInfo("America/Toronto")
DEFAULT_BROKERAGE_NAME = "All-Risks Insurance Brokers Limited"

_FALLBACK_CATEGORIES = (
    "POLICY CHANGE",
    "ENDORSEMENT",
    "AUTO FORMS",
    "COMMERCIAL",
    "GENERAL FORMS",
    "General Documents",
)

# ─── Coverage & Label Dictionaries ──────────────────────────────────────────────────
_AUTO_COVERAGE_LABELS: dict[str, str] = {
    "tpl": "Third-Party Liability (BI & PD)",
    "accident_benefits": "Statutory Accident Benefits",
    "dcpd": "Direct Compensation – Property Damage (DCPD)",
    "uninsured_auto": "Uninsured Automobile",
    "collision": "Collision or Upset",
    "comprehensive": "Comprehensive",
    "all_perils": "All Perils",
    "specified_perils": "Specified Perils",
    "loss_of_use": "OPCF 20 — Loss of Use (Rental Vehicle)",
    "opcf_20": "OPCF 20 — Loss of Use (Rental Vehicle)",
    "opcf27": "OPCF 27 — Damage to Non-Owned Automobiles",
    "opcf_27": "OPCF 27 — Damage to Non-Owned Automobiles",
    "opcf_27b": "OPCF 27B — Business Operations (Non-Owned Autos)",
    "opcf_5a": "OPCF 5A — Permission to Rent or Lease",
    "opcf_19": "OPCF 19 — Limiting the Amount Paid for Loss/Damage",
    "opcf_19a": "OPCF 19A — Agreed Value of Automobiles",
    "opcf_21a": "OPCF 21A — Monthly Reporting Basis Fleet",
    "opcf_21b": "OPCF 21B — Blanket Basis Fleet",
    "opcf_23a": "OPCF 23A — Mortgage / Lienholder Endorsement",
    "opcf_23b": "OPCF 23B — Mortgage Endorsement (Broad Form)",
    "opcf_25a": "OPCF 25A — Alteration (Non-Owned Trailers / Attached)",
    "opcf_30": "OPCF 30 — Removing Coverage for Attached Machinery",
    "opcf_35": "OPCF 35 — Emergency Road Service",
    "opcf_40": "OPCF 40 — Fire & Theft Deductible",
    "opcf_43": "OPCF 43 — Removing Depreciation Deduction",
    "opcf_44": "OPCF 44R — Family Protection Endorsement",
    "opcf_44r": "OPCF 44R — Family Protection Endorsement",
    "opcf48": "OPCF 48 — Offset Tort Deductibles",
    "opcf_48": "OPCF 48 — Offset Tort Deductibles",
}

_DRIVER_ROLE_LABELS: dict[str, str] = {
    "principal": "Principal Driver",
    "occasional": "Occasional Driver",
    "secondary": "Secondary Driver",
    "excluded": "Excluded (OPCF 28A)",
    "listed": "Listed Driver",
}

_COMMERCIAL_COV_GROUPS: tuple[tuple[str, tuple[tuple[str, str, bool], ...]], ...] = (
    (
        "BUILDING COVERAGES",
        (
            ("building", "Building", True),
            ("contents", "Contents", True),
            ("equipment", "Equipment", True),
            ("tenants_improvements", "Tenants Improvements", True),
            ("stock", "Stock", True),
            ("customers_goods", "Customers' Goods / Bailees", True),
            ("delete_same_site_clause", "Delete Same Site / Adjacent Site Clause (Building)", False),
            ("sewer_backup", "Sewer Back-Up", False),
            ("flood", "Flood", False),
            ("earthquake", "Earthquake", False),
            ("blanket_coverage", "Blanket Coverage", True),
            ("stated_amount", "Stated Amount / Waiver of Co-Insurance", True),
            ("bylaws", "By-Laws (Building)", True),
            ("extension_endorsement", "Extension Endorsement — Broadest Extensions", True),
        ),
    ),
    (
        "CONDO COVERAGES",
        (
            ("condo_unit_owners", "Commercial Condominium Unit Owners", False),
            ("condo_contingent_unit", "Coverage A — Contingent Condominium Unit", True),
            ("condo_loss_assessments", "Coverage B — Loss Assessments", True),
            ("condo_betterments", "Coverage C — Betterments & Improvements", True),
        ),
    ),
    (
        "ELECTRONIC DATA PROCESSING SYSTEMS (INCLUDING BREAKDOWN COVERAGE)",
        (
            ("electronic_data_processing", "Electronic Data Processing Systems (Incl. Breakdown)", True),
            ("off_premises_laptops", "Off-Premises Laptops", True),
        ),
    ),
    (
        "OTHER COVERAGES",
        (
            ("sign_floater", "Sign Floater", True),
        ),
    ),
)

_COMMERCIAL_NON_LOC_LABELS: dict[str, str] = {
    "contractors_equipment": "Contractors Equipment",
    "equipment_replacement_cost": "Equipment Replacement Cost",
    "rented_borrowed_equipment": "Rented / Borrowed Equipment",
    "rental_charge_reimbursement": "Rental Charge Reimbursement",
    "contractors_loss_of_income": "Contractors Loss of Income",
    "permission_to_rent": "Permission to Rent / Lease Equipment",
    "installation_floater": "Installation Floater",
    "project_site": "Project Site Coverage",
    "builders_risk": "Builders Risk",
    "transit": "Transit",
    "other_location": "Other / Unnamed Location",
    "tool_floater": "Tools Floater",
    "tools_floater": "Tools Floater",
    "tools_up_to_1000": "Tools Up to $1,000",
    "tools_over_1000": "Tools Over $1,000",
    "tools_replacement_cost": "Tools Replacement Cost",
    "miscellaneous_property": "Miscellaneous Property",
    "accounts_receivable": "Accounts Receivable",
    "valuable_papers": "Valuable Papers",
    "business_interruption_profits": "Business Interruption — Profits",
    "business_interruption_gross_earnings": "Business Interruption — Gross Earnings",
    "extra_expense": "Extra Expense",
    "rental_income": "Rental Income",
    "comprehensive_3d": "Comprehensive 3D Crime",
    "employee_dishonesty": "Employee Dishonesty",
    "form_a": "Employee Dishonesty — Form A",
    "form_b": "Employee Dishonesty — Form B",
    "third_party_extension": "Third-Party Crime Extension",
    "inside_premises": "Money & Securities (Inside Premises)",
    "outside_premises": "Money & Securities (Outside Premises)",
    "money_orders_counterfeit": "Money Orders & Counterfeit Currency",
    "money_securities_inside": "Money & Securities (Inside)",
    "money_securities_outside": "Money & Securities (Outside)",
    "depositors_forgery": "Depositors Forgery",
    "social_engineering": "Social Engineering Fraud",
    "computer_fraud": "Computer Fraud",
    "equipment_breakdown": "Equipment Breakdown",
}

_COMMERCIAL_LIABILITY_LABELS: dict[str, str] = {
    "general_aggregate": "General Aggregate Limit",
    "each_occurrence": "Each Occurrence Limit",
    "commercial_general_liability": "Commercial General Liability (CGL)",
    "products_completed_operations": "Products & Completed Operations",
    "personal_injury": "Personal Injury",
    "personal_advertising_injury": "Personal & Advertising Injury",
    "medical_payments": "Medical Payments",
    "tenants_legal_liability": "Tenants Legal Liability",
    "pollution_extension": "Pollution Liability Extension",
    "non_owned_automobiles": "Non-Owned Automobile (SPF 6)",
    "non_owned_auto": "Non-Owned Automobile (SPF 6)",
    "hired_automobiles": "Damage to Hired Automobiles (SEF 94)",
    "legal_liability_non_owned_auto": "Damage to Hired Automobiles (SEF 94)",
    "contractors_pollution_liability": "Contractors Pollution Liability",
    "umbrella_liability": "Umbrella / Excess Liability",
    "employers_liability": "Employers Liability",
    "employee_benefits_liability": "Employee Benefits Liability",
    "employee_benefits_eo": "Employee Benefits E&O",
    "cross_liability": "Cross Liability",
    "waiver_of_subrogation": "Waiver of Subrogation",
    "notice_30_days": "30 Days Notice of Cancellation",
    "notice_60_days": "60 Days Notice of Cancellation",
    "hold_harmless": "Hold Harmless Agreement",
    "waiver_in_favour": "Waiver in Favour of Named Party",
    "employers_bodily_injury": "Employers Bodily Injury",
    "voluntary_compensation": "Voluntary Compensation",
    "crane_hoist": "Crane / Hoist Operations",
    "removal_of_xcu": "Removal of XCU Exclusion",
    "rip_and_tear": "Rip & Tear Coverage",
    "broad_form_completed_operations": "Broad Form Completed Operations",
    "limited_pollution_liability": "Limited Pollution Liability",
    "cyber_privacy_breach": "Cyber / Privacy Breach",
    "legal_advice": "Legal Advice",
    "legal_expense": "Legal Expense",
    "forest_fire_fighting": "Forest Fire Fighting Expenses",
    "limited_pollution": "Limited Pollution Liability",
    "umbrella_excess": "Umbrella / Excess Liability",
    "combined_liability": "Commercial Auto — Combined Liability",
    "bodily_injury_per_person": "Commercial Auto — Bodily Injury (Per Person)",
    "bodily_injury_per_accident": "Commercial Auto — Bodily Injury (Per Accident)",
    "property_damage": "Commercial Auto — Property Damage",
    "aggregate": "Excess / Umbrella — Aggregate Limit",
}


# ─── Formatting Helpers ─────────────────────────────────────────────────────────────
def _clean(value: Any) -> str:
    return " ".join(str(value or "").split())


def _fmt_money(raw: Any) -> str:
    if raw is None or raw == "":
        return "—"
    if isinstance(raw, str):
        stripped = raw.strip()
        if not stripped:
            return "—"
        cleaned = stripped.replace("$", "").replace(",", "").strip()
        try:
            num = float(cleaned)
        except ValueError:
            return stripped
        if abs(num - round(num)) < 1e-6:
            return f"${int(round(num)):,}"
        return f"${num:,.2f}"
    val = _to_float(raw)
    if val is None:
        return _clean(raw) or "—"
    if abs(val - round(val)) < 1e-6:
        return f"${int(round(val)):,}"
    return f"${val:,.2f}"


def _fmt_signed_money(raw: Any) -> str:
    val = _to_float(raw)
    if val is None:
        return "Pending insurer rating"
    if abs(val) < 1e-6:
        return "$0.00"
    sign = "+" if val > 0 else "-"
    return f"{sign}${abs(val):,.2f}"


def _fmt_bool(value: Any) -> str:
    if value is True:
        return "Yes"
    if value is False:
        return "No"
    return "—"


def _fmt_effective_dt(value: datetime | None) -> str:
    if value is None:
        return "—"
    aware = value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
    local = aware.astimezone(TORONTO)
    return local.strftime("%b %d, %Y at %I:%M %p %Z").replace(" 0", " ")


def _fmt_title_label(raw: Any) -> str:
    text = _clean(raw)
    if not text:
        return ""
    return text.replace("_", " ").replace("-", " ").title()


def _format_named_insureds(insureds: list[dict[str, Any]] | None) -> str:
    names: list[str] = []
    for row in insureds or []:
        if not isinstance(row, dict):
            continue
        name = _clean(row.get("company_name")) or _clean(
            " ".join(filter(None, (row.get("first_name"), row.get("last_name"))))
        )
        if name:
            names.append(name)
    return ", ".join(names) or "Valued Client"


def _format_address_obj(addr: dict[str, Any] | None) -> str:
    if not isinstance(addr, dict):
        return ""
    return _format_address(addr) or ""


def _vehicle_identity(vehicle: dict[str, Any]) -> str:
    return (
        _clean(vehicle.get("vehicle_key"))
        or _clean(vehicle.get("vehicle_uuid"))
        or _clean(vehicle.get("vin"))
        or _vehicle_label(vehicle)
    )


def _vehicle_label(vehicle: dict[str, Any]) -> str:
    ymm = _clean(vehicle.get("year_make_model")) or _clean(
        " ".join(
            str(vehicle.get(k)).strip()
            for k in ("year", "make", "model")
            if vehicle.get(k) not in (None, "")
        )
    )
    return ymm or "Automobile"


def _vehicle_label_with_vin(vehicle: dict[str, Any]) -> str:
    label = _vehicle_label(vehicle)
    vin = _clean(vehicle.get("vin"))
    return f"{label} · VIN {vin}" if vin else label


def _driver_field(driver: dict[str, Any], key: str) -> Any:
    val = driver.get(key)
    if val not in (None, ""):
        return val
    snap = driver.get("member_snapshot")
    if isinstance(snap, dict):
        return snap.get(key)
    return None


def _driver_identity(driver: dict[str, Any]) -> str:
    mid = driver.get("member_id")
    if mid is not None:
        return f"member:{mid}"
    lic = _clean(_driver_field(driver, "licence_number"))
    if lic:
        return f"lic:{lic.upper()}"
    return f"name:{_driver_name(driver).lower()}|{_clean(_driver_field(driver, 'date_of_birth'))}"


def _driver_name(driver: dict[str, Any]) -> str:
    return (
        _clean(" ".join(filter(None, (_driver_field(driver, "first_name"), _driver_field(driver, "last_name")))))
        or "Listed Driver"
    )


def _driver_summary_line(driver: dict[str, Any]) -> str:
    parts = [_driver_name(driver)]
    prov = _clean(_driver_field(driver, "licence_province")).upper()
    lclass = _clean(_driver_field(driver, "licence_class"))
    lic = _clean(_driver_field(driver, "licence_number"))
    cred = " ".join(p for p in (prov, f"Class {lclass}" if lclass else "") if p)
    if cred:
        parts.append(cred)
    if lic:
        parts.append(lic)
    return " · ".join(parts)


def _driver_assignments_for_driver(
    driver: dict[str, Any],
    vehicles_by_key: dict[str, dict[str, Any]],
) -> list[tuple[str, str, str]]:
    """Return list of (vehicle_label, vin, role_label) — never using unit numbers."""
    raw_list = driver.get("vehicle_assignments")
    pairs: list[tuple[str, str]] = []
    if isinstance(raw_list, list):
        for entry in raw_list:
            if not isinstance(entry, dict):
                continue
            vkey = _clean(entry.get("vehicle_key"))
            role = _clean(entry.get("role"))
            if vkey and role:
                pairs.append((vkey, role))
    elif driver.get("principal_vehicle_key") and driver.get("role"):
        pairs.append((_clean(driver.get("principal_vehicle_key")), _clean(driver.get("role"))))

    out: list[tuple[str, str, str]] = []
    for vkey, role in pairs:
        veh = vehicles_by_key.get(vkey)
        v_label = _vehicle_label(veh) if veh else "Insured Automobile"
        v_vin = _clean(veh.get("vin")) if veh else "—"
        role_label = _DRIVER_ROLE_LABELS.get(role.lower(), _fmt_title_label(role))
        out.append((v_label, v_vin or "—", role_label))
    return out


def _principal_driver_for_vehicle(
    vehicle_key: str,
    drivers: list[dict[str, Any]],
) -> str | None:
    for drv in drivers:
        raw_list = drv.get("vehicle_assignments")
        if isinstance(raw_list, list):
            for entry in raw_list:
                if (
                    isinstance(entry, dict)
                    and _clean(entry.get("vehicle_key")) == vehicle_key
                    and _clean(entry.get("role")).lower() == "principal"
                ):
                    return _driver_name(drv)
        elif (
            _clean(drv.get("principal_vehicle_key")) == vehicle_key
            and _clean(drv.get("role")).lower() == "principal"
        ):
            return _driver_name(drv)
    return None


def _cov_map(vehicle: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(c["coverage_code"]): c
        for c in (vehicle.get("coverages") or [])
        if isinstance(c, dict) and c.get("coverage_code")
    }


def _cov_included(cov: dict[str, Any] | None) -> bool:
    if not cov:
        return False
    if "state" in cov:
        return cov["state"] == "included"
    return not cov.get("is_waived", True)


def _format_opcf43_term(cov: dict[str, Any]) -> str | None:
    raw_notes = str(cov.get("notes") or "").strip()
    if raw_notes and raw_notes.isdigit():
        return f"{int(raw_notes)} Months"
    if raw_notes and not raw_notes.startswith("{"):
        return raw_notes
    if cov.get("limit_amount") is not None:
        months = _to_float(cov["limit_amount"])
        if months is not None:
            return f"{int(months)} Months"
    return None


def _format_auto_coverage_summary(cov: dict[str, Any] | None) -> str:
    if not cov:
        return "Not Included"
    code = str(cov.get("coverage_code") or "")
    if code == "dcpd" and cov.get("state") == "excluded":
        return "Declined (OPCF 49)"
    if not _cov_included(cov):
        return "Not Included"
    parts: list[str] = []
    if code == "opcf_43":
        term = _format_opcf43_term(cov)
        if term:
            parts.append(term)
    elif cov.get("limit_amount") is not None:
        parts.append(f"{_fmt_money(cov['limit_amount'])} Limit")
    if cov.get("deductible") is not None:
        parts.append(f"{_fmt_money(cov['deductible'])} Ded.")
    return " · ".join(parts) if parts else "Included"


def _build_lienholder_line(vehicle: dict[str, Any]) -> str | None:
    name = _clean(vehicle.get("lienholder_name"))
    if not name:
        return None
    addr1 = _clean(vehicle.get("lienholder_address1")) or _clean(vehicle.get("lienholder_address"))
    addr2 = _clean(vehicle.get("lienholder_address2"))
    street = ", ".join(p for p in (addr1, addr2) if p)
    city = _clean(vehicle.get("lienholder_city"))
    prov = _clean(vehicle.get("lienholder_province")).upper()
    postal = _fmt_postal(vehicle.get("lienholder_postal") or vehicle.get("lienholder_postal_code"))
    prov_post = " ".join(p for p in (prov, postal) if p)
    city_part = ", ".join(p for p in (city, prov_post) if p)
    return ", ".join(p for p in (name, street, city_part) if p)


def _format_commercial_loc_address(location: dict[str, Any]) -> str:
    addr = location.get("address")
    text = _format_address_obj(addr) if isinstance(addr, dict) else ""
    return text or "Commercial Risk Location"


# ─── Diff & Section Builders ────────────────────────────────────────────────────────
def _diff_policy_level(
    before_snapshot: dict[str, Any],
    after_snapshot: dict[str, Any],
) -> list[tuple[str, str, str, str]]:
    rows: list[tuple[str, str, str, str]] = []
    b_ins = _format_named_insureds(before_snapshot.get("named_insureds"))
    a_ins = _format_named_insureds(after_snapshot.get("named_insureds"))
    if b_ins != a_ins:
        rows.append(("UPDATED", "Named Insured", b_ins, a_ins))

    b_mail = _format_address_obj((before_snapshot.get("resolved_addresses") or {}).get("mailing"))
    a_mail = _format_address_obj((after_snapshot.get("resolved_addresses") or {}).get("mailing"))
    if b_mail != a_mail:
        rows.append(("UPDATED", "Mailing Address", b_mail or "—", a_mail or "—"))

    b_risk = _format_address_obj((before_snapshot.get("resolved_addresses") or {}).get("risk"))
    a_risk = _format_address_obj((after_snapshot.get("resolved_addresses") or {}).get("risk"))
    if b_risk != a_risk:
        rows.append(("UPDATED", "Risk Address", b_risk or "—", a_risk or "—"))
    return rows


def _analyze_auto_change(
    before_contract: dict[str, Any],
    after_contract: dict[str, Any],
    *,
    is_commercial_auto: bool,
    driver_removal_reason: str | None = None,
    opcf_28a_required: bool | None = None,
) -> dict[str, Any]:
    b_vehicles = list(before_contract.get("vehicles") or [])
    a_vehicles = list(after_contract.get("vehicles") or [])
    b_vmap = {_vehicle_identity(v): v for v in b_vehicles}
    a_vmap = {_vehicle_identity(v): v for v in a_vehicles}

    b_drivers = list(before_contract.get("drivers") or [])
    a_drivers = list(after_contract.get("drivers") or [])
    b_dmap = {_driver_identity(d): d for d in b_drivers}
    a_dmap = {_driver_identity(d): d for d in a_drivers}

    removed_vehicles = [v for k, v in b_vmap.items() if k not in a_vmap]
    added_vehicles = [v for k, v in a_vmap.items() if k not in b_vmap]
    updated_vehicles: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for k, a_veh in a_vmap.items():
        if k in b_vmap and b_vmap[k] != a_veh:
            updated_vehicles.append((b_vmap[k], a_veh))

    removed_drivers = [d for k, d in b_dmap.items() if k not in a_dmap]
    added_drivers = [d for k, d in a_dmap.items() if k not in b_dmap]
    updated_drivers: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for k, a_drv in a_dmap.items():
        if k in b_dmap and b_dmap[k] != a_drv:
            updated_drivers.append((b_dmap[k], a_drv))

    diff_rows: list[tuple[str, str, str, str]] = []

    # Vehicle diffs (never use unit numbers)
    for veh in removed_vehicles:
        diff_rows.append(("REMOVED", "Vehicle", _vehicle_label_with_vin(veh), "Deleted from policy"))
    for veh in added_vehicles:
        item_label = "Replacement Vehicle" if removed_vehicles else "Vehicle"
        diff_rows.append(("ADDED", item_label, "—", _vehicle_label_with_vin(veh)))
        lh = _build_lienholder_line(veh)
        if lh:
            role_lbl = "Lessor" if _clean(veh.get("ownership")).lower() == "leased" else "Lienholder"
            diff_rows.append(("ADDED", role_lbl, "—", lh))

    for b_veh, a_veh in updated_vehicles:
        v_title = _vehicle_label(a_veh)
        b_lh = _build_lienholder_line(b_veh)
        a_lh = _build_lienholder_line(a_veh)
        if b_lh != a_lh:
            action = "ADDED" if not b_lh else ("REMOVED" if not a_lh else "UPDATED")
            diff_rows.append((action, f"Lienholder ({v_title})", b_lh or "None", a_lh or "Removed"))

        for field_key, field_lbl in (
            ("vin", "VIN"),
            ("year", "Year"),
            ("make", "Make"),
            ("model", "Model"),
            ("ownership", "Ownership"),
            ("use_code", "Use"),
            ("use_class", "Use Class"),
            ("annual_km", "Annual KM"),
            ("km_one_way", "Commute One-Way KM"),
            ("business_km", "Business KM"),
            ("business_pct", "Business %"),
            ("pleasure_pct", "Pleasure %"),
            ("winter_tires", "Winter Tires"),
            ("normal_radius", "Normal Radius"),
            ("max_radius", "Max Radius"),
            ("gvw", "GVW"),
        ):
            if b_veh.get(field_key) != a_veh.get(field_key):
                b_raw = b_veh.get(field_key)
                a_raw = a_veh.get(field_key)
                diff_rows.append((
                    "UPDATED",
                    f"{field_lbl} ({v_title})",
                    _fmt_bool(b_raw) if isinstance(b_raw, bool) else (_clean(b_raw) or "—"),
                    _fmt_bool(a_raw) if isinstance(a_raw, bool) else (_clean(a_raw) or "—"),
                ))

        b_cm = _cov_map(b_veh)
        a_cm = _cov_map(a_veh)
        for code in sorted(set(b_cm) | set(a_cm)):
            b_str = _format_auto_coverage_summary(b_cm.get(code))
            a_str = _format_auto_coverage_summary(a_cm.get(code))
            if b_str != a_str:
                lbl = _AUTO_COVERAGE_LABELS.get(code, _fmt_title_label(code))
                action = (
                    "ADDED"
                    if b_str == "Not Included"
                    else ("REMOVED" if a_str == "Not Included" else "UPDATED")
                )
                diff_rows.append((action, f"{lbl} ({v_title})", b_str, a_str))

    # Driver diffs (never use driver/unit numbers)
    for drv in removed_drivers:
        lic = _clean(_driver_field(drv, "licence_number"))
        dob = _clean(_driver_field(drv, "date_of_birth"))
        rem_parts = [_driver_name(drv)]
        if lic:
            rem_parts.append(f"Lic: {lic}")
        if dob:
            rem_parts.append(f"DOB: {dob}")
        diff_rows.append(("REMOVED", "Driver", " · ".join(rem_parts), "Deleted from policy"))
    for drv in added_drivers:
        diff_rows.append(("ADDED", "Driver", "—", _driver_summary_line(drv)))

    # Assignment diffs for all vehicles after change
    common_vkeys = set(b_vmap) & set(a_vmap)
    for a_veh in a_vehicles:
        vk = _vehicle_identity(a_veh)
        prev_p = _principal_driver_for_vehicle(vk, b_drivers) if vk in b_vmap else None
        curr_p = _principal_driver_for_vehicle(vk, a_drivers)
        if vk in b_vmap and prev_p != curr_p:
            diff_rows.append((
                "UPDATED",
                f"Principal Driver ({_vehicle_label(a_veh)})",
                prev_p or "Unassigned",
                curr_p or "Unassigned",
            ))

    def _driver_role_map(drv: dict[str, Any]) -> dict[str, str]:
        roles: dict[str, str] = {}
        raw_list = drv.get("vehicle_assignments")
        if isinstance(raw_list, list):
            for entry in raw_list:
                if not isinstance(entry, dict):
                    continue
                vkey = _clean(entry.get("vehicle_key"))
                role = _clean(entry.get("role")).lower()
                if vkey and role:
                    roles[vkey] = role
        elif drv.get("principal_vehicle_key") and drv.get("role"):
            roles[_clean(drv.get("principal_vehicle_key"))] = _clean(drv.get("role")).lower()
        return roles

    has_non_principal_assignment_change = False
    for b_drv, a_drv in updated_drivers:
        d_name = _driver_name(a_drv)
        for fk, flbl in (
            ("licence_number", "Licence #"),
            ("licence_class", "Licence Class"),
            ("occupation", "Occupation"),
        ):
            if _driver_field(b_drv, fk) != _driver_field(a_drv, fk):
                diff_rows.append((
                    "UPDATED",
                    f"{flbl} ({d_name})",
                    _clean(_driver_field(b_drv, fk)) or "—",
                    _clean(_driver_field(a_drv, fk)) or "—",
                ))
        if (b_drv.get("convictions") or []) != (a_drv.get("convictions") or []):
            diff_rows.append((
                "UPDATED",
                f"Convictions ({d_name})",
                f"{len(b_drv.get('convictions') or [])} recorded",
                f"{len(a_drv.get('convictions') or [])} recorded",
            ))
        if (b_drv.get("claims") or []) != (a_drv.get("claims") or []):
            diff_rows.append((
                "UPDATED",
                f"Claims ({d_name})",
                f"{len(b_drv.get('claims') or [])} recorded",
                f"{len(a_drv.get('claims') or [])} recorded",
            ))
        if (b_drv.get("suspensions") or []) != (a_drv.get("suspensions") or []):
            diff_rows.append((
                "UPDATED",
                f"Suspensions ({d_name})",
                f"{len(b_drv.get('suspensions') or [])} recorded",
                f"{len(a_drv.get('suspensions') or [])} recorded",
            ))
        b_roles = _driver_role_map(b_drv)
        a_roles = _driver_role_map(a_drv)
        for vk in sorted((set(b_roles) | set(a_roles)) & common_vkeys):
            b_role = b_roles.get(vk)
            a_role = a_roles.get(vk)
            if b_role == a_role:
                continue
            # Principal-to-unassigned or unassigned-to-principal already covered above
            if {b_role, a_role} <= {"principal", None}:
                continue
            has_non_principal_assignment_change = True
            v_lbl = _vehicle_label(a_vmap[vk])
            b_rlbl = _DRIVER_ROLE_LABELS.get(b_role, _fmt_title_label(b_role)) if b_role else "Unassigned"
            a_rlbl = _DRIVER_ROLE_LABELS.get(a_role, _fmt_title_label(a_role)) if a_role else "Unassigned"
            action = "ADDED" if not b_role else ("REMOVED" if not a_role else "UPDATED")
            diff_rows.append((action, f"Driver Assignment ({d_name} · {v_lbl})", b_rlbl, a_rlbl))

    # Choose crisp pill text (ignore driver assignment churn caused purely by vehicle substitution)
    has_veh = bool(added_vehicles or removed_vehicles or updated_vehicles)
    has_driver_profile_change = any(
        _driver_field(b_d, fk) != _driver_field(a_d, fk)
        for b_d, a_d in updated_drivers
        for fk in ("licence_number", "licence_class", "occupation", "convictions", "claims", "suspensions")
    )
    has_existing_veh_reassignment = has_non_principal_assignment_change or any(
        vk in b_vmap
        and _principal_driver_for_vehicle(vk, b_drivers)
        != _principal_driver_for_vehicle(vk, a_drivers)
        for a_veh in a_vehicles
        for vk in (_vehicle_identity(a_veh),)
    )
    has_drv = bool(
        added_drivers or removed_drivers or has_driver_profile_change or has_existing_veh_reassignment
    )
    if has_veh and has_drv:
        pill_text = "VEHICLE & DRIVER CHANGE"
    elif added_vehicles and removed_vehicles:
        pill_text = "COMMERCIAL VEHICLE CHANGE" if is_commercial_auto else "VEHICLE SUBSTITUTION"
    elif added_vehicles:
        pill_text = "ADD COMMERCIAL VEHICLE" if is_commercial_auto else "ADD VEHICLE"
    elif removed_vehicles:
        pill_text = "REMOVE COMMERCIAL VEHICLE" if is_commercial_auto else "REMOVE VEHICLE"
    elif updated_vehicles:
        pill_text = "COMMERCIAL VEHICLE CHANGE" if is_commercial_auto else "VEHICLE COVERAGE UPDATE"
    elif added_drivers and not removed_drivers:
        pill_text = "ADD DRIVER"
    elif removed_drivers and not added_drivers:
        pill_text = "REMOVE DRIVER"
    elif has_drv:
        pill_text = "DRIVER UPDATE"
    else:
        pill_text = "AUTO ENDORSEMENT"

    return {
        "pill_text": pill_text,
        "diff_rows": diff_rows,
        "added_vehicles": added_vehicles,
        "removed_vehicles": removed_vehicles,
        "updated_vehicles": [a for _, a in updated_vehicles],
        "added_drivers": added_drivers,
        "removed_drivers": removed_drivers,
        "updated_drivers": [a for _, a in updated_drivers],
        "all_after_vehicles": a_vehicles,
        "all_before_vehicles": b_vehicles,
        "all_after_drivers": a_drivers,
        "all_before_drivers": b_drivers,
        "driver_removal_reason": _clean(driver_removal_reason) or None,
        "opcf_28a_required": opcf_28a_required,
    }


def _summarize_commercial_location_coverages(location: dict[str, Any]) -> str:
    cov_block = location.get("coverages") or {}
    covs = cov_block.get("coverages") if isinstance(cov_block, dict) else {}
    if not isinstance(covs, dict):
        return "Details below"
    parts: list[str] = []
    if (covs.get("broad_form") or {}).get("included"):
        parts.append("Broad Form")
    elif (covs.get("named_perils") or {}).get("included"):
        parts.append("Named Perils")
    if (covs.get("replacement_cost") or {}).get("included"):
        parts.append("RC")
    elif (covs.get("actual_cash_value") or {}).get("included"):
        parts.append("ACV")
    short_labels = (
        ("building", "Bldg"),
        ("contents", "Contents"),
        ("equipment", "Equip"),
        ("tenants_improvements", "TI"),
        ("stock", "Stock"),
        ("electronic_data_processing", "EDP"),
        ("sign_floater", "Sign"),
    )
    for key, short in short_labels:
        entry = covs.get(key)
        if isinstance(entry, dict) and entry.get("limit") not in (None, ""):
            parts.append(f"{short} {_fmt_money(entry['limit'])}")
    return " · ".join(parts) if parts else "See location coverage schedule"


def _analyze_commercial_change(
    before_contract: dict[str, Any],
    after_contract: dict[str, Any],
) -> dict[str, Any]:
    b_locs = list(before_contract.get("locations") or [])
    a_locs = list(after_contract.get("locations") or [])
    b_lmap = {_clean(loc.get("location_id")) or _format_commercial_loc_address(loc): loc for loc in b_locs}
    a_lmap = {_clean(loc.get("location_id")) or _format_commercial_loc_address(loc): loc for loc in a_locs}

    removed_locations = [loc for k, loc in b_lmap.items() if k not in a_lmap]
    added_locations = [loc for k, loc in a_lmap.items() if k not in b_lmap]
    updated_locations: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for k, a_loc in a_lmap.items():
        if k in b_lmap and b_lmap[k] != a_loc:
            updated_locations.append((b_lmap[k], a_loc))

    diff_rows: list[tuple[str, str, str, str]] = []
    for loc in removed_locations:
        diff_rows.append(("REMOVED", "Risk Location", _format_commercial_loc_address(loc), "Deleted from policy"))
    for loc in added_locations:
        addr = _format_commercial_loc_address(loc)
        info = loc.get("information") or {}
        occ = _clean(info.get("occupied_as"))
        rev = info.get("annual_revenue")
        desc_parts = [addr]
        if occ:
            desc_parts.append(occ)
        if rev not in (None, ""):
            desc_parts.append(f"Revenue: {_fmt_money(rev)}")
        diff_rows.append(("ADDED", "Risk Location", "—", " · ".join(desc_parts)))
        cov_summary = _summarize_commercial_location_coverages(loc)
        diff_rows.append(("ADDED", "Location Coverages", "—", cov_summary))

    for b_loc, a_loc in updated_locations:
        b_addr = _format_commercial_loc_address(b_loc)
        addr = _format_commercial_loc_address(a_loc)
        if b_addr != addr:
            diff_rows.append(("UPDATED", "Location Address", b_addr, addr))
        b_info = b_loc.get("information") or {}
        a_info = a_loc.get("information") or {}
        if b_info.get("annual_revenue") != a_info.get("annual_revenue"):
            diff_rows.append((
                "UPDATED",
                f"Location Revenue ({addr})",
                _fmt_money(b_info.get("annual_revenue")),
                _fmt_money(a_info.get("annual_revenue")),
            ))
        if b_info.get("occupied_as") != a_info.get("occupied_as"):
            diff_rows.append((
                "UPDATED",
                f"Occupancy ({addr})",
                _clean(b_info.get("occupied_as")) or "—",
                _clean(a_info.get("occupied_as")) or "—",
            ))
        if (b_loc.get("coverages") or {}) != (a_loc.get("coverages") or {}):
            diff_rows.append((
                "UPDATED",
                f"Location Coverages ({addr})",
                _summarize_commercial_location_coverages(b_loc),
                _summarize_commercial_location_coverages(a_loc),
            ))
        if b_info != a_info and b_info.get("annual_revenue") == a_info.get("annual_revenue") and b_info.get("occupied_as") == a_info.get("occupied_as"):
            diff_rows.append(("UPDATED", f"Location Details ({addr})", "Previous details", "Updated (see below)"))

    def _fmt_comm_amount_entry(entry: Any, *, show_deductible: bool = True) -> str:
        if not isinstance(entry, dict):
            return "Not Included"
        included = entry.get("included")
        if included is False:
            return "Not Included"
        if included is not True and entry.get("limit") is None and entry.get("deductible") is None:
            return "Not Included"
        limit_str = _fmt_money(entry.get("limit")) if entry.get("limit") is not None else "Included"
        if show_deductible and entry.get("deductible") is not None:
            return f"{limit_str} (Ded {_fmt_money(entry.get('deductible'))})"
        return limit_str

    def _diff_comm_cov_map(
        b_map: dict[str, Any],
        a_map: dict[str, Any],
        labels: dict[str, str],
        *,
        prefix: str = "",
        show_deductible: bool = True,
    ) -> None:
        for key in sorted(set(b_map) | set(a_map)):
            b_txt = _fmt_comm_amount_entry(b_map.get(key), show_deductible=show_deductible)
            a_txt = _fmt_comm_amount_entry(a_map.get(key), show_deductible=show_deductible)
            if b_txt != a_txt:
                base_lbl = labels.get(key, _fmt_title_label(key))
                lbl = f"{prefix} — {base_lbl}" if prefix else base_lbl
                action = "ADDED" if b_txt == "Not Included" else ("REMOVED" if a_txt == "Not Included" else "UPDATED")
                diff_rows.append((action, lbl, b_txt, a_txt))

    def _diff_comm_schedule(
        b_rows: list[dict[str, Any]],
        a_rows: list[dict[str, Any]],
        title: str,
    ) -> None:
        b_by_id = {_clean(r.get("id")) or str(i): r for i, r in enumerate(b_rows) if isinstance(r, dict)}
        a_by_id = {_clean(r.get("id")) or str(i): r for i, r in enumerate(a_rows) if isinstance(r, dict)}

        def _fmt_item(row: dict[str, Any]) -> str:
            parts = [
                _clean(row.get("year")),
                _clean(row.get("description")),
                f"S/N {_clean(row.get('serial_number'))}" if _clean(row.get("serial_number")) else "",
                _fmt_money(row.get("limit")) if row.get("limit") is not None else "",
            ]
            return " · ".join(p for p in parts if p) or "Scheduled Item"

        for k, row in b_by_id.items():
            if k not in a_by_id:
                diff_rows.append(("REMOVED", title, _fmt_item(row), "Deleted from schedule"))
        for k, row in a_by_id.items():
            if k not in b_by_id:
                diff_rows.append(("ADDED", title, "—", _fmt_item(row)))
            elif b_by_id[k] != row:
                diff_rows.append(("UPDATED", title, _fmt_item(b_by_id[k]), _fmt_item(row)))

    # Non-location coverages diff (multi_peril, crime, equipment_breakdown, business_interruption, schedules + legacy fallback)
    b_nl_root = before_contract.get("non_location_coverages") or {}
    a_nl_root = after_contract.get("non_location_coverages") or {}
    _diff_comm_cov_map(b_nl_root.get("multi_peril") or {}, a_nl_root.get("multi_peril") or {}, _COMMERCIAL_NON_LOC_LABELS)
    _diff_comm_cov_map(b_nl_root.get("crime") or {}, a_nl_root.get("crime") or {}, _COMMERCIAL_NON_LOC_LABELS)
    if b_nl_root.get("coverages") or a_nl_root.get("coverages"):
        _diff_comm_cov_map(b_nl_root.get("coverages") or {}, a_nl_root.get("coverages") or {}, _COMMERCIAL_NON_LOC_LABELS)

    b_eb = b_nl_root.get("equipment_breakdown") or {}
    a_eb = a_nl_root.get("equipment_breakdown") or {}
    if b_eb != a_eb:
        b_eb_txt = _fmt_comm_amount_entry(b_eb)
        a_eb_txt = _fmt_comm_amount_entry(a_eb)
        if b_eb_txt != a_eb_txt:
            action = "ADDED" if b_eb_txt == "Not Included" else ("REMOVED" if a_eb_txt == "Not Included" else "UPDATED")
            diff_rows.append((action, "Equipment Breakdown", b_eb_txt, a_eb_txt))
        for eb_key, eb_lbl in (
            ("spoilage_limit", "Equipment Breakdown — Spoilage Limit"),
            ("production_machinery", "Equipment Breakdown — Production Machinery"),
            ("consequential_loss", "Equipment Breakdown — Consequential Loss"),
            ("business_interruption_follows_forms", "Equipment Breakdown — BI Follows Forms"),
        ):
            if b_eb.get(eb_key) != a_eb.get(eb_key):
                bv, av = b_eb.get(eb_key), a_eb.get(eb_key)
                b_s = _fmt_bool(bv) if isinstance(bv, bool) else (_fmt_money(bv) if eb_key.endswith("_limit") else (_clean(bv) or "—"))
                a_s = _fmt_bool(av) if isinstance(av, bool) else (_fmt_money(av) if eb_key.endswith("_limit") else (_clean(av) or "—"))
                diff_rows.append(("UPDATED", eb_lbl, b_s, a_s))

    b_bi = b_nl_root.get("business_interruption") or {}
    a_bi = a_nl_root.get("business_interruption") or {}
    if b_bi != a_bi:
        _flatten_generic_diff(b_bi, a_bi, prefix="Business Interruption", out=diff_rows, limit=len(diff_rows) + 12)

    _diff_comm_schedule(
        list(b_nl_root.get("equipment_schedule") or []),
        list(a_nl_root.get("equipment_schedule") or []),
        "Scheduled Equipment",
    )
    _diff_comm_schedule(
        list(b_nl_root.get("tool_schedule") or []),
        list(a_nl_root.get("tool_schedule") or []),
        "Scheduled Tools",
    )

    # Commercial liability diff (coded `liability` block + legacy `commercial_liability` fallback)
    b_liab_root = before_contract.get("liability") or before_contract.get("commercial_liability") or {}
    a_liab_root = after_contract.get("liability") or after_contract.get("commercial_liability") or {}
    _diff_comm_cov_map(
        b_liab_root.get("coverages") or {},
        a_liab_root.get("coverages") or {},
        _COMMERCIAL_LIABILITY_LABELS,
        show_deductible=True,
    )
    b_lopt = b_liab_root.get("options") or {}
    a_lopt = a_liab_root.get("options") or {}
    for key in sorted(set(b_lopt) | set(a_lopt)):
        bv = bool(b_lopt.get(key))
        av = bool(a_lopt.get(key))
        if bv != av:
            lbl = _COMMERCIAL_LIABILITY_LABELS.get(key, _fmt_title_label(key))
            diff_rows.append(("ADDED" if av else "REMOVED", f"Liability Option — {lbl}", "Included" if bv else "Not Included", "Included" if av else "Not Included"))
    for lkey, llbl in (
        ("description_of_operations", "Liability — Description of Operations"),
        ("commercial_liability_type", "Commercial Liability Form"),
        ("deductible_basis", "Liability Deductible Basis"),
    ):
        bv = b_liab_root.get(lkey)
        av = a_liab_root.get(lkey)
        if bv != av:
            b_s = ", ".join(_fmt_title_label(x) for x in bv) if isinstance(bv, list) else (_fmt_title_label(bv) if lkey == "deductible_basis" else _clean(bv))
            a_s = ", ".join(_fmt_title_label(x) for x in av) if isinstance(av, list) else (_fmt_title_label(av) if lkey == "deductible_basis" else _clean(av))
            diff_rows.append(("UPDATED", llbl, b_s or "—", a_s or "—"))

    for sub_key, sub_lbl in (("auto_insurance", "Commercial Auto"), ("excess_insurance", "Excess / Umbrella")):
        b_sub = b_liab_root.get(sub_key) or {}
        a_sub = a_liab_root.get(sub_key) or {}
        if b_sub != a_sub:
            if bool(b_sub.get("included")) != bool(a_sub.get("included")):
                av = bool(a_sub.get("included"))
                diff_rows.append(("ADDED" if av else "REMOVED", sub_lbl, "Included" if b_sub.get("included") else "Not Included", "Included" if av else "Not Included"))
            for sk, sl in (("insurer", "Insurer"), ("policy_number", "Policy #")):
                if b_sub.get(sk) != a_sub.get(sk):
                    diff_rows.append(("UPDATED", f"{sub_lbl} — {sl}", _clean(b_sub.get(sk)) or "—", _clean(a_sub.get(sk)) or "—"))
            _diff_comm_cov_map(b_sub.get("coverages") or {}, a_sub.get("coverages") or {}, _COMMERCIAL_LIABILITY_LABELS, prefix=sub_lbl)
            b_sopt = b_sub.get("options") or {}
            a_sopt = a_sub.get("options") or {}
            for key in sorted(set(b_sopt) | set(a_sopt)):
                bv, av = bool(b_sopt.get(key)), bool(a_sopt.get(key))
                if bv != av:
                    diff_rows.append(("ADDED" if av else "REMOVED", f"{sub_lbl} — {_fmt_title_label(key)}", "Included" if bv else "Not Included", "Included" if av else "Not Included"))

    # Operations total annual revenue diff
    b_ops_rev = (before_contract.get("operations") or {}).get("annual_gross_revenue")
    a_ops_rev = (after_contract.get("operations") or {}).get("annual_gross_revenue")
    if b_ops_rev != a_ops_rev:
        diff_rows.append(("UPDATED", "Annual Gross Revenue (Total)", _fmt_money(b_ops_rev), _fmt_money(a_ops_rev)))

    if added_locations and not removed_locations:
        pill_text = "ADD LOCATION"
    elif removed_locations and not added_locations:
        pill_text = "REMOVE LOCATION"
    elif updated_locations:
        pill_text = "LOCATION UPDATE"
    else:
        pill_text = "COMMERCIAL ENDORSEMENT"

    return {
        "pill_text": pill_text,
        "diff_rows": diff_rows,
        "added_locations": added_locations,
        "updated_locations": [a for _, a in updated_locations],
        "removed_locations": removed_locations,
    }


def _format_home_loc_address(location: dict[str, Any]) -> str:
    prop = location.get("property")
    if isinstance(prop, dict):
        line = _clean(_risk_address_line(prop))
        if line and line != "Risk Address Pending":
            return line
        street = _clean(prop.get("street_address") or prop.get("address1"))
        city = _clean(prop.get("city"))
        prov = _clean(prop.get("province")).upper()
        postal = _fmt_postal(prop.get("postal_code"))
        prov_post = " ".join(p for p in (prov, postal) if p)
        fallback = ", ".join(p for p in (street, city, prov_post) if p)
        if fallback:
            return fallback
    addr = location.get("address")
    if isinstance(addr, dict):
        line = _format_address_obj(addr)
        if line:
            return line
    return "Insured Property Location"


def _home_locations_list(contract: dict[str, Any]) -> list[dict[str, Any]]:
    if isinstance(contract.get("locations"), list):
        return [loc for loc in contract["locations"] if isinstance(loc, dict)]
    if isinstance(contract.get("property"), dict):
        return [contract]
    return []


def _fmt_home_coverage_row(cov: dict[str, Any] | None) -> str:
    if not isinstance(cov, dict) or cov.get("status") != "included":
        return "Not Included"
    parts: list[str] = []
    if cov.get("limit_amount") not in (None, ""):
        parts.append(f"{_fmt_money(cov['limit_amount'])} Limit")
    if cov.get("deductible") not in (None, ""):
        parts.append(f"{_fmt_money(cov['deductible'])} Ded.")
    return " · ".join(parts) if parts else "Included"


def _fmt_home_mortgage_row(mort: dict[str, Any]) -> str:
    name = _clean(mort.get("name")) or "Mortgagee"
    addr = ", ".join(
        p for p in (
            _clean(mort.get("address")),
            _clean(mort.get("city")),
            " ".join(x for x in (_clean(mort.get("province")).upper(), _fmt_postal(mort.get("postal_code"))) if x),
        ) if p
    )
    return f"{name} ({addr})" if addr else name


def _diff_home_location(
    b_loc: dict[str, Any],
    a_loc: dict[str, Any],
    addr: str,
    out: list[tuple[str, str, str, str]],
) -> None:
    # Diff structured Home v2 coverages cleanly (avoid raw Python list-of-dict repr)
    b_covs = {str(c["code"]): c for c in (b_loc.get("coverages") or []) if isinstance(c, dict) and c.get("code")}
    a_covs = {str(c["code"]): c for c in (a_loc.get("coverages") or []) if isinstance(c, dict) and c.get("code")}
    for code in sorted(set(b_covs) | set(a_covs)):
        b_txt = _fmt_home_coverage_row(b_covs.get(code))
        a_txt = _fmt_home_coverage_row(a_covs.get(code))
        if b_txt != a_txt:
            lbl = _HOME_COVERAGE_LABELS.get(code, _fmt_title_label(code))
            action = "ADDED" if b_txt == "Not Included" else ("REMOVED" if a_txt == "Not Included" else "UPDATED")
            out.append((action, f"{addr} · {lbl}", b_txt, a_txt))

    # Diff structured Home v2 mortgages cleanly
    b_morts = list(b_loc.get("mortgages") or [])
    a_morts = list(a_loc.get("mortgages") or [])
    if b_morts != a_morts:
        b_mmap = {_clean(m.get("id")) or _clean(m.get("name")) or str(i): m for i, m in enumerate(b_morts) if isinstance(m, dict)}
        a_mmap = {_clean(m.get("id")) or _clean(m.get("name")) or str(i): m for i, m in enumerate(a_morts) if isinstance(m, dict)}
        for k, m in b_mmap.items():
            if k not in a_mmap:
                out.append(("REMOVED", f"{addr} · Mortgagee", _fmt_home_mortgage_row(m), "Removed"))
        for k, m in a_mmap.items():
            if k not in b_mmap:
                out.append(("ADDED", f"{addr} · Mortgagee", "—", _fmt_home_mortgage_row(m)))
            elif b_mmap[k] != m:
                out.append(("UPDATED", f"{addr} · Mortgagee", _fmt_home_mortgage_row(b_mmap[k]), _fmt_home_mortgage_row(m)))

    # Diff remaining location fields (excluding already-handled coverages & mortgages)
    b_rest = {k: v for k, v in b_loc.items() if k not in ("coverages", "mortgages")}
    a_rest = {k: v for k, v in a_loc.items() if k not in ("coverages", "mortgages")}
    _flatten_generic_diff(b_rest, a_rest, prefix=addr, out=out, limit=len(out) + 25)


def _analyze_home_change(
    before_contract: dict[str, Any],
    after_contract: dict[str, Any],
) -> dict[str, Any]:
    b_locs = _home_locations_list(before_contract)
    a_locs = _home_locations_list(after_contract)
    b_lmap = {_clean(loc.get("location_id")) or _format_home_loc_address(loc): loc for loc in b_locs}
    a_lmap = {_clean(loc.get("location_id")) or _format_home_loc_address(loc): loc for loc in a_locs}

    removed_locations = [loc for k, loc in b_lmap.items() if k not in a_lmap]
    added_locations = [loc for k, loc in a_lmap.items() if k not in b_lmap]
    updated_locations: list[tuple[dict[str, Any], dict[str, Any]]] = [
        (b_lmap[k], a_loc) for k, a_loc in a_lmap.items() if k in b_lmap and b_lmap[k] != a_loc
    ]

    diff_rows: list[tuple[str, str, str, str]] = []
    # For removed locations, show ONLY the address being removed
    for loc in removed_locations:
        diff_rows.append(("REMOVED", "Risk Location", _format_home_loc_address(loc), "Deleted from policy"))
    for loc in added_locations:
        diff_rows.append(("ADDED", "Risk Location", "—", _format_home_loc_address(loc)))
    for b_loc, a_loc in updated_locations:
        addr = _format_home_loc_address(a_loc)
        _diff_home_location(b_loc, a_loc, addr, diff_rows)

    if added_locations and not removed_locations:
        pill_text = "ADD LOCATION"
    elif removed_locations and not added_locations:
        pill_text = "REMOVE LOCATION"
    elif updated_locations:
        pill_text = "PROPERTY UPDATE"
    else:
        pill_text = "PROPERTY ENDORSEMENT"

    return {
        "pill_text": pill_text,
        "diff_rows": diff_rows,
        "added_locations": added_locations,
        "removed_locations": removed_locations,
        "updated_locations": [a for _, a in updated_locations],
    }


def _flatten_generic_diff(
    before: Any,
    after: Any,
    prefix: str = "",
    out: list[tuple[str, str, str, str]] | None = None,
    limit: int = 25,
) -> list[tuple[str, str, str, str]]:
    if out is None:
        out = []
    if len(out) >= limit or before == after:
        return out
    if isinstance(before, dict) and isinstance(after, dict):
        for key in sorted(set(before) | set(after)):
            if key in ("schema_version", "commercial_schema_version", "vehicle_key", "location_id", "member_id"):
                continue
            label = f"{prefix} · {_fmt_title_label(key)}" if prefix else _fmt_title_label(key)
            _flatten_generic_diff(before.get(key), after.get(key), label, out, limit)
        return out
    b_txt = "—" if before in (None, "", [], {}) else (_fmt_bool(before) if isinstance(before, bool) else _clean(before)[:90])
    a_txt = "—" if after in (None, "", [], {}) else (_fmt_bool(after) if isinstance(after, bool) else _clean(after)[:90])
    action = "ADDED" if b_txt == "—" else ("REMOVED" if a_txt == "—" else "UPDATED")
    out.append((action, prefix or "Contract Field", b_txt, a_txt))
    return out


# ─── ReportLab Styles & Chrome ──────────────────────────────────────────────────────
def _styles() -> dict[str, ParagraphStyle]:
    return {
        "lbl_blue": ParagraphStyle("lb", fontName="Helvetica-Bold", fontSize=6.2, leading=7.8, textColor=BRAND_BLUE_DARK),
        "lbl": ParagraphStyle("l", fontName="Helvetica-Bold", fontSize=6.1, leading=7.6, textColor=TEXT_MUTED),
        "kpi_carrier": ParagraphStyle("kc", fontName="Helvetica-Bold", fontSize=9.0, leading=11.0, textColor=BRAND_NAVY),
        "kpi_policy": ParagraphStyle("kp", fontName="Helvetica-Bold", fontSize=9.8, leading=11.8, textColor=BRAND_BLUE_DARK),
        "kpi_date": ParagraphStyle("kd", fontName="Helvetica-Bold", fontSize=9.0, leading=11.0, textColor=BRAND_NAVY),
        "val": ParagraphStyle("v", fontName="Helvetica-Bold", fontSize=9.2, leading=11.4, textColor=TEXT_PRIMARY),
        "val_sm": ParagraphStyle("vs", fontName="Helvetica", fontSize=7.5, leading=9.5, textColor=TEXT_SECONDARY),
        "sec_hdr": ParagraphStyle("sh", fontName="Helvetica-Bold", fontSize=7.4, leading=9.4, textColor=WHITE),
        "sub_hdr": ParagraphStyle("subh", fontName="Helvetica-Bold", fontSize=6.9, leading=8.8, textColor=BRAND_NAVY),
        "tbl_hdr": ParagraphStyle("th", fontName="Helvetica-Bold", fontSize=6.8, leading=8.6, textColor=WHITE),
        "tbl_hdr_r": ParagraphStyle("thr", fontName="Helvetica-Bold", fontSize=6.8, leading=8.6, textColor=WHITE, alignment=TA_RIGHT),
        "tbl_hdr_c": ParagraphStyle("thc", fontName="Helvetica-Bold", fontSize=6.8, leading=8.6, textColor=WHITE, alignment=TA_CENTER),
        "cell": ParagraphStyle("c", fontName="Helvetica", fontSize=7.3, leading=9.1, textColor=TEXT_PRIMARY),
        "cell_b": ParagraphStyle("cb", fontName="Helvetica-Bold", fontSize=7.3, leading=9.1, textColor=TEXT_PRIMARY),
        "cell_muted": ParagraphStyle("cm", fontName="Helvetica", fontSize=7.1, leading=8.8, textColor=TEXT_MUTED),
        "cell_r": ParagraphStyle("cr", fontName="Helvetica-Bold", fontSize=7.3, leading=9.1, textColor=BRAND_NAVY, alignment=TA_RIGHT),
        "cell_r_norm": ParagraphStyle("crn", fontName="Helvetica", fontSize=7.3, leading=9.1, textColor=TEXT_PRIMARY, alignment=TA_RIGHT),
        "cell_c": ParagraphStyle("cc", fontName="Helvetica", fontSize=7.3, leading=9.1, textColor=TEXT_PRIMARY, alignment=TA_CENTER),
        "badge_add": ParagraphStyle("ba", fontName="Helvetica-Bold", fontSize=6.2, leading=7.8, textColor=TEXT_GREEN, alignment=TA_CENTER),
        "badge_rem": ParagraphStyle("br", fontName="Helvetica-Bold", fontSize=6.2, leading=7.8, textColor=TEXT_RED, alignment=TA_CENTER),
        "badge_upd": ParagraphStyle("bu", fontName="Helvetica-Bold", fontSize=6.2, leading=7.8, textColor=TEXT_AMBER, alignment=TA_CENTER),
        "sig_name": ParagraphStyle("sn", fontName="Times-BoldItalic", fontSize=11.5, leading=13.5, textColor=BRAND_NAVY),
        "sig_sub": ParagraphStyle("ss", fontName="Helvetica", fontSize=6.8, leading=8.5, textColor=TEXT_MUTED),
        "legal": ParagraphStyle("lg", fontName="Helvetica", fontSize=6.4, leading=8.2, textColor=TEXT_MUTED),
    }


def _make_canvas(meta: dict[str, Any]):
    class ChangeLetterCanvas(pdfcanvas.Canvas):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._saved_states: list[dict] = []

        def showPage(self):
            self._saved_states.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            total = len(self._saved_states)
            for idx, state in enumerate(self._saved_states, start=1):
                self.__dict__.update(state)
                self._draw_chrome(idx, total)
                super().showPage()
            super().save()

        def _draw_chrome(self, page_num: int, total_pages: int):
            self.saveState()
            hdr_h = 60
            rule_y = PAGE_H - hdr_h

            # Clean white header with crisp All-Risks blue bottom rule
            self.setStrokeColor(BRAND_BLUE)
            self.setLineWidth(1.8)
            self.line(MARGIN_X, rule_y, PAGE_W - MARGIN_X, rule_y)

            if LOGO_PATH.is_file():
                logo_h = 30
                logo_w = logo_h * 3.1
                self.drawImage(
                    str(LOGO_PATH),
                    MARGIN_X,
                    rule_y + 13,
                    width=logo_w,
                    height=logo_h,
                    mask="auto",
                )

            subtitle = _clean(meta.get("subtitle"))
            title_y = rule_y + 27 if subtitle else rule_y + 22
            self.setFont("Helvetica-Bold", 14.0)
            self.setFillColor(BRAND_NAVY)
            self.drawRightString(PAGE_W - MARGIN_X, title_y, "POLICY CHANGE REQUEST")

            if subtitle:
                self.setFont("Helvetica-Bold", 7.4)
                self.setFillColor(BRAND_BLUE_DARK)
                self.drawRightString(PAGE_W - MARGIN_X, rule_y + 15, subtitle)

            brk = meta["broker"]
            y = 20
            self.setStrokeColor(BORDER_LIGHT)
            self.setLineWidth(0.6)
            self.line(MARGIN_X, y + 10, PAGE_W - MARGIN_X, y + 10)
            self.setFont("Helvetica-Bold", 6.8)
            self.setFillColor(BRAND_NAVY)
            office_line = "  |  ".join(p for p in (brk["brokerage"], brk["address"]) if p)
            self.drawString(MARGIN_X, y, office_line)
            self.setFont("Helvetica", 6.7)
            self.setFillColor(TEXT_MUTED)
            contact_line = "  ·  ".join(
                p for p in (f"{brk['name']} ({brk['title']})", brk["phone"], brk["email"]) if p
            )
            self.drawString(MARGIN_X, y - 8.2, contact_line)
            self.setFont("Helvetica-Bold", 6.8)
            self.setFillColor(TEXT_SECONDARY)
            self.drawRightString(
                PAGE_W - MARGIN_X,
                y - 3.5,
                f"Policy #{meta['policy_number']}  ·  Page {page_num} of {total_pages}",
            )
            self.restoreState()

    return ChangeLetterCanvas


def _section_bar(title: str, st: dict[str, ParagraphStyle]) -> Table:
    tbl = Table([[Paragraph(_esc(title), st["sec_hdr"])]], colWidths=[CONTENT_W])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BRAND_NAVY),
        ("LINEBEFORE", (0, 0), (0, -1), 3.0, BRAND_BLUE),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
    ]))
    return tbl


def _sub_bar(title: str, st: dict[str, ParagraphStyle]) -> Table:
    tbl = Table([[Paragraph(_esc(title), st["sub_hdr"])]], colWidths=[CONTENT_W])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BG_SUBHDR),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER_LIGHT),
        ("LINEBEFORE", (0, 0), (0, -1), 2.2, BRAND_BLUE_DARK),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 2.0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.0),
    ]))
    return tbl


def _badge_cell(action: str, st: dict[str, ParagraphStyle]) -> tuple[Paragraph, Any]:
    a = action.upper()
    if a == "ADDED":
        return Paragraph("ADDED", st["badge_add"]), BG_GREEN_TINT
    if a == "REMOVED":
        return Paragraph("REMOVED", st["badge_rem"]), BG_RED_TINT
    return Paragraph("UPDATED", st["badge_upd"]), BG_AMBER_TINT


def _build_common_top(meta: dict[str, Any], st: dict[str, ParagraphStyle]) -> list:
    story: list = []
    if meta.get("is_draft"):
        draft_bar = Table(
            [[Paragraph("DRAFT — NOT YET ISSUED (FOR REVIEW ONLY)", st["badge_upd"])]],
            colWidths=[CONTENT_W],
        )
        draft_bar.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), BG_AMBER_TINT),
            ("BOX", (0, 0), (-1, -1), 0.7, TEXT_AMBER),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 3.0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3.0),
        ]))
        story.append(draft_bar)
        story.append(Spacer(1, 4))
    policy_bar = Table(
        [[
            [Paragraph("INSURING COMPANY", st["lbl_blue"]), Spacer(1, 1), Paragraph(_esc(meta["insurer"]), st["kpi_carrier"])],
            [Paragraph("POLICY NUMBER", st["lbl_blue"]), Spacer(1, 1), Paragraph(_esc(meta["policy_number"]), st["kpi_policy"])],
            [Paragraph("CHANGE EFFECTIVE", st["lbl_blue"]), Spacer(1, 1), Paragraph(_esc(meta["change_effective"]), st["kpi_date"])],
            [Paragraph("POLICY TERM", st["lbl_blue"]), Spacer(1, 1), Paragraph(_esc(meta["policy_term"]), ParagraphStyle("pt", parent=st["kpi_date"], fontSize=8.0))],
        ]],
        colWidths=[CONTENT_W * 0.31, CONTENT_W * 0.23, CONTENT_W * 0.24, CONTENT_W * 0.22],
    )
    policy_bar.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), WHITE),
        ("BACKGROUND", (1, 0), (1, 0), BG_BLUE_TINT),
        ("BOX", (0, 0), (-1, -1), 0.8, BRAND_NAVY),
        ("LINEABOVE", (0, 0), (-1, 0), 2.2, BRAND_BLUE),
        ("LINEBEFORE", (1, 0), (-1, 0), 0.5, BORDER_LIGHT),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 4.0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.0),
    ]))
    story.append(policy_bar)
    story.append(Spacer(1, 4))

    insured_card = Table(
        [[
            [
                Paragraph("NAMED INSURED", st["lbl_blue"]),
                Paragraph(_esc(meta["named_insured"]), st["val"]),
                Paragraph(_esc(meta["insured_address"] or "—"), st["val_sm"]),
            ],
        ]],
        colWidths=[CONTENT_W],
    )
    insured_card.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BG_LIGHT),
        ("BOX", (0, 0), (-1, -1), 0.6, BORDER_LIGHT),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 3.8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.8),
    ]))
    story.append(insured_card)
    story.append(Spacer(1, 5.5))
    return story


def _build_diff_table(rows: list[tuple[str, str, str, str]], st: dict[str, ParagraphStyle]) -> Table:
    table_data: list[list[Any]] = [[
        Paragraph("ACTION", st["tbl_hdr_c"]),
        Paragraph("ITEM", st["tbl_hdr"]),
        Paragraph("PREVIOUS", st["tbl_hdr"]),
        Paragraph("NEW / REQUESTED", st["tbl_hdr"]),
    ]]
    style_cmds: list[Any] = [
        ("BACKGROUND", (0, 0), (-1, 0), BRAND_NAVY),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER_LIGHT),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER_SUBTLE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5.5),
        ("TOPPADDING", (0, 0), (-1, -1), 2.4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.4),
    ]
    for r_idx, (action, item, prev, new) in enumerate(rows, start=1):
        badge_p, badge_bg = _badge_cell(action, st)
        table_data.append([
            badge_p,
            Paragraph(_esc(item), st["cell_b"]),
            Paragraph(_esc(prev), st["cell_muted"]),
            Paragraph(_esc(new), st["cell"]),
        ])
        if r_idx % 2 == 0:
            style_cmds.append(("BACKGROUND", (1, r_idx), (-1, r_idx), BG_LIGHT))
        style_cmds.append(("BACKGROUND", (0, r_idx), (0, r_idx), badge_bg))

    tbl = Table(
        table_data,
        colWidths=[CONTENT_W * 0.11, CONTENT_W * 0.23, CONTENT_W * 0.29, CONTENT_W * 0.37],
        repeatRows=1,
    )
    tbl.setStyle(TableStyle(style_cmds))
    return tbl


def _build_kv_grid(
    pairs: list[tuple[str, str]],
    cols: int,
    st: dict[str, ParagraphStyle],
    *,
    pad_y: float = 2.3,
    col_weights: list[float] | None = None,
) -> Table:
    rows_out: list[list[Any]] = []
    for i in range(0, len(pairs), cols):
        chunk = pairs[i : i + cols]
        row_cells = []
        for k, v in chunk:
            row_cells.append([
                Paragraph(_esc(k.upper()), st["lbl"]),
                Paragraph(_esc(v), st["cell_b"]),
            ])
        while len(row_cells) < cols:
            row_cells.append("")
        rows_out.append(row_cells)
    widths = [CONTENT_W * w for w in col_weights] if col_weights else [CONTENT_W / cols] * cols
    tbl = Table(rows_out, colWidths=widths)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), WHITE),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER_LIGHT),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER_SUBTLE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), pad_y),
        ("BOTTOMPADDING", (0, 0), (-1, -1), pad_y),
    ]))
    return tbl


def _build_simple_table(
    headers: list[tuple[str, str]],
    rows: list[list[str]],
    col_weights: list[float],
    st: dict[str, ParagraphStyle],
    *,
    pad_y: float = 2.2,
    bold_cols: set[int] | None = None,
) -> Table:
    bold_cols = bold_cols if bold_cols is not None else {0}
    hdr_row = [
        Paragraph(_esc(lbl), st["tbl_hdr_r" if align == "R" else ("tbl_hdr_c" if align == "C" else "tbl_hdr")])
        for lbl, align in headers
    ]
    data: list[list[Any]] = [hdr_row]
    style_cmds: list[Any] = [
        ("BACKGROUND", (0, 0), (-1, 0), BRAND_NAVY),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER_LIGHT),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER_SUBTLE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), pad_y),
        ("BOTTOMPADDING", (0, 0), (-1, -1), pad_y),
    ]
    for r_idx, row in enumerate(rows, start=1):
        cells = []
        for c_idx, val in enumerate(row):
            align = headers[c_idx][1]
            if align == "R":
                p_style = st["cell_r"] if c_idx in bold_cols else st["cell_r_norm"]
            elif align == "C":
                p_style = st["cell_c"]
            else:
                p_style = st["cell_b"] if c_idx in bold_cols else st["cell"]
            cells.append(Paragraph(_esc(val), p_style))
        data.append(cells)
        if r_idx % 2 == 0:
            style_cmds.append(("BACKGROUND", (0, r_idx), (-1, r_idx), BG_LIGHT))

    tbl = Table(data, colWidths=[CONTENT_W * w for w in col_weights], repeatRows=1)
    tbl.setStyle(TableStyle(style_cmds))
    return tbl


def _build_commercial_coverage_table(
    sections: list[tuple[str, list[tuple[str, str, str, str]]]],
    st: dict[str, ParagraphStyle],
) -> Table:
    data: list[list[Any]] = [[
        Paragraph("COVERAGE", st["tbl_hdr"]),
        Paragraph("DEDUCTIBLE", st["tbl_hdr_r"]),
        Paragraph("CO-INSURANCE", st["tbl_hdr_c"]),
        Paragraph("LIMIT", st["tbl_hdr_r"]),
    ]]
    style_cmds: list[Any] = [
        ("BACKGROUND", (0, 0), (-1, 0), BRAND_NAVY),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER_LIGHT),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER_SUBTLE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 2.0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.0),
    ]
    row_cursor = 1
    for sec_title, rows in sections:
        data.append([Paragraph(_esc(sec_title), st["sub_hdr"]), "", "", ""])
        style_cmds.append(("SPAN", (0, row_cursor), (-1, row_cursor)))
        style_cmds.append(("BACKGROUND", (0, row_cursor), (-1, row_cursor), BG_SUBHDR))
        row_cursor += 1
        for local_i, (cov, ded, coins, lim) in enumerate(rows):
            data.append([
                Paragraph(_esc(cov), st["cell_b"]),
                Paragraph(_esc(ded), st["cell_r_norm"]),
                Paragraph(_esc(coins), st["cell_c"]),
                Paragraph(_esc(lim), st["cell_r"]),
            ])
            if local_i % 2 == 1:
                style_cmds.append(("BACKGROUND", (0, row_cursor), (-1, row_cursor), BG_LIGHT))
            row_cursor += 1

    tbl = Table(
        data,
        colWidths=[CONTENT_W * 0.54, CONTENT_W * 0.14, CONTENT_W * 0.14, CONTENT_W * 0.18],
        repeatRows=1,
    )
    tbl.setStyle(TableStyle(style_cmds))
    return tbl


def _build_compact_footer_block(meta: dict[str, Any], st: dict[str, ParagraphStyle]) -> list:
    story: list = []
    if meta.get("note"):
        note_tbl = Table(
            [[Paragraph(f"<font color='#007FB3'><b>NOTE:</b></font>  {_esc(meta['note'])}", st["cell"])]],
            colWidths=[CONTENT_W],
        )
        note_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), BG_LIGHT),
            ("BOX", (0, 0), (-1, -1), 0.5, BORDER_LIGHT),
            ("LINEBEFORE", (0, 0), (0, -1), 2.4, BRAND_BLUE),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 3.2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3.2),
        ]))
        story.append(note_tbl)
        story.append(Spacer(1, 5))

    brk = meta["broker"]
    contact_lines = [
        Paragraph(
            "BROKERAGE CONTACT",
            ParagraphStyle("bch", fontName="Helvetica-Bold", fontSize=6.2, leading=7.8, textColor=colors.HexColor("#7DD3FC")),
        )
    ]
    if brk.get("phone"):
        contact_lines.append(
            Paragraph(f"<b>Direct:</b> {_esc(brk['phone'])}", ParagraphStyle("bci", fontName="Helvetica", fontSize=7.4, leading=9.5, textColor=WHITE))
        )
    if brk.get("email"):
        contact_lines.append(
            Paragraph(f"<b>Email:</b> {_esc(brk['email'])}", ParagraphStyle("bci2", fontName="Helvetica", fontSize=7.4, leading=9.5, textColor=WHITE))
        )

    sig_bar = Table(
        [[
            [
                Paragraph("AUTHORIZED BROKER", st["lbl_blue"]),
                Paragraph(_esc(brk["name"]), st["sig_name"]),
                Paragraph(f"{_esc(brk['title'])}  ·  {_esc(brk['brokerage'])}", st["sig_sub"]),
            ],
            contact_lines,
        ]],
        colWidths=[CONTENT_W * 0.58, CONTENT_W * 0.42],
    )
    sig_bar.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), BG_LIGHT),
        ("BACKGROUND", (1, 0), (1, 0), BRAND_NAVY),
        ("BOX", (0, 0), (-1, -1), 0.6, BORDER_LIGHT),
        ("LINEABOVE", (1, 0), (1, 0), 2.0, BRAND_BLUE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 4.0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.0),
    ]))
    story.append(sig_bar)
    story.append(Spacer(1, 3.5))
    story.append(
        Paragraph(
            "Please process effective as indicated above and issue updated declarations / billing. Advise immediately if additional underwriting documentation is required.",
            st["legal"],
        )
    )
    return story


# ─── Line-Specific Section Renderers ────────────────────────────────────────────────
def _append_auto_vehicle_sections(
    story: list,
    vehicle: dict[str, Any],
    after_drivers: list[dict[str, Any]],
    st: dict[str, ParagraphStyle],
    *,
    tag_prefix: str = "VEHICLE DETAILS",
) -> None:
    label = _vehicle_label(vehicle)
    pairs: list[tuple[str, str]] = [("Year / Make / Model", label)]
    if _clean(vehicle.get("vin")):
        pairs.append(("VIN", _clean(vehicle.get("vin"))))
    ownership_parts = [
        _fmt_title_label(vehicle.get("ownership")) if vehicle.get("ownership") else "",
        _fmt_title_label(vehicle.get("purchase_condition")) if vehicle.get("purchase_condition") else "",
    ]
    ownership_txt = " · ".join(p for p in ownership_parts if p)
    if ownership_txt:
        pairs.append(("Ownership / Condition", ownership_txt))
    if _clean(vehicle.get("purchase_date")):
        pairs.append(("Purchase Date", _clean(vehicle.get("purchase_date"))))
    if vehicle.get("purchase_price") not in (None, ""):
        pairs.append(("Purchase Price", _fmt_money(vehicle.get("purchase_price"))))
    if vehicle.get("km_at_purchase") not in (None, ""):
        pairs.append(("KM at Purchase", f"{int(_to_float(vehicle['km_at_purchase']) or 0):,} km"))

    use_parts = [
        _clean(vehicle.get("use_class")),
        _fmt_title_label(vehicle.get("use_code")) if vehicle.get("use_code") else "",
    ]
    use_txt = " — ".join(p for p in use_parts if p)
    if use_txt:
        pairs.append(("Use Class / Code", use_txt))

    if vehicle.get("business_pct") not in (None, "") or vehicle.get("pleasure_pct") not in (None, ""):
        bp = vehicle.get("business_pct")
        pp = vehicle.get("pleasure_pct")
        split_parts = []
        if bp not in (None, ""):
            split_parts.append(f"{bp}% Business")
        if pp not in (None, ""):
            split_parts.append(f"{pp}% Pleasure")
        pairs.append(("Business / Pleasure %", " · ".join(split_parts)))

    if vehicle.get("annual_km") not in (None, ""):
        pairs.append(("Annual KM", f"{int(_to_float(vehicle['annual_km']) or 0):,} km/yr"))
    if vehicle.get("km_one_way") not in (None, ""):
        pairs.append(("Commute One-Way", f"{int(_to_float(vehicle['km_one_way']) or 0):,} km"))
    if vehicle.get("business_km") not in (None, ""):
        pairs.append(("Business KM", f"{int(_to_float(vehicle['business_km']) or 0):,} km/yr"))

    if vehicle.get("normal_radius") not in (None, "") or vehicle.get("max_radius") not in (None, ""):
        r_parts = []
        if vehicle.get("normal_radius") not in (None, ""):
            r_parts.append(f"{vehicle['normal_radius']} km Normal")
        if vehicle.get("max_radius") not in (None, ""):
            r_parts.append(f"{vehicle['max_radius']} km Max")
        pairs.append(("Radius (Normal / Max)", " · ".join(r_parts)))

    if vehicle.get("gvw") not in (None, ""):
        gvw_num = _to_float(vehicle.get("gvw"))
        pairs.append(("Gross Vehicle Weight", f"{int(gvw_num):,} kg (GVW)" if gvw_num is not None else _clean(vehicle.get("gvw"))))

    principal = _principal_driver_for_vehicle(_vehicle_identity(vehicle), after_drivers)
    if principal:
        pairs.append(("Assigned Principal Driver", principal))

    if vehicle.get("winter_tires") is True:
        pairs.append(("Winter Tires", "Yes"))

    lh = _build_lienholder_line(vehicle)
    if lh:
        lh_lbl = "Lessor (OPCF 5A)" if _clean(vehicle.get("ownership")).lower() == "leased" else "Lienholder (OPCF 23A)"
        pairs.append((lh_lbl, lh))

    story.append(_section_bar(f"{tag_prefix} — {label.upper()}", st))
    story.append(Spacer(1, 2.5))
    story.append(_build_kv_grid(pairs, cols=3, st=st))
    story.append(Spacer(1, 5.5))

    # Coverages & Endorsements table (included coverages only)
    cov_rows: list[list[str]] = []
    for cov in vehicle.get("coverages") or []:
        if not isinstance(cov, dict) or not _cov_included(cov):
            continue
        code = str(cov.get("coverage_code") or "")
        name = _AUTO_COVERAGE_LABELS.get(code, _fmt_title_label(code))
        if code == "opcf_43":
            lim = _format_opcf43_term(cov) or "Included"
        elif cov.get("limit_amount") is not None:
            lim = _fmt_money(cov["limit_amount"])
        else:
            lim = "Included"
        ded = _fmt_money(cov["deductible"]) if cov.get("deductible") is not None else "—"
        cov_rows.append([name, lim, ded])

    if cov_rows:
        story.append(_section_bar(f"COVERAGES & ENDORSEMENTS — {label.upper()}", st))
        story.append(Spacer(1, 2.5))
        story.append(
            _build_simple_table(
                [("COVERAGE / ENDORSEMENT", "L"), ("LIMIT / TERMS", "R"), ("DEDUCTIBLE", "R")],
                cov_rows,
                col_weights=[0.56, 0.26, 0.18],
                st=st,
                bold_cols={0, 1},
            )
        )
        story.append(Spacer(1, 5.5))


def _append_added_driver_sections(
    story: list,
    driver: dict[str, Any],
    after_vehicles_by_key: dict[str, dict[str, Any]],
    st: dict[str, ParagraphStyle],
) -> None:
    name = _driver_name(driver)
    pairs: list[tuple[str, str]] = [("Full Name", name)]
    if _clean(_driver_field(driver, "date_of_birth")):
        pairs.append(("Date of Birth", _clean(_driver_field(driver, "date_of_birth"))))
    gm_parts = [
        _fmt_title_label(_driver_field(driver, "gender")),
        _fmt_title_label(_driver_field(driver, "marital_status")),
    ]
    gm_txt = " · ".join(p for p in gm_parts if p)
    if gm_txt:
        pairs.append(("Gender / Marital Status", gm_txt))
    if _clean(_driver_field(driver, "relationship")):
        pairs.append(("Relationship", _fmt_title_label(_driver_field(driver, "relationship"))))
    if _clean(_driver_field(driver, "occupation")):
        pairs.append(("Occupation", _clean(_driver_field(driver, "occupation"))))
    if driver.get("retired") is not None:
        pairs.append(("Retired", _fmt_bool(driver.get("retired"))))
    if _clean(_driver_field(driver, "licence_number")):
        pairs.append(("Licence Number", _clean(_driver_field(driver, "licence_number"))))
    prov = _clean(_driver_field(driver, "licence_province")).upper()
    lclass = _clean(_driver_field(driver, "licence_class"))
    if prov or lclass:
        pairs.append(("Province / Class", " · ".join(p for p in (prov, f"Class {lclass}" if lclass else "") if p)))
    if driver.get("years_licensed") is not None:
        pairs.append(("Years Licensed", f"{driver['years_licensed']} years"))

    g_dates = [
        _clean(driver.get("g1_date")),
        _clean(driver.get("g2_date")),
        _clean(driver.get("g_date")),
    ]
    if any(g_dates):
        pairs.append(("G1 / G2 / G Dates", " / ".join(d or "—" for d in g_dates)))
    if driver.get("drivers_training") is not None:
        pairs.append(("Driver Training", _fmt_bool(driver.get("drivers_training"))))
    if _clean(driver.get("continuously_insured_since")):
        pairs.append(("Continuously Insured Since", _clean(driver.get("continuously_insured_since"))))
    if _clean(driver.get("current_carrier")):
        pairs.append(("Current / Prior Carrier", _clean(driver.get("current_carrier"))))
    if _clean(driver.get("current_company_since")):
        pairs.append(("With Prior Carrier Since", _clean(driver.get("current_company_since"))))

    story.append(_section_bar(f"NEW DRIVER DETAILS — {name.upper()}", st))
    story.append(Spacer(1, 2.5))
    story.append(_build_kv_grid(pairs, cols=3, st=st))
    story.append(Spacer(1, 5.5))

    assignments = _driver_assignments_for_driver(driver, after_vehicles_by_key)
    if assignments:
        story.append(_section_bar("VEHICLE ASSIGNMENTS", st))
        story.append(Spacer(1, 2.5))
        story.append(
            _build_simple_table(
                [("VEHICLE", "L"), ("VIN", "L"), ("ASSIGNED ROLE", "R")],
                [[v_lbl, v_vin, role] for v_lbl, v_vin, role in assignments],
                col_weights=[0.42, 0.34, 0.24],
                st=st,
                bold_cols={0, 2},
            )
        )
        story.append(Spacer(1, 5.5))

    # Driving Record: Convictions, Claims, Suspensions
    record_rows: list[list[str]] = []
    convictions = [c for c in (driver.get("convictions") or []) if isinstance(c, dict)]
    if convictions:
        for conv in convictions:
            detail = _clean(conv.get("conviction_type")) or "Conviction"
            if conv.get("speed_kmh") not in (None, ""):
                detail = f"{detail} ({conv['speed_kmh']} km/h)"
            record_rows.append([
                "Conviction",
                _clean(conv.get("date")) or "—",
                detail,
                _fmt_title_label(conv.get("severity")) or "—",
            ])
    else:
        record_rows.append(["Convictions", "—", "None", "—"])

    claims = [c for c in (driver.get("claims") or []) if isinstance(c, dict)]
    if claims:
        for clm in claims:
            fault = (
                "At Fault"
                if clm.get("at_fault") is True
                else ("Not At Fault" if clm.get("at_fault") is False else "—")
            )
            record_rows.append([
                "Claim",
                _clean(clm.get("date")) or "—",
                _clean(clm.get("description")) or "Claim",
                fault,
            ])
    else:
        record_rows.append(["Claims", "—", "None", "—"])

    suspensions = [s for s in (driver.get("suspensions") or []) if isinstance(s, dict)]
    if suspensions:
        for susp in suspensions:
            dur = f"{susp['duration_months']} mos" if susp.get("duration_months") is not None else "—"
            record_rows.append([
                "Suspension",
                _clean(susp.get("date")) or "—",
                _clean(susp.get("description")) or "Licence Suspension",
                dur,
            ])
    else:
        record_rows.append(["Suspensions", "—", "None", "—"])

    story.append(_section_bar("DRIVING RECORD — CONVICTIONS, CLAIMS & SUSPENSIONS", st))
    story.append(Spacer(1, 2.5))
    story.append(
        _build_simple_table(
            [("RECORD TYPE", "L"), ("DATE", "C"), ("DETAILS", "L"), ("SEVERITY / FAULT", "R")],
            record_rows,
            col_weights=[0.18, 0.16, 0.44, 0.22],
            st=st,
            bold_cols={0, 3},
        )
    )
    story.append(Spacer(1, 5.5))


def _append_removed_driver_sections(
    story: list,
    driver: dict[str, Any],
    st: dict[str, ParagraphStyle],
    *,
    removal_reason: str | None = None,
    opcf_28a_required: bool | None = None,
) -> None:
    """For driver removals, stick strictly to Name, Driver's Licence, and Date of Birth (plus optional reason/28A if entered)."""
    name = _driver_name(driver)
    pairs: list[tuple[str, str]] = [("Full Name", name)]
    lic = _clean(_driver_field(driver, "licence_number"))
    pairs.append(("Driver's Licence", lic or "—"))
    dob = _clean(_driver_field(driver, "date_of_birth"))
    pairs.append(("Date of Birth", dob or "—"))

    if removal_reason:
        pairs.append(("Reason for Removal", removal_reason))
    if opcf_28a_required is not None:
        pairs.append((
            "OPCF 28A Exclusion",
            "Required — signed OPCF 28A to follow" if opcf_28a_required else "Not required",
        ))

    story.append(_section_bar(f"REMOVED DRIVER — {name.upper()}", st))
    story.append(Spacer(1, 2.5))
    story.append(_build_kv_grid(pairs, cols=3, st=st))
    story.append(Spacer(1, 5.5))


def _append_commercial_location_sections(
    story: list,
    location: dict[str, Any],
    st: dict[str, ParagraphStyle],
    *,
    tag_prefix: str = "RISK LOCATION",
) -> None:
    addr = _format_commercial_loc_address(location)
    info = location.get("information") if isinstance(location.get("information"), dict) else {}

    # 1. Location Details (Address, Occupancy, Annual Revenue, Broker Visit, Vacancy/Renovations)
    top_pairs: list[tuple[str, str]] = [("Location Address", addr)]
    if _clean(info.get("occupied_as")):
        top_pairs.append(("Occupied As", _clean(info.get("occupied_as"))))
    if info.get("annual_revenue") not in (None, ""):
        top_pairs.append(("Annual Revenue (Location)", _fmt_money(info.get("annual_revenue"))))
    if info.get("operational_on_effective_date") is not None:
        op_txt = _fmt_bool(info.get("operational_on_effective_date"))
        if info.get("operational_on_effective_date") is False and _clean(info.get("not_operational_explanation")):
            op_txt = f"No — {_clean(info.get('not_operational_explanation'))}"
        top_pairs.append(("Operational on Eff. Date", op_txt))
    if _clean(info.get("insured_square_feet")):
        top_pairs.append(("Sq. Ft. Occupied (Insured)", _clean(info.get("insured_square_feet"))))
    if _clean(info.get("others_square_feet")):
        top_pairs.append(("Sq. Ft. Occupied (Others)", _clean(info.get("others_square_feet"))))
    if _clean(info.get("other_occupants")):
        top_pairs.append(("Other Occupants", _clean(info.get("other_occupants"))))
    if info.get("broker_visited") is not None:
        visit_parts = [_fmt_bool(info.get("broker_visited"))]
        areas = info.get("visit_areas") or []
        if areas:
            visit_parts.append(" & ".join(_fmt_title_label(a) for a in areas))
        if _clean(info.get("visit_date")):
            visit_parts.append(_clean(info.get("visit_date")))
        top_pairs.append(("Has Broker Visited", " · ".join(visit_parts)))
    if _clean(info.get("broker_assessment")):
        top_pairs.append(("Broker Assessment", _fmt_title_label(info.get("broker_assessment"))))

    vr_parts: list[str] = []
    if info.get("building_vacant") is not None:
        v_txt = f"Vacant: {_fmt_bool(info.get('building_vacant'))}"
        if info.get("building_vacant") is True and _clean(info.get("vacant_square_feet")):
            v_txt += f" ({_clean(info.get('vacant_square_feet'))})"
        vr_parts.append(v_txt)
    if info.get("renovations_planned") is not None:
        r_txt = f"Renovations: {_fmt_bool(info.get('renovations_planned'))}"
        if info.get("renovations_planned") is True and _clean(info.get("renovation_value")):
            r_txt += f" ({_fmt_money(info.get('renovation_value'))})"
        vr_parts.append(r_txt)
    if vr_parts:
        top_pairs.append(("Vacancy / Renovations", "  ·  ".join(vr_parts)))
    if info.get("renovations_planned") is True and _clean(info.get("renovation_description")):
        top_pairs.append(("Renovation Details", _clean(info.get("renovation_description"))))

    story.append(_section_bar(f"{tag_prefix} — LOCATION DETAILS", st))
    story.append(Spacer(1, 2))
    story.append(_build_kv_grid(top_pairs, cols=3, st=st, pad_y=1.9, col_weights=[0.39, 0.34, 0.27]))

    # Construction Details sub-block (only populated fields)
    const_pairs: list[tuple[str, str]] = []
    sy_parts = [
        f"{_clean(info.get('stories'))} stories" if _clean(info.get("stories")) else "",
        f"Built {_clean(info.get('year_built'))}" if _clean(info.get("year_built")) else "",
        f"{_clean(info.get('total_building_square_feet'))} sq ft total"
        if _clean(info.get("total_building_square_feet"))
        else "",
    ]
    sy = " · ".join(p for p in sy_parts if p)
    if sy:
        const_pairs.append(("Building Summary", sy))
    if _clean(info.get("exterior_walls")):
        const_pairs.append(("Exterior Walls", _clean(info.get("exterior_walls"))))
    fb = " · ".join(p for p in (_clean(info.get("floors")), _clean(info.get("basement"))) if p)
    if fb:
        const_pairs.append(("Floors / Basement", fb))
    rc = " · ".join(p for p in (_clean(info.get("roof_construction")), _clean(info.get("roof_covering"))) if p)
    if rc:
        const_pairs.append(("Roof Construction / Covering", rc))
    ru = " ".join(p for p in (_clean(info.get("roof_update_year")), f"({_fmt_title_label(info.get('roof_update_details'))})" if _clean(info.get("roof_update_details")) else "") if p)
    if ru:
        const_pairs.append(("Roof Update", ru))
    el_parts = [_clean(info.get("electrical_system"))]
    if _clean(info.get("electrical_update_year")):
        el_parts.append(f"{_clean(info.get('electrical_update_year'))}" + (f" ({_fmt_title_label(info.get('electrical_update_details'))})" if _clean(info.get("electrical_update_details")) else ""))
    el_txt = " · ".join(p for p in el_parts if p)
    if el_txt:
        const_pairs.append(("Electrical System", el_txt))
    pl_parts = [_clean(info.get("plumbing"))]
    if _clean(info.get("plumbing_update_year")):
        pl_parts.append(f"{_clean(info.get('plumbing_update_year'))}" + (f" ({_fmt_title_label(info.get('plumbing_update_details'))})" if _clean(info.get("plumbing_update_details")) else ""))
    pl_txt = " · ".join(p for p in pl_parts if p)
    if pl_txt:
        const_pairs.append(("Plumbing", pl_txt))
    ht = " · ".join(p for p in (_clean(info.get("primary_heating")), _clean(info.get("heating_fuel"))) if p)
    if ht:
        const_pairs.append(("Primary Heating / Fuel", ht))
    hu = " ".join(p for p in (_clean(info.get("heating_update_year")), f"({_fmt_title_label(info.get('heating_update_details'))})" if _clean(info.get("heating_update_details")) else "") if p)
    if hu:
        const_pairs.append(("Heating Update", hu))
    if _clean(info.get("other_protection")):
        const_pairs.append(("Other Protection", _clean(info.get("other_protection"))))

    if const_pairs:
        story.append(Spacer(1, 2.5))
        story.append(_sub_bar("CONSTRUCTION DETAILS", st))
        story.append(_build_kv_grid(const_pairs, cols=3, st=st, pad_y=1.9, col_weights=[0.39, 0.34, 0.27]))

    # Protection & Surrounding Exposures sub-block (only populated fields)
    prot_pairs: list[tuple[str, str]] = []
    hf = " · ".join(p for p in (_clean(info.get("hydrant_distance")), _clean(info.get("fire_hall_distance"))) if p)
    if hf:
        prot_pairs.append(("Fire Hydrant / Fire Hall", hf))
    if info.get("portable_extinguishers") is not None or _clean(info.get("extinguishing_agent")):
        ex = " — ".join(p for p in (_fmt_bool(info.get("portable_extinguishers")) if info.get("portable_extinguishers") is not None else "", _clean(info.get("extinguishing_agent"))) if p)
        prot_pairs.append(("Portable Extinguishers", ex))
    if info.get("sprinkler_system") is not None or info.get("standpipe_hose") is not None:
        sp_parts = []
        if info.get("sprinkler_system") is not None:
            s_txt = _fmt_bool(info.get("sprinkler_system"))
            if _clean(info.get("sprinkler_coverage_percent")):
                s_txt += f" · {_clean(info.get('sprinkler_coverage_percent'))}%"
            if _clean(info.get("sprinkler_design")):
                s_txt += f" ({_clean(info.get('sprinkler_design'))})"
            sp_parts.append(s_txt)
        if info.get("standpipe_hose") is not None:
            sp_parts.append(f"Standpipe: {_fmt_bool(info.get('standpipe_hose'))}")
        prot_pairs.append(("Sprinkler / Standpipe", " · ".join(sp_parts)))
    burglar = _clean(info.get("burglar_alarm_type"))
    if burglar and _clean(info.get("burglar_alarm_other")):
        burglar = f"{burglar}: {_clean(info.get('burglar_alarm_other'))}"
    alarms = " · ".join(p for p in (_clean(info.get("fire_alarm_type")), burglar) if p)
    if alarms:
        prot_pairs.append(("Fire Alarm / Burglar Alarm", alarms))
    safe = " · ".join(p for p in (_clean(info.get("safe_type")), _clean(info.get("safe_class_rating"))) if p)
    if safe:
        prot_pairs.append(("Safe Type / Rating", safe))

    def _fmt_exposure(label: str, dist: str, occ: str) -> str:
        bits = [dist, f"({occ})" if occ else ""]
        return f"{label}: {' '.join(b for b in bits if b)}"

    lr_parts = []
    l_dist, l_occ = _clean(info.get("left_distance")), _clean(info.get("left_occupancy"))
    if l_dist or l_occ:
        lr_parts.append(_fmt_exposure("Left", l_dist, l_occ))
    r_dist, r_occ = _clean(info.get("right_distance")), _clean(info.get("right_occupancy"))
    if r_dist or r_occ:
        lr_parts.append(_fmt_exposure("Right", r_dist, r_occ))
    if lr_parts:
        prot_pairs.append(("Left / Right Exposures", " · ".join(lr_parts)))

    bf_parts = []
    b_dist, b_occ = _clean(info.get("behind_distance")), _clean(info.get("behind_occupancy"))
    if b_dist or b_occ:
        bf_parts.append(_fmt_exposure("Behind", b_dist, b_occ))
    f_dist = _clean(info.get("front_distance"))
    f_desc = _clean(info.get("front_occupancy")) or _clean(info.get("front_description"))
    if f_dist or f_desc:
        bf_parts.append(_fmt_exposure("Front", f_dist, f_desc))
    if bf_parts:
        prot_pairs.append(("Behind / Front Exposures", " · ".join(bf_parts)))

    if prot_pairs:
        story.append(Spacer(1, 2.5))
        story.append(_sub_bar("PROTECTION & SURROUNDING EXPOSURES", st))
        story.append(_build_kv_grid(prot_pairs, cols=3, st=st, pad_y=1.9, col_weights=[0.39, 0.34, 0.27]))

    story.append(Spacer(1, 4.5))

    # 2. Location Coverages (exact RewriteCommercialLocationCoverages.vue 4-column table)
    cov_block = location.get("coverages") if isinstance(location.get("coverages"), dict) else {}
    covs = cov_block.get("coverages") if isinstance(cov_block.get("coverages"), dict) else {}
    sections: list[tuple[str, list[tuple[str, str, str, str]]]] = []

    for grp_title, grp_defs in _COMMERCIAL_COV_GROUPS:
        grp_rows: list[tuple[str, str, str, str]] = []
        for key, lbl, has_amounts in grp_defs:
            entry = covs.get(key)
            if not isinstance(entry, dict):
                continue
            included = entry.get("included") is True
            has_val = (
                entry.get("limit") not in (None, "")
                or entry.get("deductible") not in (None, "")
                or _clean(entry.get("co_insurance")) != ""
            )
            if not included and not has_val:
                continue
            ded = _fmt_money(entry.get("deductible")) if entry.get("deductible") not in (None, "") else "—"
            coins = _clean(entry.get("co_insurance")) or "—"
            lim = _fmt_money(entry.get("limit")) if (has_amounts and entry.get("limit") not in (None, "")) else "Included"
            row_label = lbl
            if key == "off_premises_laptops" and cov_block.get("laptop_count") is not None:
                extra = f"{cov_block['laptop_count']} Laptops"
                if cov_block.get("laptop_value") is not None:
                    extra += f" · {_fmt_money(cov_block['laptop_value'])} value"
                row_label = f"{lbl} ({extra})"
            grp_rows.append((row_label, ded, coins, lim))

        if grp_rows:
            title_out = grp_title
            if grp_title == "BUILDING COVERAGES":
                tags = []
                if (covs.get("broad_form") or {}).get("included"):
                    tags.append("Broad Form / All Risk")
                elif (covs.get("named_perils") or {}).get("included"):
                    tags.append("Named Perils / Fire & EC")
                if (covs.get("replacement_cost") or {}).get("included"):
                    tags.append("Basis of Loss Settlement: Replacement Cost (Excl. Stock)")
                elif (covs.get("actual_cash_value") or {}).get("included"):
                    tags.append("Basis of Loss Settlement: Actual Cash Value")
                if tags:
                    title_out = f"{grp_title}  —  {'  ·  '.join(tags)}"
            sections.append((title_out, grp_rows))

    if sections:
        story.append(_section_bar(f"{tag_prefix} — LOCATION COVERAGES", st))
        story.append(Spacer(1, 2))
        story.append(_build_commercial_coverage_table(sections, st))
        story.append(Spacer(1, 5))


# ─── Public Payload & PDF Renderer ──────────────────────────────────────────────────
def build_policy_change_letter_payload(
    quote: models.PolicyRewriteQuote,
    change: models.PolicyRewriteChange,
    *,
    before_snapshot: dict[str, Any],
    after_snapshot: dict[str, Any],
    note: str | None = None,
    driver_removal_reason: str | None = None,
    opcf_28a_required: bool | None = None,
    actor: models.User | None = None,
) -> dict[str, Any]:
    line = db.session.get(models.LineOfBusiness, quote.line_of_business_id)
    if line is None:
        raise PolicyRewriteQuoteError("The policy line of business is missing.", 409)

    after_contract = after_snapshot.get("contract_data") or {}
    before_contract = before_snapshot.get("contract_data") or {}
    adapter = rewrite_lines.adapter_for(line, require_active=False, contract=after_contract)
    contract_type = adapter.key

    basis = after_snapshot.get("commission_basis") or {}
    company_name = _clean((basis.get("company") or {}).get("name")) or "Insurer TBD"
    line_name = _clean((basis.get("line_of_business") or {}).get("name")) or _clean(line.name) or "Policy"

    is_commercial_auto = contract_type == "auto" and (
        getattr(line, "business_segment", None) == "commercial"
        or any(v.get("is_commercial") for v in (after_contract.get("vehicles") or []) if isinstance(v, dict))
        or any(v.get("is_commercial") for v in (before_contract.get("vehicles") or []) if isinstance(v, dict))
    )

    subtitle_map = {
        "auto": None if is_commercial_auto else "ONTARIO AUTOMOBILE ENDORSEMENT (OAP 1)",
        "commercial": None,
        "home": "ONTARIO PROPERTY / HABITATIONAL ENDORSEMENT",
        "garage_auto": "GARAGE AUTOMOBILE ENDORSEMENT (OAP 4)",
        "form": None,
    }

    document_details = after_snapshot.get("document_details") or {}
    broker_info = document_details.get("broker_information") or {}
    office = document_details.get("assigned_office") or assigned_office_details(basis)
    branch_addr = _format_address_obj(office.get("branch_address"))

    broker_email = _clean(broker_info.get("broker_email"))
    if not broker_email:
        agent_id = (basis.get("agent") or {}).get("id")
        agent = db.session.get(models.User, agent_id) if agent_id else None
        broker_email = _clean(getattr(agent, "email", None)) or _clean(getattr(actor, "email", None))
    broker_name = (
        _clean(broker_info.get("broker_name"))
        or _clean(getattr(actor, "full_name", None))
        or _clean(getattr(actor, "username", None))
        or "Authorized Representative"
    )
    broker = {
        "brokerage": _clean(office.get("brokerage_name")) or DEFAULT_BROKERAGE_NAME,
        "name": broker_name,
        "title": "Licensed Insurance Broker",
        "phone": _clean(broker_info.get("broker_phone")),
        "email": broker_email,
        "address": branch_addr,
    }

    start_str = _fmt_date(after_snapshot.get("start_date") or (quote.start_date.isoformat() if quote.start_date else None))
    expiry_str = _fmt_date(after_snapshot.get("expiry_date") or (quote.expiry_date.isoformat() if quote.expiry_date else None))
    policy_term = f"{start_str} – {expiry_str}" if start_str and expiry_str else "—"

    mailing_addr = _format_address_obj((after_snapshot.get("resolved_addresses") or {}).get("mailing"))
    if not mailing_addr and quote.account is not None:
        mailing_addr = _format_address_obj({
            "address1": quote.account.address1,
            "address2": quote.account.address2,
            "city": quote.account.city,
            "province": quote.account.province,
            "postal_code": quote.account.postal_code,
        })

    policy_level_diffs = _diff_policy_level(before_snapshot, after_snapshot)

    analysis: dict[str, Any]
    if contract_type == "auto":
        analysis = _analyze_auto_change(
            before_contract,
            after_contract,
            is_commercial_auto=is_commercial_auto,
            driver_removal_reason=driver_removal_reason,
            opcf_28a_required=opcf_28a_required,
        )
    elif contract_type == "commercial":
        analysis = _analyze_commercial_change(before_contract, after_contract)
    elif contract_type == "home":
        analysis = _analyze_home_change(before_contract, after_contract)
    else:
        generic_diffs = _flatten_generic_diff(before_contract, after_contract)
        analysis = {"pill_text": "POLICY ENDORSEMENT", "diff_rows": generic_diffs}

    all_diffs = [*policy_level_diffs, *analysis["diff_rows"]]
    if not all_diffs:
        all_diffs = [("UPDATED", "Policy Endorsement", "Prior contract", "Updated contract details on file")]

    effective_note = _clean(note) if note is not None else _clean(change.notes)

    return {
        "contract_type": contract_type,
        "subtitle": subtitle_map.get(contract_type, "POLICY ENDORSEMENT REQUEST"),
        "pill_text": analysis["pill_text"],
        "is_draft": change.status == "draft",
        "issue_date": _fmt_date(app_now().date().isoformat()),
        "change_ref": f"PCH-{change.id}",
        "insurer": company_name,
        "policy_number": _clean(quote.policy_number) or f"Quote #{quote.id}",
        "change_effective": _fmt_effective_dt(change.effective_at),
        "policy_term": policy_term,
        "named_insured": _format_named_insureds(after_snapshot.get("named_insureds")),
        "insured_address": mailing_addr,
        "line_of_business": line_name,
        "premium_display": _fmt_signed_money(change.premium),
        "note": effective_note or None,
        "broker": broker,
        "diff_rows": all_diffs,
        "analysis": analysis,
    }


def render_policy_change_letter_pdf(payload: dict[str, Any]) -> BytesIO:
    """Render concise All-Risks branded Policy Change Request PDF bytes."""
    st = _styles()
    story = _build_common_top(payload, st)

    story.append(_section_bar("CHANGE SUMMARY", st))
    story.append(Spacer(1, 2.5))
    story.append(_build_diff_table(payload["diff_rows"], st))
    story.append(Spacer(1, 6))

    contract_type = payload["contract_type"]
    analysis = payload["analysis"]

    if contract_type == "auto":
        after_vehicles = analysis.get("all_after_vehicles") or []
        after_drivers = analysis.get("all_after_drivers") or []
        after_vmap = {_vehicle_identity(v): v for v in after_vehicles}

        for veh in analysis.get("added_vehicles") or []:
            prefix = "REPLACEMENT VEHICLE DETAILS" if analysis.get("removed_vehicles") else "ADDED VEHICLE DETAILS"
            _append_auto_vehicle_sections(story, veh, after_drivers, st, tag_prefix=prefix)
        for veh in analysis.get("updated_vehicles") or []:
            _append_auto_vehicle_sections(story, veh, after_drivers, st, tag_prefix="UPDATED VEHICLE DETAILS")

        for drv in analysis.get("added_drivers") or []:
            _append_added_driver_sections(story, drv, after_vmap, st)

        removed_drivers = analysis.get("removed_drivers") or []
        for drv in removed_drivers:
            _append_removed_driver_sections(
                story,
                drv,
                st,
                removal_reason=analysis.get("driver_removal_reason"),
                opcf_28a_required=analysis.get("opcf_28a_required"),
            )

    elif contract_type == "commercial":
        for loc in analysis.get("added_locations") or []:
            _append_commercial_location_sections(story, loc, st, tag_prefix="ADDED LOCATION")
        for loc in analysis.get("updated_locations") or []:
            _append_commercial_location_sections(story, loc, st, tag_prefix="UPDATED LOCATION")

    story.extend(_build_compact_footer_block(payload, st))

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=MARGIN_X,
        rightMargin=MARGIN_X,
        topMargin=70,
        bottomMargin=32,
        title=f"Policy Change Request - {payload['policy_number']}",
    )
    doc.build(story, canvasmaker=_make_canvas(payload))
    buf.seek(0)
    return buf


def _resolve_change_letter_category() -> models.DocumentCategory:
    configured = SettingsService.get("policy_change_letter_category_name", default="POLICY CHANGE")
    candidates = [configured, *[name for name in _FALLBACK_CATEGORIES if name != configured]]
    rows = db.session.execute(
        sa.select(models.DocumentCategory).where(
            models.DocumentCategory.name.in_(candidates),
            models.DocumentCategory.category_type == "client_document",
            models.DocumentCategory.is_active.is_(True),
        )
    ).scalars().all()
    by_name = {row.name: row for row in rows}
    for name in candidates:
        if name in by_name:
            return by_name[name]
    fallback = db.session.execute(
        sa.select(models.DocumentCategory)
        .where(
            models.DocumentCategory.category_type == "client_document",
            models.DocumentCategory.is_active.is_(True),
        )
        .order_by(models.DocumentCategory.sort_order, models.DocumentCategory.id)
    ).scalars().first()
    if fallback is not None:
        return fallback
    raise PolicyRewriteQuoteError(
        "No active client document category is available for saving the policy change letter.", 409,
    )


def _resolve_snapshots_and_revision(
    quote: models.PolicyRewriteQuote,
    change: models.PolicyRewriteChange,
) -> tuple[dict[str, Any], dict[str, Any], models.PolicyRewriteRevision | None]:
    if change.status not in ("draft", "issued"):
        raise PolicyRewriteQuoteError(
            "Policy change letters can only be generated for draft or issued changes.", 409,
        )

    source_change = None
    if change.source_change_id is not None:
        source_change = db.session.execute(
            sa.select(models.PolicyRewriteChange).where(
                models.PolicyRewriteChange.id == change.source_change_id,
                models.PolicyRewriteChange.quote_id == quote.id,
            )
        ).scalar_one_or_none()
    before_snapshot = rewrite_change_service.issued_snapshot(quote, source_change)

    revision: models.PolicyRewriteRevision | None = None
    if change.status == "issued":
        revision = db.session.execute(
            sa.select(models.PolicyRewriteRevision)
            .where(
                models.PolicyRewriteRevision.quote_id == quote.id,
                models.PolicyRewriteRevision.change_id == change.id,
                models.PolicyRewriteRevision.revision_type == "change_issue",
            )
            .order_by(models.PolicyRewriteRevision.id.desc())
        ).scalars().first()
        after_snapshot = (
            rewrite_change_service.issued_snapshot(quote, change)
            if revision is not None
            else deepcopy(change.contract_snapshot)
        )
    else:
        revision = db.session.execute(
            sa.select(models.PolicyRewriteRevision)
            .where(
                models.PolicyRewriteRevision.quote_id == quote.id,
                models.PolicyRewriteRevision.change_id == change.id,
                models.PolicyRewriteRevision.revision_type == "change_review",
            )
            .order_by(models.PolicyRewriteRevision.id.desc())
        ).scalars().first()
        after_snapshot = deepcopy(change.contract_snapshot)

    return before_snapshot, after_snapshot, revision


def generate_policy_change_letter(
    quote: models.PolicyRewriteQuote,
    change: models.PolicyRewriteChange,
    *,
    note: str | None = None,
    driver_removal_reason: str | None = None,
    opcf_28a_required: bool | None = None,
    actor: models.User | None = None,
) -> models.Document:
    """Generate and persist a built-in branded Policy Change Request PDF on request."""
    before_snapshot, after_snapshot, revision = _resolve_snapshots_and_revision(quote, change)
    payload = build_policy_change_letter_payload(
        quote,
        change,
        before_snapshot=before_snapshot,
        after_snapshot=after_snapshot,
        note=note,
        driver_removal_reason=driver_removal_reason,
        opcf_28a_required=opcf_28a_required,
        actor=actor,
    )
    category = _resolve_change_letter_category()

    store_context = {
        "revision_id": revision.id if revision is not None else None,
        "cancellation_id": None,
        "revision_type": revision.revision_type if revision is not None else "change_draft",
        "data": {"policy": {"policy_number": quote.policy_number}},
    }

    def _write_pdf(output_path: Path):
        stream = render_policy_change_letter_pdf(payload)
        Path(output_path).write_bytes(stream.getvalue())

    return service.store_document(
        quote,
        store_context,
        name="Policy Change Request",
        category=category,
        render=_write_pdf,
        audit_changes={
            "document_kind": "policy_change_letter",
            "change_id": change.id,
            "change_status": change.status,
            "change_type": payload["pill_text"],
        },
    )

"""Generate client-facing Style 1 Personal Auto Quote Proposal PDFs from saved DB quotes."""

from __future__ import annotations

import json
import re
from copy import deepcopy
from datetime import date
from io import BytesIO
from pathlib import Path
from typing import Any

import sqlalchemy as sa
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen import canvas as pdfcanvas
from reportlab.platypus import (
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

import models
from app.extensions import db
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError, assigned_office_details
from app.utils.core.settings_service import app_now

# ─── Brand Palette & Constants ──────────────────────────────────────────────
BRAND_BLUE = colors.HexColor("#009DDC")
BRAND_BLUE_DARK = colors.HexColor("#007FB3")
BRAND_CHARCOAL = colors.HexColor("#2E3136")
TEXT_PRIMARY = colors.HexColor("#1F2429")
TEXT_SECONDARY = colors.HexColor("#4B5563")
TEXT_MUTED = colors.HexColor("#6B7280")
BORDER_LIGHT = colors.HexColor("#DCE3EA")
BORDER_SUBTLE = colors.HexColor("#E8EDF2")
BG_LIGHT = colors.HexColor("#F5F7F9")
BG_BLUE_TINT = colors.HexColor("#EAF6FC")
BG_GREEN_TINT = colors.HexColor("#E8F7EF")
TEXT_GREEN = colors.HexColor("#13795B")
BG_AMBER_TINT = colors.HexColor("#FFF8E6")
BORDER_AMBER = colors.HexColor("#F0C36D")
WHITE = colors.white

PAYMENT_PLAN_FEE_RATE = 0.013  # 1.3% carrier monthly payment plan fee

PAGE_W, PAGE_H = letter
MARGIN_X = 38
MARGIN_TOP_INNER = 52
MARGIN_BOTTOM = 42
CONTENT_W = PAGE_W - 2 * MARGIN_X

LOGO_PATH = Path(__file__).with_name("assets") / "all-risks-logo.png"


# ─── Coercion & Formatting Helpers ──────────────────────────────────────────
def _to_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _fmt_money(value: Any, *, cents: bool = True) -> str:
    val = _to_float(value)
    if val is None:
        return "—"
    if cents:
        return f"${val:,.2f}"
    return f"${int(round(val)):,}" if abs(val - round(val)) < 0.005 else f"${val:,.2f}"


def _fmt_limit(value: Any) -> str:
    val = _to_float(value)
    if val is None:
        return "Included"
    return f"${int(val):,}" if val.is_integer() else f"${val:,.2f}"


def monthly_with_fee(term_premium: Any, term_months: int = 12) -> float | None:
    val = _to_float(term_premium)
    if val is None or term_months <= 0:
        return None
    return round((val * (1.0 + PAYMENT_PLAN_FEE_RATE)) / term_months, 2)


def _fmt_date(iso_date: str | None) -> str:
    if not iso_date:
        return "—"
    try:
        dt = date.fromisoformat(str(iso_date)[:10])
        return f"{dt.strftime('%b')} {dt.day}, {dt.year}"
    except ValueError:
        return str(iso_date)


def _fmt_postal(postal: str | None) -> str:
    if not postal:
        return ""
    cleaned = re.sub(r"\s+", "", str(postal).strip()).upper()
    if len(cleaned) == 6 and cleaned[0].isalpha() and cleaned[1].isdigit():
        return f"{cleaned[:3]} {cleaned[3:]}"
    return str(postal).strip()


def _format_address(addr: dict[str, Any] | None) -> str:
    if not addr:
        return ""
    street = ", ".join(
        str(addr[k]).strip() for k in ("address1", "address2") if addr.get(k) and str(addr[k]).strip()
    )
    prov_post = " ".join(
        p for p in ((addr.get("province") or "").strip(), _fmt_postal(addr.get("postal_code"))) if p
    )
    parts = [p for p in (street, (addr.get("city") or "").strip(), prov_post) if p]
    return ", ".join(parts)


def compute_term_months(start_date: str | None, expiry_date: str | None) -> int:
    if not start_date or not expiry_date:
        return 12
    try:
        d1 = date.fromisoformat(str(start_date)[:10])
        d2 = date.fromisoformat(str(expiry_date)[:10])
        days = (d2 - d1).days
        if 150 <= days <= 215:
            return 6
        if days > 0:
            return max(1, round(days / 30.4375))
    except ValueError:
        pass
    return 12


def _mask_licence(lic: str | None) -> str:
    if not lic:
        return "Pending"
    tail = lic.replace("-", "")[-5:]
    return f"•••••-{tail}"


def _esc(text: Any) -> str:
    if text is None:
        return ""
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _cov_map(vehicle: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {c["coverage_code"]: c for c in (vehicle.get("coverages") or []) if c.get("coverage_code")}


def _cov_included(cov: dict[str, Any] | None) -> bool:
    if not cov:
        return False
    if "state" in cov:
        return cov["state"] == "included"
    return not cov.get("is_waived", True)


def _cov_unknown(cov: dict[str, Any] | None) -> bool:
    return bool(cov and cov.get("state") == "unknown")


def _ab_notes(vehicle: dict[str, Any]) -> dict[str, Any]:
    ab = _cov_map(vehicle).get("accident_benefits")
    if not ab or not ab.get("notes"):
        return {}
    if isinstance(ab["notes"], dict):
        return ab["notes"]
    try:
        parsed = json.loads(ab["notes"])
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def _ab_breakdown(vehicle: dict[str, Any]) -> dict[str, float]:
    ab = _cov_map(vehicle).get("accident_benefits") or {}
    raw = ab.get("quoted_premium_breakdown") or {}
    out: dict[str, float] = {}
    for k, v in raw.items():
        fv = _to_float(v)
        if fv is not None:
            out[k] = fv
    return out


def _ab_total(vehicle: dict[str, Any]) -> float | None:
    ab = _cov_map(vehicle).get("accident_benefits") or {}
    return _to_float(ab.get("quoted_premium"))


def _has_physical_damage(vehicle: dict[str, Any]) -> tuple[bool, str]:
    cm = _cov_map(vehicle)
    if _cov_included(cm.get("all_perils")):
        ded = _to_float(cm["all_perils"].get("deductible"))
        return True, f"All Perils · {_fmt_limit(ded)} ded." if ded is not None else "All Perils"
    parts = []
    if _cov_included(cm.get("collision")):
        ded = _to_float(cm["collision"].get("deductible"))
        parts.append(f"Coll. ({_fmt_limit(ded)})" if ded is not None else "Collision")
    if _cov_included(cm.get("comprehensive")):
        ded = _to_float(cm["comprehensive"].get("deductible"))
        parts.append(f"Comp. ({_fmt_limit(ded)})" if ded is not None else "Comprehensive")
    if _cov_included(cm.get("specified_perils")):
        ded = _to_float(cm["specified_perils"].get("deductible"))
        parts.append(f"Spec. ({_fmt_limit(ded)})" if ded is not None else "Specified Perils")
    if parts:
        return True, " / ".join(parts)
    return False, "Not Included"


def _tier_badge_text(vehicle: dict[str, Any]) -> tuple[str, bool]:
    cm = _cov_map(vehicle)
    if _cov_included(cm.get("all_perils")):
        return "FULL COVERAGE (ALL PERILS)", True
    has_coll = _cov_included(cm.get("collision"))
    has_comp = _cov_included(cm.get("comprehensive"))
    has_sp = _cov_included(cm.get("specified_perils"))
    if has_coll and (has_comp or has_sp):
        return "FULL COVERAGE", True
    if has_comp:
        return "COMPREHENSIVE ONLY", True
    if has_sp:
        return "SPECIFIED PERILS ONLY", True
    if has_coll:
        return "COLLISION COVERAGE", True
    return "LIABILITY ONLY", False


def _principal_driver_name(vehicle: dict[str, Any]) -> str:
    for role in vehicle.get("driver_roles") or []:
        if (role.get("role") or "").lower() == "principal":
            return role.get("name") or "—"
    roles = vehicle.get("driver_roles") or []
    return roles[0].get("name") if roles else "—"


def _person_name(obj: dict[str, Any] | None) -> str:
    if not obj:
        return ""
    if obj.get("company_name"):
        return str(obj["company_name"]).strip()
    parts = [str(obj[k]).strip() for k in ("first_name", "last_name") if obj.get(k) and str(obj[k]).strip()]
    return " ".join(parts)


# ─── Snapshot Normalizer ────────────────────────────────────────────────────
def normalize_proposal_payload(
    *,
    quote_id: int,
    customer_code: str,
    policy_number: str | None,
    prepared_date: str | None,
    snapshot: dict[str, Any],
    account_name: str | None = None,
    driver_members: dict[int, dict[str, Any]] | None = None,
    fallback_insurer: str | None = None,
    fallback_broker: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Normalize a PolicyRewriteQuote / revision snapshot into the Style 1 proposal payload."""
    contract = snapshot.get("contract_data") or {}
    driver_members = driver_members or {}

    ni_names = [_person_name(ni) for ni in (snapshot.get("named_insureds") or [])]
    ni_names = [n for n in ni_names if n]
    insured_name = " & ".join(ni_names) if ni_names else (account_name or "Valued Client")

    resolved_addresses = snapshot.get("resolved_addresses") or {}
    addr = _format_address(resolved_addresses.get("mailing"))

    commission_basis = snapshot.get("commission_basis") or {}
    company = commission_basis.get("company") or {}
    carrier = company.get("name") or fallback_insurer or "Insurer TBD"

    doc_details = snapshot.get("document_details") or {}
    office = doc_details.get("assigned_office") or {}
    brk_info = doc_details.get("broker_information") or {}
    fb_brk = fallback_broker or {}

    branch_addr_dict = office.get("branch_address") or fb_brk.get("branch_address") or {}
    branch_addr = _format_address(branch_addr_dict)
    branch_city = (branch_addr_dict.get("city") or "").strip()
    broker_name = (
        (brk_info.get("broker_name") or "").strip()
        or (fb_brk.get("name") or "").strip()
        or "Your Broker"
    )
    broker = {
        "brokerage": (office.get("brokerage_name") or fb_brk.get("brokerage") or "All-Risks Insurance Brokers").strip(),
        "branch": (brk_info.get("branch_name") or fb_brk.get("branch") or "").strip(),
        "name": broker_name,
        "title": f"Insurance Broker · {branch_city}" if branch_city else "Insurance Broker",
        "phone": (brk_info.get("broker_phone") or fb_brk.get("phone") or "").strip(),
        "email": (brk_info.get("broker_email") or fb_brk.get("email") or "").strip(),
        "address": branch_addr,
    }

    vehicles: list[dict[str, Any]] = []
    veh_by_key: dict[str, dict[str, Any]] = {}
    for v in contract.get("vehicles") or []:
        v_copy = {
            **deepcopy(v),
            "vehicle_premium": _to_float(v.get("quoted_premium")),
            "driver_roles": [],
            "endorsement_packages": [
                {**p, "quoted_premium": _to_float(p.get("quoted_premium"))}
                for p in (v.get("endorsement_packages") or [])
            ],
            "coverages": [
                {
                    **c,
                    "limit_amount": _to_float(c.get("limit_amount")),
                    "deductible": _to_float(c.get("deductible")),
                    "quoted_premium": _to_float(c.get("quoted_premium")),
                }
                for c in (v.get("coverages") or [])
            ],
        }
        vehicles.append(v_copy)
        if v_copy.get("vehicle_key"):
            veh_by_key[v_copy["vehicle_key"]] = v_copy

    drivers: list[dict[str, Any]] = []
    for d in contract.get("drivers") or []:
        member_id = d.get("member_id")
        member_rec = driver_members.get(member_id) if member_id is not None else None
        full_name = (
            _person_name(d)
            or _person_name(d.get("member_snapshot"))
            or _person_name(member_rec)
            or "Unnamed Driver"
        )
        assignments = list(d.get("vehicle_assignments") or [])
        if not assignments and d.get("principal_vehicle_key"):
            assignments = [{"vehicle_key": d["principal_vehicle_key"], "role": d.get("role") or "principal"}]

        for asgn in assignments:
            v_target = veh_by_key.get(asgn.get("vehicle_key", ""))
            if v_target is not None:
                v_target["driver_roles"].append({
                    "name": full_name,
                    "role": asgn.get("role") or "principal",
                })

        drivers.append({
            **deepcopy(d),
            "resolved_name": full_name,
            "resolved_assignments": assignments,
        })

    premium = _to_float(snapshot.get("premium"))
    if premium is None:
        v_prems = [v["vehicle_premium"] for v in vehicles if v["vehicle_premium"] is not None]
        premium = sum(v_prems) if v_prems else None

    start_dt = snapshot.get("start_date")
    expiry_dt = snapshot.get("expiry_date")

    return {
        "quote_id": quote_id,
        "quote_ref": policy_number or snapshot.get("policy_number") or f"Q-{quote_id}",
        "account_code": customer_code or "—",
        "prepared_date": prepared_date or app_now().date().isoformat(),
        "effective_date": start_dt,
        "expiry_date": expiry_dt,
        "term_months": compute_term_months(start_dt, expiry_dt),
        "insured_name": insured_name,
        "address": addr,
        "carrier": carrier,
        "premium": premium,
        "vehicles": vehicles,
        "drivers": drivers,
        "broker": broker,
    }


# ─── Typography Styles ──────────────────────────────────────────────────────
def _make_styles() -> dict[str, ParagraphStyle]:
    return {
        "kicker_right": ParagraphStyle(
            "kicker_right", fontName="Helvetica-Bold", fontSize=10, leading=13,
            textColor=BRAND_BLUE, alignment=TA_RIGHT,
        ),
        "meta_right": ParagraphStyle(
            "meta_right", fontName="Helvetica", fontSize=8.2, leading=11.5,
            textColor=TEXT_SECONDARY, alignment=TA_RIGHT,
        ),
        "logo_fallback": ParagraphStyle(
            "logo_fallback", fontName="Helvetica-Bold", fontSize=12, leading=15,
            textColor=BRAND_CHARCOAL,
        ),
        "hero_label_left": ParagraphStyle(
            "hero_label_left", fontName="Helvetica-Bold", fontSize=7.2, leading=10,
            textColor=BRAND_BLUE,
        ),
        "hero_name": ParagraphStyle(
            "hero_name", fontName="Helvetica-Bold", fontSize=15, leading=19,
            textColor=WHITE, spaceAfter=3,
        ),
        "hero_sub": ParagraphStyle(
            "hero_sub", fontName="Helvetica", fontSize=8.3, leading=12,
            textColor=colors.HexColor("#D7DEE6"),
        ),
        "hero_sub_bold": ParagraphStyle(
            "hero_sub_bold", fontName="Helvetica", fontSize=8.3, leading=12,
            textColor=WHITE,
        ),
        "hero_label_right": ParagraphStyle(
            "hero_label_right", fontName="Helvetica-Bold", fontSize=7.2, leading=10,
            textColor=colors.HexColor("#D9F2FC"), alignment=TA_RIGHT,
        ),
        "hero_price": ParagraphStyle(
            "hero_price", fontName="Helvetica-Bold", fontSize=22, leading=25,
            textColor=WHITE, alignment=TA_RIGHT, spaceAfter=2,
        ),
        "hero_monthly": ParagraphStyle(
            "hero_monthly", fontName="Helvetica-Bold", fontSize=9.2, leading=12.5,
            textColor=WHITE, alignment=TA_RIGHT,
        ),
        "hero_fee_note": ParagraphStyle(
            "hero_fee_note", fontName="Helvetica", fontSize=7.0, leading=9.5,
            textColor=colors.HexColor("#D9F2FC"), alignment=TA_RIGHT,
        ),
        "veh_eyebrow": ParagraphStyle(
            "veh_eyebrow", fontName="Helvetica-Bold", fontSize=7.1, leading=9.2,
            textColor=BRAND_BLUE,
        ),
        "veh_title": ParagraphStyle(
            "veh_title", fontName="Helvetica-Bold", fontSize=9.2, leading=11.6,
            textColor=TEXT_PRIMARY, spaceAfter=1.5,
        ),
        "veh_driver": ParagraphStyle(
            "veh_driver", fontName="Helvetica", fontSize=7.8, leading=10.2,
            textColor=TEXT_SECONDARY, spaceAfter=3,
        ),
        "veh_cost": ParagraphStyle(
            "veh_cost", fontName="Helvetica-Bold", fontSize=9.2, leading=11.5,
            textColor=BRAND_CHARCOAL,
        ),
        "badge_full": ParagraphStyle(
            "badge_full", fontName="Helvetica-Bold", fontSize=6.6, leading=8.5,
            textColor=TEXT_GREEN, alignment=TA_CENTER,
        ),
        "badge_liab": ParagraphStyle(
            "badge_liab", fontName="Helvetica-Bold", fontSize=6.6, leading=8.5,
            textColor=TEXT_SECONDARY, alignment=TA_CENTER,
        ),
        "sec_title": ParagraphStyle(
            "sec_title", fontName="Helvetica-Bold", fontSize=11.3, leading=14.2,
            textColor=TEXT_PRIMARY,
        ),
        "sec_sub": ParagraphStyle(
            "sec_sub", fontName="Helvetica", fontSize=7.9, leading=10.8,
            textColor=TEXT_MUTED, spaceBefore=2, spaceAfter=6,
        ),
        "tbl_hdr": ParagraphStyle(
            "tbl_hdr", fontName="Helvetica-Bold", fontSize=7.3, leading=9.3,
            textColor=WHITE,
        ),
        "tbl_hdr_c": ParagraphStyle(
            "tbl_hdr_c", fontName="Helvetica-Bold", fontSize=7.2, leading=9.2,
            textColor=WHITE, alignment=TA_CENTER,
        ),
        "tbl_hdr_c_sm": ParagraphStyle(
            "tbl_hdr_c_sm", fontName="Helvetica-Bold", fontSize=6.8, leading=8.6,
            textColor=WHITE, alignment=TA_CENTER,
        ),
        "tbl_hdr_r": ParagraphStyle(
            "tbl_hdr_r", fontName="Helvetica-Bold", fontSize=7.3, leading=9.3,
            textColor=WHITE, alignment=TA_RIGHT,
        ),
        "tbl_group": ParagraphStyle(
            "tbl_group", fontName="Helvetica-Bold", fontSize=6.9, leading=9.2,
            textColor=BRAND_BLUE_DARK,
        ),
        "tbl_label": ParagraphStyle(
            "tbl_label", fontName="Helvetica-Bold", fontSize=7.8, leading=10.2,
            textColor=TEXT_PRIMARY,
        ),
        "tbl_label_sm": ParagraphStyle(
            "tbl_label_sm", fontName="Helvetica-Bold", fontSize=7.4, leading=9.6,
            textColor=TEXT_PRIMARY,
        ),
        "tbl_cell": ParagraphStyle(
            "tbl_cell", fontName="Helvetica", fontSize=7.6, leading=10.2,
            textColor=TEXT_PRIMARY,
        ),
        "tbl_cell_c": ParagraphStyle(
            "tbl_cell_c", fontName="Helvetica-Bold", fontSize=7.7, leading=10.2,
            textColor=TEXT_PRIMARY, alignment=TA_CENTER,
        ),
        "tbl_cell_c_blue": ParagraphStyle(
            "tbl_cell_c_blue", fontName="Helvetica-Bold", fontSize=7.7, leading=10.2,
            textColor=BRAND_BLUE_DARK, alignment=TA_CENTER,
        ),
        "tbl_cell_c_muted": ParagraphStyle(
            "tbl_cell_c_muted", fontName="Helvetica", fontSize=7.6, leading=10.2,
            textColor=TEXT_MUTED, alignment=TA_CENTER,
        ),
        "tbl_cell_c_sm": ParagraphStyle(
            "tbl_cell_c_sm", fontName="Helvetica-Bold", fontSize=7.2, leading=9.4,
            textColor=TEXT_PRIMARY, alignment=TA_CENTER,
        ),
        "tbl_cell_c_blue_sm": ParagraphStyle(
            "tbl_cell_c_blue_sm", fontName="Helvetica-Bold", fontSize=7.2, leading=9.4,
            textColor=BRAND_BLUE_DARK, alignment=TA_CENTER,
        ),
        "tbl_cell_c_muted_sm": ParagraphStyle(
            "tbl_cell_c_muted_sm", fontName="Helvetica", fontSize=7.1, leading=9.4,
            textColor=TEXT_MUTED, alignment=TA_CENTER,
        ),
        "tbl_cell_r": ParagraphStyle(
            "tbl_cell_r", fontName="Helvetica-Bold", fontSize=7.8, leading=10.2,
            textColor=TEXT_PRIMARY, alignment=TA_RIGHT,
        ),
        "tbl_cost_r": ParagraphStyle(
            "tbl_cost_r", fontName="Helvetica-Bold", fontSize=7.8, leading=10.0,
            textColor=BRAND_CHARCOAL, alignment=TA_RIGHT,
        ),
        "tbl_cost_muted": ParagraphStyle(
            "tbl_cost_muted", fontName="Helvetica", fontSize=7.3, leading=9.8,
            textColor=TEXT_MUTED, alignment=TA_RIGHT,
        ),
        "tbl_cost_bundle": ParagraphStyle(
            "tbl_cost_bundle", fontName="Helvetica-Oblique", fontSize=7.0, leading=9.4,
            textColor=BRAND_BLUE_DARK, alignment=TA_RIGHT,
        ),
        "ab_sum_lbl": ParagraphStyle(
            "ab_sum_lbl", fontName="Helvetica-Bold", fontSize=6.7, leading=8.8,
            textColor=TEXT_MUTED,
        ),
        "ab_sum_val": ParagraphStyle(
            "ab_sum_val", fontName="Helvetica-Bold", fontSize=11.0, leading=13.5,
            textColor=TEXT_PRIMARY,
        ),
        "ab_sum_val_blue": ParagraphStyle(
            "ab_sum_val_blue", fontName="Helvetica-Bold", fontSize=11.0, leading=13.5,
            textColor=BRAND_BLUE_DARK,
        ),
        "ab_sum_sub": ParagraphStyle(
            "ab_sum_sub", fontName="Helvetica", fontSize=7.0, leading=9.5,
            textColor=TEXT_MUTED,
        ),
        "footnote": ParagraphStyle(
            "footnote", fontName="Helvetica-Oblique", fontSize=7.1, leading=9.8,
            textColor=TEXT_MUTED,
        ),
        "nav_item": ParagraphStyle(
            "nav_item", fontName="Helvetica-Bold", fontSize=7.3, leading=9.8,
            textColor=TEXT_PRIMARY, alignment=TA_CENTER,
        ),
        "callout": ParagraphStyle(
            "callout", fontName="Helvetica", fontSize=7.6, leading=10.6,
            textColor=TEXT_PRIMARY,
        ),
        "guide_title": ParagraphStyle(
            "guide_title", fontName="Helvetica-Bold", fontSize=8.3, leading=10.8,
            textColor=BRAND_BLUE_DARK, spaceAfter=2,
        ),
        "guide_body": ParagraphStyle(
            "guide_body", fontName="Helvetica", fontSize=7.5, leading=10.4,
            textColor=TEXT_SECONDARY,
        ),
        "bullet": ParagraphStyle(
            "bullet", fontName="Helvetica", fontSize=7.8, leading=11.0,
            textColor=TEXT_PRIMARY, leftIndent=10, firstLineIndent=-8, spaceAfter=3,
        ),
        "step": ParagraphStyle(
            "step", fontName="Helvetica", fontSize=7.8, leading=11.0,
            textColor=TEXT_PRIMARY, spaceAfter=5,
        ),
        "broker_hdr": ParagraphStyle(
            "broker_hdr", fontName="Helvetica-Bold", fontSize=7.2, leading=10,
            textColor=BRAND_BLUE, spaceAfter=3,
        ),
        "broker_name": ParagraphStyle(
            "broker_name", fontName="Helvetica-Bold", fontSize=11.5, leading=14,
            textColor=WHITE,
        ),
        "broker_role": ParagraphStyle(
            "broker_role", fontName="Helvetica", fontSize=8.0, leading=11,
            textColor=colors.HexColor("#CBD5E1"), spaceAfter=6,
        ),
        "broker_info": ParagraphStyle(
            "broker_info", fontName="Helvetica", fontSize=8.0, leading=11.5,
            textColor=WHITE,
        ),
        "disclosure_hdr": ParagraphStyle(
            "disclosure_hdr", fontName="Helvetica-Bold", fontSize=7.3, leading=10,
            textColor=TEXT_SECONDARY, spaceAfter=2,
        ),
        "disclosure": ParagraphStyle(
            "disclosure", fontName="Helvetica", fontSize=6.9, leading=9.8,
            textColor=TEXT_MUTED,
        ),
    }


def _section_header(title: str, subtitle: str, styles: dict[str, ParagraphStyle]) -> list:
    bar = Table([["", Paragraph(title, styles["sec_title"])]], colWidths=[4, CONTENT_W - 4])
    bar.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), BRAND_BLUE),
        ("LEFTPADDING", (0, 0), (0, 0), 0),
        ("RIGHTPADDING", (0, 0), (0, 0), 0),
        ("LEFTPADDING", (1, 0), (1, 0), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    if not subtitle:
        return [bar]
    return [bar, Paragraph(subtitle, styles["sec_sub"])]


# ─── Page Chrome (Two-Pass Canvas for Exact "Page X of Y") ──────────────────
class _ProposalCanvas(pdfcanvas.Canvas):
    meta: dict[str, Any] = {}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict[str, Any]] = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_chrome(self._pageNumber, total_pages)
            super().showPage()
        super().save()

    def _draw_chrome(self, page_num: int, total_pages: int):
        self.saveState()
        broker = self.meta["broker"]

        if page_num > 1:
            bar_h = 22
            sub_h = 15
            self.setFillColor(BRAND_CHARCOAL)
            self.rect(0, PAGE_H - bar_h, PAGE_W, bar_h, stroke=0, fill=1)
            self.setFont("Helvetica-Bold", 8.0)
            self.setFillColor(WHITE)
            self.drawString(MARGIN_X, PAGE_H - 14.5, "PERSONAL AUTO INSURANCE PROPOSAL")
            self.setFont("Helvetica", 7.6)
            self.setFillColor(colors.HexColor("#D7DEE6"))
            right_txt = (
                f"{self.meta['insured_name']}  |  Ref: {self.meta['quote_ref']}"
                f"  |  {self.meta['carrier']}  |  Eff. {_fmt_date(self.meta['effective_date'])}"
            )
            self.drawRightString(PAGE_W - MARGIN_X, PAGE_H - 14.5, right_txt)

            sub_y = PAGE_H - bar_h - sub_h
            self.setFillColor(BG_BLUE_TINT)
            self.rect(0, sub_y, PAGE_W, sub_h, stroke=0, fill=1)
            self.setFillColor(BRAND_BLUE)
            self.rect(0, sub_y, PAGE_W, 1.4, stroke=0, fill=1)
            self.setFont("Helvetica-Bold", 7.3)
            self.setFillColor(BRAND_BLUE_DARK)
            self.drawString(MARGIN_X, sub_y + 4.8, "YOUR BROKER:")
            self.setFont("Helvetica-Bold", 7.3)
            self.setFillColor(TEXT_PRIMARY)
            left_brk = f"{broker['name']}" + (f"  ·  {broker['brokerage']}" if broker.get("brokerage") else "")
            self.drawString(MARGIN_X + 61, sub_y + 4.8, left_brk)
            right_contact = "  ·  ".join(p for p in (broker.get("phone"), broker.get("email")) if p)
            if right_contact:
                self.setFont("Helvetica-Bold", 7.3)
                self.setFillColor(BRAND_BLUE_DARK)
                self.drawRightString(PAGE_W - MARGIN_X, sub_y + 4.8, right_contact)

        footer_y = 30
        self.setStrokeColor(BORDER_LIGHT)
        self.setLineWidth(0.7)
        self.line(MARGIN_X, footer_y + 8, PAGE_W - MARGIN_X, footer_y + 8)

        contact_parts = [p for p in (f"Prepared by {broker['name']}", broker["phone"], broker["email"]) if p]
        broker_line_1 = " · ".join(p for p in (broker["brokerage"], broker["address"]) if p)
        broker_short = f"{broker['brokerage']} · {broker['name']}" + (f" ({broker['phone']})" if broker["phone"] else "")

        if page_num == 1:
            self.setFont("Helvetica-Bold", 7.3)
            self.setFillColor(TEXT_PRIMARY)
            self.drawString(MARGIN_X, footer_y - 2, broker_line_1)
            self.setFont("Helvetica", 7.2)
            self.setFillColor(TEXT_MUTED)
            self.drawString(MARGIN_X, footer_y - 12, "  |  ".join(contact_parts))
            self.setFont("Helvetica-Bold", 7.6)
            self.setFillColor(BRAND_BLUE_DARK)
            self.drawRightString(
                PAGE_W - MARGIN_X, footer_y - 6,
                f"Quote #{self.meta['quote_id']} ({self.meta['quote_ref']})  ·  Page {page_num} of {total_pages}",
            )
        else:
            self.setFont("Helvetica-Bold", 7.3)
            self.setFillColor(TEXT_PRIMARY)
            self.drawString(MARGIN_X, footer_y - 2, broker_short)
            self.setFont("Helvetica-Oblique", 7.0)
            self.setFillColor(TEXT_MUTED)
            self.drawString(
                MARGIN_X, footer_y - 12,
                "Quote proposal only — coverage is not bound until confirmed in writing by your broker.",
            )
            self.setFont("Helvetica-Bold", 7.6)
            self.setFillColor(BRAND_BLUE_DARK)
            self.drawRightString(
                PAGE_W - MARGIN_X, footer_y - 6,
                f"Page {page_num} of {total_pages}",
            )

        self.restoreState()


def _make_canvas_class(meta: dict[str, Any]):
    class BoundProposalCanvas(_ProposalCanvas):
        pass

    BoundProposalCanvas.meta = meta
    return BoundProposalCanvas


# ─── Page 1 Components ──────────────────────────────────────────────────────
def _build_coverage_table(
    vehicles: list[dict[str, Any]],
    styles: dict[str, ParagraphStyle],
    *,
    compact: bool = False,
) -> Table:
    n_veh = len(vehicles)
    if n_veh == 1:
        label_w = CONTENT_W * 0.62
        veh_col_widths = [label_w, CONTENT_W - label_w]
    elif n_veh >= 4:
        label_w = CONTENT_W * 0.34
        veh_col_widths = [label_w] + [(CONTENT_W - label_w) / n_veh] * n_veh
    else:
        label_w = CONTENT_W * 0.42
        veh_col_widths = [label_w] + [(CONTENT_W - label_w) / n_veh] * n_veh

    hdr_style = styles["tbl_hdr_c_sm"] if compact else styles["tbl_hdr_c"]
    lbl_style = styles["tbl_label_sm"] if compact else styles["tbl_label"]
    c_norm = styles["tbl_cell_c_sm"] if compact else styles["tbl_cell_c"]
    c_blue = styles["tbl_cell_c_blue_sm"] if compact else styles["tbl_cell_c_blue"]
    c_mute = styles["tbl_cell_c_muted_sm"] if compact else styles["tbl_cell_c_muted"]

    hdr_row = [Paragraph("COVERAGE / ENDORSEMENT", styles["tbl_hdr"])]
    for offset, v in enumerate(vehicles):
        title = f"VEH {offset + 1} · {_esc(v.get('year') or '')} {_esc(v.get('make'))} {_esc(v.get('model'))}".strip()
        hdr_row.append(Paragraph(title, hdr_style))

    rows: list[list] = [hdr_row]
    row_styles: list[tuple] = [
        ("BACKGROUND", (0, 0), (-1, 0), BRAND_CHARCOAL),
        ("TOPPADDING", (0, 0), (-1, 0), 5.5 if compact else 6.2),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 5.5 if compact else 6.2),
    ]

    def add_group(title: str):
        r_idx = len(rows)
        rows.append([Paragraph(title, styles["tbl_group"])] + [""] * n_veh)
        row_styles.append(("SPAN", (0, r_idx), (-1, r_idx)))
        row_styles.append(("BACKGROUND", (0, r_idx), (-1, r_idx), BG_BLUE_TINT))
        row_styles.append(("TOPPADDING", (0, r_idx), (-1, r_idx), 3.6 if compact else 4.2))
        row_styles.append(("BOTTOMPADDING", (0, r_idx), (-1, r_idx), 3.6 if compact else 4.2))

    def cell_para(text: str, tone: str = "normal") -> Paragraph:
        st = c_blue if tone == "accent" else c_mute if tone == "muted" else c_norm
        return Paragraph(text, st)

    def add_cov_row(label: str, values: list[tuple[str, str]]):
        r_idx = len(rows)
        rows.append([Paragraph(label, lbl_style)] + [cell_para(t, tone) for t, tone in values])
        row_styles.append(("BACKGROUND", (0, r_idx), (-1, r_idx), WHITE if r_idx % 2 == 0 else BG_LIGHT))

    add_group("CORE STATUTORY COVERAGES")
    add_cov_row(
        "Third-Party Liability (BI &amp; PD)" if compact else "Third-Party Liability (Bodily Injury &amp; Property Damage)",
        [(_fmt_limit(_cov_map(v).get("tpl", {}).get("limit_amount")), "accent") for v in vehicles],
    )
    add_cov_row(
        "Statutory Accident Benefits" if compact else "Statutory Accident Benefits (see AB Schedule)",
        [
            (
                "Enhanced"
                if _ab_notes(v).get("med_rehab_upgrade") in ("130k", "1m")
                or _ab_notes(v).get("income_replacement") not in (None, "none", "400")
                else "Standard",
                "accent",
            )
            for v in vehicles
        ],
    )
    add_cov_row(
        "Direct Compensation (DCPD)" if compact else "Direct Compensation – Property Damage (DCPD)",
        [
            (
                (
                    f"Incl. ({_fmt_limit(_cov_map(v)['dcpd'].get('deductible'))} ded.)"
                    if compact
                    else f"Included ({_fmt_limit(_cov_map(v)['dcpd'].get('deductible'))} ded.)"
                )
                if _cov_included(_cov_map(v).get("dcpd"))
                else ("To Confirm" if _cov_unknown(_cov_map(v).get("dcpd")) else "Declined (OPCF 49)"),
                "normal" if _cov_included(_cov_map(v).get("dcpd")) else "muted",
            )
            for v in vehicles
        ],
    )
    add_cov_row("Uninsured Automobile", [("Included", "normal") for _ in vehicles])

    add_group("PHYSICAL DAMAGE (LOSS OR DAMAGE TO YOUR VEHICLE)")
    add_cov_row(
        "All Perils / Collision / Comprehensive",
        [(_has_physical_damage(v)[1], "accent" if _has_physical_damage(v)[0] else "muted") for v in vehicles],
    )

    add_group("ENDORSEMENTS &amp; POLICY PROTECTIONS")
    add_cov_row(
        "OPCF 44R — Family Protection",
        [
            (
                _fmt_limit(_cov_map(v)["opcf_44"].get("limit_amount"))
                if _cov_included(_cov_map(v).get("opcf_44"))
                else ("To Confirm" if _cov_unknown(_cov_map(v).get("opcf_44")) else "Not Included"),
                "normal" if _cov_included(_cov_map(v).get("opcf_44")) else "muted",
            )
            for v in vehicles
        ],
    )

    def end_val(v: dict[str, Any], code: str, fmt_kind: str = "limit") -> tuple[str, str]:
        c = _cov_map(v).get(code)
        if _cov_unknown(c):
            return "To Confirm", "muted"
        if not _cov_included(c):
            return "Not Included", "muted"
        if fmt_kind == "limit":
            base = _fmt_limit(c.get("limit_amount"))
        elif fmt_kind == "months":
            raw_notes = str(c.get("notes") or "").strip()
            if raw_notes and not raw_notes.startswith("{"):
                base = f"{_esc(raw_notes)} mo." if raw_notes.isdigit() else _esc(raw_notes)
            else:
                base = "Included"
        else:
            base = "Included"
        return base, "accent"

    add_cov_row("OPCF 20 — Loss of Use (Rental Vehicle)", [end_val(v, "loss_of_use", "limit") for v in vehicles])
    add_cov_row("OPCF 27 — Non-Owned Auto Liability", [end_val(v, "opcf27", "limit") for v in vehicles])
    if any(_cov_included(_cov_map(v).get("opcf_43")) for v in vehicles):
        add_cov_row("OPCF 43 — Waiver of Depreciation", [end_val(v, "opcf_43", "months") for v in vehicles])
    if any(_cov_included(_cov_map(v).get("opcf48")) or _ab_notes(v).get("opcf48") for v in vehicles):
        add_cov_row(
            "OPCF 48 — Offset Tort Deductibles",
            [
                ("Included", "accent")
                if (_cov_included(_cov_map(v).get("opcf48")) or _ab_notes(v).get("opcf48"))
                else ("Not Included", "muted")
                for v in vehicles
            ],
        )
    add_cov_row("Accident Forgiveness", [end_val(v, "accident_forgiveness", "bool") for v in vehicles])
    add_cov_row("Minor Conviction Protection", [end_val(v, "conviction_protection", "bool") for v in vehicles])

    extra_rows = sum(
        1
        for flag in (
            any(_cov_included(_cov_map(v).get("opcf_43")) for v in vehicles),
            any(_cov_included(_cov_map(v).get("opcf48")) or _ab_notes(v).get("opcf48") for v in vehicles),
        )
        if flag
    )
    pad_v = 3.8 if compact else (4.5 if extra_rows >= 1 else 5.0)
    pad_h = 5.5 if compact else 8
    cov_tbl = Table(rows, colWidths=veh_col_widths, repeatRows=1)
    cov_tbl.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.7, BORDER_LIGHT),
        ("INNERGRID", (0, 1), (-1, -1), 0.4, BORDER_SUBTLE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), pad_h),
        ("RIGHTPADDING", (0, 0), (-1, -1), pad_h),
        ("TOPPADDING", (0, 1), (-1, -1), pad_v),
        ("BOTTOMPADDING", (0, 1), (-1, -1), pad_v),
        *row_styles,
    ]))
    return cov_tbl


def _build_vehicle_cards(
    vehicles: list[dict[str, Any]],
    term_months: int,
    styles: dict[str, ParagraphStyle],
) -> list:
    n_veh = len(vehicles)
    if n_veh == 0:
        return []
    gap = 8

    def horizontal_card(idx: int, veh: dict[str, Any], width: float) -> Table:
        v_prem = veh.get("vehicle_premium")
        v_mo = monthly_with_fee(v_prem, term_months)
        badge_txt, is_full = _tier_badge_text(veh)
        right_w = min(width * 0.44, 155 if width > 350 else 118)
        left_w = width - 16 - right_w
        badge_style = (
            ParagraphStyle("bf_sm", parent=styles["badge_full"], fontSize=6.1, leading=8)
            if width < 350 and is_full
            else styles["badge_full" if is_full else "badge_liab"]
        )
        badge_inner = Table([[Paragraph(badge_txt, badge_style)]], colWidths=[right_w])
        badge_inner.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, 0), BG_GREEN_TINT if is_full else BG_LIGHT),
            ("TOPPADDING", (0, 0), (0, 0), 3),
            ("BOTTOMPADDING", (0, 0), (0, 0), 3),
            ("LEFTPADDING", (0, 0), (0, 0), 4),
            ("RIGHTPADDING", (0, 0), (0, 0), 4),
        ]))
        if v_prem is not None:
            cost_html = (
                f"<b>{_fmt_money(v_prem)}</b> <font color='#6B7280' size='7.0'>/yr</font><br/>"
                f"<font color='#6B7280' size='7.2'>{_fmt_money(v_mo)} / mo</font>"
                if width < 350
                else f"<b>{_fmt_money(v_prem)}</b> <font color='#6B7280' size='7.4'>/ yr</font>  "
                     f"<font color='#6B7280' size='7.5'>·  {_fmt_money(v_mo)}/mo</font>"
            )
        else:
            cost_html = "<font color='#6B7280' size='7.5'>Included in policy total</font>"

        veh_name = f"{_esc(veh.get('year') or '')} {_esc(veh.get('make'))} {_esc(veh.get('model'))}".strip()
        inner = Table(
            [[
                [
                    Paragraph(f"VEHICLE {idx + 1}", styles["veh_eyebrow"]),
                    Paragraph(veh_name, styles["veh_title"]),
                    Paragraph(f"Principal: <b>{_esc(_principal_driver_name(veh))}</b>", styles["veh_driver"]),
                ],
                [
                    Paragraph(cost_html, ParagraphStyle("vcr", parent=styles["veh_cost"], alignment=TA_RIGHT)),
                    Spacer(1, 3.5),
                    badge_inner,
                ],
            ]],
            colWidths=[left_w, right_w],
        )
        inner.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]))
        card = Table([[inner]], colWidths=[width])
        card.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), WHITE),
            ("BOX", (0, 0), (-1, -1), 0.7, BORDER_LIGHT),
            ("LINEABOVE", (0, 0), (-1, 0), 2.5, BRAND_BLUE),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]))
        return card

    if n_veh == 1:
        return [horizontal_card(0, vehicles[0], CONTENT_W)]

    if n_veh >= 4:
        half_w = (CONTENT_W - gap) / 2
        blocks: list = []
        for row_start in range(0, n_veh, 2):
            pair = vehicles[row_start : row_start + 2]
            c1 = horizontal_card(row_start, pair[0], half_w)
            c2 = horizontal_card(row_start + 1, pair[1], half_w) if len(pair) > 1 else ""
            row_tbl = Table([[c1, "", c2]], colWidths=[half_w, gap, half_w])
            row_tbl.setStyle(TableStyle([
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6 if row_start + 2 < n_veh else 0),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]))
            blocks.append(row_tbl)
        return blocks

    card_w = (CONTENT_W - gap * (n_veh - 1)) / n_veh
    row_cells = []
    col_widths = []
    for idx, veh in enumerate(vehicles):
        v_prem = veh.get("vehicle_premium")
        v_mo = monthly_with_fee(v_prem, term_months)
        badge_txt, is_full = _tier_badge_text(veh)
        inner_w = card_w - 18
        badge = Table([[Paragraph(badge_txt, styles["badge_full" if is_full else "badge_liab"])]], colWidths=[inner_w])
        badge.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, 0), BG_GREEN_TINT if is_full else BG_LIGHT),
            ("TOPPADDING", (0, 0), (0, 0), 3.5),
            ("BOTTOMPADDING", (0, 0), (0, 0), 3.5),
            ("LEFTPADDING", (0, 0), (0, 0), 4),
            ("RIGHTPADDING", (0, 0), (0, 0), 4),
        ]))
        cost_line = (
            f"<b>{_fmt_money(v_prem)}</b> <font color='#6B7280' size='7.4'>/ yr</font>"
            f"  <font color='#6B7280' size='7.5'>·  {_fmt_money(v_mo)}/mo</font>"
            if v_prem is not None
            else "<font color='#6B7280' size='7.8'>Included in policy total</font>"
        )
        veh_name = f"{_esc(veh.get('year') or '')} {_esc(veh.get('make'))} {_esc(veh.get('model'))}".strip()
        card_body = [
            Paragraph(f"VEHICLE {idx + 1}", styles["veh_eyebrow"]),
            Paragraph(veh_name, styles["veh_title"]),
            Paragraph(f"Principal: <b>{_esc(_principal_driver_name(veh))}</b>", styles["veh_driver"]),
            Paragraph(cost_line, styles["veh_cost"]),
            Spacer(1, 5),
            badge,
        ]
        card = Table([[card_body]], colWidths=[card_w])
        card.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), WHITE),
            ("BOX", (0, 0), (-1, -1), 0.7, BORDER_LIGHT),
            ("LINEABOVE", (0, 0), (-1, 0), 2.5, BRAND_BLUE),
            ("LEFTPADDING", (0, 0), (-1, -1), 9),
            ("RIGHTPADDING", (0, 0), (-1, -1), 9),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        row_cells.append(card)
        col_widths.append(card_w)
        if idx < n_veh - 1:
            row_cells.append("")
            col_widths.append(gap)

    container = Table([row_cells], colWidths=col_widths)
    container.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return [container]


# ─── Page Builders ──────────────────────────────────────────────────────────
def _build_page1(data: dict[str, Any], styles: dict[str, ParagraphStyle]) -> list:
    story: list = []
    vehicles = data["vehicles"]
    n_veh = len(vehicles)
    term_months = data.get("term_months", 12)
    annual_prem = data["premium"]
    monthly_prem = monthly_with_fee(annual_prem, term_months)
    broker = data["broker"]

    if LOGO_PATH.is_file():
        logo_w = 132
        logo_h = logo_w * (296 / 901)
        left_brand: Any = Image(str(LOGO_PATH), width=logo_w, height=logo_h)
    else:
        left_brand = Paragraph(_esc(broker["brokerage"]), styles["logo_fallback"])

    meta_right = [
        Paragraph("PERSONAL AUTO QUOTE PROPOSAL", styles["kicker_right"]),
        Paragraph(
            f"Quote #{data['quote_id']} (Ref: <b>{_esc(data['quote_ref'])}</b>) · Client #{_esc(data['account_code'])}",
            styles["meta_right"],
        ),
        Paragraph(
            f"Prepared {_esc(_fmt_date(data['prepared_date']))} · Effective "
            f"{_esc(_fmt_date(data['effective_date']))} – {_esc(_fmt_date(data['expiry_date']))}",
            styles["meta_right"],
        ),
    ]
    top_tbl = Table([[left_brand, meta_right]], colWidths=[170, CONTENT_W - 170])
    top_tbl.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(top_tbl)

    # Prominent Broker Contact Ribbon on Page 1
    brk_left_html = (
        f"<font color='#007FB3'><b>YOUR BROKER:</b></font>  <b>{_esc(broker['name'])}</b>"
        + (f"  <font color='#4B5563'>·  {_esc(broker['title'])}</font>" if broker.get("title") else "")
    )
    brk_right_parts = [_esc(p) for p in (broker.get("phone"), broker.get("email")) if p]
    brk_right_html = f"<font color='#007FB3'><b>{'  ·  '.join(brk_right_parts)}</b></font>"
    brk_strip = Table(
        [[
            Paragraph(brk_left_html, ParagraphStyle("bsl", parent=styles["tbl_cell"], fontSize=7.7, leading=9.8)),
            Paragraph(brk_right_html, ParagraphStyle("bsr", parent=styles["tbl_cell"], fontSize=7.7, leading=9.8, alignment=TA_RIGHT)),
        ]],
        colWidths=[CONTENT_W * 0.56, CONTENT_W * 0.44],
    )
    brk_strip.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BG_BLUE_TINT),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#B6DFF2")),
        ("LINEBEFORE", (0, 0), (0, -1), 2.5, BRAND_BLUE),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 4.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.2),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(brk_strip)
    story.append(Spacer(1, 6))

    # Hero Banner
    left_w = CONTENT_W * 0.62
    right_w = CONTENT_W - left_w
    left_hero: list = [
        Paragraph("PREPARED FOR", styles["hero_label_left"]),
        Paragraph(_esc(data["insured_name"]), styles["hero_name"]),
    ]
    if data.get("address"):
        left_hero.append(Paragraph(_esc(data["address"]), styles["hero_sub"]))
    left_hero.extend([
        Spacer(1, 4),
        Paragraph(
            f"<b>Insurer:</b> {_esc(data['carrier'])}  ·  <b>Term:</b> {term_months} Months "
            f"({_esc(_fmt_date(data['effective_date']))} to {_esc(_fmt_date(data['expiry_date']))})",
            styles["hero_sub_bold"],
        ),
    ])
    right_hero = [
        Paragraph(
            "ESTIMATED ANNUAL PREMIUM" if term_months == 12 else f"ESTIMATED {term_months}-MONTH PREMIUM",
            styles["hero_label_right"],
        ),
        Paragraph(_fmt_money(annual_prem), styles["hero_price"]),
        Paragraph(f"Est. {_fmt_money(monthly_prem)} / month", styles["hero_monthly"]),
        Paragraph("Includes 1.3% monthly payment plan fee", styles["hero_fee_note"]),
    ]
    hero = Table([[left_hero, right_hero]], colWidths=[left_w, right_w])
    hero.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), BRAND_CHARCOAL),
        ("BACKGROUND", (1, 0), (1, 0), BRAND_BLUE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (0, 0), 14),
        ("RIGHTPADDING", (0, 0), (0, 0), 12),
        ("LEFTPADDING", (1, 0), (1, 0), 12),
        ("RIGHTPADDING", (1, 0), (1, 0), 14),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(hero)
    story.append(Spacer(1, 8))

    story.extend(_build_vehicle_cards(vehicles, term_months, styles))
    story.append(Spacer(1, 9))

    if vehicles:
        veh_phrase = f"all {n_veh} vehicles" if n_veh > 1 else "your vehicle"
        story.extend(_section_header(
            "Coverage Summary at a Glance",
            f"Summary of quoted coverages across {veh_phrase}. Underwriting details, Accident Benefits pricing &amp; coverage explanations follow.",
            styles,
        ))
        story.append(_build_coverage_table(vehicles, styles, compact=(n_veh >= 4)))

    story.append(Spacer(1, 6))
    ab_sum = sum((_ab_total(v) or 0.0) for v in vehicles)
    opt_ab_sum = sum((_ab_breakdown(v).get("optional_total", 0.0)) for v in vehicles)
    has_enhanced_ab = opt_ab_sum > 0 or any(
        _ab_notes(v).get("med_rehab_upgrade") in ("130k", "1m")
        or _ab_notes(v).get("income_replacement") not in (None, "none", "400")
        for v in vehicles
    )
    ab_prefix = (
        "Enhanced Ontario Accident Benefits are included"
        if has_enhanced_ab
        else "Ontario Statutory Accident Benefits are included"
    )
    ab_note = (
        f" (total Accident Benefits: {_fmt_money(ab_sum)}/yr — see the Accident Benefits schedule for itemized pricing)"
        if ab_sum > 0
        else " — see the Accident Benefits schedule for full details"
    )
    story.append(Paragraph(
        f"{ab_prefix}{ab_note}. Monthly estimates include the 1.3% carrier payment plan fee.",
        styles["footnote"],
    ))
    story.append(Spacer(1, 6))

    nav = Table(
        [[
            Paragraph("Next: Vehicles, Drivers &amp; Next Steps", styles["nav_item"]),
            Paragraph("Included: Accident Benefits &amp; Pricing", styles["nav_item"]),
            Paragraph("Final Page: Coverage &amp; Endorsement Guide", styles["nav_item"]),
        ]],
        colWidths=[CONTENT_W / 3] * 3,
    )
    nav.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BG_BLUE_TINT),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#C5E6F5")),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(nav)
    story.append(PageBreak())
    return story


def _build_underwriting_table_block(
    data: dict[str, Any],
    styles: dict[str, ParagraphStyle],
    term_months: int,
) -> list:
    story: list = []
    vehicles = data["vehicles"]

    story.extend(_section_header(
        "Vehicle Underwriting Details",
        f"Vehicle identification, ownership, usage, and per-vehicle pricing recorded on Quote #{data['quote_id']} ({_esc(data['quote_ref'])}).",
        styles,
    ))

    col_w = [CONTENT_W * 0.28, CONTENT_W * 0.21, CONTENT_W * 0.13, CONTENT_W * 0.22, CONTENT_W * 0.16]
    v_rows = [[
        Paragraph("VEHICLE &amp; PRINCIPAL DRIVER", styles["tbl_hdr"]),
        Paragraph("VIN", styles["tbl_hdr"]),
        Paragraph("OWNERSHIP", styles["tbl_hdr"]),
        Paragraph("USE &amp; KILOMETRES", styles["tbl_hdr"]),
        Paragraph("VEHICLE COST", styles["tbl_hdr_r"]),
    ]]
    v_row_styles: list[tuple] = [
        ("BACKGROUND", (0, 0), (-1, 0), BRAND_CHARCOAL),
        ("BOX", (0, 0), (-1, -1), 0.7, BORDER_LIGHT),
        ("INNERGRID", (0, 1), (-1, -1), 0.4, BORDER_SUBTLE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 5.6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5.6),
    ]

    for i, v in enumerate(vehicles):
        r_idx = i + 1
        vin = (v.get("vin") or "").strip()
        vin_p = (
            Paragraph(_esc(vin), styles["tbl_cell"])
            if vin
            else Paragraph("<font color='#9A6700'><b>Pending Confirmation</b></font>", styles["tbl_cell"])
        )
        own = (v.get("ownership") or "Owned").title()
        use = (v.get("use_code") or "Pleasure").title()
        ann_val = _to_float(v.get("annual_km"))
        ann = f"{int(ann_val):,} km/yr" if ann_val is not None else "—"
        daily_val = _to_float(v.get("km_one_way"))
        daily = f"{int(daily_val)} km one-way" if daily_val else "0 km commute"
        v_prem = v.get("vehicle_premium")
        v_mo = monthly_with_fee(v_prem, term_months)
        cost_html = (
            f"<b>{_fmt_money(v_prem)}</b><br/><font color='#6B7280' size='7.0'>{_fmt_money(v_mo)} / mo</font>"
            if v_prem is not None
            else "—"
        )
        veh_name = f"{_esc(v.get('year') or '')} {_esc(v.get('make'))} {_esc(v.get('model'))}".strip()
        veh_html = (
            f"<b>Veh {i + 1} · {veh_name}</b><br/>"
            f"<font color='#6B7280' size='7.0'>Principal: {_esc(_principal_driver_name(v))}</font>"
        )
        v_rows.append([
            Paragraph(veh_html, styles["tbl_cell"]),
            vin_p,
            Paragraph(_esc(own), styles["tbl_cell"]),
            Paragraph(f"{_esc(use)} · {ann}<br/><font color='#6B7280' size='7.0'>{daily}</font>", styles["tbl_cell"]),
            Paragraph(cost_html, styles["tbl_cell_r"]),
        ])
        v_row_styles.append(("BACKGROUND", (0, r_idx), (-1, r_idx), WHITE if r_idx % 2 == 1 else BG_LIGHT))

    veh_tbl = Table(v_rows, colWidths=col_w, repeatRows=1)
    veh_tbl.setStyle(TableStyle(v_row_styles))
    story.append(veh_tbl)
    return story


def _build_drivers_table_block(data: dict[str, Any], styles: dict[str, ParagraphStyle]) -> list:
    story: list = []
    vehicles = data["vehicles"]
    drivers = data["drivers"]
    veh_idx_by_key = {v.get("vehicle_key"): (i, v) for i, v in enumerate(vehicles, 1) if v.get("vehicle_key")}

    story.extend(_section_header(
        "Rated Drivers &amp; Vehicle Assignments",
        "All drivers listed on the quote, their vehicle assignments, and disclosed driving history.",
        styles,
    ))

    col_w = [CONTENT_W * 0.21, CONTENT_W * 0.28, CONTENT_W * 0.26, CONTENT_W * 0.25]
    d_rows = [[
        Paragraph("DRIVER", styles["tbl_hdr"]),
        Paragraph("DOB / LICENCE", styles["tbl_hdr"]),
        Paragraph("ASSIGNED VEHICLE", styles["tbl_hdr"]),
        Paragraph("DISCLOSED HISTORY", styles["tbl_hdr"]),
    ]]
    d_styles: list[tuple] = [
        ("BACKGROUND", (0, 0), (-1, 0), BRAND_CHARCOAL),
        ("BOX", (0, 0), (-1, -1), 0.7, BORDER_LIGHT),
        ("INNERGRID", (0, 1), (-1, -1), 0.4, BORDER_SUBTLE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 5.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5.5),
    ]

    for i, drv in enumerate(drivers):
        r_idx = i + 1
        full_name = drv.get("resolved_name") or "Unnamed Driver"
        rel = drv.get("relationship") or "Insured"
        lic_class = drv.get("licence_class") or "G"
        lic_prov = drv.get("licence_province") or "ON"
        g_dt = _esc(_fmt_date(drv.get("g_date")))
        ins_since = _esc(_fmt_date(drv.get("continuously_insured_since")))
        dob_html = (
            f"DOB: {_esc(_fmt_date(drv.get('date_of_birth')))}<br/>"
            f"Class {_esc(lic_class)} ({_esc(lic_prov)}) · G: {g_dt}<br/>"
            f"<font color='#6B7280' size='6.9'>Lic: {_esc(_mask_licence(drv.get('licence_number')))}"
            + (f" · Insured since {ins_since}" if drv.get("continuously_insured_since") else "")
            + "</font>"
        )
        assignments = []
        for asgn in drv.get("resolved_assignments") or []:
            found = veh_idx_by_key.get(asgn.get("vehicle_key"))
            if found:
                v_i, v = found
                role_lbl = (asgn.get("role") or "principal").title()
                v_name = f"{_esc(v.get('year') or '')} {_esc(v.get('make'))} {_esc(v.get('model'))}".strip()
                assignments.append(f"<b>Veh {v_i}: {v_name}</b> ({_esc(role_lbl)})")
        assign_html = "<br/>".join(assignments) if assignments else "—"

        hist_items = []
        convs_sorted = sorted(drv.get("convictions") or [], key=lambda x: str(x.get("date") or ""), reverse=True)
        claims_sorted = sorted(drv.get("claims") or [], key=lambda x: str(x.get("date") or ""), reverse=True)
        for conv in convs_sorted:
            ct = conv.get("conviction_type") or conv.get("severity") or "Ticket"
            spd = f" ({_esc(conv['speed_kmh'])} km/h)" if conv.get("speed_kmh") else ""
            hist_items.append(f"{_esc(_fmt_date(conv.get('date')))} - {_esc(ct)}{spd}")
        for clm in claims_sorted:
            fault = "At-Fault" if clm.get("at_fault") else "Not At-Fault"
            hist_items.append(f"{_esc(_fmt_date(clm.get('date')))} - {fault}")
        hist_html = "<br/>".join(hist_items) if hist_items else "Clean record (0 claims, 0 convictions)"

        d_rows.append([
            Paragraph(f"<b>{_esc(full_name)}</b><br/><font color='#6B7280' size='7.0'>{_esc(rel)}</font>", styles["tbl_cell"]),
            Paragraph(dob_html, styles["tbl_cell"]),
            Paragraph(assign_html, styles["tbl_cell"]),
            Paragraph(hist_html, ParagraphStyle("dh", parent=styles["tbl_cell"], fontSize=7.2, leading=9.6)),
        ])
        d_styles.append(("BACKGROUND", (0, r_idx), (-1, r_idx), WHITE if r_idx % 2 == 1 else BG_LIGHT))

    story.append(Table(d_rows, colWidths=col_w, style=TableStyle(d_styles), repeatRows=1))
    return story


def build_review_items(data: dict[str, Any]) -> list[str]:
    """Generate dynamic, quote-driven Ontario broker review & E&O confirmation items."""
    vehicles = data["vehicles"]
    drivers = data["drivers"]
    bullets: list[str] = []

    def v_label(i: int, v: dict[str, Any]) -> str:
        name = f"{_esc(v.get('year') or '')} {_esc(v.get('make'))} {_esc(v.get('model'))}".strip()
        return f"Vehicle {i} ({name})"

    if not data.get("address"):
        bullets.append("Confirm your current mailing and vehicle garaging address (not yet recorded on file).")

    missing_vins = [v_label(i, v) for i, v in enumerate(vehicles, 1) if len((v.get("vin") or "").strip()) < 17]
    if missing_vins:
        bullets.append(f"Provide the 17-character VIN for {', '.join(missing_vins)} prior to binding.")

    missing_lh = [
        f"{v_label(i, v)} ({_esc((v.get('ownership') or '').title())})"
        for i, v in enumerate(vehicles, 1)
        if (v.get("ownership") or "").lower() in ("leased", "financed") and not (v.get("lienholder_name") or "").strip()
    ]
    if missing_lh:
        bullets.append(
            f"Provide the full lessor/lienholder name and address for {', '.join(missing_lh)} so OPCF 5A / OPCF 23A can be properly recorded."
        )

    has_opcf28a = any(_cov_included(_cov_map(v).get("opcf_28a")) for v in vehicles) or any(
        (d.get("role") or "").lower() == "excluded"
        or any((a.get("role") or "").lower() == "excluded" for a in (d.get("resolved_assignments") or []))
        for d in drivers
    )
    if has_opcf28a:
        bullets.append(
            "<b>Excluded Driver (OPCF 28A):</b> A signed OPCF 28A form is required before binding — the excluded driver has NO coverage under this policy if they drive the vehicle."
        )

    dcpd_declined = [v_label(i, v) for i, v in enumerate(vehicles, 1) if _cov_map(v).get("dcpd", {}).get("state") == "excluded"]
    if dcpd_declined:
        bullets.append(
            f"<b>DCPD Declined (OPCF 49):</b> Direct Compensation – Property Damage is waived on {', '.join(dcpd_declined)} — no recovery for vehicle damage even when another Ontario driver is at fault. A signed OPCF 49 form is required prior to binding."
        )

    liab_only = [v_label(i, v) for i, v in enumerate(vehicles, 1) if not _has_physical_damage(v)[0]]
    if liab_only:
        bullets.append(
            f"Physical Damage (Collision/Comprehensive/All Perils) is NOT included on {', '.join(liab_only)} — damage from at-fault collisions, theft, fire, hail, or vandalism would not be covered."
        )
    no_coll_only = [
        v_label(i, v)
        for i, v in enumerate(vehicles, 1)
        if _has_physical_damage(v)[0]
        and not _cov_included(_cov_map(v).get("all_perils"))
        and not _cov_included(_cov_map(v).get("collision"))
    ]
    if no_coll_only:
        bullets.append(
            f"Collision coverage is NOT included on {', '.join(no_coll_only)} — at-fault collision or upset damage to your vehicle would not be covered."
        )
    spec_perils = [v_label(i, v) for i, v in enumerate(vehicles, 1) if _cov_included(_cov_map(v).get("specified_perils"))]
    if spec_perils:
        bullets.append(
            f"Specified Perils (named perils only) applies to {', '.join(spec_perils)} — vandalism, falling objects, and non-named glass breakage are not covered."
        )

    high_deds = []
    for i, v in enumerate(vehicles, 1):
        cm = _cov_map(v)
        for code, lbl in (
            ("all_perils", "All Perils"),
            ("collision", "Collision"),
            ("comprehensive", "Comprehensive"),
            ("specified_perils", "Specified Perils"),
        ):
            if _cov_included(cm.get(code)):
                ded = _to_float(cm[code].get("deductible"))
                if ded is not None and ded >= 2000:
                    high_deds.append(f"Vehicle {i} {lbl} ({_fmt_limit(ded)})")
        if _cov_included(cm.get("dcpd")):
            d_ded = _to_float(cm["dcpd"].get("deductible"))
            if d_ded is not None and d_ded > 0:
                high_deds.append(f"Vehicle {i} DCPD ({_fmt_limit(d_ded)})")
    if high_deds:
        bullets.append(f"Confirm higher deductible selection on {', '.join(high_deds)} matches your out-of-pocket comfort level.")

    low_tpl = [
        v_label(i, v)
        for i, v in enumerate(vehicles, 1)
        if _cov_included(_cov_map(v).get("tpl"))
        and (_to_float(_cov_map(v)["tpl"].get("limit_amount")) or 0) < 2_000_000
    ]
    if low_tpl:
        min_tpl = min(
            _to_float(_cov_map(v)["tpl"].get("limit_amount")) or 1_000_000
            for v in vehicles
            if _cov_included(_cov_map(v).get("tpl"))
        )
        bullets.append(
            f"Third-Party Liability is quoted at {_fmt_limit(min_tpl)} — let me know if you would like to see pricing for $2,000,000 liability protection."
        )

    biz_vehs = [
        v_label(i, v)
        for i, v in enumerate(vehicles, 1)
        if (v.get("use_code") or "").lower() == "business"
        or (v.get("business_km") or 0) > 0
        or v.get("is_commercial")
    ]
    if biz_vehs:
        bullets.append(
            f"Confirm business use and annual business kilometres for {', '.join(biz_vehs)} (delivery, courier, or rideshare use requires separate carrier approval)."
        )

    if vehicles:
        no_ir = all(_ab_notes(v).get("income_replacement") in (None, "none") for v in vehicles)
        base_mr = any(_ab_notes(v).get("med_rehab_upgrade") in (None, "none") for v in vehicles)
        if no_ir:
            bullets.append(
                "Income Replacement Benefit is not included on this quote — please confirm this matches your current employment/retirement status (optional Accident Benefits can be customized before binding)."
            )
        elif base_mr:
            bullets.append(
                "Medical &amp; Rehab is quoted at the mandatory $65,000 non-catastrophic base limit — let me know if you would like pricing for enhanced limits."
            )

    missing_lic = [_esc(d.get("resolved_name") or "Unnamed Driver") for d in drivers if not (d.get("licence_number") or "").strip()]
    if missing_lic:
        bullets.append(f"Provide Ontario driver's licence number(s) for {', '.join(missing_lic)} so MVR &amp; Autoplus reports can be ordered.")

    grad_drvs = [
        f"{_esc(d.get('resolved_name') or 'Driver')} ({_esc(d.get('licence_class'))})"
        for d in drivers
        if (d.get("licence_class") or "").upper() in ("G1", "G2", "M1", "M2")
    ]
    if grad_drvs:
        bullets.append(f"Confirm graduated licence dates and driver's training certificate (if applicable) for {', '.join(grad_drvs)}.")

    unknown_covs = sorted({
        c["coverage_code"]
        for v in vehicles
        for c in (v.get("coverages") or [])
        if c.get("state") == "unknown"
    })
    if unknown_covs:
        bullets.append("Confirm selection for any coverage marked 'To Confirm' in the Coverage Summary.")

    if data.get("address"):
        bullets.append("Confirm all listed drivers, garaging address, annual kilometres, and claims/conviction history are complete and accurate.")
    else:
        bullets.append("Confirm all listed drivers, annual kilometres, and claims/conviction history are complete and accurate.")

    bullets.append("Review annual vs. monthly payment preference — monthly estimates include the 1.3% carrier payment plan fee.")
    return bullets


def _build_review_checklist_block(data: dict[str, Any], styles: dict[str, ParagraphStyle]) -> list:
    story: list = []
    story.extend(_section_header(
        "Items to Review &amp; Confirm Before Binding",
        "Quick checklist of details to confirm so your final policy matches your expectations.",
        styles,
    ))
    review_bullets = build_review_items(data)
    b_style = (
        ParagraphStyle("bul_sm", parent=styles["bullet"], fontSize=7.4, leading=10.2, spaceAfter=2.2)
        if len(review_bullets) >= 5
        else styles["bullet"]
    )
    review_rows = [[Paragraph(f"•  {item}", b_style)] for item in review_bullets] or [[Paragraph("—", b_style)]]
    review_box = Table(review_rows, colWidths=[CONTENT_W])
    review_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BG_AMBER_TINT),
        ("BOX", (0, 0), (-1, -1), 0.7, BORDER_AMBER),
        ("LEFTPADDING", (0, 0), (-1, -1), 11),
        ("RIGHTPADDING", (0, 0), (-1, -1), 11),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
        ("TOPPADDING", (0, 0), (-1, 0), 7),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 5),
    ]))
    story.append(review_box)
    return story


def _build_action_and_disclosures_block(data: dict[str, Any], styles: dict[str, ParagraphStyle]) -> list:
    story: list = []
    broker = data["broker"]

    steps_w = CONTENT_W * 0.59
    broker_w = CONTENT_W - steps_w - 10
    step_st = ParagraphStyle("step_sm", parent=styles["step"], fontSize=7.5, leading=10.3, spaceAfter=4)
    steps_box = Table(
        [[[
            Paragraph("<b>1. Review your coverages:</b> Let me know if you want to adjust deductibles, modify physical damage, or update any optional Accident Benefits.", step_st),
            Paragraph("<b>2. Confirm details:</b> Verify vehicle VINs, driver licences, and your preferred payment plan (annual or monthly).", step_st),
            Paragraph("<b>3. Bind your policy:</b> Once approved, I will order standard MVR &amp; Autoplus reports, issue your pink liability slips, and send confirmation of coverage.", step_st),
        ]]],
        colWidths=[steps_w],
    )
    steps_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BG_LIGHT),
        ("BOX", (0, 0), (-1, -1), 0.6, BORDER_SUBTLE),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 7.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5.5),
    ]))

    broker_items: list = [
        Paragraph("YOUR INSURANCE BROKER", styles["broker_hdr"]),
        Paragraph(_esc(broker["name"]), styles["broker_name"]),
        Paragraph(_esc(broker["title"]), styles["broker_role"]),
    ]
    if broker["phone"]:
        broker_items.append(Paragraph(f"<b>Direct:</b> {_esc(broker['phone'])}", styles["broker_info"]))
    if broker["email"]:
        broker_items.append(Paragraph(f"<b>Email:</b> {_esc(broker['email'])}", styles["broker_info"]))
    if broker["address"]:
        broker_items.append(Spacer(1, 3))
        broker_items.append(Paragraph(f"<font color='#CBD5E1' size='7.3'>{_esc(broker['address'])}</font>", styles["broker_info"]))

    broker_box = Table([[broker_items]], colWidths=[broker_w])
    broker_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BRAND_CHARCOAL),
        ("LINEABOVE", (0, 0), (-1, 0), 3, BRAND_BLUE),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 7.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7.5),
    ]))

    cta = Table([[steps_box, "", broker_box]], colWidths=[steps_w, 10, broker_w])
    cta.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))

    story.append(KeepTogether([*_section_header("Ready to Proceed? Next Steps", "", styles), Spacer(1, 5), cta]))
    story.append(Spacer(1, 8))
    story.append(KeepTogether([
        Paragraph("IMPORTANT PROPOSAL DISCLOSURES", styles["disclosure_hdr"]),
        Paragraph(
            "This document is a quotation proposal prepared for discussion purposes only and does not constitute a binder, "
            "contract, or guarantee of insurance coverage. No coverage is in force until formally bound and confirmed in writing "
            f"by {_esc(broker['brokerage'])}. Quoted premiums and terms are based on the information provided and remain "
            "subject to carrier underwriting approval, Motor Vehicle Report (MVR) and Autoplus claims history verification, "
            "applicable discounts, and any carrier rate changes prior to binding. Monthly payment estimates include the standard "
            "1.3% carrier payment plan fee. Actual policy terms, conditions, limits, and exclusions are governed solely by the "
            "Ontario Automobile Policy (OAP 1) and applicable endorsements issued by the insurer.",
            ParagraphStyle("disc_sm", parent=styles["disclosure"], fontSize=6.7, leading=9.3),
        ),
    ]))
    return story


def _build_page2_profile_and_bind(data: dict[str, Any], styles: dict[str, ParagraphStyle]) -> list:
    story: list = []
    term_months = data.get("term_months", 12)
    if data["vehicles"]:
        story.extend(_build_underwriting_table_block(data, styles, term_months))
        story.append(Spacer(1, 9))
    if data["drivers"]:
        story.extend(_build_drivers_table_block(data, styles))
        story.append(Spacer(1, 9))
    story.extend(_build_review_checklist_block(data, styles))
    story.append(Spacer(1, 9))
    story.extend(_build_action_and_disclosures_block(data, styles))
    story.append(PageBreak())
    return story


def _build_ab_pricing_page(data: dict[str, Any], styles: dict[str, ParagraphStyle]) -> list:
    story: list = []
    vehicles = data["vehicles"]
    n_veh = len(vehicles)
    term_months = data.get("term_months", 12)
    abs_list = [_ab_notes(v) for v in vehicles]
    bds = [_ab_breakdown(v) for v in vehicles]

    story.extend(_section_header(
        "Statutory &amp; Optional Accident Benefits — Schedule &amp; Pricing",
        "Clear cost breakdown of your mandatory base Accident Benefits and each optional benefit selected on your quote.",
        styles,
    ))

    eff_raw = str(data.get("effective_date") or "")[:10]
    try:
        is_post_reform = not eff_raw or date.fromisoformat(eff_raw) >= date(2026, 7, 1)
    except ValueError:
        is_post_reform = True

    if is_post_reform:
        reform_text = (
            "<b>Ontario Auto Reform Note (Effective July 1, 2026):</b> Medical, Rehabilitation &amp; Attendant Care "
            "($65,000 non-catastrophic / $1,000,000 catastrophic) remains mandatory, while Income Replacement, Non-Earner, "
            "Caregiver, Housekeeping, Death, Funeral, and Expense benefits are individually selectable optional benefits. "
            "Costs below show what each selection adds to your annual premium."
        )
    else:
        reform_text = (
            "<b>Ontario Statutory Accident Benefits Schedule (SABS):</b> Standard mandatory Accident Benefits are included "
            "on every Ontario automobile policy, with optional enhancements available to increase Medical/Rehab, Income Replacement, "
            "Caregiver, Housekeeping, Death, Funeral, and Indexation limits. Costs below show what each selection adds to your annual premium."
        )

    reform = Table(
        [[Paragraph(reform_text, styles["callout"])]],
        colWidths=[CONTENT_W],
    )
    reform.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BG_BLUE_TINT),
        ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#B6DFF2")),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(reform)
    story.append(Spacer(1, 7))

    base_sum = sum(bd.get("base", 0.0) for bd in bds)
    opt_sum = sum(bd.get("optional_total", 0.0) for bd in bds)
    tot_sum = sum((_ab_total(v) or (bd.get("base", 0.0) + bd.get("optional_total", 0.0))) for v, bd in zip(vehicles, bds))

    kpi_w = (CONTENT_W - 12) / 3
    kpi_cells = [
        Table(
            [[[
                Paragraph("MANDATORY BASE AB", styles["ab_sum_lbl"]),
                Paragraph(f"{_fmt_money(base_sum)} <font size='7.5' color='#6B7280'>/ yr</font>", styles["ab_sum_val"]),
            ]]],
            colWidths=[kpi_w],
        ),
        "",
        Table(
            [[[
                Paragraph("OPTIONAL AB ENHANCEMENTS", styles["ab_sum_lbl"]),
                Paragraph(f"{_fmt_money(opt_sum)} <font size='7.5' color='#6B7280'>/ yr</font>", styles["ab_sum_val_blue"]),
            ]]],
            colWidths=[kpi_w],
        ),
        "",
        Table(
            [[[
                Paragraph("TOTAL ACCIDENT BENEFITS", styles["ab_sum_lbl"]),
                Paragraph(f"{_fmt_money(tot_sum)} <font size='7.5' color='#6B7280'>/ yr</font>", styles["ab_sum_val"]),
            ]]],
            colWidths=[kpi_w],
        ),
    ]
    for idx_k in (0, 2, 4):
        kpi_cells[idx_k].setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), BG_BLUE_TINT if idx_k == 2 else BG_LIGHT),
            ("BOX", (0, 0), (-1, -1), 0.6, BORDER_LIGHT),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 5.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5.5),
        ]))
    kpi_row = Table([kpi_cells], colWidths=[kpi_w, 6, kpi_w, 6, kpi_w])
    kpi_row.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(kpi_row)
    story.append(Spacer(1, 7))

    opt_fields_all = (
        "med_rehab_upgrade", "med_rehab_catastrophic", "caregiver", "housekeeping",
        "dependant_care", "income_replacement", "non_earner", "death_benefit",
        "funeral", "indexation", "lost_education", "visitors_expenses", "personal_items",
    )
    itemized_opt_sum = sum(sum(bd.get(f, 0.0) for f in opt_fields_all) for bd in bds)
    unitemized_opt_diff = round(opt_sum - itemized_opt_sum, 2)
    bundled_titles: list[str] = []

    def fmt_ab(field: str, val: Any, ab: dict[str, Any]) -> tuple[str, bool]:
        if field == "base":
            return "$65K Non-Cat / $1M Cat", True
        if field == "med_rehab_upgrade":
            if val == "1m":
                return "$1,000,000 (All Injuries)", True
            if val == "130k":
                return "$130,000 (Non-Cat.)", True
            return "Base Only ($65K)", False
        if field == "med_rehab_catastrophic":
            return ("Included (+$1,000,000)", True) if val else ("Not Included", False)
        if field == "caregiver":
            if not val or val == "none":
                return "Not Included", False
            cond = "All Impairments" if ab.get("caregiver_condition") == "impairment" else "Catastrophic Only"
            return f"$250/wk · $50 add'l<br/>{cond}", True
        if field == "housekeeping":
            if not val or val == "none":
                return "Not Included", False
            cond = "All Impairments" if ab.get("housekeeping_condition") == "impairment" else "Catastrophic Only"
            return f"$100/week<br/>{cond}", True
        if field == "dependant_care":
            if not val or val == "none":
                return "Not Included", False
            return "$75/$25 (Up to $150/wk)", True
        if field == "income_replacement":
            if not val or val == "none":
                return "Not Included", False
            return f"${_esc(val)}/week", True
        if field == "non_earner":
            if not val or val == "none":
                return "Not Included", False
            return f"${_esc(val)}/week", True
        if field == "death_benefit":
            if not val or val == "none":
                return "Not Included", False
            mapping = {
                "50k_20k": "$50K Spouse / $20K Dep.",
                "25k_10k": "$25K Spouse / $10K Dep.",
                "50k_10k": "$50K Spouse / $10K Dep.",
                "20k_10k": "$20K Spouse / $10K Dep.",
            }
            return mapping.get(str(val), _esc(val)), True
        if field == "funeral":
            if not val or val == "none":
                return "Not Included", False
            f_val = _to_float(val)
            return (f"${int(f_val):,}" if f_val is not None else _esc(val)), True
        if field == "indexation":
            return ("Included", True) if val else ("Not Included", False)
        if field == "lost_education":
            if not val or val == "none":
                return "Not Included", False
            return "Up to $15,000", True
        if field in ("visitors_expenses", "personal_items"):
            return ("Included", True) if val else ("Not Included", False)
        return _esc(val or "Not Included"), bool(val)

    def summarize_option(field: str) -> tuple[str, str, bool]:
        if field == "base":
            scope = f"All {n_veh} Vehicles" if n_veh > 1 else "Mandatory"
            return scope, "$65K Non-Cat / $1M Cat", True
        if not abs_list:
            return "Policy", "Not Included", False
        formatted = [fmt_ab(field, ab.get(field), ab) for ab in abs_list]
        texts = [t for t, _ in formatted]
        if len(set(texts)) == 1:
            scope = f"All {n_veh} Vehicles" if n_veh > 1 else "Quoted Vehicle"
            return scope, texts[0], formatted[0][1]
        grouped: dict[str, list[int]] = {}
        for idx, t in enumerate(texts, 1):
            grouped.setdefault(t, []).append(idx)
        lines = []
        for t, idxs in grouped.items():
            v_lbl = f"V{idxs[0]}" if len(idxs) == 1 else f"V{'&amp;'.join(str(x) for x in idxs)}"
            lines.append(f"{v_lbl}: {t}")
        return "Varies by Vehicle", "<br/>".join(lines), any(inc for _, inc in formatted)

    def cost_cell(field: str, title: str, included: bool) -> Paragraph:
        if not included:
            return Paragraph("—", styles["tbl_cost_muted"])
        vals = [bd.get(field) for bd in bds]
        if all(v is None for v in vals):
            if unitemized_opt_diff > 0.005:
                bundled_titles.append(title)
                return Paragraph("Bundled in opt. AB*", styles["tbl_cost_bundle"])
            return Paragraph("Included", styles["tbl_cost_muted"])
        total = sum(float(v or 0.0) for v in vals)
        txt = "Included ($0)" if total == 0 else _fmt_money(total, cents=False)
        return Paragraph(txt, styles["tbl_cost_r"])

    col_w = [CONTENT_W * 0.24, CONTENT_W * 0.20, CONTENT_W * 0.14, CONTENT_W * 0.42]
    rows: list[list] = [[
        Paragraph("ACCIDENT BENEFIT", styles["tbl_hdr"]),
        Paragraph("QUOTED LIMIT / OPTION", styles["tbl_hdr_c"]),
        Paragraph("ANNUAL COST", styles["tbl_hdr_r"]),
        Paragraph("PLAIN-ENGLISH EXPLANATION", styles["tbl_hdr"]),
    ]]
    r_styles: list[tuple] = [
        ("BACKGROUND", (0, 0), (-1, 0), BRAND_CHARCOAL),
        ("BOX", (0, 0), (-1, -1), 0.7, BORDER_LIGHT),
        ("INNERGRID", (0, 1), (-1, -1), 0.4, BORDER_SUBTLE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6.5),
        ("TOPPADDING", (0, 0), (-1, 0), 5.5),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 5.5),
    ]

    groups = (
        ("MEDICAL, REHABILITATION &amp; CARE", (
            ("base", "Base Accident Benefits (Mandatory)",
             "Mandatory statutory Medical, Rehab &amp; Attendant Care base coverage required on all Ontario auto policies."),
            ("med_rehab_upgrade", "Medical &amp; Rehab Upgrade",
             "Upgrades non-catastrophic medical, physiotherapy, and attendant care above the $65,000 base limit."),
            ("med_rehab_catastrophic", "Additional Catastrophic",
             "Adds an extra $1,000,000 in medical, rehab, and attendant care for catastrophic injuries (up to $2M total)."),
            ("caregiver", "Caregiver Benefit",
             "Reimburses dependant-care costs if a primary caregiver suffers a qualifying injury."),
            ("housekeeping", "Housekeeping &amp; Maintenance",
             "Pays reasonable housekeeping and home maintenance expenses if injuries prevent those tasks."),
            ("dependant_care", "Dependant Care Benefit",
             "Helps pay extra childcare or dependant-care expenses for employed insureds injured in a collision."),
        )),
        ("INCOME &amp; FAMILY FINANCIAL SUPPORT", (
            ("income_replacement", "Income Replacement",
             "Replaces up to 70% of gross income if unable to work due to an auto accident, up to the weekly maximum."),
            ("non_earner", "Non-Earner Benefit",
             "Weekly support for students, retirees, or non-employed individuals who cannot carry on a normal life."),
            ("death_benefit", "Death Benefit",
             "Lump-sum payment to eligible surviving spouse and dependants following a fatal collision."),
            ("funeral", "Funeral Expenses",
             "Covers funeral costs up to the selected vehicle limit in the event of a fatal collision."),
            ("indexation", "Indexation (Inflation)",
             "Optional annual CPI inflation adjustment on ongoing weekly benefits and remaining limits."),
        )),
        ("ADDITIONAL EXPENSE BENEFITS", (
            ("lost_education", "Lost Education Expenses",
             "Reimburses tuition, books, and fees for a student unable to continue schooling due to injuries."),
            ("visitors_expenses", "Expenses of Visitors",
             "Covers reasonable travel and lodging for immediate family visiting an injured insured person."),
            ("personal_items", "Damage to Personal Items",
             "Covers clothing, glasses, hearing aids, dentures, and medical devices damaged in an accident."),
        )),
    )

    desc_style = ParagraphStyle("abd", parent=styles["tbl_cell"], fontSize=7.2, leading=9.2)
    for g_title, items in groups:
        g_idx = len(rows)
        rows.append([Paragraph(g_title, styles["tbl_group"]), "", "", ""])
        r_styles.append(("SPAN", (0, g_idx), (-1, g_idx)))
        r_styles.append(("BACKGROUND", (0, g_idx), (-1, g_idx), BG_BLUE_TINT))
        r_styles.append(("TOPPADDING", (0, g_idx), (-1, g_idx), 3.4))
        r_styles.append(("BOTTOMPADDING", (0, g_idx), (-1, g_idx), 3.4))

        for field, title, desc in items:
            scope, val_html, included = summarize_option(field)
            r_idx = len(rows)
            rows.append([
                Paragraph(f"<b>{title}</b><br/><font color='#6B7280' size='6.5'>{scope}</font>", styles["tbl_cell"]),
                Paragraph(val_html, styles["tbl_cell_c_blue_sm"] if included else styles["tbl_cell_c_muted_sm"]),
                cost_cell(field, title, included),
                Paragraph(desc, desc_style),
            ])
            r_styles.append(("BACKGROUND", (0, r_idx), (-1, r_idx), WHITE if r_idx % 2 == 0 else BG_LIGHT))
            r_styles.append(("TOPPADDING", (0, r_idx), (-1, r_idx), 3.4))
            r_styles.append(("BOTTOMPADDING", (0, r_idx), (-1, r_idx), 3.4))

    tot_idx = len(rows)
    rows.append([
        Paragraph("<b>TOTAL ACCIDENT BENEFITS</b>", styles["tbl_hdr"]),
        "",
        Paragraph(f"{_fmt_money(tot_sum)} / yr", styles["tbl_hdr_r"]),
        "",
    ])
    r_styles.append(("BACKGROUND", (0, tot_idx), (-1, tot_idx), BRAND_CHARCOAL))
    r_styles.append(("TOPPADDING", (0, tot_idx), (-1, tot_idx), 5.2))
    r_styles.append(("BOTTOMPADDING", (0, tot_idx), (-1, tot_idx), 5.2))

    ab_tbl = Table(rows, colWidths=col_w, repeatRows=1)
    ab_tbl.setStyle(TableStyle(r_styles))
    story.append(ab_tbl)

    if unitemized_opt_diff > 0.005 and bundled_titles:
        story.append(Spacer(1, 5))
        story.append(Paragraph(
            f"* Carrier-bundled optional Accident Benefits ({', '.join(bundled_titles)}) account for the remaining "
            f"{_fmt_money(unitemized_opt_diff)}/yr included in the {_fmt_money(opt_sum)}/yr Optional AB total.",
            styles["footnote"],
        ))

    story.append(PageBreak())
    return story


def _build_final_coverage_guide_page(data: dict[str, Any], styles: dict[str, ParagraphStyle]) -> list:
    """Always the final informational page: What Your Coverages & Endorsements Protect."""
    story: list = []
    vehicles = data["vehicles"]

    story.extend(_section_header(
        "What Your Coverages &amp; Endorsements Protect",
        "Plain-English guide to the coverages quoted so you know exactly how your policy responds.",
        styles,
    ))

    tpl_limits = sorted({
        val
        for v in vehicles
        if _cov_map(v).get("tpl")
        for val in (_to_float(_cov_map(v).get("tpl", {}).get("limit_amount")),)
        if val is not None
    })
    tpl_txt = _fmt_limit(tpl_limits[0]) if len(tpl_limits) == 1 else "your selected limit"
    full_nums = [i + 1 for i, v in enumerate(vehicles) if _has_physical_damage(v)[0]]
    liab_nums = [i + 1 for i, v in enumerate(vehicles) if not _has_physical_damage(v)[0]]
    all_use_all_perils = bool(full_nums) and all(
        _cov_included(_cov_map(vehicles[n - 1]).get("all_perils")) for n in full_nums
    )
    sp_nums = [i + 1 for i, v in enumerate(vehicles) if _cov_included(_cov_map(v).get("specified_perils"))]
    dcpd_incl = [i + 1 for i, v in enumerate(vehicles) if _cov_included(_cov_map(v).get("dcpd"))]
    dcpd_decl = [i + 1 for i, v in enumerate(vehicles) if _cov_map(v).get("dcpd", {}).get("state") == "excluded"]
    dcpd_deds = sorted({
        val
        for n in dcpd_incl
        if _cov_map(vehicles[n - 1]).get("dcpd")
        for val in (_to_float(_cov_map(vehicles[n - 1]).get("dcpd", {}).get("deductible")),)
        if val is not None
    })

    def veh_scope(nums: list[int]) -> str:
        if len(vehicles) <= 1:
            return ""
        if len(nums) == len(vehicles):
            return " (All Vehicles)"
        if len(nums) == 1:
            return f" (Vehicle {nums[0]} Only)"
        if len(nums) == 2:
            return f" (Vehicles {nums[0]} &amp; {nums[1]})"
        return f" (Vehicles {', '.join(str(n) for n in nums[:-1])} &amp; {nums[-1]})"

    def join_natural(items: list[str]) -> str:
        if len(items) <= 1:
            return items[0] if items else ""
        if len(items) == 2:
            return f"{items[0]} and {items[1]}"
        return ", ".join(items[:-1]) + f", and {items[-1]}"

    def limit_summary(pairs: list[tuple[int, dict[str, Any]]]) -> str:
        limits = [p[1].get("limit_amount") for p in pairs]
        if len(set(limits)) == 1:
            return f"up to {_fmt_limit(limits[0])}"
        return "up to " + join_natural([f"{_fmt_limit(c.get('limit_amount'))} (Veh {n})" for n, c in pairs])

    if full_nums and liab_nums:
        phys_title = f"Physical Damage{veh_scope(full_nums)}"
        phys_body = (
            f"Protects {join_natural([f'Vehicle {n}' for n in full_nums])} against covered physical damage "
            f"(All Perils, Collision, Comprehensive, or Specified Perils as scheduled) subject to each vehicle's deductible. "
            f"Not included on {join_natural([f'Vehicle {n}' for n in liab_nums])}."
        )
    elif full_nums:
        if all_use_all_perils:
            phys_title = "Physical Damage — All Perils"
            phys_body = (
                "Combines Collision (impact with another vehicle or object) and Comprehensive "
                "(theft, fire, vandalism, hail, falling objects, glass) into broad physical damage protection."
            )
        elif len(sp_nums) == len(full_nums):
            phys_title = "Physical Damage — Specified Perils"
            phys_body = (
                "Covers only specifically named perils such as fire, theft, lightning, windstorm, hail, rising water, "
                "earthquake, explosion, and riot (does not include broader Comprehensive perils like vandalism or glass)."
            )
        else:
            phys_title = "Physical Damage — Collision &amp; Comprehensive"
            phys_body = (
                "Collision covers impact with another vehicle or object; Comprehensive covers non-collision perils "
                "including theft, fire, vandalism, hail, falling objects, and glass, subject to your deductibles."
            )
    else:
        phys_title = "Physical Damage (Not Included)"
        phys_body = "Collision, Comprehensive, All Perils, and Specified Perils are not included on this quote."

    if dcpd_incl:
        ded_txt = f"a {_fmt_limit(dcpd_deds[0])} deductible" if len(dcpd_deds) == 1 and dcpd_deds[0] is not None else "your scheduled deductible"
        dcpd_body = (
            f"Covers damage to your vehicle and its contents when another insured Ontario driver is at fault, "
            f"settled directly through your own insurer. Quoted at {ded_txt}"
            + (f" on {join_natural([f'Vehicle {n}' for n in dcpd_incl])}." if dcpd_decl else ".")
        )
    else:
        dcpd_body = "Direct Compensation – Property Damage (DCPD) has been declined (OPCF 49) on this quote."

    opcf20_vehs = [(i + 1, _cov_map(v)["loss_of_use"]) for i, v in enumerate(vehicles) if _cov_included(_cov_map(v).get("loss_of_use"))]
    opcf27_vehs = [(i + 1, _cov_map(v)["opcf27"]) for i, v in enumerate(vehicles) if _cov_included(_cov_map(v).get("opcf27"))]
    opcf44_vehs = [i + 1 for i, v in enumerate(vehicles) if _cov_included(_cov_map(v).get("opcf_44"))]
    opcf43_vehs = [(i + 1, _cov_map(v)["opcf_43"]) for i, v in enumerate(vehicles) if _cov_included(_cov_map(v).get("opcf_43"))]
    opcf48_vehs = [i + 1 for i, v in enumerate(vehicles) if _cov_included(_cov_map(v).get("opcf48")) or _ab_notes(v).get("opcf48")]
    af_vehs = [i + 1 for i, v in enumerate(vehicles) if _cov_included(_cov_map(v).get("accident_forgiveness"))]
    cp_vehs = [i + 1 for i, v in enumerate(vehicles) if _cov_included(_cov_map(v).get("conviction_protection"))]

    guide_cards: list[tuple[str, str]] = [
        (
            "Third-Party Liability (TPL)",
            f"Protects you if you are legally responsible for injuring or killing another person or damaging "
            f"someone else's property in a motor vehicle accident. Includes legal defence costs. Quoted at {tpl_txt}.",
        ),
        (
            f"OPCF 20 — Loss of Use{veh_scope([n for n, _ in opcf20_vehs]) if opcf20_vehs else ''}",
            (
                f"Reimburses rental vehicle or alternative transportation costs {limit_summary(opcf20_vehs)} "
                f"while your vehicle is being repaired or replaced following a covered physical damage claim."
            )
            if opcf20_vehs
            else "Optional coverage reimbursing rental car costs after a covered claim (not included).",
        ),
        (
            f"Direct Compensation – Property Damage (DCPD){veh_scope(dcpd_incl) if dcpd_decl and dcpd_incl else ''}",
            dcpd_body,
        ),
        (
            f"OPCF 27 — Non-Owned Auto Liability{veh_scope([n for n, _ in opcf27_vehs]) if opcf27_vehs else ''}",
            (
                f"Extends physical damage liability {limit_summary(opcf27_vehs)} when you rent or "
                f"borrow a qualifying passenger vehicle in Canada or the U.S. (often eliminating rental collision waivers)."
            )
            if opcf27_vehs
            else "Optional coverage extending physical damage protection to rented or borrowed vehicles (not included).",
        ),
        (
            "Uninsured Automobile Coverage",
            "Protects you and your family if injured or killed by an uninsured motorist or hit-and-run driver, "
            "and provides limited vehicle damage coverage for identified uninsured drivers.",
        ),
        (
            f"OPCF 44R — Family Protection{veh_scope(opcf44_vehs) if opcf44_vehs else ''}",
            (
                f"Protects you and eligible family members if injured by an underinsured driver, "
                f"topping up the difference between the at-fault driver's limit and your own {tpl_txt} limit."
            )
            if opcf44_vehs
            else "Optional family protection against underinsured motorists (not included on this quote).",
        ),
        (phys_title, phys_body),
    ]

    if sp_nums and len(sp_nums) < len(full_nums):
        guide_cards.append((
            f"Specified Perils{veh_scope(sp_nums)}",
            "Covers only specifically named perils (fire, theft, lightning, windstorm, hail, rising water, earthquake, "
            "explosion, riot) on the listed vehicle — does not include broader Comprehensive perils like vandalism or glass.",
        ))

    if af_vehs:
        guide_cards.append((
            f"Accident Forgiveness{veh_scope(af_vehs)}",
            "Protects your driving record from a rate increase after your first eligible at-fault accident "
            "(subject to insurer eligibility rules).",
        ))

    if cp_vehs:
        guide_cards.append((
            f"Minor Conviction Protection{veh_scope(cp_vehs)}",
            "Shields your insurance rate from surcharges following a first eligible minor traffic conviction "
            "(subject to insurer terms and eligibility).",
        ))

    if opcf43_vehs:
        mo_parts = []
        for n, c in opcf43_vehs:
            raw_n = str(c.get("notes") or "").strip()
            mo_txt = f"{raw_n} months" if raw_n.isdigit() else ""
            if len(vehicles) == 1:
                mo_parts.append(f"up to {mo_txt}" if mo_txt else "qualifying new vehicles")
            else:
                mo_parts.append(f"Vehicle {n}" + (f" ({mo_txt})" if mo_txt else ""))
        guide_cards.append((
            f"OPCF 43 — Waiver of Depreciation{veh_scope([n for n, _ in opcf43_vehs])}",
            f"Waives depreciation on a covered total loss for {join_natural(mo_parts)}, settling the claim "
            f"based on the original purchase price, MSRP, or replacement cost of a new vehicle of similar kind and quality (whichever is less).",
        ))

    if opcf48_vehs:
        guide_cards.append((
            f"OPCF 48 — Offset Tort Deductibles{veh_scope(opcf48_vehs)}",
            "Reduces the statutory Ontario tort deductible applied to non-pecuniary (pain-and-suffering) court awards "
            "by $10,000 for injured claimants and $5,000 for eligible Family Law Act claimants.",
        ))

    if dcpd_decl:
        guide_cards.append((
            f"OPCF 49 — DCPD Declined{veh_scope(dcpd_decl)}",
            "Removes Direct Compensation – Property Damage coverage. You agree not to recover from your insurer or the "
            "at-fault driver for damage to your vehicle or loss of use even when another Ontario driver is at fault. Requires a signed OPCF 49.",
        ))

    g_gap = 10
    g_col_w = (CONTENT_W - g_gap) / 2
    dense = len(guide_cards) > 10
    card_pad_v = 6.0 if dense else 7.8
    row_gap = 6.0 if dense else 7.8

    guide_title_lg = ParagraphStyle(
        "gt_lg", parent=styles["guide_title"],
        fontSize=8.2 if dense else 8.6, leading=10.5 if dense else 11.2, spaceAfter=2 if dense else 2.5,
    )
    guide_body_lg = ParagraphStyle(
        "gb_lg", parent=styles["guide_body"],
        fontSize=7.5 if dense else 7.8, leading=10.3 if dense else 11.0,
    )

    def make_guide_card(title: str, body: str) -> Table:
        card = Table(
            [[[Paragraph(title, guide_title_lg), Paragraph(body, guide_body_lg)]]],
            colWidths=[g_col_w],
        )
        card.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), BG_LIGHT),
            ("BOX", (0, 0), (-1, -1), 0.5, BORDER_SUBTLE),
            ("LINEABOVE", (0, 0), (-1, 0), 1.8, BRAND_BLUE),
            ("LEFTPADDING", (0, 0), (-1, -1), 11),
            ("RIGHTPADDING", (0, 0), (-1, -1), 11),
            ("TOPPADDING", (0, 0), (-1, -1), card_pad_v),
            ("BOTTOMPADDING", (0, 0), (-1, -1), card_pad_v),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        return card

    for idx in range(0, len(guide_cards), 2):
        pair = guide_cards[idx : idx + 2]
        c1 = make_guide_card(pair[0][0], pair[0][1])
        c2 = make_guide_card(pair[1][0], pair[1][1]) if len(pair) > 1 else ""
        gt = Table([[c1, "", c2]], colWidths=[g_col_w, g_gap, g_col_w])
        gt.setStyle(TableStyle([
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), row_gap if idx + 2 < len(guide_cards) else 0),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story.append(gt)

    if dcpd_decl and dcpd_incl:
        dcpd_note_clause = "at your scheduled DCPD deductible on covered vehicles (OPCF 49 waives DCPD where declined)"
    elif dcpd_decl:
        dcpd_note_clause = "unless waived by OPCF 49 (as quoted on this proposal)"
    elif len(dcpd_deds) == 1 and dcpd_deds[0] is not None:
        dcpd_note_clause = f"at your DCPD deductible ({_fmt_limit(dcpd_deds[0])} on this quote)"
    else:
        dcpd_note_clause = "at your scheduled DCPD deductible"

    story.append(Spacer(1, 10))
    note_box = Table(
        [[Paragraph(
            "<b>Good to Know — How Deductibles &amp; Endorsements Work:</b> Your deductible is the portion you pay toward "
            "repairs in an at-fault collision or comprehensive claim (for example, hail, theft, or glass). In Ontario, "
            "when another insured Ontario driver is 100% at fault, Direct Compensation – Property Damage (DCPD) responds "
            f"{dcpd_note_clause}. All descriptions above are plain-English summaries for your convenience; "
            "exact terms, conditions, limits, and exclusions are governed by the Ontario Automobile Policy (OAP 1) and applicable "
            "carrier endorsements. Please reach out to your broker anytime if you would like to review or customize any option.",
            ParagraphStyle("gn", parent=styles["callout"], fontSize=7.4 if dense else 7.7, leading=10.4 if dense else 11.0),
        )]],
        colWidths=[CONTENT_W],
    )
    note_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BG_BLUE_TINT),
        ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#B6DFF2")),
        ("LEFTPADDING", (0, 0), (-1, -1), 11),
        ("RIGHTPADDING", (0, 0), (-1, -1), 11),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(note_box)
    return story


# ─── Public Rendering & DB Entrypoints ──────────────────────────────────────
def render_auto_quote_proposal(data: dict[str, Any]) -> BytesIO:
    """Render a normalized Auto Quote Proposal payload into an in-memory PDF stream."""
    styles = _make_styles()
    output = BytesIO()
    doc = SimpleDocTemplate(
        output,
        pagesize=letter,
        leftMargin=MARGIN_X,
        rightMargin=MARGIN_X,
        topMargin=MARGIN_TOP_INNER,
        bottomMargin=MARGIN_BOTTOM,
        title=f"Auto Quote Proposal - {data['quote_ref']}",
    )
    story: list = [Spacer(1, -26)]
    story.extend(_build_page1(data, styles))
    story.extend(_build_page2_profile_and_bind(data, styles))
    story.extend(_build_ab_pricing_page(data, styles))
    story.extend(_build_final_coverage_guide_page(data, styles))

    doc.build(story, canvasmaker=_make_canvas_class(data))
    output.seek(0)
    return output


def _resolve_snapshot_for_proposal(quote, *, revision=None, saved_quote: bool = True, version: int | None = None):
    if saved_quote:
        quote = db.session.execute(
            sa.select(models.PolicyRewriteQuote)
            .where(
                models.PolicyRewriteQuote.id == quote.id,
                models.PolicyRewriteQuote.client_customer_code == quote.client_customer_code,
            )
            .with_for_update(read=True)
            .execution_options(populate_existing=True)
        ).scalar_one_or_none()
        if quote is None:
            raise PolicyRewriteQuoteError("The saved quote or policy is no longer available.", 404)
        if version is not None and version != quote.version:
            raise PolicyRewriteQuoteError(
                "The saved quote or policy changed. Reload before downloading the proposal.", 409,
            )
        if quote.status == "issued":
            from app.services.policy.rewrite_change_service import active_tip, issued_snapshot

            snapshot = deepcopy(issued_snapshot(quote, active_tip(quote)))
        else:
            from app.services.policy.rewrite_auto_quote_service import contract_snapshot

            snapshot = deepcopy(contract_snapshot(quote))
        return quote, snapshot

    if revision is None or revision.quote_id != quote.id:
        raise PolicyRewriteQuoteError("The revision does not belong to this policy.", 404)
    allowed = {"issue", "change_issue", "review", "change_review", "asset_baseline", "asset_edit"}
    if revision.revision_type not in allowed:
        raise PolicyRewriteQuoteError("The selected revision cannot be printed as a quote proposal.", 409)
    return quote, deepcopy(revision.contract_snapshot)


def _proposal_filename(payload: dict[str, Any]) -> str:
    safe_ref = re.sub(r"[^A-Za-z0-9._-]+", "-", str(payload["quote_ref"])).strip("-") or f"Quote-{payload['quote_id']}"
    return f"Auto Quote Proposal - {safe_ref}.pdf"


def _strip_markup(text: str) -> str:
    clean = re.sub(r"<[^>]+>", "", text)
    return clean.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")


def _extract_first_name(insured_name: str, snapshot: dict[str, Any] | None = None) -> str:
    if snapshot:
        insureds = snapshot.get("named_insureds") or []
        if insureds:
            first = (insureds[0].get("first_name") or "").strip()
            if first:
                return first
            company = (insureds[0].get("company_name") or "").strip()
            if company:
                return company
    cleaned = (insured_name or "").strip()
    if not cleaned:
        return "there"
    first_person = cleaned.split("&", 1)[0].strip()
    return first_person.split()[0] if first_person else "there"


def build_auto_quote_email_draft(
    payload: dict[str, Any],
    *,
    recipient_email: str | None = None,
    first_name: str | None = None,
) -> dict[str, Any]:
    """Build a ready-to-send client email draft matching the Style 1 Auto Quote Proposal."""
    carrier = payload.get("carrier") or "your insurer"
    eff_date = _fmt_date(payload.get("effective_date"))
    exp_date = _fmt_date(payload.get("expiry_date"))
    term_months = payload.get("term_months", 12)
    annual_prem = _fmt_money(payload.get("premium"))
    monthly_prem = _fmt_money(monthly_with_fee(payload.get("premium"), term_months))
    greeting_name = (first_name or "").strip() or _extract_first_name(payload.get("insured_name") or "")

    vehicles = payload.get("vehicles") or []
    veh_names = [
        " ".join(str(v[k]).strip() for k in ("year", "make", "model") if v.get(k) not in (None, "")).strip()
        for v in vehicles
    ]
    veh_summary = ", ".join(n for n in veh_names if n) or "Quoted vehicle"

    review_lines = [f"• {_strip_markup(item)}" for item in build_review_items(payload)]
    review_block = "\n".join(review_lines)

    broker = payload.get("broker") or {}
    broker_name = broker.get("name") or "Your Broker"
    brokerage = broker.get("brokerage") or "All-Risks Insurance Brokers"
    broker_phone = broker.get("phone") or ""
    broker_email = broker.get("email") or ""
    branch_address = broker.get("address") or ""

    contact_sentence = (
        f"Feel free to reply to this email or call me directly at {broker_phone} if you have any questions."
        if broker_phone
        else "Feel free to reply to this email if you have any questions."
    )

    sig_lines = [broker_name, f"Insurance Broker | {brokerage}"]
    if broker_phone:
        sig_lines.append(f"Direct: {broker_phone}")
    if broker_email:
        sig_lines.append(f"Email: {broker_email}")
    if branch_address:
        sig_lines.append(branch_address)

    prem_label = "Estimated Annual Premium" if term_months == 12 else f"Estimated {term_months}-Month Premium"
    subject = f"Your Personal Auto Insurance Quote — {carrier} (Effective {eff_date})"
    body = (
        f"Hi {greeting_name},\n\n"
        f"Thank you for the opportunity to quote your auto insurance. "
        f"I have attached your personalized Personal Auto Insurance Proposal with {carrier} for your review.\n\n"
        f"Quote Snapshot:\n"
        f"• Insurer: {carrier}\n"
        f"• Term: {term_months} Months ({eff_date} – {exp_date})\n"
        f"• Vehicles Quoted: {veh_summary}\n"
        f"• {prem_label}: {annual_prem}\n"
        f"• Estimated Monthly Payment: {monthly_prem}/month (includes the 1.3% monthly payment plan fee)\n\n"
        f"What's Inside the Attached Proposal:\n"
        f"• Page 1 — Premium summary, per-vehicle cost breakdown, and coverages at a glance\n"
        f"• Page 2 — Vehicle underwriting details, rated drivers, items to confirm before binding, and next steps\n"
        f"• Reference Pages (at the end) — Statutory & optional Accident Benefits pricing breakdown, plus a plain-English guide to your coverages and endorsements\n\n"
        f"Items to Review Before Binding:\n"
        f"{review_block}\n\n"
        f"Next Steps:\n"
        f"Please take a few minutes to review the attached proposal and let me know if you would like to adjust any deductibles, "
        f"modify physical damage coverage, or customize any optional Accident Benefits. Once you confirm the details above and your "
        f"preferred payment plan (annual or monthly), I can order the required MVR and Autoplus reports and get your policy bound right away.\n\n"
        f"{contact_sentence}\n\n"
        f"Best regards,\n\n"
        + "\n".join(sig_lines)
        + "\n\n---\n"
        f"Please note: This email and attached proposal are for quotation and discussion purposes only. "
        f"No coverage is bound or in force until formally confirmed in writing by {brokerage}. "
        f"Quoted rates remain subject to MVR/Autoplus verification and insurer underwriting approval."
    )

    return {
        "to": (recipient_email or "").strip(),
        "subject": subject,
        "body": body,
        "filename": _proposal_filename(payload),
        "insured_name": payload.get("insured_name") or "",
        "quote_ref": payload.get("quote_ref") or "",
    }


def _load_proposal_payload(
    quote,
    *,
    revision=None,
    saved_quote: bool = True,
    version: int | None = None,
) -> tuple[Any, dict[str, Any], dict[str, Any]]:
    line = db.session.get(models.LineOfBusiness, quote.line_of_business_id)
    if line is None or line.coverage_type != "auto":
        raise PolicyRewriteQuoteError("Quote proposals are only available for Auto quotes.", 422)

    quote, snapshot = _resolve_snapshot_for_proposal(
        quote, revision=revision, saved_quote=saved_quote, version=version,
    )
    if not isinstance(snapshot, dict) or not isinstance(snapshot.get("contract_data"), dict):
        raise PolicyRewriteQuoteError("The saved Auto quote snapshot is invalid.", 409)

    doc_details = snapshot.setdefault("document_details", {})
    commission_basis = snapshot.get("commission_basis") or {}
    if not doc_details.get("assigned_office") and commission_basis:
        doc_details["assigned_office"] = assigned_office_details(commission_basis)
    if not doc_details.get("broker_information"):
        from app.services.policy.rewrite_lines.commercial import broker_information

        branch_id = (commission_basis.get("branch") or {}).get("id") or quote.branch_id
        agent_id = (commission_basis.get("agent") or {}).get("id") or quote.writing_user_id
        doc_details["broker_information"] = broker_information(branch_id, agent_id)

    driver_ids = [
        d["member_id"]
        for d in (snapshot["contract_data"].get("drivers") or [])
        if d.get("member_id") and not _person_name(d) and not _person_name(d.get("member_snapshot"))
    ]
    driver_members: dict[int, dict[str, Any]] = {}
    if driver_ids:
        rows = db.session.execute(
            sa.select(models.AccountMember).where(models.AccountMember.id.in_(driver_ids))
        ).scalars().all()
        for row in rows:
            driver_members[row.id] = {
                "first_name": row.first_name,
                "last_name": row.last_name,
                "company_name": row.company_name,
            }

    insurer = db.session.get(models.InsuranceCompany, quote.insurance_company_id) if quote.insurance_company_id else None
    prepared_date = quote.created_at.date().isoformat() if getattr(quote, "created_at", None) else app_now().date().isoformat()
    payload = normalize_proposal_payload(
        quote_id=quote.id,
        customer_code=quote.client_customer_code,
        policy_number=quote.policy_number,
        prepared_date=prepared_date,
        snapshot=snapshot,
        account_name=quote.account.name if getattr(quote, "account", None) else None,
        driver_members=driver_members,
        fallback_insurer=insurer.name if insurer else None,
    )
    return quote, snapshot, payload


def _resolve_recipient_email(quote, snapshot: dict[str, Any]) -> str:
    account = getattr(quote, "account", None)
    if account and getattr(account, "primary_email", None):
        return str(account.primary_email).strip()
    for ni in snapshot.get("named_insureds") or []:
        mid = ni.get("member_id")
        if mid:
            member = db.session.get(models.AccountMember, mid)
            emails = getattr(member, "emails", None) if member else None
            if isinstance(emails, list) and emails:
                primary = next((e.get("email") for e in emails if isinstance(e, dict) and e.get("type") == "primary" and e.get("email")), None)
                if primary:
                    return str(primary).strip()
                first = next((e.get("email") for e in emails if isinstance(e, dict) and e.get("email")), None)
                if first:
                    return str(first).strip()
    return ""


def print_auto_quote_proposal(
    quote,
    *,
    revision=None,
    saved_quote: bool = True,
    version: int | None = None,
) -> tuple[BytesIO, str]:
    """Build and render the Style 1 Auto Quote Proposal PDF for a saved quote or revision."""
    _quote, _snapshot, payload = _load_proposal_payload(
        quote, revision=revision, saved_quote=saved_quote, version=version,
    )
    pdf_stream = render_auto_quote_proposal(payload)
    return pdf_stream, _proposal_filename(payload)


def get_auto_quote_proposal_email_draft(
    quote,
    *,
    revision=None,
    saved_quote: bool = True,
    version: int | None = None,
) -> dict[str, Any]:
    """Build an auto-populated client email draft for an Auto quote proposal."""
    loaded_quote, snapshot, payload = _load_proposal_payload(
        quote, revision=revision, saved_quote=saved_quote, version=version,
    )
    recipient = _resolve_recipient_email(loaded_quote, snapshot)
    first_name = _extract_first_name(payload.get("insured_name") or "", snapshot)
    return build_auto_quote_email_draft(payload, recipient_email=recipient, first_name=first_name)

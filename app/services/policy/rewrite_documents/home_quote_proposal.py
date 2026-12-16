"""Generate client-facing Style 1 Personal Property (Homeowner / Condo / Tenant) Quote Proposal PDFs & email drafts."""

from __future__ import annotations

import re
from copy import deepcopy
from datetime import date
from io import BytesIO
from typing import Any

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
from app.services.policy.rewrite_documents.auto_quote_proposal import (
    BG_AMBER_TINT,
    BG_BLUE_TINT,
    BG_GREEN_TINT,
    BG_LIGHT,
    BORDER_AMBER,
    BORDER_LIGHT,
    BORDER_SUBTLE,
    BRAND_BLUE,
    BRAND_BLUE_DARK,
    BRAND_CHARCOAL,
    CONTENT_W,
    LOGO_PATH,
    MARGIN_BOTTOM,
    MARGIN_TOP_INNER,
    MARGIN_X,
    PAGE_H,
    PAGE_W,
    TEXT_GREEN,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    WHITE,
    _esc,
    _extract_first_name,
    _fmt_date,
    _fmt_limit,
    _fmt_money,
    _fmt_postal,
    _format_address,
    _person_name,
    _resolve_recipient_email,
    _resolve_snapshot_for_proposal,
    _strip_markup,
    _to_float,
    compute_term_months,
)

# ─── Constants ──────────────────────────────────────────────────────────────
HOME_PAYMENT_PLAN_FEE_RATE = 0.03  # 3% carrier monthly payment plan fee for property policies
ONTARIO_PST_RATE = 0.08            # 8% Ontario Provincial Sales Tax (PST) on property insurance
ONTARIO_RST_RATE = ONTARIO_PST_RATE  # Backwards-compatible alias

CORE_CODES_BY_TYPE: dict[str, tuple[str, ...]] = {
    "homeowner": ("dwelling", "detached_structures", "contents", "additional_living", "liability"),
    "condo": (
        "contents",
        "improvements",
        "loss_assessment",
        "additional_living",
        "liability",
        "contingent_liability",
        "unit_owners_protection",
    ),
    "tenant": ("contents", "additional_living", "liability"),
}

ENDORSEMENT_ORDER: tuple[str, ...] = (
    "sewer_backup",
    "overland_water",
    "ground_water",
    "above_ground_water",
    "service_line",
    "bylaws",
    "claim_free_protection",
)

WATER_CODES: tuple[str, ...] = (
    "sewer_backup",
    "overland_water",
    "ground_water",
    "above_ground_water",
)

FRIENDLY_COVERAGE_LABELS: dict[str, str] = {
    "dwelling": "Dwelling (Building)",
    "detached_structures": "Detached Private Structures",
    "contents": "Personal Property (Contents)",
    "additional_living": "Additional Living Expenses",
    "liability": "Personal Liability",
    "improvements": "Improvements & Betterments",
    "loss_assessment": "Loss Assessment (Condo Corp. Deductible)",
    "contingent_liability": "Contingent Liability",
    "unit_owners_protection": "Unit Owner's Protection",
    "sewer_backup": "Sewer Backup",
    "overland_water": "Overland Water",
    "ground_water": "Ground Water",
    "above_ground_water": "Above Ground Water Damage",
    "service_line": "Service Line Coverage",
    "bylaws": "By-Laws Coverage",
    "claim_free_protection": "Claims Forgiveness",
}

# Parser artifact `other:*` rows that duplicate structured property highlights or OCR noise
IGNORED_OTHER_CODES = {
    "other:deductible",
    "other:single_limit",
    "other:guaranteed_building_replacement_cost",
    "other:o_outbuildings",
}

POLICY_TYPE_LABELS = {
    "homeowner": "Homeowner",
    "condo": "Condo Unit Owner",
    "tenant": "Tenant",
}

POLICY_TYPE_EMAIL_LABELS = {
    "homeowner": "Homeowner",
    "condo": "Condo",
    "tenant": "Tenant",
}

OCCUPANCY_LABELS = {
    "owner_occupied": "Owner Occupied",
    "tenant_occupied": "Tenant Occupied / Rented",
    "seasonal": "Seasonal",
    "rental_property": "Rental Property",
}


def _is_rental_property(prop: dict[str, Any] | None) -> bool:
    return str((prop or {}).get("occupancy_type") or "").strip().lower() == "rental_property"


def friendly_coverage_label(
    code: str,
    prop: dict[str, Any] | None = None,
    fallback: str | None = None,
) -> str:
    if code == "additional_living" and _is_rental_property(prop):
        return "Rental Income"
    return FRIENDLY_COVERAGE_LABELS.get(code, fallback or code.replace("_", " ").title())


# ─── Formatting & Pricing Helpers ───────────────────────────────────────────
def _title_address(text: str | None) -> str:
    if not text:
        return ""
    cleaned = str(text).strip()
    if cleaned.isupper():
        return " ".join(
            part if re.match(r"^[A-Z]?\d+[A-Z]?$", part) or part in ("ON", "NE", "NW", "SE", "SW") else part.title()
            for part in cleaned.split()
        )
    return cleaned


def _risk_address_line(prop: dict[str, Any]) -> str:
    street = _title_address(prop.get("risk_address"))
    city = _title_address(prop.get("risk_city"))
    prov = (prop.get("risk_province") or "").strip().upper()
    postal = _fmt_postal(prop.get("risk_postal_code"))
    prov_post = " ".join(p for p in (prov, postal) if p)
    return ", ".join(p for p in (street, city, prov_post) if p) or "Risk Address Pending"


def _short_address(prop: dict[str, Any]) -> str:
    street = _title_address(prop.get("risk_address"))
    if street:
        return street[:24] + ("…" if len(street) > 24 else "")
    return _title_address(prop.get("risk_city")) or "Location"


def _base_deductible(loc: dict[str, Any]) -> float | None:
    prop = loc.get("property") or {}
    for key in ("base_deductible", "all_peril_deductible", "contents_deductible"):
        val = _to_float(prop.get(key))
        if val is not None:
            return val
    for cov in loc.get("coverages") or []:
        if cov.get("code") in ("other:deductible", "all_peril_deductible") and cov.get("deductible") is not None:
            return _to_float(cov.get("deductible"))
    return None


def _tax_rate_for_payload(data: dict[str, Any]) -> float:
    provinces = {
        ((loc.get("property") or {}).get("risk_province") or "").strip().upper()
        for loc in (data.get("locations") or [])
    }
    provinces.discard("")
    if not provinces or "ON" in provinces:
        return ONTARIO_PST_RATE
    return 0.0


def compute_home_pricing(
    base_premium: Any,
    *,
    tax_rate: float = ONTARIO_PST_RATE,
    term_months: int = 12,
) -> dict[str, float | None]:
    """Compute pre-tax base, Ontario 8% PST, tax-included total, and monthly estimate with 3% fee."""
    base = _to_float(base_premium)
    if base is None:
        return {"base": None, "tax": None, "total": None, "monthly": None}
    tax = round(base * tax_rate, 2)
    total = round(base + tax, 2)
    monthly = round((total * (1.0 + HOME_PAYMENT_PLAN_FEE_RATE)) / max(1, term_months), 2)
    return {"base": base, "tax": tax, "total": total, "monthly": monthly}


def _cov_map(loc: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {c["code"]: c for c in (loc.get("coverages") or []) if c.get("code")}


def _cov_included(cov: dict[str, Any] | None) -> bool:
    return bool(cov and cov.get("status") == "included")


def _cov_status_label(cov: dict[str, Any] | None) -> tuple[str, str]:
    if not cov:
        return "Not Included", "muted"
    status = cov.get("status")
    if status == "included":
        return "Included", "green"
    if status == "unavailable":
        return "Not Offered", "muted"
    return "To Confirm", "muted"


def _fmt_limit_or(value: Any, none_text: str = "Included") -> str:
    val = _to_float(value)
    if val is None:
        return none_text
    return _fmt_limit(val)


def _extract_locations(contract: dict[str, Any]) -> list[dict[str, Any]]:
    if not isinstance(contract, dict):
        return []
    raw_locs = contract.get("locations")
    if isinstance(raw_locs, list):
        return [deepcopy(loc) for loc in raw_locs if isinstance(loc, dict)]
    if "policy_type" in contract and "property" in contract:
        return [{
            "location_id": "location-1",
            "policy_type": contract["policy_type"],
            "property": deepcopy(contract.get("property") or {}),
            "coverages": deepcopy(contract.get("coverages") or []),
            "mortgages": deepcopy(contract.get("mortgages") or []),
        }]
    return []


# ─── Snapshot Normalizer ────────────────────────────────────────────────────
def normalize_home_proposal_payload(
    *,
    quote_id: int,
    customer_code: str,
    policy_number: str | None,
    prepared_date: str | None,
    snapshot: dict[str, Any],
    account_name: str | None = None,
    fallback_insurer: str | None = None,
    fallback_broker: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Normalize a Home PolicyRewriteQuote / revision snapshot into the Style 1 proposal payload."""
    contract = snapshot.get("contract_data") or {}
    locations = _extract_locations(contract)

    ni_names = [_person_name(ni) for ni in (snapshot.get("named_insureds") or [])]
    ni_names = [n for n in ni_names if n]
    insured_name = " & ".join(ni_names) if ni_names else (account_name or "Valued Client")

    resolved_addresses = snapshot.get("resolved_addresses") or {}
    addr = _format_address(resolved_addresses.get("mailing"))
    if not addr and locations:
        addr = _risk_address_line(locations[0].get("property") or {})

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

    start_date = snapshot.get("start_date")
    expiry_date = snapshot.get("expiry_date")
    term_months = compute_term_months(start_date, expiry_date)
    quote_ref = (policy_number or "").strip() or f"Q-{quote_id}"

    return {
        "quote_id": quote_id,
        "quote_ref": quote_ref,
        "account_code": customer_code,
        "insured_name": insured_name,
        "address": addr,
        "carrier": carrier,
        "prepared_date": prepared_date or date.today().isoformat(),
        "effective_date": start_date,
        "expiry_date": expiry_date,
        "term_months": term_months,
        "premium": _to_float(snapshot.get("premium")),
        "broker": broker,
        "locations": locations,
    }


# ─── Typography Styles (Style 1) ────────────────────────────────────────────
def _make_styles() -> dict[str, ParagraphStyle]:
    return {
        "kicker_right": ParagraphStyle(
            "kicker_right", fontName="Helvetica-Bold", fontSize=7.8, leading=10,
            textColor=BRAND_BLUE_DARK, alignment=TA_RIGHT,
        ),
        "meta_right": ParagraphStyle(
            "meta_right", fontName="Helvetica", fontSize=7.8, leading=10.8,
            textColor=TEXT_SECONDARY, alignment=TA_RIGHT,
        ),
        "logo_fallback": ParagraphStyle(
            "logo_fallback", fontName="Helvetica-Bold", fontSize=14, leading=16,
            textColor=BRAND_CHARCOAL,
        ),
        "hero_label_left": ParagraphStyle(
            "hero_label_left", fontName="Helvetica-Bold", fontSize=7.4, leading=9.5,
            textColor=colors.HexColor("#93D7F5"),
        ),
        "hero_name": ParagraphStyle(
            "hero_name", fontName="Helvetica-Bold", fontSize=16.5, leading=20,
            textColor=WHITE, spaceAfter=2,
        ),
        "hero_sub": ParagraphStyle(
            "hero_sub", fontName="Helvetica", fontSize=8.4, leading=11.5,
            textColor=colors.HexColor("#D7DEE6"),
        ),
        "hero_sub_bold": ParagraphStyle(
            "hero_sub_bold", fontName="Helvetica", fontSize=8.4, leading=11.5,
            textColor=WHITE,
        ),
        "hero_label_right": ParagraphStyle(
            "hero_label_right", fontName="Helvetica-Bold", fontSize=7.2, leading=9.5,
            textColor=colors.HexColor("#E0F4FC"), alignment=TA_RIGHT,
        ),
        "hero_price": ParagraphStyle(
            "hero_price", fontName="Helvetica-Bold", fontSize=22, leading=25,
            textColor=WHITE, alignment=TA_RIGHT,
        ),
        "hero_tax_sub": ParagraphStyle(
            "hero_tax_sub", fontName="Helvetica", fontSize=7.4, leading=10,
            textColor=colors.HexColor("#E0F4FC"), alignment=TA_RIGHT,
        ),
        "hero_monthly": ParagraphStyle(
            "hero_monthly", fontName="Helvetica-Bold", fontSize=9.2, leading=12.5,
            textColor=WHITE, alignment=TA_RIGHT,
        ),
        "hero_fee_note": ParagraphStyle(
            "hero_fee_note", fontName="Helvetica", fontSize=6.6, leading=8.8,
            textColor=colors.HexColor("#D5EFFA"), alignment=TA_RIGHT,
        ),
        "sec_title": ParagraphStyle(
            "sec_title", fontName="Helvetica-Bold", fontSize=10.8, leading=13.5,
            textColor=BRAND_CHARCOAL,
        ),
        "sec_sub": ParagraphStyle(
            "sec_sub", fontName="Helvetica", fontSize=7.8, leading=10.5,
            textColor=TEXT_MUTED, spaceBefore=2, spaceAfter=5,
        ),
        "card_eyebrow": ParagraphStyle(
            "card_eyebrow", fontName="Helvetica-Bold", fontSize=6.8, leading=9,
            textColor=BRAND_BLUE_DARK,
        ),
        "card_title": ParagraphStyle(
            "card_title", fontName="Helvetica-Bold", fontSize=10.2, leading=12.8,
            textColor=TEXT_PRIMARY, spaceAfter=1.5,
        ),
        "card_sub": ParagraphStyle(
            "card_sub", fontName="Helvetica", fontSize=7.8, leading=10.4,
            textColor=TEXT_SECONDARY,
        ),
        "badge_green": ParagraphStyle(
            "badge_green", fontName="Helvetica-Bold", fontSize=6.7, leading=8.8,
            textColor=TEXT_GREEN, alignment=TA_CENTER,
        ),
        "badge_blue": ParagraphStyle(
            "badge_blue", fontName="Helvetica-Bold", fontSize=6.7, leading=8.8,
            textColor=BRAND_BLUE_DARK, alignment=TA_CENTER,
        ),
        "badge_muted": ParagraphStyle(
            "badge_muted", fontName="Helvetica-Bold", fontSize=6.7, leading=8.8,
            textColor=TEXT_SECONDARY, alignment=TA_CENTER,
        ),
        "tbl_hdr": ParagraphStyle(
            "tbl_hdr", fontName="Helvetica-Bold", fontSize=7.4, leading=9.6,
            textColor=WHITE,
        ),
        "tbl_hdr_c": ParagraphStyle(
            "tbl_hdr_c", fontName="Helvetica-Bold", fontSize=7.4, leading=9.6,
            textColor=WHITE, alignment=TA_CENTER,
        ),
        "tbl_hdr_r": ParagraphStyle(
            "tbl_hdr_r", fontName="Helvetica-Bold", fontSize=7.4, leading=9.6,
            textColor=WHITE, alignment=TA_RIGHT,
        ),
        "tbl_group": ParagraphStyle(
            "tbl_group", fontName="Helvetica-Bold", fontSize=7.0, leading=9.2,
            textColor=BRAND_BLUE_DARK,
        ),
        "tbl_label": ParagraphStyle(
            "tbl_label", fontName="Helvetica", fontSize=8.0, leading=10.4,
            textColor=TEXT_PRIMARY,
        ),
        "tbl_cell": ParagraphStyle(
            "tbl_cell", fontName="Helvetica", fontSize=7.9, leading=10.3,
            textColor=TEXT_PRIMARY,
        ),
        "tbl_cell_c": ParagraphStyle(
            "tbl_cell_c", fontName="Helvetica", fontSize=7.9, leading=10.3,
            textColor=TEXT_PRIMARY, alignment=TA_CENTER,
        ),
        "tbl_cell_c_blue": ParagraphStyle(
            "tbl_cell_c_blue", fontName="Helvetica-Bold", fontSize=7.9, leading=10.3,
            textColor=BRAND_BLUE_DARK, alignment=TA_CENTER,
        ),
        "tbl_cell_c_green": ParagraphStyle(
            "tbl_cell_c_green", fontName="Helvetica-Bold", fontSize=7.6, leading=10.0,
            textColor=TEXT_GREEN, alignment=TA_CENTER,
        ),
        "tbl_cell_c_muted": ParagraphStyle(
            "tbl_cell_c_muted", fontName="Helvetica", fontSize=7.7, leading=10.0,
            textColor=TEXT_MUTED, alignment=TA_CENTER,
        ),
        "tbl_cell_r": ParagraphStyle(
            "tbl_cell_r", fontName="Helvetica", fontSize=7.9, leading=10.3,
            textColor=TEXT_PRIMARY, alignment=TA_RIGHT,
        ),
        "tbl_cell_r_bold": ParagraphStyle(
            "tbl_cell_r_bold", fontName="Helvetica-Bold", fontSize=8.0, leading=10.3,
            textColor=TEXT_PRIMARY, alignment=TA_RIGHT,
        ),
        "footnote": ParagraphStyle(
            "footnote", fontName="Helvetica-Oblique", fontSize=7.1, leading=9.8,
            textColor=TEXT_MUTED,
        ),
        "nav_item": ParagraphStyle(
            "nav_item", fontName="Helvetica-Bold", fontSize=7.5, leading=10,
            textColor=BRAND_BLUE_DARK, alignment=TA_CENTER,
        ),
        "kv_label": ParagraphStyle(
            "kv_label", fontName="Helvetica-Bold", fontSize=6.7, leading=8.8,
            textColor=TEXT_MUTED,
        ),
        "kv_val": ParagraphStyle(
            "kv_val", fontName="Helvetica", fontSize=8.0, leading=10.4,
            textColor=TEXT_PRIMARY,
        ),
        "bullet": ParagraphStyle(
            "bullet", fontName="Helvetica", fontSize=7.6, leading=10.5,
            textColor=TEXT_PRIMARY, leftIndent=10, firstLineIndent=-8, spaceAfter=2.5,
        ),
        "guide_title": ParagraphStyle(
            "guide_title", fontName="Helvetica-Bold", fontSize=8.4, leading=10.8,
            textColor=BRAND_CHARCOAL, spaceAfter=2.2,
        ),
        "guide_body": ParagraphStyle(
            "guide_body", fontName="Helvetica", fontSize=7.6, leading=10.6,
            textColor=TEXT_SECONDARY,
        ),
        "callout": ParagraphStyle(
            "callout", fontName="Helvetica", fontSize=7.7, leading=10.7,
            textColor=TEXT_PRIMARY,
        ),
        "step": ParagraphStyle(
            "step", fontName="Helvetica", fontSize=7.6, leading=10.4,
            textColor=TEXT_PRIMARY, spaceAfter=4,
        ),
        "broker_hdr": ParagraphStyle(
            "broker_hdr", fontName="Helvetica-Bold", fontSize=7.2, leading=9.5,
            textColor=colors.HexColor("#93D7F5"), spaceAfter=3,
        ),
        "broker_name": ParagraphStyle(
            "broker_name", fontName="Helvetica-Bold", fontSize=11.0, leading=13.5,
            textColor=WHITE,
        ),
        "broker_role": ParagraphStyle(
            "broker_role", fontName="Helvetica", fontSize=7.9, leading=10.5,
            textColor=colors.HexColor("#D7DEE6"), spaceAfter=5,
        ),
        "broker_info": ParagraphStyle(
            "broker_info", fontName="Helvetica", fontSize=8.0, leading=11.2,
            textColor=WHITE,
        ),
        "disclosure_hdr": ParagraphStyle(
            "disclosure_hdr", fontName="Helvetica-Bold", fontSize=7.4, leading=9.8,
            textColor=TEXT_SECONDARY, spaceAfter=2,
        ),
        "disclosure": ParagraphStyle(
            "disclosure", fontName="Helvetica", fontSize=6.8, leading=9.5,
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
class _HomeProposalCanvas(pdfcanvas.Canvas):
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
            self.drawString(MARGIN_X, PAGE_H - 14.5, self.meta["running_title"])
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
    class BoundHomeCanvas(_HomeProposalCanvas):
        pass

    BoundHomeCanvas.meta = meta
    return BoundHomeCanvas


# ─── Page 1: Executive Summary & Coverages at a Glance ──────────────────────
def _policy_headline_label(locations: list[dict[str, Any]]) -> tuple[str, str]:
    types = [loc.get("policy_type") for loc in locations if loc.get("policy_type")]
    unique = list(dict.fromkeys(types))
    if len(locations) > 1:
        return "PERSONAL PROPERTY QUOTE PROPOSAL", "PERSONAL PROPERTY INSURANCE PROPOSAL"
    if unique == ["homeowner"]:
        return "HOMEOWNER QUOTE PROPOSAL", "HOMEOWNER INSURANCE PROPOSAL"
    if unique == ["condo"]:
        return "CONDO INSURANCE QUOTE PROPOSAL", "CONDO INSURANCE PROPOSAL"
    if unique == ["tenant"]:
        return "TENANT INSURANCE QUOTE PROPOSAL", "TENANT INSURANCE PROPOSAL"
    return "PERSONAL PROPERTY QUOTE PROPOSAL", "PERSONAL PROPERTY INSURANCE PROPOSAL"


def _build_location_cards(locations: list[dict[str, Any]], styles: dict[str, ParagraphStyle]) -> list:
    if not locations:
        return []

    def pill(text: str, *, tone: str = "green", width: float = 116) -> Table:
        bg = BG_GREEN_TINT if tone == "green" else BG_BLUE_TINT if tone == "blue" else BG_LIGHT
        st = styles["badge_green" if tone == "green" else "badge_blue" if tone == "blue" else "badge_muted"]
        t = Table([[Paragraph(text, st)]], colWidths=[width])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, 0), bg),
            ("TOPPADDING", (0, 0), (0, 0), 3),
            ("BOTTOMPADDING", (0, 0), (0, 0), 3),
            ("LEFTPADDING", (0, 0), (0, 0), 5),
            ("RIGHTPADDING", (0, 0), (0, 0), 5),
        ]))
        return t

    if len(locations) == 1:
        loc = locations[0]
        prop = loc.get("property") or {}
        ptype = loc.get("policy_type") or "homeowner"
        ptype_label = POLICY_TYPE_LABELS.get(ptype, ptype.title()).upper()
        cov_form = (prop.get("coverage_type") or "").strip()
        badge_text = f"{ptype_label} · {cov_form.upper()}" if cov_form else ptype_label
        if len(badge_text) > 30:
            badge_text = ptype_label

        meta_bits = []
        if prop.get("structure_type"):
            meta_bits.append(_esc(prop["structure_type"]))
        if prop.get("year_built"):
            meta_bits.append(f"Built {_esc(prop['year_built'])}")
        sqft_val = _to_float(prop.get("square_footage"))
        if sqft_val is not None:
            meta_bits.append(f"{int(sqft_val):,} sq. ft.")
        if prop.get("occupancy_type"):
            meta_bits.append(_esc(OCCUPANCY_LABELS.get(prop["occupancy_type"], prop["occupancy_type"])))

        base_ded = _base_deductible(loc)
        water_ded = _to_float(prop.get("water_damage_deductible"))
        sewer_ded = _to_float((_cov_map(loc).get("sewer_backup") or {}).get("deductible"))
        overland_ded = _to_float((_cov_map(loc).get("overland_water") or {}).get("deductible"))
        effective_water_ded = water_ded or sewer_ded or overland_ded

        highlight_bits = []
        if base_ded is not None:
            highlight_bits.append(f"<b>Base Deductible:</b> {_fmt_limit(base_ded)}")
        if effective_water_ded is not None and effective_water_ded != base_ded:
            highlight_bits.append(f"<b>Water Deductible:</b> {_fmt_limit(effective_water_ded)}")
        if prop.get("replacement_cost_guaranteed") is True:
            highlight_bits.append("<b>Guaranteed Bldg. Replacement Cost:</b> Yes")
        if prop.get("single_limit") is True:
            highlight_bits.append("<b>Single Limit:</b> Yes")

        right_w = 152
        left_w = CONTENT_W - 18 - right_w
        right_stack: list = [pill(_esc(badge_text), tone="green", width=right_w)]
        if cov_form and badge_text == ptype_label:
            right_stack.extend([Spacer(1, 3), pill(_esc(cov_form.upper()), tone="blue", width=right_w)])
        elif prop.get("replacement_cost_guaranteed") is True:
            right_stack.extend([Spacer(1, 3), pill("GUARANTEED REPLACEMENT", tone="blue", width=right_w)])

        left_stack: list = [
            Paragraph("INSURED RISK LOCATION", styles["card_eyebrow"]),
            Paragraph(_esc(_risk_address_line(prop)), styles["card_title"]),
        ]
        if meta_bits:
            left_stack.append(Paragraph("  ·  ".join(meta_bits), styles["card_sub"]))
        if highlight_bits:
            left_stack.append(Spacer(1, 2.5))
            left_stack.append(Paragraph("  |  ".join(highlight_bits), styles["card_sub"]))

        inner = Table([[left_stack, right_stack]], colWidths=[left_w, right_w])
        inner.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]))
        card = Table([[inner]], colWidths=[CONTENT_W])
        card.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), WHITE),
            ("BOX", (0, 0), (-1, -1), 0.7, BORDER_LIGHT),
            ("LINEABOVE", (0, 0), (-1, 0), 2.5, BRAND_BLUE),
            ("LEFTPADDING", (0, 0), (-1, -1), 9),
            ("RIGHTPADDING", (0, 0), (-1, -1), 9),
            ("TOPPADDING", (0, 0), (-1, -1), 6.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6.5),
        ]))
        return [card]

    gap = 8
    card_w = (CONTENT_W - gap) / 2
    blocks: list = []
    for row_start in range(0, len(locations), 2):
        pair = locations[row_start : row_start + 2]
        cells = []
        for offset, loc in enumerate(pair):
            idx = row_start + offset + 1
            prop = loc.get("property") or {}
            ptype = loc.get("policy_type") or "homeowner"
            ptype_label = POLICY_TYPE_LABELS.get(ptype, ptype.title()).upper()
            base_ded = _base_deductible(loc)
            occ = OCCUPANCY_LABELS.get(prop.get("occupancy_type") or "", "")
            sub_bits = [
                b for b in (
                    _esc(prop["structure_type"]) if prop.get("structure_type") else "",
                    f"Built {_esc(prop['year_built'])}" if prop.get("year_built") else "",
                    _esc(occ) if occ else "",
                )
                if b
            ]
            ded_txt = f"Base Deductible: <b>{_fmt_limit(base_ded)}</b>" if base_ded is not None else ""
            grc_txt = " · <b>Guaranteed RC</b>" if prop.get("replacement_cost_guaranteed") is True else ""
            body = [
                Paragraph(f"LOCATION {idx}", styles["card_eyebrow"]),
                Paragraph(
                    _esc(_risk_address_line(prop)),
                    ParagraphStyle("ct_sm", parent=styles["card_title"], fontSize=9.0, leading=11.4),
                ),
                Paragraph(" · ".join(sub_bits) or "Residential Risk", styles["card_sub"]),
                Paragraph(f"{ded_txt}{grc_txt}", styles["card_sub"]) if (ded_txt or grc_txt) else Spacer(1, 1),
                Spacer(1, 4),
                pill(_esc(ptype_label), tone="green", width=card_w - 18),
            ]
            card = Table([[body]], colWidths=[card_w])
            card.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), WHITE),
                ("BOX", (0, 0), (-1, -1), 0.7, BORDER_LIGHT),
                ("LINEABOVE", (0, 0), (-1, 0), 2.5, BRAND_BLUE),
                ("LEFTPADDING", (0, 0), (-1, -1), 9),
                ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]))
            cells.append(card)
        if len(cells) == 1:
            cells.append("")
        row_tbl = Table([[cells[0], "", cells[1]]], colWidths=[card_w, gap, card_w])
        row_tbl.setStyle(TableStyle([
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6 if row_start + 2 < len(locations) else 0),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        blocks.append(row_tbl)
    return blocks


def _build_single_location_coverage_table(loc: dict[str, Any], styles: dict[str, ParagraphStyle]) -> Table:
    ptype = loc.get("policy_type") or "homeowner"
    cm = _cov_map(loc)
    base_ded = _base_deductible(loc)
    core_codes = CORE_CODES_BY_TYPE.get(ptype, CORE_CODES_BY_TYPE["homeowner"])

    # Only show the PREMIUM column if at least one OPTIONAL endorsement has an itemized premium
    optional_code_set = set(ENDORSEMENT_ORDER)
    has_optional_premium = any(
        c.get("code") in optional_code_set and _cov_included(c) and _to_float(c.get("premium")) is not None
        for c in (loc.get("coverages") or [])
    )

    if has_optional_premium:
        col_widths = [CONTENT_W * 0.41, CONTENT_W * 0.16, CONTENT_W * 0.15, CONTENT_W * 0.14, CONTENT_W * 0.14]
        headers = [
            Paragraph("COVERAGE / ENDORSEMENT", styles["tbl_hdr"]),
            Paragraph("LIMIT", styles["tbl_hdr_c"]),
            Paragraph("DEDUCTIBLE", styles["tbl_hdr_c"]),
            Paragraph("STATUS", styles["tbl_hdr_c"]),
            Paragraph("OPT. PREMIUM", styles["tbl_hdr_r"]),
        ]
    else:
        col_widths = [CONTENT_W * 0.48, CONTENT_W * 0.19, CONTENT_W * 0.17, CONTENT_W * 0.16]
        headers = [
            Paragraph("COVERAGE / ENDORSEMENT", styles["tbl_hdr"]),
            Paragraph("LIMIT", styles["tbl_hdr_c"]),
            Paragraph("DEDUCTIBLE", styles["tbl_hdr_c"]),
            Paragraph("STATUS", styles["tbl_hdr_c"]),
        ]

    n_cols = len(headers)
    rows: list[list] = [headers]
    row_styles: list[tuple] = [
        ("BACKGROUND", (0, 0), (-1, 0), BRAND_CHARCOAL),
        ("TOPPADDING", (0, 0), (-1, 0), 6.0),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 6.0),
    ]

    def add_group(title: str):
        r_idx = len(rows)
        rows.append([Paragraph(title, styles["tbl_group"])] + [""] * (n_cols - 1))
        row_styles.append(("SPAN", (0, r_idx), (-1, r_idx)))
        row_styles.append(("BACKGROUND", (0, r_idx), (-1, r_idx), BG_BLUE_TINT))
        row_styles.append(("TOPPADDING", (0, r_idx), (-1, r_idx), 4.0))
        row_styles.append(("BOTTOMPADDING", (0, r_idx), (-1, r_idx), 4.0))

    def add_row(
        label: str,
        limit_txt: str,
        ded_txt: str,
        status_txt: str,
        status_tone: str,
        prem_txt: str = "—",
        *,
        limit_accent: bool = False,
    ):
        r_idx = len(rows)
        st_style = (
            styles["tbl_cell_c_green"]
            if status_tone == "green"
            else styles["tbl_cell_c_blue"]
            if status_tone == "accent"
            else styles["tbl_cell_c_muted"]
        )
        lim_style = (
            styles["tbl_cell_c_blue"]
            if limit_accent
            else (styles["tbl_cell_c_muted"] if limit_txt == "—" else styles["tbl_cell_c"])
        )
        ded_style = styles["tbl_cell_c_muted"] if ded_txt == "—" else styles["tbl_cell_c"]
        row = [
            Paragraph(_esc(label), styles["tbl_label"]),
            Paragraph(_esc(limit_txt), lim_style),
            Paragraph(_esc(ded_txt), ded_style),
            Paragraph(_esc(status_txt), st_style),
        ]
        if has_optional_premium:
            p_st = styles["tbl_cell_r_bold"] if prem_txt != "—" else styles["tbl_cell_c_muted"]
            row.append(Paragraph(_esc(prem_txt), p_st))
        rows.append(row)
        row_styles.append(("BACKGROUND", (0, r_idx), (-1, r_idx), WHITE if r_idx % 2 == 0 else BG_LIGHT))

    # 1. Core Property & Liability Coverages (never display base itemized premiums)
    add_group("CORE PROPERTY &amp; LIABILITY COVERAGES")
    prop = loc.get("property") or {}
    prop_fallback_map = {
        "dwelling": "dwelling_limit",
        "detached_structures": "detached_structures",
        "contents": "contents_limit",
        "additional_living": "additional_living",
        "liability": "liability_limit",
        "improvements": "improvements_limit",
        "loss_assessment": "loss_assessment",
    }
    for code in core_codes:
        row = cm.get(code)
        if row is None and code in ("contingent_liability", "unit_owners_protection"):
            if code == "unit_owners_protection" and prop.get("unit_owners_protection") is True:
                row = {"code": code, "status": "included", "limit_amount": None, "deductible": None, "premium": None}
            else:
                continue
        label = friendly_coverage_label(code, prop, (row or {}).get("label"))
        status_txt, status_tone = _cov_status_label(row) if row else ("Included", "green")
        raw_lim = (row or {}).get("limit_amount")
        if raw_lim is None and code in prop_fallback_map:
            raw_lim = prop.get(prop_fallback_map[code])
        if code == "unit_owners_protection":
            lim_txt = "Included" if status_tone == "green" else "—"
        else:
            lim_txt = _fmt_limit_or(raw_lim, "Included" if status_tone == "green" else "—")
        raw_ded = (row or {}).get("deductible")
        if raw_ded is not None:
            ded_txt = _fmt_limit(raw_ded)
        elif code in ("dwelling", "contents", "improvements") and base_ded is not None and status_tone == "green":
            ded_txt = f"{_fmt_limit(base_ded)} (Base)"
        elif code == "liability":
            ded_txt = "$0"
        else:
            ded_txt = "—"
        add_row(label, lim_txt, ded_txt, status_txt, status_tone, "—", limit_accent=(status_tone == "green" and raw_lim is not None))

    # 2. Water Damage & Optional Endorsements (shows optional itemized premiums)
    add_group("WATER DAMAGE &amp; OPTIONAL ENDORSEMENTS")
    applicable_endorsements = [
        code for code in ENDORSEMENT_ORDER
        if not (ptype == "tenant" and code in ("service_line", "bylaws"))
    ]
    for code in applicable_endorsements:
        row = cm.get(code)
        if row is None and code not in WATER_CODES:
            continue
        label = FRIENDLY_COVERAGE_LABELS.get(code, (row or {}).get("label") or code)
        status_txt, status_tone = _cov_status_label(row)
        included = status_tone == "green"
        raw_lim = (row or {}).get("limit_amount") if included else None
        if not included:
            lim_txt = "—"
            ded_txt = "—"
        else:
            if code == "claim_free_protection":
                lim_txt = "Included"
                ded_txt = "—"
            else:
                lim_txt = _fmt_limit_or(raw_lim, "Policy Limit" if prop.get("single_limit") else "Included")
                raw_ded = (row or {}).get("deductible")
                if raw_ded is not None:
                    ded_txt = _fmt_limit(raw_ded)
                elif code in WATER_CODES and _to_float(prop.get("water_damage_deductible")) is not None:
                    ded_txt = _fmt_limit(prop.get("water_damage_deductible"))
                elif base_ded is not None:
                    ded_txt = f"{_fmt_limit(base_ded)} (Base)"
                else:
                    ded_txt = "—"
        prem = _to_float((row or {}).get("premium")) if included else None
        prem_txt = _fmt_money(prem, cents=False) if prem is not None else "—"
        add_row(label, lim_txt, ded_txt, status_txt, status_tone, prem_txt, limit_accent=(included and raw_lim is not None))

    # 3. Additional Carrier Coverages (`other:*` filtered, no base premiums)
    extras = [
        c for c in (loc.get("coverages") or [])
        if c.get("code", "").startswith("other:")
        and c.get("code") not in IGNORED_OTHER_CODES
        and _cov_included(c)
    ]
    if extras:
        add_group("ADDITIONAL INCLUDED POLICY COVERAGES")
        for cov in extras:
            raw_lim = cov.get("limit_amount")
            lim_txt = _fmt_limit_or(raw_lim, "Included")
            ded_txt = _fmt_limit(cov.get("deductible")) if cov.get("deductible") is not None else "—"
            add_row(cov.get("label") or cov["code"], lim_txt, ded_txt, "Included", "green", "—")

    pad_v = 4.0 if len(rows) > 15 else 4.6
    tbl = Table(rows, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.7, BORDER_LIGHT),
        ("INNERGRID", (0, 1), (-1, -1), 0.4, BORDER_SUBTLE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7.5),
        ("TOPPADDING", (0, 1), (-1, -1), pad_v),
        ("BOTTOMPADDING", (0, 1), (-1, -1), pad_v),
        *row_styles,
    ]))
    return tbl


def _build_multi_location_coverage_table(locations: list[dict[str, Any]], styles: dict[str, ParagraphStyle]) -> Table:
    n_loc = len(locations)
    if n_loc == 0:
        return Table([[Paragraph("No property locations recorded.", styles["tbl_cell"])]], colWidths=[CONTENT_W])
    label_w = CONTENT_W * (0.44 if n_loc == 2 else 0.36)
    loc_w = (CONTENT_W - label_w) / n_loc
    col_widths = [label_w] + [loc_w] * n_loc

    headers = [Paragraph("COVERAGE / ENDORSEMENT", styles["tbl_hdr"])]
    for i, loc in enumerate(locations, 1):
        ptype_short = POLICY_TYPE_LABELS.get(loc.get("policy_type") or "", "Property")
        headers.append(
            Paragraph(
                f"LOC {i} · {_esc(_short_address(loc.get('property') or {}))}<br/>"
                f"<font size='6.4'>{_esc(ptype_short)}</font>",
                styles["tbl_hdr_c"],
            )
        )

    rows: list[list] = [headers]
    row_styles: list[tuple] = [
        ("BACKGROUND", (0, 0), (-1, 0), BRAND_CHARCOAL),
        ("TOPPADDING", (0, 0), (-1, 0), 5.5),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 5.5),
    ]

    prop_fallback_map = {
        "dwelling": "dwelling_limit",
        "detached_structures": "detached_structures",
        "contents": "contents_limit",
        "additional_living": "additional_living",
        "liability": "liability_limit",
        "improvements": "improvements_limit",
        "loss_assessment": "loss_assessment",
    }

    def add_group(title: str):
        r_idx = len(rows)
        rows.append([Paragraph(title, styles["tbl_group"])] + [""] * n_loc)
        row_styles.append(("SPAN", (0, r_idx), (-1, r_idx)))
        row_styles.append(("BACKGROUND", (0, r_idx), (-1, r_idx), BG_BLUE_TINT))
        row_styles.append(("TOPPADDING", (0, r_idx), (-1, r_idx), 3.8))
        row_styles.append(("BOTTOMPADDING", (0, r_idx), (-1, r_idx), 3.8))

    def cell_for(loc: dict[str, Any], code: str, *, include_opt_premium: bool = False) -> tuple[str, str]:
        cm = _cov_map(loc)
        prop = loc.get("property") or {}
        row = cm.get(code)
        if not row:
            if code == "unit_owners_protection" and prop.get("unit_owners_protection") is True:
                return "Included", "green"
            fallback_key = prop_fallback_map.get(code)
            fallback_lim = _to_float(prop.get(fallback_key)) if fallback_key else None
            if fallback_lim is not None:
                return _fmt_limit(fallback_lim), "accent"
            return "—", "muted"
        st = row.get("status")
        if st == "unavailable":
            return "Not Offered", "muted"
        if st != "included":
            return "To Confirm", "muted"
        lim = _to_float(row.get("limit_amount"))
        if lim is None and code in prop_fallback_map:
            lim = _to_float(prop.get(prop_fallback_map[code]))
        ded = _to_float(row.get("deductible"))
        prem = _to_float(row.get("premium")) if include_opt_premium else None
        prem_suffix = f" · {_fmt_money(prem, cents=False)}/yr" if prem is not None else ""
        if code == "unit_owners_protection":
            return f"Included{prem_suffix}", "green"
        if lim is not None and ded is not None:
            return f"{_fmt_limit(lim)} ({_fmt_limit(ded)} ded.){prem_suffix}", "accent"
        if lim is not None:
            return f"{_fmt_limit(lim)}{prem_suffix}", "accent"
        if ded is not None:
            return f"Included ({_fmt_limit(ded)} ded.){prem_suffix}", "accent"
        return f"Included{prem_suffix}", "green"

    def add_cov_row(code: str, *, include_opt_premium: bool = False):
        if code == "additional_living":
            rental_flags = [_is_rental_property(loc.get("property")) for loc in locations]
            if rental_flags and all(rental_flags):
                label = "Rental Income"
            elif any(rental_flags):
                label = "Additional Living Expenses / Rental Income"
            else:
                label = FRIENDLY_COVERAGE_LABELS[code]
        else:
            label = FRIENDLY_COVERAGE_LABELS.get(code, code.replace("_", " ").title())
        r_idx = len(rows)
        vals = [cell_for(loc, code, include_opt_premium=include_opt_premium) for loc in locations]
        cells = [Paragraph(_esc(label), styles["tbl_label"])]
        for txt, tone in vals:
            st = (
                styles["tbl_cell_c_blue"]
                if tone == "accent"
                else styles["tbl_cell_c_green"]
                if tone == "green"
                else styles["tbl_cell_c_muted"]
            )
            cells.append(Paragraph(_esc(txt), st))
        rows.append(cells)
        row_styles.append(("BACKGROUND", (0, r_idx), (-1, r_idx), WHITE if r_idx % 2 == 0 else BG_LIGHT))

    all_core_order = (
        "dwelling",
        "detached_structures",
        "contents",
        "improvements",
        "loss_assessment",
        "additional_living",
        "liability",
        "contingent_liability",
        "unit_owners_protection",
    )

    def _loc_has_core(loc: dict[str, Any], code: str) -> bool:
        if code in _cov_map(loc):
            return True
        prop = loc.get("property") or {}
        if code == "unit_owners_protection" and prop.get("unit_owners_protection") is True:
            return True
        fb = prop_fallback_map.get(code)
        return bool(fb and _to_float(prop.get(fb)) is not None)

    present_core = [c for c in all_core_order if any(_loc_has_core(loc, c) for loc in locations)]
    add_group("CORE PROPERTY &amp; LIABILITY COVERAGES")
    for code in present_core:
        add_cov_row(code, include_opt_premium=False)

    present_end = [c for c in ENDORSEMENT_ORDER if c in WATER_CODES or any(c in _cov_map(loc) for loc in locations)]
    add_group("WATER DAMAGE &amp; OPTIONAL ENDORSEMENTS")
    for code in present_end:
        add_cov_row(code, include_opt_premium=True)

    tbl = Table(rows, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.7, BORDER_LIGHT),
        ("INNERGRID", (0, 1), (-1, -1), 0.4, BORDER_SUBTLE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 1), (-1, -1), 4.2),
        ("BOTTOMPADDING", (0, 1), (-1, -1), 4.2),
        *row_styles,
    ]))
    return tbl


def _build_page1(data: dict[str, Any], styles: dict[str, ParagraphStyle]) -> list:
    story: list = []
    locations = data["locations"]
    broker = data["broker"]
    tax_rate = _tax_rate_for_payload(data)
    term_months = data.get("term_months", 12)
    pricing = compute_home_pricing(data["premium"], tax_rate=tax_rate, term_months=term_months)
    kicker_title, _ = _policy_headline_label(locations)

    if LOGO_PATH.is_file():
        logo_w = 132
        logo_h = logo_w * (296 / 901)
        left_brand: Any = Image(str(LOGO_PATH), width=logo_w, height=logo_h)
    else:
        left_brand = Paragraph(_esc(broker["brokerage"]), styles["logo_fallback"])

    meta_right = [
        Paragraph(kicker_title, styles["kicker_right"]),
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

    # Prominent Broker Contact Ribbon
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
    left_w = CONTENT_W * 0.60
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

    right_hero: list = [
        Paragraph(
            (
                "ESTIMATED ANNUAL TOTAL"
                if term_months == 12 and tax_rate > 0
                else "ESTIMATED ANNUAL PREMIUM"
                if term_months == 12
                else f"ESTIMATED {term_months}-MONTH TOTAL"
            ),
            styles["hero_label_right"],
        ),
        Paragraph(_fmt_money(pricing["total"]), styles["hero_price"]),
    ]
    if tax_rate > 0 and pricing["base"] is not None:
        right_hero.append(
            Paragraph(
                f"Base {_fmt_money(pricing['base'])} + {_fmt_money(pricing['tax'])} (8% ON PST)",
                styles["hero_tax_sub"],
            )
        )
    right_hero.extend([
        Spacer(1, 2),
        Paragraph(f"Est. {_fmt_money(pricing['monthly'])} / month", styles["hero_monthly"]),
        Paragraph(
            "Includes 8% ON PST &amp; 3% monthly fee" if tax_rate > 0 else "Includes 3% monthly payment plan fee",
            styles["hero_fee_note"],
        ),
    ])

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
    story.append(Spacer(1, 7))

    story.extend(_build_location_cards(locations, styles))
    story.append(Spacer(1, 8))

    loc_phrase = f"all {len(locations)} insured locations" if len(locations) > 1 else "your insured property"
    story.extend(_section_header(
        "Coverage &amp; Endorsement Summary at a Glance",
        f"Summary of quoted coverages and water/optional endorsements for {loc_phrase}. Property details &amp; coverage explanations follow.",
        styles,
    ))
    if len(locations) == 1:
        story.append(_build_single_location_coverage_table(locations[0], styles))
    else:
        story.append(_build_multi_location_coverage_table(locations, styles))

    story.append(Spacer(1, 5))
    if tax_rate > 0:
        footnote_text = (
            "Ontario property insurance is subject to 8% Provincial Sales Tax (PST). Optional endorsement premiums shown above are pre-tax; "
            "total annual and monthly estimates in the summary banner include 8% ON PST and the 3% carrier monthly payment plan fee."
        )
    else:
        footnote_text = (
            "Optional endorsement premiums shown above reflect quoted annual endorsement costs; "
            "monthly payment estimates include the 3% carrier monthly payment plan fee."
        )
    story.append(Paragraph(footnote_text, styles["footnote"]))
    story.append(Spacer(1, 6))

    has_mortgage_type = any(loc.get("policy_type") in ("homeowner", "condo") for loc in locations)
    p2_nav_label = (
        "Page 2: Property Details, Mortgagee &amp; Next Steps"
        if has_mortgage_type
        else "Page 2: Property Details &amp; Next Steps"
    )
    nav = Table(
        [[
            Paragraph(p2_nav_label, styles["nav_item"]),
            Paragraph("Final Page: Coverage &amp; Endorsement Guide", styles["nav_item"]),
        ]],
        colWidths=[CONTENT_W / 2] * 2,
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


# ─── Page 2: Property Details, Mortgagees, Checklist, Next Steps ────────────
def _property_kv_pairs(loc: dict[str, Any]) -> list[tuple[str, str]]:
    prop = loc.get("property") or {}
    pairs: list[tuple[str, str]] = []

    def add(label: str, val: str | None):
        if val:
            pairs.append((label, val))

    add("Policy Type", POLICY_TYPE_LABELS.get(loc.get("policy_type") or "", (loc.get("policy_type") or "").title()))
    add("Coverage Form", prop.get("coverage_type"))
    add("Occupancy", OCCUPANCY_LABELS.get(prop.get("occupancy_type") or "", prop.get("occupancy_type")))
    if prop.get("dwelling_occupied_since"):
        add("Occupied Since", _fmt_date(prop["dwelling_occupied_since"]))
    add("Structure Type", prop.get("structure_type"))
    add("Construction", prop.get("construction_type"))
    if prop.get("year_built"):
        add("Year Built", str(prop["year_built"]))
    if prop.get("roof_type") or prop.get("roof_year"):
        roof_txt = " · ".join(
            p for p in (prop.get("roof_type"), f"Updated {prop['roof_year']}" if prop.get("roof_year") else None) if p
        )
        add("Roof Type & Year", roof_txt)
    sqft_val = _to_float(prop.get("square_footage"))
    if sqft_val is not None:
        add("Living Area", f"{int(sqft_val):,} sq. ft.")
    if prop.get("num_stories"):
        add("Stories", str(prop["num_stories"]))
    if prop.get("num_full_baths") is not None or prop.get("num_half_baths") is not None:
        fb = prop.get("num_full_baths") or 0
        hb = prop.get("num_half_baths") or 0
        add("Bathrooms", f"{fb} Full, {hb} Half")
    if prop.get("basement_area_sqft") or prop.get("finished_basement_percent") or prop.get("basement_present") is not None:
        b_parts = []
        bsmt_sqft = _to_float(prop.get("basement_area_sqft"))
        bsmt_fin = _to_float(prop.get("finished_basement_percent"))
        if bsmt_sqft is not None and bsmt_sqft > 0:
            b_parts.append(f"{int(bsmt_sqft):,} sq. ft.")
        if bsmt_fin is not None and (bsmt_sqft or bsmt_fin):
            b_parts.append(f"{int(bsmt_fin)}% finished")
        if not b_parts:
            b_parts.append("Yes" if prop.get("basement_present") else "None")
        add("Basement", " · ".join(b_parts))
    if prop.get("garage_type") or prop.get("garage_spaces"):
        g_parts = [p for p in (prop.get("garage_type"), f"{prop['garage_spaces']}-car" if prop.get("garage_spaces") else None) if p]
        add("Garage", " · ".join(g_parts))
    if prop.get("family_count") or prop.get("number_of_units"):
        u_parts = []
        if prop.get("family_count"):
            u_parts.append(f"{prop['family_count']} family" if prop["family_count"] == 1 else f"{prop['family_count']} families")
        if prop.get("number_of_units"):
            u_parts.append(f"{prop['number_of_units']} unit" if prop["number_of_units"] == 1 else f"{prop['number_of_units']} units")
        if prop.get("in_law_suite") is True:
            u_parts.append("In-law suite")
        add("Occupancy Profile", " · ".join(u_parts))
    if prop.get("metres_to_hydrant") is not None or prop.get("kilometres_to_firehall") is not None:
        f_parts = []
        hyd_val = _to_float(prop.get("metres_to_hydrant"))
        fh_val = _to_float(prop.get("kilometres_to_firehall"))
        if hyd_val is not None:
            f_parts.append(f"Hydrant ≤ {int(hyd_val)} m")
        if fh_val is not None:
            f_parts.append(f"Fire Hall ≤ {fh_val:g} km")
        add("Fire Protection", " · ".join(f_parts))
    if prop.get("replacement_cost_guaranteed") is not None:
        add("Guaranteed Bldg. RC", "Yes" if prop["replacement_cost_guaranteed"] else "No")
    if prop.get("single_limit") is not None:
        add("Single Limit", "Yes" if prop["single_limit"] else "No")
    return pairs


def _build_property_details_block(data: dict[str, Any], styles: dict[str, ParagraphStyle]) -> list:
    story: list = []
    locations = data["locations"]
    story.extend(_section_header(
        "Property Underwriting Details",
        f"Risk location characteristics and underwriting details recorded on Quote #{data['quote_id']} ({_esc(data['quote_ref'])}).",
        styles,
    ))

    cols = 3
    col_w = CONTENT_W / cols

    for idx, loc in enumerate(locations, 1):
        prop = loc.get("property") or {}
        pairs = _property_kv_pairs(loc)
        rows: list[list] = []
        if len(locations) > 1:
            hdr = Paragraph(
                f"LOCATION {idx}  ·  {_esc(_risk_address_line(prop))}  "
                f"({POLICY_TYPE_LABELS.get(loc.get('policy_type') or '', '').upper()})",
                styles["tbl_hdr"],
            )
            rows.append([hdr, "", ""])
        for i in range(0, len(pairs), cols):
            chunk = pairs[i : i + cols]
            row_cells = []
            for label, val in chunk:
                row_cells.append([
                    Paragraph(_esc(label.upper()), styles["kv_label"]),
                    Paragraph(_esc(val), styles["kv_val"]),
                ])
            while len(row_cells) < cols:
                row_cells.append("")
            rows.append(row_cells)

        if not rows:
            continue

        t_style: list[tuple] = [
            ("BOX", (0, 0), (-1, -1), 0.7, BORDER_LIGHT),
            ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER_SUBTLE),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 4.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
        ]
        start_r = 0
        if len(locations) > 1:
            t_style.extend([
                ("SPAN", (0, 0), (-1, 0)),
                ("BACKGROUND", (0, 0), (-1, 0), BRAND_CHARCOAL),
            ])
            start_r = 1
        for r_i in range(start_r, len(rows)):
            t_style.append(("BACKGROUND", (0, r_i), (-1, r_i), WHITE if (r_i - start_r) % 2 == 0 else BG_LIGHT))

        tbl = Table(rows, colWidths=[col_w] * cols)
        tbl.setStyle(TableStyle(t_style))
        story.append(KeepTogether([tbl]))
        if idx < len(locations):
            story.append(Spacer(1, 6))

    mortgage_locs = [loc for loc in locations if loc.get("policy_type") in ("homeowner", "condo")]
    if mortgage_locs:
        recorded_mortgages = []
        for idx, loc in enumerate(locations, 1):
            for mort in loc.get("mortgages") or []:
                recorded_mortgages.append((idx, loc, mort))
        if recorded_mortgages:
            story.append(Spacer(1, 7))
            m_rows = [[
                Paragraph("MORTGAGEE / LOSS PAYEE", styles["tbl_hdr"]),
                Paragraph("ADDRESS", styles["tbl_hdr"]),
                Paragraph("APPLIES TO", styles["tbl_hdr"]),
            ]]
            m_styles: list[tuple] = [
                ("BACKGROUND", (0, 0), (-1, 0), BRAND_CHARCOAL),
                ("BOX", (0, 0), (-1, -1), 0.7, BORDER_LIGHT),
                ("INNERGRID", (0, 1), (-1, -1), 0.4, BORDER_SUBTLE),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 7.5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7.5),
                ("TOPPADDING", (0, 0), (-1, -1), 4.8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4.8),
            ]
            for r_i, (loc_idx, loc, mort) in enumerate(recorded_mortgages, 1):
                addr = ", ".join(
                    p for p in (mort.get("address"), mort.get("city"), mort.get("province"), _fmt_postal(mort.get("postal_code"))) if p
                )
                loc_ref = (
                    f"Location {loc_idx} ({_short_address(loc.get('property') or {})})"
                    if len(locations) > 1
                    else _short_address(loc.get("property") or {})
                )
                m_rows.append([
                    Paragraph(f"<b>{_esc(mort.get('name'))}</b>", styles["tbl_cell"]),
                    Paragraph(_esc(addr or "Address to confirm"), styles["tbl_cell"]),
                    Paragraph(_esc(loc_ref), styles["tbl_cell"]),
                ])
                m_styles.append(("BACKGROUND", (0, r_i), (-1, r_i), WHITE if r_i % 2 == 1 else BG_LIGHT))
            m_tbl = Table(m_rows, colWidths=[CONTENT_W * 0.34, CONTENT_W * 0.42, CONTENT_W * 0.24])
            m_tbl.setStyle(TableStyle(m_styles))
            story.append(KeepTogether([m_tbl]))
    return story


def build_home_review_items(data: dict[str, Any]) -> list[str]:
    """Generate dynamic Ontario Home/Condo/Tenant broker & E&O pre-bind review bullets."""
    locations = data.get("locations") or []
    tax_rate = _tax_rate_for_payload(data)
    bullets: list[str] = []

    def loc_prefix(idx: int) -> str:
        return f"Location {idx} — " if len(locations) > 1 else ""

    # 1. Water coverage review
    for idx, loc in enumerate(locations, 1):
        cm = _cov_map(loc)
        missing_water = []
        for code in WATER_CODES:
            row = cm.get(code)
            if not _cov_included(row):
                status_tag = "not offered" if (row and row.get("status") == "unavailable") else "not included"
                missing_water.append(f"{FRIENDLY_COVERAGE_LABELS[code]} ({status_tag})")
        if missing_water:
            bullets.append(
                f"<b>{loc_prefix(idx)}Water Coverage Review:</b> {', '.join(missing_water)}. "
                "Please confirm your preferred water coverage options or ask us to review carrier water wording details."
            )

    # 2. Separate / higher water deductible
    for idx, loc in enumerate(locations, 1):
        base_ded = _base_deductible(loc)
        prop = loc.get("property") or {}
        cm = _cov_map(loc)
        water_deds = {
            _to_float(d)
            for d in (
                prop.get("water_damage_deductible"),
                (cm.get("sewer_backup") or {}).get("deductible") if _cov_included(cm.get("sewer_backup")) else None,
                (cm.get("overland_water") or {}).get("deductible") if _cov_included(cm.get("overland_water")) else None,
            )
            if _to_float(d) is not None
        }
        higher = [d for d in sorted(water_deds) if base_ded is not None and d > base_ded]
        if higher:
            bullets.append(
                f"<b>{loc_prefix(idx)}Water Damage Deductible:</b> Your quoted water/sewer deductible is "
                f"<b>{_fmt_limit(higher[-1])}</b> compared to your <b>{_fmt_limit(base_ded)}</b> base all-peril deductible."
            )

    # 3. Homeowner: Guaranteed Replacement Cost & Rebuild Value / Older Home Updates
    for idx, loc in enumerate(locations, 1):
        prop = loc.get("property") or {}
        ptype = loc.get("policy_type")
        if ptype == "homeowner":
            if prop.get("replacement_cost_guaranteed") is True:
                bullets.append(
                    f"<b>{loc_prefix(idx)}Rebuild Value &amp; Renovations:</b> Guaranteed Building Replacement Cost is included — "
                    "please confirm square footage, finished basement details, and any recent renovations so your rebuild estimate stays accurate."
                )
            else:
                bullets.append(
                    f"<b>{loc_prefix(idx)}Guaranteed Replacement Cost:</b> Not currently shown as included — confirm your dwelling rebuild limit "
                    f"({_fmt_limit_or(prop.get('dwelling_limit'), 'as quoted')}) is sufficient to reconstruct the home at current construction costs."
                )
            yr_val = _to_float(prop.get("year_built"))
            yr = int(yr_val) if yr_val is not None else None
            roof_val = _to_float(prop.get("roof_year"))
            roof_yr = int(roof_val) if roof_val is not None else None
            current_year = app_now().date().year
            if (yr and yr <= 1980) or (roof_yr and current_year - roof_yr >= 15) or not roof_yr:
                bullets.append(
                    f"<b>{loc_prefix(idx)}Home Systems &amp; Roof Updates:</b> Because this home was built in {_esc(yr or 'an earlier year')}, "
                    "please confirm update years for the roof, plumbing (no Kitec, Poly-B, or galvanized pipes), electrical (no knob-and-tube or 60-amp service), and heating."
                )

    # 4. Condo: Master Policy Deductible Assessment Check
    for idx, loc in enumerate(locations, 1):
        if loc.get("policy_type") == "condo":
            cm = _cov_map(loc)
            la_lim = (cm.get("loss_assessment") or {}).get("limit_amount") or (loc.get("property") or {}).get("loss_assessment")
            bullets.append(
                f"<b>{loc_prefix(idx)}Condo Corp. Deductible Check:</b> Your Loss Assessment coverage is quoted at "
                f"<b>{_fmt_limit_or(la_lim, 'as quoted')}</b>. Please check your condo corporation's Master Policy Certificate to confirm their "
                "water/standard deductibles (often $25,000–$100,000+) do not exceed your unit policy limit."
            )

    # 5. Mortgagee confirmation
    for idx, loc in enumerate(locations, 1):
        if loc.get("policy_type") in ("homeowner", "condo"):
            prop = loc.get("property") or {}
            morts = loc.get("mortgages") or []
            m_count_val = _to_float(prop.get("mortgage_count"))
            m_count = int(m_count_val) if m_count_val is not None else None
            if m_count and m_count > 0 and not morts:
                bullets.append(
                    f"<b>{loc_prefix(idx)}Mortgagee / Loss Payee Pending:</b> {m_count} mortgage(s) indicated — please provide your lender's full name, "
                    "mailing address, and mortgage/loan number prior to binding."
                )
            elif morts:
                names = ", ".join(m.get("name") for m in morts if m.get("name"))
                bullets.append(
                    f"<b>{loc_prefix(idx)}Mortgagee Verification:</b> Confirm lender details ({_esc(names)}) and provide your mortgage reference number if closing/refinancing."
                )
            elif m_count == 0:
                bullets.append(
                    f"<b>{loc_prefix(idx)}Mortgage / HELOC Check:</b> Quoted as mortgage-free — please let us know if there is a mortgage or home equity line of credit (HELOC) registered on title."
                )

    # 6. Occupancy / Basement / Seasonal check
    for idx, loc in enumerate(locations, 1):
        prop = loc.get("property") or {}
        if prop.get("occupancy_type") in ("tenant_occupied", "seasonal", "rental_property") or prop.get("in_law_suite") is True:
            occ_lbl = _esc(OCCUPANCY_LABELS.get(prop.get("occupancy_type") or "", "special occupancy"))
            bullets.append(
                f"<b>{loc_prefix(idx)}Occupancy &amp; Usage Confirmation:</b> Quoted as {occ_lbl}"
                + (" with an in-law suite" if prop.get("in_law_suite") else "")
                + " — confirm whether any short-term rentals, home-based business, or additional tenants apply."
            )

    # 7. High-value sub-limits reminder
    bullets.append(
        "<b>Special Sub-Limits on Contents:</b> Standard policies apply sub-limits to jewellery, watches, bicycles, fine art, collectibles, "
        "and home business property. Let us know if you need any high-value items scheduled separately."
    )

    # 8. Payment plan & multi-policy bundle (3% fee)
    tax_clause = "; 8% ON PST applies to property premiums" if tax_rate > 0 else ""
    bullets.append(
        f"<b>Payment Plan &amp; Bundling:</b> Confirm annual vs. monthly payment preference (monthly includes 3% carrier fee{tax_clause}) "
        "and let us know if you would like to bundle with your Auto policy."
    )
    return bullets


def _build_page2(data: dict[str, Any], styles: dict[str, ParagraphStyle]) -> list:
    story: list = []
    broker = data["broker"]
    tax_rate = _tax_rate_for_payload(data)

    story.extend(_build_property_details_block(data, styles))
    story.append(Spacer(1, 9))

    review_bullets = build_home_review_items(data)
    b_style = (
        ParagraphStyle("bul_sm", parent=styles["bullet"], fontSize=7.3, leading=10.0, spaceAfter=2.1)
        if len(review_bullets) >= 6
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
        ("TOPPADDING", (0, 0), (-1, 0), 6.5),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 4.5),
    ]))
    story.extend(_section_header(
        "Items to Review &amp; Confirm Before Binding",
        "Quick checklist of details to confirm so your final policy matches your property and coverage expectations.",
        styles,
    ))
    story.append(review_box)
    story.append(Spacer(1, 9))

    ptypes = {loc.get("policy_type") for loc in (data.get("locations") or [])}
    if ptypes == {"tenant"}:
        step2_text = (
            "<b>2. Confirm tenancy details:</b> Verify unit address, move-in/lease dates, prior claims history, "
            "and whether your landlord requires proof of insurance."
        )
    elif ptypes == {"condo"}:
        step2_text = (
            "<b>2. Confirm unit &amp; condo details:</b> Verify unit upgrades, condo corporation Master Policy deductible, "
            "prior claims history, and any mortgagee details."
        )
    else:
        step2_text = (
            "<b>2. Confirm property details:</b> Verify building updates (roof, plumbing, electrical, heating), "
            "prior claims history, and any mortgagee details."
        )

    steps_w = CONTENT_W * 0.59
    broker_w = CONTENT_W - steps_w - 10
    step_st = ParagraphStyle("step_sm", parent=styles["step"], fontSize=7.5, leading=10.2, spaceAfter=3.8)
    steps_box = Table(
        [[[
            Paragraph("<b>1. Review your coverages:</b> Let me know if you want to adjust deductibles, increase contents/liability limits, or schedule high-value items.", step_st),
            Paragraph(step2_text, step_st),
            Paragraph("<b>3. Bind your policy:</b> Once confirmed with your preferred payment plan (annual or monthly), I will finalize underwriting and issue your Confirmation of Insurance / Binder.", step_st),
        ]]],
        colWidths=[steps_w],
    )
    steps_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BG_LIGHT),
        ("BOX", (0, 0), (-1, -1), 0.6, BORDER_SUBTLE),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 7.0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5.0),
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
        ("TOPPADDING", (0, 0), (-1, -1), 7.0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7.0),
    ]))

    cta = Table([[steps_box, "", broker_box]], colWidths=[steps_w, 10, broker_w])
    cta.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))

    tax_disclosure = (
        "Ontario property insurance is subject to 8% Provincial Sales Tax (PST), and monthly payment estimates include the standard "
        "3% carrier payment plan fee. "
        if tax_rate > 0
        else "Monthly payment estimates include the standard 3% carrier payment plan fee. "
    )

    story.append(KeepTogether([*_section_header("Ready to Proceed? Next Steps", "", styles), Spacer(1, 5), cta]))
    story.append(Spacer(1, 7))
    story.append(KeepTogether([
        Paragraph("IMPORTANT PROPOSAL DISCLOSURES", styles["disclosure_hdr"]),
        Paragraph(
            "This document is a quotation proposal prepared for discussion purposes only and does not constitute a binder, "
            "contract, or guarantee of insurance coverage. No coverage is in force until formally bound and confirmed in writing "
            f"by {_esc(broker['brokerage'])}. Quoted premiums and terms are based on the information provided and remain "
            "subject to carrier underwriting approval, claims history verification, property inspection or photos if required by the "
            f"insurer, applicable discounts, and any carrier rate changes prior to binding. {tax_disclosure}"
            "Actual policy terms, conditions, limits, sub-limits, and exclusions are governed solely by the policy wording and endorsements issued by the insurer.",
            ParagraphStyle("disc_sm", parent=styles["disclosure"], fontSize=6.6, leading=9.2),
        ),
    ]))
    story.append(PageBreak())
    return story


# ─── Final Informational Page: What Your Coverages & Endorsements Protect ───
def _build_final_guide_page(data: dict[str, Any], styles: dict[str, ParagraphStyle]) -> list:
    story: list = []
    locations = data["locations"]
    ptypes = {loc.get("policy_type") for loc in locations}
    all_included_codes = {
        c["code"]
        for loc in locations
        for c in (loc.get("coverages") or [])
        if _cov_included(c)
    }
    any_single_limit = any((loc.get("property") or {}).get("single_limit") is True for loc in locations)
    any_grc = any((loc.get("property") or {}).get("replacement_cost_guaranteed") is True for loc in locations)

    story.extend(_section_header(
        "What Your Property Coverages &amp; Endorsements Protect",
        "Plain-English guide to the coverages quoted so you know exactly how your policy responds.",
        styles,
    ))

    guide_cards: list[tuple[str, str]] = []

    if "homeowner" in ptypes:
        guide_cards.append((
            "Dwelling (Building)" + (" &amp; Guaranteed RC" if any_grc else ""),
            "Protects the physical structure of your home and attached structures (such as an attached garage or deck) against insured perils."
            + (
                " With Guaranteed Building Replacement Cost, the insurer covers the full cost to rebuild with materials of similar kind and quality even if it exceeds the stated dwelling limit (subject to maintaining accurate rebuild info)."
                if any_grc
                else " Covers repairs or reconstruction up to your stated Dwelling limit, subject to your deductible."
            ),
        ))
        guide_cards.append((
            "Detached Private Structures",
            "Covers structures on your property that are separated from the main home by a clear space — such as a detached garage, shed, gazebo, or fencing — against insured damage.",
        ))

    if "condo" in ptypes:
        guide_cards.append((
            "Improvements &amp; Betterments",
            "Covers upgrades and renovations made to your condo unit beyond the corporation's standard unit definition — such as upgraded flooring, cabinetry, countertops, or bathroom fixtures.",
        ))
        guide_cards.append((
            "Loss Assessment (Condo Corp. Deductible)",
            "Helps protect you if the condominium corporation levies a special assessment for an insured loss to common elements or charges back the corporation's Master Policy deductible to unit owners.",
        ))

    guide_cards.append((
        "Personal Property (Contents)",
        "Covers your personal belongings — furniture, clothing, electronics, appliances, and everyday items — against insured losses at home and temporarily away from home (subject to policy sub-limits for items like jewellery or bicycles).",
    ))
    all_rental = bool(locations) and all(_is_rental_property(loc.get("property")) for loc in locations)
    any_rental = any(_is_rental_property(loc.get("property")) for loc in locations)
    if all_rental:
        guide_cards.append((
            "Rental Income",
            "Covers lost fair rental income if your rented property becomes uninhabitable due to an insured loss, helping protect your cash flow while repairs are completed.",
        ))
    elif any_rental:
        guide_cards.append((
            "Additional Living Expenses / Rental Income",
            "Pays necessary additional living costs if an owner-occupied home becomes uninhabitable due to an insured loss, or covers lost fair rental income for insured rental properties.",
        ))
    else:
        guide_cards.append((
            "Additional Living Expenses (ALE)",
            "Pays the necessary increase in living costs — such as hotel stays, short-term rental housing, and extra meal costs — if your home or unit becomes uninhabitable due to an insured loss.",
        ))
    guide_cards.append((
        "Personal Liability" + (" &amp; Contingent Liability" if "contingent_liability" in all_included_codes else ""),
        "Protects you if you are legally responsible for unintentional bodily injury to someone else or accidental damage to another person's property (worldwide), including legal defence costs."
        + (
            " Contingent Liability provides backup protection if the condo corporation's master policy is insufficient."
            if "contingent_liability" in all_included_codes
            else ""
        ),
    ))

    if "sewer_backup" in all_included_codes:
        guide_cards.append((
            "Sewer Backup",
            "Covers sudden and accidental water damage caused by the backing up or escape of water or sewage through sewers, drains, septic systems, or sump pumps, subject to the Sewer Backup limit and deductible.",
        ))
    if "overland_water" in all_included_codes:
        guide_cards.append((
            "Overland Water",
            "Covers sudden and accidental freshwater flooding entering your property from above ground — such as heavy rainfall accumulation, rapid snowmelt, or overflowing rivers and lakes.",
        ))
    if "ground_water" in all_included_codes:
        guide_cards.append((
            "Ground Water",
            "Covers sudden and accidental entry of water from below ground level through foundation walls, basement floors, or window wells due to rising water tables.",
        ))
    if "above_ground_water" in all_included_codes:
        guide_cards.append((
            "Above Ground Water Damage",
            "Extends protection for sudden water entry from above-ground openings such as wind-driven rain or melting snow entering through the roof, walls, or windows.",
        ))
    if "service_line" in all_included_codes:
        guide_cards.append((
            "Service Line Coverage",
            "Covers the cost to repair or replace damaged underground utility lines on your property (water supply, sewer piping, electrical, gas, or communications lines) caused by wear, root intrusion, or collapse.",
        ))
    if "bylaws" in all_included_codes:
        guide_cards.append((
            "By-Laws Coverage",
            "Pays the extra construction and demolition costs required to bring damaged portions of your home up to current municipal building codes and by-laws following an insured loss.",
        ))
    if "claim_free_protection" in all_included_codes:
        guide_cards.append((
            "Claims Forgiveness",
            "Protects your claims-free discount after your first eligible property claim so your renewal rate is not impacted by losing that discount (subject to insurer eligibility rules).",
        ))
    if any_single_limit:
        guide_cards.append((
            "Single Limit Coverage",
            "Combines your property limits (Dwelling, Detached Structures, Contents, and Additional Living Expenses) into one flexible combined pool so funds can be allocated where needed most in a major loss.",
        ))

    g_gap = 10
    g_col_w = (CONTENT_W - g_gap) / 2
    dense = len(guide_cards) > 10
    card_pad_v = 5.8 if dense else 7.4
    row_gap = 5.8 if dense else 7.4

    guide_title_st = ParagraphStyle(
        "gt_h", parent=styles["guide_title"],
        fontSize=8.1 if dense else 8.5, leading=10.4 if dense else 11.0, spaceAfter=2.0,
    )
    guide_body_st = ParagraphStyle(
        "gb_h", parent=styles["guide_body"],
        fontSize=7.4 if dense else 7.7, leading=10.2 if dense else 10.8,
    )

    def make_card(title: str, body: str) -> Table:
        card = Table(
            [[[Paragraph(title, guide_title_st), Paragraph(body, guide_body_st)]]],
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
        c1 = make_card(pair[0][0], pair[0][1])
        c2 = make_card(pair[1][0], pair[1][1]) if len(pair) > 1 else ""
        gt = Table([[c1, "", c2]], colWidths=[g_col_w, g_gap, g_col_w])
        gt.setStyle(TableStyle([
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), row_gap if idx + 2 < len(guide_cards) else 0),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story.append(gt)

    story.append(Spacer(1, 10))
    note_box = Table(
        [[Paragraph(
            "<b>Good to Know — Deductibles, Water Endorsements &amp; Sub-Limits:</b> Your deductible is the amount you pay toward "
            "an insured property claim before coverage responds (some water endorsements carry a separate higher deductible as shown on Page 1). "
            "Water coverages (Sewer Backup, Overland Water, Ground Water, and Above Ground Water) are optional endorsements whose scope "
            "varies by insurer. Standard policies also include special sub-limits for valuables such as jewellery, bicycles, and collectibles. "
            "All descriptions above are plain-English summaries; exact coverage terms and exclusions are governed by the policy wording issued by the insurer.",
            ParagraphStyle("gn_h", parent=styles["callout"], fontSize=7.4 if dense else 7.6, leading=10.3 if dense else 10.8),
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


# ─── Public Rendering, Email Draft & DB Entrypoints ─────────────────────────
def render_home_quote_proposal(data: dict[str, Any]) -> BytesIO:
    """Render a normalized Home/Condo/Tenant Quote Proposal payload into an in-memory PDF stream."""
    styles = _make_styles()
    output = BytesIO()
    doc = SimpleDocTemplate(
        output,
        pagesize=letter,
        leftMargin=MARGIN_X,
        rightMargin=MARGIN_X,
        topMargin=MARGIN_TOP_INNER,
        bottomMargin=MARGIN_BOTTOM,
        title=f"Home Quote Proposal - {data['quote_ref']}",
    )
    story: list = [Spacer(1, -26)]
    story.extend(_build_page1(data, styles))
    story.extend(_build_page2(data, styles))
    story.extend(_build_final_guide_page(data, styles))

    _, running_title = _policy_headline_label(data["locations"])
    meta = {
        "quote_id": data["quote_id"],
        "quote_ref": data["quote_ref"],
        "insured_name": data["insured_name"],
        "carrier": data["carrier"],
        "effective_date": data["effective_date"],
        "broker": data["broker"],
        "running_title": running_title,
    }
    doc.build(story, canvasmaker=_make_canvas_class(meta))
    output.seek(0)
    return output


def _home_proposal_filename(payload: dict[str, Any]) -> str:
    safe_ref = re.sub(r"[^A-Za-z0-9._-]+", "-", str(payload["quote_ref"])).strip("-") or f"Quote-{payload['quote_id']}"
    locations = payload.get("locations") or []
    ptypes = list(dict.fromkeys(loc.get("policy_type") for loc in locations if loc.get("policy_type")))
    if len(locations) == 1 and ptypes == ["condo"]:
        prefix = "Condo Quote Proposal"
    elif len(locations) == 1 and ptypes == ["tenant"]:
        prefix = "Tenant Quote Proposal"
    else:
        prefix = "Home Quote Proposal"
    return f"{prefix} - {safe_ref}.pdf"


def build_home_quote_email_draft(
    payload: dict[str, Any],
    *,
    recipient_email: str | None = None,
    first_name: str | None = None,
) -> dict[str, Any]:
    """Build a ready-to-send client email draft matching the Style 1 Home/Condo/Tenant Proposal."""
    carrier = payload.get("carrier") or "your insurer"
    eff_date = _fmt_date(payload.get("effective_date"))
    exp_date = _fmt_date(payload.get("expiry_date"))
    term_months = payload.get("term_months", 12)
    tax_rate = _tax_rate_for_payload(payload)
    pricing = compute_home_pricing(payload.get("premium"), tax_rate=tax_rate, term_months=term_months)
    greeting_name = (first_name or "").strip() or _extract_first_name(payload.get("insured_name") or "")

    locations = payload.get("locations") or []
    ptypes = list(dict.fromkeys(loc.get("policy_type") for loc in locations if loc.get("policy_type")))
    if len(locations) == 1 and ptypes:
        line_label = POLICY_TYPE_EMAIL_LABELS.get(ptypes[0], "Property")
    else:
        line_label = "Personal Property"

    prop_addresses = [_risk_address_line(loc.get("property") or {}) for loc in locations]
    prop_summary = "; ".join(a for a in prop_addresses if a) or "Quoted property"

    term_label = "Annual" if term_months == 12 else f"{term_months}-Month"
    if tax_rate > 0 and pricing["base"] is not None:
        prem_line = (
            f"Estimated {term_label} Total: {_fmt_money(pricing['total'])} "
            f"(Base {_fmt_money(pricing['base'])} + {_fmt_money(pricing['tax'])} 8% ON PST)"
        )
        monthly_note = "includes 8% ON PST and the 3% monthly payment plan fee"
    else:
        prem_line = f"Estimated {term_label} Premium: {_fmt_money(pricing['total'])}"
        monthly_note = "includes the 3% monthly payment plan fee"

    review_lines = [f"• {_strip_markup(item)}" for item in build_home_review_items(payload)]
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

    if set(ptypes) == {"tenant"}:
        page2_summary = "Page 2 — Property details, items to confirm before binding, and next steps"
        next_steps_body = (
            "Please take a few minutes to review the attached proposal and let me know if you would like to adjust "
            "your contents limit, liability limit, deductibles, or water endorsements. Once you confirm your details "
            "and preferred payment plan (annual or monthly), I can finalize your policy and issue proof of insurance right away."
        )
    elif set(ptypes) == {"condo"}:
        page2_summary = "Page 2 — Unit & building details, mortgagee, items to confirm before binding, and next steps"
        next_steps_body = (
            "Please take a few minutes to review the attached proposal and check your condo corporation's Master Policy "
            "deductible against your Loss Assessment limit. Once you confirm the details above and your preferred "
            "payment plan (annual or monthly), I can finalize underwriting and issue your Confirmation of Insurance right away."
        )
    else:
        page2_summary = "Page 2 — Property underwriting details, mortgagee, items to confirm before binding, and next steps"
        next_steps_body = (
            "Please take a few minutes to review the attached proposal and let me know if you would like to adjust "
            "deductibles, schedule any high-value items, or review water coverage options. Once you confirm the property "
            "details above and your preferred payment plan (annual or monthly), I can finalize underwriting and issue your "
            "Confirmation of Insurance / Binder right away."
        )

    subject = f"Your {line_label} Insurance Quote — {carrier} (Effective {eff_date})"
    body = (
        f"Hi {greeting_name},\n\n"
        f"Thank you for the opportunity to quote your {line_label.lower()} insurance. "
        f"I have attached your personalized {line_label} Insurance Proposal with {carrier} for your review.\n\n"
        f"Quote Snapshot:\n"
        f"• Insurer: {carrier}\n"
        f"• Policy Type: {line_label}\n"
        f"• Insured Property: {prop_summary}\n"
        f"• Term: {term_months} Months ({eff_date} – {exp_date})\n"
        f"• {prem_line}\n"
        f"• Estimated Monthly Payment: {_fmt_money(pricing['monthly'])}/month ({monthly_note})\n\n"
        f"What's Inside the Attached Proposal:\n"
        f"• Page 1 — Premium summary, risk location overview, and coverages & endorsements at a glance\n"
        f"• {page2_summary}\n"
        f"• Final Page — Plain-English guide to your property coverages and endorsements\n\n"
        f"Items to Review Before Binding:\n"
        f"{review_block}\n\n"
        f"Next Steps:\n"
        f"{next_steps_body}\n\n"
        f"{contact_sentence}\n\n"
        f"Best regards,\n\n"
        + "\n".join(sig_lines)
        + "\n\n---\n"
        f"Please note: This email and attached proposal are for quotation and discussion purposes only. "
        f"No coverage is bound or in force until formally confirmed in writing by {brokerage}. "
        f"Quoted rates remain subject to claims history verification, property inspection if required, and insurer underwriting approval."
    )

    return {
        "to": (recipient_email or "").strip(),
        "subject": subject,
        "body": body,
        "filename": _home_proposal_filename(payload),
        "insured_name": payload.get("insured_name") or "",
        "quote_ref": payload.get("quote_ref") or "",
    }


def _load_home_proposal_payload(
    quote,
    *,
    revision=None,
    saved_quote: bool = True,
    version: int | None = None,
) -> tuple[Any, dict[str, Any], dict[str, Any]]:
    line = db.session.get(models.LineOfBusiness, quote.line_of_business_id)
    if line is None or line.coverage_type != "home":
        raise PolicyRewriteQuoteError("Home quote proposals are only available for Home quotes.", 422)

    quote, snapshot = _resolve_snapshot_for_proposal(
        quote, revision=revision, saved_quote=saved_quote, version=version,
    )
    if not isinstance(snapshot, dict) or not isinstance(snapshot.get("contract_data"), dict):
        raise PolicyRewriteQuoteError("The saved Home quote snapshot is invalid.", 409)

    locations = _extract_locations(snapshot["contract_data"])
    if not locations:
        raise PolicyRewriteQuoteError(
            "Record at least one Home property location before generating a quote proposal.", 422,
        )

    doc_details = snapshot.setdefault("document_details", {})
    commission_basis = snapshot.get("commission_basis") or {}
    if not doc_details.get("assigned_office") and commission_basis:
        doc_details["assigned_office"] = assigned_office_details(commission_basis)
    if not doc_details.get("broker_information"):
        from app.services.policy.rewrite_lines.commercial import broker_information

        branch_id = (commission_basis.get("branch") or {}).get("id") or quote.branch_id
        agent_id = (commission_basis.get("agent") or {}).get("id") or quote.writing_user_id
        doc_details["broker_information"] = broker_information(branch_id, agent_id)

    insurer = db.session.get(models.InsuranceCompany, quote.insurance_company_id) if quote.insurance_company_id else None
    prepared_date = quote.created_at.date().isoformat() if getattr(quote, "created_at", None) else app_now().date().isoformat()
    payload = normalize_home_proposal_payload(
        quote_id=quote.id,
        customer_code=quote.client_customer_code,
        policy_number=quote.policy_number,
        prepared_date=prepared_date,
        snapshot=snapshot,
        account_name=quote.account.name if getattr(quote, "account", None) else None,
        fallback_insurer=insurer.name if insurer else None,
    )
    return quote, snapshot, payload


def print_home_quote_proposal(
    quote,
    *,
    revision=None,
    saved_quote: bool = True,
    version: int | None = None,
) -> tuple[BytesIO, str]:
    """Build and render the Style 1 Home/Condo/Tenant Quote Proposal PDF for a saved quote or revision."""
    _quote, _snapshot, payload = _load_home_proposal_payload(
        quote, revision=revision, saved_quote=saved_quote, version=version,
    )
    pdf_stream = render_home_quote_proposal(payload)
    return pdf_stream, _home_proposal_filename(payload)


def get_home_quote_proposal_email_draft(
    quote,
    *,
    revision=None,
    saved_quote: bool = True,
    version: int | None = None,
) -> dict[str, Any]:
    """Build an auto-populated client email draft for a Home/Condo/Tenant quote proposal."""
    loaded_quote, snapshot, payload = _load_home_proposal_payload(
        quote, revision=revision, saved_quote=saved_quote, version=version,
    )
    recipient = _resolve_recipient_email(loaded_quote, snapshot)
    first_name = _extract_first_name(payload.get("insured_name") or "", snapshot)
    return build_home_quote_email_draft(payload, recipient_email=recipient, first_name=first_name)

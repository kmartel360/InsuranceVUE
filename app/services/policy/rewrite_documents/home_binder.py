"""Generate Executive Certificate Property / Home Insurance Binder PDFs (Confirmation of Insurance)."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Any

import sqlalchemy as sa
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen import canvas as pdfcanvas
from reportlab.platypus import Flowable, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

import models
from app.extensions import db
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.services.policy.rewrite_documents import service
from app.services.policy.rewrite_documents.auto_binder import (
    BG_BLUE_TINT,
    BG_GREEN_TINT,
    BG_LIGHT,
    BORDER_LIGHT,
    BORDER_SUBTLE,
    BRAND_BLUE,
    BRAND_BLUE_DARK,
    BRAND_NAVY,
    CONTENT_W,
    LOGO_REVERSE_PATH,
    MARGIN_X,
    PAGE_H,
    PAGE_W,
    TEXT_GREEN,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    WHITE,
)
from app.services.policy.rewrite_documents.auto_quote_proposal import (
    _esc,
    _fmt_date,
    _fmt_limit,
    _fmt_postal,
    _format_address,
    _to_float,
)
from app.services.policy.rewrite_documents.home_quote_proposal import (
    FRIENDLY_COVERAGE_LABELS,
    OCCUPANCY_LABELS,
    POLICY_TYPE_LABELS,
    WATER_CODES,
    _base_deductible,
    _risk_address_line,
)
from app.utils.core.settings_service import SettingsService, app_now

HOME_BINDER_LEGAL = (
    "This Confirmation of Property Insurance serves as temporary proof of insurance coverage bound on the insured location "
    "described above, effective at 12:01 a.m. standard time on the Effective Date shown, pending issuance of the formal policy "
    "documents by the insurer. Coverage is subject to all terms, conditions, limits, deductibles, and exclusions of the policy "
    "wording and applicable endorsements. This binder does not amend, extend, or alter the coverage afforded by the policy and "
    "is valid for 30 days from the Issue Date unless superseded earlier by the policy or cancelled in accordance with statutory conditions."
)

_SUBTITLES_BY_TYPE: dict[str, str] = {
    "homeowner": "TEMPORARY HOMEOWNERS INSURANCE BINDER",
    "condo": "TEMPORARY CONDOMINIUM UNIT OWNER INSURANCE BINDER",
    "tenant": "TEMPORARY TENANTS INSURANCE BINDER",
}

# Lender / lawyer-relevant property & water endorsements (excludes Claims Forgiveness)
_BINDER_ENDORSEMENT_CODES: tuple[str, ...] = (
    "sewer_backup",
    "overland_water",
    "ground_water",
    "above_ground_water",
    "service_line",
    "bylaws",
)

_FALLBACK_CATEGORIES = (
    "HOME FORMS",
    "PROPERTY FORMS",
    "HABITATIONAL FORMS",
    "CERTIFICATE",
    "GENERAL FORMS",
    "General Documents",
)


# ─── Payload Normalization ──────────────────────────────────────────────────
def _cov_map(location: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        c["code"]: c
        for c in (location.get("coverages") or [])
        if isinstance(c, dict) and c.get("code")
    }


def _fmt_money_or(value: Any, fallback: str = "Included") -> str:
    val = _to_float(value)
    if val is None:
        return fallback
    return _fmt_limit(val)


def _fmt_deductible_cell(value: Any) -> str:
    val = _to_float(value)
    if val is None:
        return "—"
    return _fmt_limit(val)


def _format_policy_form(policy_type: str, prop: dict[str, Any]) -> str:
    base_label = POLICY_TYPE_LABELS.get(policy_type, policy_type.replace("_", " ").title() or "Property")
    cov_type = str(prop.get("coverage_type") or "").strip()
    if cov_type and cov_type.lower() not in base_label.lower():
        return f"{base_label} ({cov_type})"
    return base_label


def _format_occupancy(policy_type: str, prop: dict[str, Any]) -> str:
    raw = str(prop.get("occupancy_type") or "").strip().lower()
    if raw:
        return OCCUPANCY_LABELS.get(raw, raw.replace("_", " ").title())
    if policy_type == "tenant":
        return "Tenant Occupied"
    return "Owner Occupied"


def _build_location_coverages(location: dict[str, Any]) -> list[dict[str, Any]]:
    """Build lender/lawyer-focused core property & liability coverages."""
    policy_type = str(location.get("policy_type") or "homeowner").strip().lower()
    prop = location.get("property") or {}
    cm = _cov_map(location)
    base_ded = _base_deductible(location)
    if base_ded is None:
        base_ded = _to_float(location.get("base_deductible"))

    rows: list[dict[str, Any]] = []

    def add_cov(
        code: str,
        *,
        prop_key: str | None = None,
        is_liability: bool = False,
        is_boolean: bool = False,
        only_if_limit: bool = False,
    ) -> None:
        cov = cm.get(code)
        label = FRIENDLY_COVERAGE_LABELS.get(code, code.replace("_", " ").title())
        raw_limit = cov.get("limit_amount") if cov else None
        if raw_limit is None and prop_key:
            raw_limit = prop.get(prop_key)
        if cov is None:
            if only_if_limit and raw_limit is None:
                return
            included = raw_limit is not None
        else:
            included = cov.get("status") == "included"
            if only_if_limit and (not included or raw_limit is None):
                return

        if not included:
            rows.append({
                "name": label,
                "included": False,
                "limit": "—",
                "deductible": "—",
            })
            return

        if is_boolean:
            limit_str = "Included"
            ded_str = "—"
        elif is_liability:
            limit_str = _fmt_money_or(raw_limit, "Included")
            ded_str = "Nil"
        else:
            limit_str = _fmt_money_or(raw_limit, "Included")
            cov_ded = _to_float(cov.get("deductible")) if cov else None
            ded_str = _fmt_deductible_cell(cov_ded if cov_ded is not None else base_ded)

        rows.append({
            "name": label,
            "included": True,
            "limit": limit_str,
            "deductible": ded_str,
        })

    if policy_type == "homeowner":
        add_cov("dwelling", prop_key="dwelling_limit")
        grc = prop.get("replacement_cost_guaranteed")
        if isinstance(grc, bool):
            rows.append({
                "name": "Guaranteed Building Replacement Cost",
                "included": grc,
                "limit": "Included" if grc else "—",
                "deductible": "—",
            })
        add_cov("detached_structures", prop_key="detached_structures")
        add_cov("contents", prop_key="contents_limit")
        add_cov("additional_living", prop_key="additional_living")
        add_cov("liability", prop_key="liability_limit", is_liability=True)
    elif policy_type == "condo":
        add_cov("contents", prop_key="contents_limit")
        add_cov("improvements", prop_key="improvements_limit")
        add_cov("loss_assessment", prop_key="loss_assessment")
        add_cov("additional_living", prop_key="additional_living")
        add_cov("liability", prop_key="liability_limit", is_liability=True)
        add_cov("unit_owners_protection", is_boolean=True)
        add_cov("contingent_liability", is_liability=True, only_if_limit=True)
    else:
        add_cov("contents", prop_key="contents_limit")
        add_cov("additional_living", prop_key="additional_living")
        add_cov("liability", prop_key="liability_limit", is_liability=True)

    return rows


def _build_location_endorsements(location: dict[str, Any]) -> list[dict[str, str]]:
    """Build included water & property endorsements (excludes Claims Forgiveness)."""
    cm = _cov_map(location)
    prop = location.get("property") or {}
    base_ded = _base_deductible(location)
    if base_ded is None:
        base_ded = _to_float(location.get("base_deductible"))
    water_ded = _to_float(prop.get("water_damage_deductible"))

    rows: list[dict[str, str]] = []
    for code in _BINDER_ENDORSEMENT_CODES:
        cov = cm.get(code)
        if not cov or cov.get("status") != "included":
            continue
        label = FRIENDLY_COVERAGE_LABELS.get(code, cov.get("label") or code.replace("_", " ").title())
        limit_str = _fmt_money_or(cov.get("limit_amount"), "Included")
        cov_ded = _to_float(cov.get("deductible"))
        if cov_ded is not None:
            ded_val = cov_ded
        elif code in WATER_CODES and water_ded is not None:
            ded_val = water_ded
        else:
            ded_val = base_ded
        rows.append({
            "name": label,
            "limit": limit_str,
            "deductible": _fmt_deductible_cell(ded_val),
        })
    return rows


def _build_mortgages(location: dict[str, Any]) -> list[dict[str, str]]:
    results: list[dict[str, str]] = []
    for raw in location.get("mortgages") or []:
        if not isinstance(raw, dict):
            continue
        name = str(raw.get("name") or "").strip()
        if not name:
            continue
        street = str(raw.get("address") or "").strip()
        city = str(raw.get("city") or "").strip()
        prov = str(raw.get("province") or "").strip().upper()
        postal = _fmt_postal(raw.get("postal_code"))
        prov_post = " ".join(p for p in (prov, postal) if p)
        city_prov_postal = ", ".join(p for p in (city, prov_post) if p)
        address_line = ", ".join(p for p in (street, city_prov_postal) if p)
        results.append({"name": name, "address_line": address_line})
    return results


def build_home_binder_payload(
    context: dict[str, Any],
    locations: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build normalized Home Binder payload from rewrite build_document_context + selected locations."""
    data = context["data"]
    policy = data.get("policy") or {}
    company = data.get("company") or {}
    addresses = data.get("addresses") or {}

    mailing_addr = _format_address(addresses.get("mailing"))
    branch_addr = _format_address(addresses.get("branch"))

    broker_name = (policy.get("broker_name") or "").strip() or "Authorized Representative"
    broker = {
        "brokerage": (policy.get("brokerage_name") or "").strip() or "All-Risks Insurance Brokers Limited",
        "branch": (policy.get("broker_branch_name") or "").strip(),
        "name": broker_name,
        "title": "Licensed Insurance Broker (RIBO)",
        "phone": (policy.get("broker_phone") or "").strip(),
        "email": (policy.get("broker_email") or "").strip(),
        "address": branch_addr,
    }

    issue_date_raw = policy.get("generation_date") or app_now().date().isoformat()

    location_records: list[dict[str, Any]] = []
    for loc in locations:
        policy_type = str(loc.get("policy_type") or "homeowner").strip().lower()
        prop = loc.get("property") or {}
        risk_addr = _risk_address_line(prop)
        location_records.append({
            "policy_type": policy_type,
            "risk_address": risk_addr,
            "policy_form": _format_policy_form(policy_type, prop),
            "occupancy": _format_occupancy(policy_type, prop),
            "coverages": _build_location_coverages(loc),
            "endorsements": _build_location_endorsements(loc),
            "mortgages": _build_mortgages(loc),
        })

    if not mailing_addr and location_records:
        mailing_addr = location_records[0]["risk_address"]

    return {
        "policy_number": (policy.get("policy_number") or "").strip() or "Pending Issuance",
        "insurance_company": (company.get("name") or "").strip() or "Insurer TBD",
        "effective_date": _fmt_date(policy.get("effective_date")),
        "expiry_date": _fmt_date(policy.get("expiry_date")),
        "issue_date": _fmt_date(issue_date_raw),
        "named_insured": (policy.get("named_insureds_display") or "").strip() or "Valued Client",
        "insured_address": mailing_addr or "On file with broker",
        "broker": broker,
        "locations": location_records,
    }


class _LocationSubtitleMarker(Flowable):
    """Zero-height flowable that updates the active page subtitle on the canvas."""

    def __init__(self, subtitle: str):
        super().__init__()
        self.subtitle = subtitle
        self.width = 0
        self.height = 0

    def draw(self):
        self.canv._current_subtitle = self.subtitle


# ─── Two-Pass Canvas (Executive Navy Header & Footer on Every Page) ─────────
class _ExecutiveHomeBinderCanvas(pdfcanvas.Canvas):
    meta: dict[str, Any] = {}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict[str, Any]] = []
        self._current_subtitle: str = "TEMPORARY PROPERTY INSURANCE BINDER"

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
        brk = self.meta["broker"]
        subtitle = self._current_subtitle or "TEMPORARY PROPERTY INSURANCE BINDER"
        hdr_h = 74

        # Full-bleed dark navy top header band + All-Risks blue accent stripe
        self.setFillColor(BRAND_NAVY)
        self.rect(0, PAGE_H - hdr_h, PAGE_W, hdr_h, stroke=0, fill=1)
        self.setFillColor(BRAND_BLUE)
        self.rect(0, PAGE_H - hdr_h - 3, PAGE_W, 3, stroke=0, fill=1)

        if LOGO_REVERSE_PATH.is_file():
            logo_w = 132
            logo_h = logo_w * (296 / 901)
            self.drawImage(
                str(LOGO_REVERSE_PATH),
                MARGIN_X,
                PAGE_H - hdr_h + (hdr_h - logo_h) / 2,
                width=logo_w,
                height=logo_h,
                mask="auto",
            )
        else:
            self.setFont("Helvetica-Bold", 13.0)
            self.setFillColor(WHITE)
            self.drawString(MARGIN_X, PAGE_H - 42, brk["brokerage"])

        self.setFont("Helvetica-Bold", 14.5)
        self.setFillColor(WHITE)
        self.drawRightString(PAGE_W - MARGIN_X, PAGE_H - 28, "CONFIRMATION OF INSURANCE")
        self.setFont("Helvetica-Bold", 7.6)
        self.setFillColor(colors.HexColor("#7DD3FC"))
        self.drawRightString(PAGE_W - MARGIN_X, PAGE_H - 41, subtitle)

        pill_txt = "COVERAGE BOUND"
        self.setFont("Helvetica-Bold", 6.8)
        pill_w = 78
        pill_h = 13
        pill_x = PAGE_W - MARGIN_X - pill_w
        pill_y = PAGE_H - 61
        self.setFillColor(BG_GREEN_TINT)
        self.roundRect(pill_x, pill_y, pill_w, pill_h, 2.5, stroke=0, fill=1)
        self.setFillColor(TEXT_GREEN)
        self.drawCentredString(pill_x + pill_w / 2, pill_y + 3.8, pill_txt)

        self.setFont("Helvetica", 7.6)
        self.setFillColor(colors.HexColor("#CBD5E1"))
        self.drawRightString(pill_x - 8, pill_y + 3.8, f"Issued {self.meta['issue_date']}")

        # Footer
        y = 26
        self.setStrokeColor(BORDER_LIGHT)
        self.setLineWidth(0.7)
        self.line(MARGIN_X, y + 12, PAGE_W - MARGIN_X, y + 12)
        line1 = "  |  ".join(p for p in (brk["brokerage"], brk["address"]) if p)
        line2 = "  ·  ".join(
            p for p in (f"{brk['name']} ({brk['title']})", brk["phone"], brk["email"]) if p
        )
        self.setFont("Helvetica-Bold", 7.2)
        self.setFillColor(BRAND_NAVY)
        self.drawString(MARGIN_X, y, line1)
        self.setFont("Helvetica", 7.1)
        self.setFillColor(TEXT_MUTED)
        self.drawString(MARGIN_X, y - 9.5, line2)
        self.setFont("Helvetica-Bold", 7.2)
        self.setFillColor(TEXT_SECONDARY)
        self.drawRightString(
            PAGE_W - MARGIN_X,
            y - 4,
            f"Confirmation of Property Insurance  ·  Page {page_num} of {total_pages}",
        )
        self.restoreState()


def _make_canvas_class(meta: dict[str, Any]):
    class BoundHomeBinderCanvas(_ExecutiveHomeBinderCanvas):
        pass

    BoundHomeBinderCanvas.meta = meta
    return BoundHomeBinderCanvas


# ─── ReportLab Document Builder ─────────────────────────────────────────────
def _make_styles() -> dict[str, ParagraphStyle]:
    return {
        "lbl_blue": ParagraphStyle("lb", fontName="Helvetica-Bold", fontSize=6.8, leading=9.0, textColor=BRAND_BLUE_DARK),
        "kpi_carrier": ParagraphStyle("kc", fontName="Helvetica-Bold", fontSize=10.4, leading=13.0, textColor=BRAND_NAVY),
        "kpi_policy": ParagraphStyle("kp", fontName="Helvetica-Bold", fontSize=11.4, leading=14.0, textColor=BRAND_BLUE_DARK),
        "kpi_date": ParagraphStyle("kd", fontName="Helvetica-Bold", fontSize=10.6, leading=13.2, textColor=BRAND_NAVY),
        "val": ParagraphStyle("v", fontName="Helvetica-Bold", fontSize=9.6, leading=12.2, textColor=TEXT_PRIMARY),
        "val_sm": ParagraphStyle("vs", fontName="Helvetica", fontSize=8.3, leading=10.8, textColor=TEXT_SECONDARY),
        "tbl_hdr": ParagraphStyle("th", fontName="Helvetica-Bold", fontSize=7.3, leading=9.5, textColor=WHITE),
        "tbl_hdr_c": ParagraphStyle("thc", fontName="Helvetica-Bold", fontSize=7.3, leading=9.5, textColor=WHITE, alignment=TA_CENTER),
        "tbl_hdr_r": ParagraphStyle("thr", fontName="Helvetica-Bold", fontSize=7.3, leading=9.5, textColor=WHITE, alignment=TA_RIGHT),
        "grp": ParagraphStyle("gr", fontName="Helvetica-Bold", fontSize=7.1, leading=9.2, textColor=BRAND_BLUE_DARK),
        "cell": ParagraphStyle("c", fontName="Helvetica", fontSize=8.1, leading=10.4, textColor=TEXT_PRIMARY),
        "cell_b": ParagraphStyle("cb", fontName="Helvetica-Bold", fontSize=8.1, leading=10.4, textColor=TEXT_PRIMARY),
        "cell_r_blue": ParagraphStyle("crb", fontName="Helvetica-Bold", fontSize=8.1, leading=10.4, textColor=BRAND_BLUE_DARK, alignment=TA_RIGHT),
        "cell_r": ParagraphStyle("cr", fontName="Helvetica", fontSize=8.0, leading=10.4, textColor=TEXT_SECONDARY, alignment=TA_RIGHT),
        "cell_r_muted": ParagraphStyle("crm", fontName="Helvetica", fontSize=7.8, leading=10.2, textColor=TEXT_MUTED, alignment=TA_RIGHT),
        "cell_green": ParagraphStyle("cg", fontName="Helvetica-Bold", fontSize=7.6, leading=9.8, textColor=TEXT_GREEN, alignment=TA_CENTER),
        "cell_muted": ParagraphStyle("cm", fontName="Helvetica", fontSize=7.6, leading=9.8, textColor=TEXT_MUTED, alignment=TA_CENTER),
        "sig_name": ParagraphStyle("sn", fontName="Times-BoldItalic", fontSize=15.5, leading=18.5, textColor=BRAND_NAVY),
        "sig_sub": ParagraphStyle("ss", fontName="Helvetica", fontSize=7.5, leading=10.0, textColor=TEXT_MUTED),
        "legal": ParagraphStyle("lg", fontName="Helvetica", fontSize=6.9, leading=9.5, textColor=TEXT_MUTED),
    }


def _build_mortgage_block(mortgages: list[dict[str, str]], st: dict[str, ParagraphStyle]) -> Table:
    if not mortgages:
        mort_none = Table(
            [[Paragraph("<b>MORTGAGEE / LOSS PAYEE:</b>  None recorded", st["val_sm"])]],
            colWidths=[CONTENT_W],
        )
        mort_none.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), BG_LIGHT),
            ("BOX", (0, 0), (-1, -1), 0.6, BORDER_LIGHT),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 6.0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6.0),
        ]))
        return mort_none

    hdr_right = "STANDARD MORTGAGE CLAUSE"
    ordinals = ("1ST MORTGAGEE", "2ND MORTGAGEE", "3RD MORTGAGEE", "4TH MORTGAGEE")

    if len(mortgages) == 1:
        m = mortgages[0]
        m_body: list = [
            Paragraph(_esc(m["name"]), ParagraphStyle("mn", parent=st["val"], fontSize=10.0, leading=12.6)),
        ]
        if m.get("address_line"):
            m_body.append(Paragraph(_esc(m["address_line"]), st["val_sm"]))
        mort_tbl = Table(
            [
                [
                    Paragraph("MORTGAGEE / LOSS PAYEE", ParagraphStyle("mh", fontName="Helvetica-Bold", fontSize=7.3, leading=9.4, textColor=WHITE)),
                    Paragraph(hdr_right, ParagraphStyle("mr", fontName="Helvetica-Bold", fontSize=6.9, leading=9.0, textColor=colors.HexColor("#7DD3FC"), alignment=TA_RIGHT)),
                ],
                [m_body, ""],
            ],
            colWidths=[CONTENT_W * 0.62, CONTENT_W * 0.38],
        )
        mort_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), BRAND_NAVY),
            ("SPAN", (0, 1), (1, 1)),
            ("BACKGROUND", (0, 1), (-1, 1), WHITE),
            ("BOX", (0, 0), (-1, -1), 0.7, BORDER_LIGHT),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, 0), 4.6),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 4.6),
            ("TOPPADDING", (0, 1), (-1, 1), 6.0),
            ("BOTTOMPADDING", (0, 1), (-1, 1), 6.0),
        ]))
        return mort_tbl

    # 2 or more mortgagees: render in clean 2-column rows
    table_rows: list[list[Any]] = [[
        Paragraph("MORTGAGEES / LOSS PAYEES", ParagraphStyle("mh2", fontName="Helvetica-Bold", fontSize=7.3, leading=9.4, textColor=WHITE)),
        Paragraph(hdr_right, ParagraphStyle("mr2", fontName="Helvetica-Bold", fontSize=6.9, leading=9.0, textColor=colors.HexColor("#7DD3FC"), alignment=TA_RIGHT)),
    ]]
    styles: list[tuple] = [
        ("BACKGROUND", (0, 0), (-1, 0), BRAND_NAVY),
        ("BOX", (0, 0), (-1, -1), 0.7, BORDER_LIGHT),
        ("VALIGN", (0, 1), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, 0), 4.6),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 4.6),
        ("TOPPADDING", (0, 1), (-1, -1), 5.5),
        ("BOTTOMPADDING", (0, 1), (-1, -1), 5.5),
    ]
    for pair_start in range(0, len(mortgages), 2):
        row_idx = len(table_rows)
        pair = mortgages[pair_start:pair_start + 2]
        cells: list[Any] = []
        for offset, m in enumerate(pair):
            m_idx = pair_start + offset
            ord_lbl = ordinals[m_idx] if m_idx < len(ordinals) else f"MORTGAGEE {m_idx + 1}"
            cell = [
                Paragraph(ord_lbl, st["lbl_blue"]),
                Spacer(1, 1.2),
                Paragraph(_esc(m["name"]), ParagraphStyle("mn2", parent=st["val"], fontSize=9.3, leading=11.6)),
            ]
            if m.get("address_line"):
                cell.append(Paragraph(_esc(m["address_line"]), st["val_sm"]))
            cells.append(cell)
        if len(cells) == 1:
            cells.append("")
        table_rows.append(cells)
        styles.append(("BACKGROUND", (0, row_idx), (-1, row_idx), WHITE))
        styles.append(("LINEBEFORE", (1, row_idx), (1, row_idx), 0.5, BORDER_LIGHT))
        if row_idx > 1:
            styles.append(("LINEABOVE", (0, row_idx), (-1, row_idx), 0.5, BORDER_LIGHT))

    return Table(table_rows, colWidths=[CONTENT_W * 0.50, CONTENT_W * 0.50], style=TableStyle(styles))


def _build_location_binder_page(
    data: dict[str, Any],
    loc: dict[str, Any],
    st: dict[str, ParagraphStyle],
) -> list:
    story: list = []
    brk = data["broker"]

    # 1. Pronounced 4-Column Policy Identity Bar
    policy_bar = Table(
        [[
            [
                Paragraph("INSURING COMPANY", st["lbl_blue"]),
                Spacer(1, 2),
                Paragraph(_esc(data["insurance_company"]), st["kpi_carrier"]),
            ],
            [
                Paragraph("POLICY / BINDER NUMBER", st["lbl_blue"]),
                Spacer(1, 2),
                Paragraph(_esc(data["policy_number"]), st["kpi_policy"]),
            ],
            [
                Paragraph("EFFECTIVE DATE", st["lbl_blue"]),
                Spacer(1, 2),
                Paragraph(_esc(data["effective_date"]), st["kpi_date"]),
            ],
            [
                Paragraph("EXPIRY DATE", st["lbl_blue"]),
                Spacer(1, 2),
                Paragraph(_esc(data["expiry_date"]), st["kpi_date"]),
            ],
        ]],
        colWidths=[CONTENT_W * 0.34, CONTENT_W * 0.26, CONTENT_W * 0.20, CONTENT_W * 0.20],
    )
    policy_bar.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), WHITE),
        ("BACKGROUND", (1, 0), (1, 0), BG_BLUE_TINT),
        ("BOX", (0, 0), (-1, -1), 0.9, BRAND_NAVY),
        ("LINEABOVE", (0, 0), (-1, 0), 2.5, BRAND_BLUE),
        ("LINEBEFORE", (1, 0), (-1, 0), 0.6, BORDER_LIGHT),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 6.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6.2),
    ]))
    story.append(policy_bar)
    story.append(Spacer(1, 6.5))

    # 2. Named Insured & Mailing Address
    insured_card = Table(
        [[
            [
                Paragraph("NAMED INSURED", st["lbl_blue"]),
                Spacer(1, 1.5),
                Paragraph(_esc(data["named_insured"]), ParagraphStyle("ni", parent=st["val"], fontSize=11.0, leading=13.5)),
            ],
            [
                Paragraph("MAILING ADDRESS", st["lbl_blue"]),
                Spacer(1, 1.5),
                Paragraph(
                    _esc(data["insured_address"]),
                    ParagraphStyle("na", parent=st["val"], fontName="Helvetica", fontSize=8.8, leading=11.5),
                ),
            ],
        ]],
        colWidths=[CONTENT_W * 0.45, CONTENT_W * 0.55],
    )
    insured_card.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BG_LIGHT),
        ("BOX", (0, 0), (-1, -1), 0.7, BORDER_LIGHT),
        ("LINEBEFORE", (1, 0), (1, 0), 0.5, BORDER_LIGHT),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 6.0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6.0),
    ]))
    story.append(insured_card)
    story.append(Spacer(1, 6.5))

    # 3. Insured Location Strip (Clean symmetrical border, no left blue bar)
    prop_strip = Table(
        [[
            [
                Paragraph("INSURED LOCATION (RISK ADDRESS)", st["lbl_blue"]),
                Spacer(1, 1.5),
                Paragraph(_esc(loc["risk_address"]), ParagraphStyle("ra", parent=st["val"], fontSize=10.0, leading=12.6)),
            ],
            [
                Paragraph("POLICY FORM", st["lbl_blue"]),
                Spacer(1, 1.5),
                Paragraph(_esc(loc["policy_form"]), ParagraphStyle("pf", parent=st["val"], fontSize=9.4, leading=12.0)),
            ],
            [
                Paragraph("OCCUPANCY", st["lbl_blue"]),
                Spacer(1, 1.5),
                Paragraph(_esc(loc["occupancy"]), ParagraphStyle("oc", parent=st["val"], fontSize=9.4, leading=12.0)),
            ],
        ]],
        colWidths=[CONTENT_W * 0.54, CONTENT_W * 0.25, CONTENT_W * 0.21],
    )
    prop_strip.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BG_BLUE_TINT),
        ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#A9D8EE")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 6.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6.2),
    ]))
    story.append(prop_strip)
    story.append(Spacer(1, 7.5))

    # 4. Unified Coverage & Endorsements Schedule (Navy #1B2430 header)
    total_rows = len(loc["coverages"]) + len(loc["endorsements"])
    row_pad_v = 2.8 if total_rows > 11 else 3.6

    sched_rows = [[
        Paragraph("SECTION / COVERAGE", st["tbl_hdr"]),
        Paragraph("STATUS", st["tbl_hdr_c"]),
        Paragraph("LIMIT", st["tbl_hdr_r"]),
        Paragraph("DEDUCTIBLE", st["tbl_hdr_r"]),
    ]]
    sched_styles: list[tuple] = [
        ("BACKGROUND", (0, 0), (-1, 0), BRAND_NAVY),
        ("BOX", (0, 0), (-1, -1), 0.7, BORDER_LIGHT),
        ("INNERGRID", (0, 1), (-1, -1), 0.4, BORDER_SUBTLE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8.5),
        ("TOPPADDING", (0, 0), (-1, 0), 4.8),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 4.8),
        ("TOPPADDING", (0, 1), (-1, -1), row_pad_v),
        ("BOTTOMPADDING", (0, 1), (-1, -1), row_pad_v),
    ]

    def add_group(title: str):
        r_idx = len(sched_rows)
        sched_rows.append([Paragraph(title, st["grp"]), "", "", ""])
        sched_styles.extend([
            ("SPAN", (0, r_idx), (-1, r_idx)),
            ("BACKGROUND", (0, r_idx), (-1, r_idx), BG_BLUE_TINT),
            ("TOPPADDING", (0, r_idx), (-1, r_idx), 3.4),
            ("BOTTOMPADDING", (0, r_idx), (-1, r_idx), 3.4),
        ])

    add_group("PROPERTY & LIABILITY COVERAGES")
    for cov in loc["coverages"]:
        r_idx = len(sched_rows)
        sched_rows.append([
            Paragraph(_esc(cov["name"]), st["cell_b"] if cov["included"] else st["cell"]),
            Paragraph("Included" if cov["included"] else "Not Included", st["cell_green"] if cov["included"] else st["cell_muted"]),
            Paragraph(_esc(cov["limit"]), st["cell_r_blue"] if cov["included"] else st["cell_r_muted"]),
            Paragraph(_esc(cov["deductible"]), st["cell_r"] if cov["included"] else st["cell_r_muted"]),
        ])
        sched_styles.append(("BACKGROUND", (0, r_idx), (-1, r_idx), WHITE if r_idx % 2 == 0 else BG_LIGHT))

    if loc["endorsements"]:
        add_group("WATER & PROPERTY ENDORSEMENTS")
        for end in loc["endorsements"]:
            r_idx = len(sched_rows)
            sched_rows.append([
                Paragraph(_esc(end["name"]), st["cell_b"]),
                Paragraph("Included", st["cell_green"]),
                Paragraph(_esc(end["limit"]), st["cell_r_blue"]),
                Paragraph(_esc(end["deductible"]), st["cell_r"]),
            ])
            sched_styles.append(("BACKGROUND", (0, r_idx), (-1, r_idx), WHITE if r_idx % 2 == 0 else BG_LIGHT))

    story.append(
        Table(
            sched_rows,
            colWidths=[CONTENT_W * 0.48, CONTENT_W * 0.14, CONTENT_W * 0.21, CONTENT_W * 0.17],
            style=TableStyle(sched_styles),
        )
    )
    story.append(Spacer(1, 7.5))

    # 5. Mortgagee / Loss Payee Box (Matching Navy #1B2430 header)
    story.append(_build_mortgage_block(loc.get("mortgages") or [], st))
    story.append(Spacer(1, 7.5))

    # 6. Authorized Representative + Date of Issue (Left) & Matching Navy Broker Card (Right)
    left_w = CONTENT_W * 0.54
    gap = 12
    card_w = CONTENT_W - left_w - gap

    left_sig = Table(
        [[[
            Paragraph("AUTHORIZED REPRESENTATIVE", st["lbl_blue"]),
            Spacer(1, 3),
            Paragraph(_esc(brk["name"]), st["sig_name"]),
            Table(
                [[""]],
                colWidths=[left_w - 22],
                style=TableStyle([
                    ("LINEABOVE", (0, 0), (-1, 0), 0.7, BRAND_NAVY),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]),
            ),
            Paragraph(f"<b>{_esc(brk['name'])}</b>  ·  {_esc(brk['title'])}", st["sig_sub"]),
            Spacer(1, 5),
            Paragraph(
                f"<font color='#6B7280'><b>DATE OF ISSUE:</b></font>  <b>{_esc(data['issue_date'])}</b>",
                ParagraphStyle("doi", fontName="Helvetica", fontSize=8.5, leading=10.8, textColor=BRAND_NAVY),
            ),
        ]]],
        colWidths=[left_w],
    )
    left_sig.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BG_LIGHT),
        ("BOX", (0, 0), (-1, -1), 0.6, BORDER_LIGHT),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 6.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6.2),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))

    card_items: list = [
        Paragraph(
            "YOUR INSURANCE BROKER",
            ParagraphStyle("bch", fontName="Helvetica-Bold", fontSize=6.8, leading=8.8, textColor=colors.HexColor("#7DD3FC"), spaceAfter=1.5),
        ),
        Paragraph(
            _esc(brk["name"]),
            ParagraphStyle("bcn", fontName="Helvetica-Bold", fontSize=10.8, leading=13.0, textColor=WHITE),
        ),
        Paragraph(
            _esc(brk["brokerage"]),
            ParagraphStyle("bcr", fontName="Helvetica", fontSize=7.4, leading=9.6, textColor=colors.HexColor("#CBD5E1"), spaceAfter=4),
        ),
    ]
    if brk["phone"]:
        card_items.append(
            Paragraph(
                f"<b>Direct:</b> {_esc(brk['phone'])}",
                ParagraphStyle("bci", fontName="Helvetica", fontSize=7.9, leading=10.6, textColor=WHITE),
            )
        )
    if brk["email"]:
        card_items.append(
            Paragraph(
                f"<b>Email:</b> {_esc(brk['email'])}",
                ParagraphStyle("bci2", fontName="Helvetica", fontSize=7.9, leading=10.6, textColor=WHITE),
            )
        )
    if brk["address"]:
        card_items.append(Spacer(1, 2))
        card_items.append(
            Paragraph(
                _esc(brk["address"]),
                ParagraphStyle("bca", fontName="Helvetica", fontSize=7.2, leading=9.4, textColor=colors.HexColor("#CBD5E1")),
            )
        )

    broker_card = Table([[card_items]], colWidths=[card_w])
    broker_card.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BRAND_NAVY),
        ("LINEABOVE", (0, 0), (-1, 0), 2.8, BRAND_BLUE),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 6.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6.2),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))

    sig_row = Table([[left_sig, "", broker_card]], colWidths=[left_w, gap, card_w])
    sig_row.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(sig_row)
    story.append(Spacer(1, 5.5))
    story.append(Paragraph(HOME_BINDER_LEGAL, st["legal"]))
    return story


def render_home_binder(data: dict[str, Any]) -> BytesIO:
    """Render one or more selected Home locations into an Executive Certificate Binder PDF stream."""
    locations = data.get("locations") or []
    if not locations:
        raise ValueError("At least one insured location is required to render a Home Binder.")
    styles = _make_styles()
    output = BytesIO()
    doc = SimpleDocTemplate(
        output,
        pagesize=letter,
        leftMargin=MARGIN_X,
        rightMargin=MARGIN_X,
        topMargin=85,
        bottomMargin=42,
        title=f"Home Insurance Binder - {data['policy_number']}",
    )
    story: list = []
    for idx, loc in enumerate(locations):
        if idx > 0:
            story.append(PageBreak())
        subtitle = _SUBTITLES_BY_TYPE.get(loc["policy_type"], "TEMPORARY PROPERTY INSURANCE BINDER")
        story.append(_LocationSubtitleMarker(subtitle))
        story.extend(_build_location_binder_page(data, loc, styles))

    meta = {
        "broker": data["broker"],
        "issue_date": data["issue_date"],
    }
    doc.build(story, canvasmaker=_make_canvas_class(meta))
    output.seek(0)
    return output


def _resolve_home_binder_category() -> models.DocumentCategory:
    configured = SettingsService.get("home_binder_category_name", default="HOME FORMS")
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
    raise PolicyRewriteQuoteError(
        "The home-binder document category is unavailable. Ask an administrator to configure it.", 409,
    )


def generate_home_binder(
    quote,
    location_keys: list[str],
    *,
    revision=None,
    saved_quote: bool = False,
    version: int | None = None,
):
    """Generate and persist an Executive Certificate Home Binder PDF for selected locations."""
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
            raise PolicyRewriteQuoteError("The saved policy or quote is no longer available.", 404)
        if version != quote.version:
            raise PolicyRewriteQuoteError(
                "The saved policy or quote changed. Reload the source and select locations again.", 409,
            )
    context = service.build_document_context(quote, revision, saved_quote=saved_quote)
    if context["contract_type"] != "home":
        raise PolicyRewriteQuoteError("Home binders are only available for Home contracts.", 422)
    if not location_keys or len(location_keys) != len(set(location_keys)):
        raise PolicyRewriteQuoteError("Select one or more distinct locations.", 422)

    locations = context["data"]["contract"]["locations"]
    by_key: dict[str, dict[str, Any]] = {}
    for asset, location in zip(context["assets"]["locations"], locations, strict=True):
        key = asset["key"]
        if not key or key in by_key:
            raise PolicyRewriteQuoteError(
                "The saved location identities are invalid. Correct the saved source before generating a binder.",
                409,
            )
        by_key[key] = location
    if any(key not in by_key for key in location_keys):
        raise PolicyRewriteQuoteError("Select locations from the chosen saved source.", 422)

    category = _resolve_home_binder_category()
    selected = [by_key[key] for key in location_keys]
    payload = build_home_binder_payload(context, selected)

    def _write_pdf(output_path: Path):
        stream = render_home_binder(payload)
        Path(output_path).write_bytes(stream.getvalue())

    return service.store_document(
        quote,
        context,
        name="Home Binder",
        category=category,
        render=_write_pdf,
        audit_changes={
            "document_kind": "home_binder",
            "location_keys": location_keys,
            "location_count": len(selected),
        },
    )

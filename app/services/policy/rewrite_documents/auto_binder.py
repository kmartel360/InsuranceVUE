"""Generate Executive Certificate Auto Insurance Binder PDFs (Confirmation of Insurance)."""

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
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

import models
from app.extensions import db
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.services.policy.rewrite_documents import service
from app.services.policy.rewrite_documents.auto_quote_proposal import (
    _esc,
    _fmt_date,
    _fmt_limit,
    _fmt_postal,
    _format_address,
    _to_float,
)
from app.utils.core.settings_service import SettingsService, app_now

# ─── Brand Palette (Executive Certificate — Uniform #1B2430 Navy) ───────────
BRAND_BLUE = colors.HexColor("#009DDC")
BRAND_BLUE_DARK = colors.HexColor("#007FB3")
BRAND_NAVY = colors.HexColor("#1B2430")
TEXT_PRIMARY = colors.HexColor("#1F2429")
TEXT_SECONDARY = colors.HexColor("#4B5563")
TEXT_MUTED = colors.HexColor("#6B7280")
BORDER_LIGHT = colors.HexColor("#D5DEE7")
BORDER_SUBTLE = colors.HexColor("#E8EDF2")
BG_LIGHT = colors.HexColor("#F5F7F9")
BG_BLUE_TINT = colors.HexColor("#EAF6FC")
BG_GREEN_TINT = colors.HexColor("#E6F6EE")
TEXT_GREEN = colors.HexColor("#0F7A54")
WHITE = colors.white

PAGE_W, PAGE_H = letter
MARGIN_X = 38
CONTENT_W = PAGE_W - 2 * MARGIN_X

LOGO_REVERSE_PATH = Path(__file__).with_name("assets") / "all-risks-logo-reverse.png"

BINDER_LEGAL = (
    "This Confirmation of Automobile Insurance serves as temporary proof of insurance coverage bound on the vehicle described "
    "above, effective at 12:01 a.m. standard time on the Effective Date shown, pending issuance of the formal policy documents "
    "by the insurer. Coverage is subject to all terms, conditions, limits, deductibles, and exclusions of the Ontario Automobile "
    "Policy (OAP 1) and applicable endorsements. This binder does not amend, extend, or alter the coverage afforded by the policy "
    "and is valid for 30 days from the Issue Date unless superseded earlier by the policy or cancelled in accordance with statutory conditions."
)

# Lender / dealership-relevant OPCF endorsements (excludes Accident Forgiveness & Minor Conviction Protection)
_BINDER_ENDORSEMENTS: tuple[tuple[str, str, str, str], ...] = (
    ("opcf_23a", "OPCF 23A", "Mortgage / Lienholder Endorsement", "bool"),
    ("opcf_5a", "OPCF 5A", "Permission to Rent or Lease", "bool"),
    ("opcf_43", "OPCF 43", "Removing Depreciation Deduction", "months"),
    ("loss_of_use", "OPCF 20", "Loss of Use (Rental Vehicle)", "limit"),
    ("opcf27", "OPCF 27", "Liability for Damage to Non-Owned Autos", "limit"),
    ("opcf_44", "OPCF 44R", "Family Protection Endorsement", "limit"),
    ("opcf48", "OPCF 48", "Offset Tort Deductibles", "bool"),
)

_FALLBACK_CATEGORIES = ("AUTO FORMS", "CERTIFICATE", "GENERAL FORMS", "General Documents")


# ─── Payload Normalization ──────────────────────────────────────────────────
def _cov_map(vehicle: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        c["coverage_code"]: c
        for c in (vehicle.get("coverages") or [])
        if isinstance(c, dict) and c.get("coverage_code")
    }


def _cov_included(cov: dict[str, Any] | None) -> bool:
    if not cov:
        return False
    if "state" in cov:
        return cov["state"] == "included"
    return not cov.get("is_waived", True)


def _format_deductible(value: Any) -> str:
    val = _to_float(value)
    if val is None:
        return "Included"
    return f"{_fmt_limit(val)} Deductible"


def _format_limit(value: Any) -> str:
    val = _to_float(value)
    if val is None:
        return "Included"
    return f"{_fmt_limit(val)} Limit"


def _build_vehicle_coverages(vehicle: dict[str, Any]) -> list[dict[str, Any]]:
    """Build dealership/lender-focused coverages (excludes Accident Benefits)."""
    cm = _cov_map(vehicle)
    rows: list[dict[str, Any]] = []

    # Third-Party Liability
    tpl = cm.get("tpl")
    tpl_inc = _cov_included(tpl) or tpl is None
    tpl_limit = _to_float((tpl or {}).get("limit_amount"))
    rows.append({
        "name": "Third-Party Liability (BI & PD)",
        "included": tpl_inc,
        "detail": (
            f"{_fmt_limit(tpl_limit)} Limit"
            if tpl_inc and tpl_limit is not None
            else ("Pending Confirmation" if tpl_inc else "Not Included")
        ),
    })

    # Direct Compensation – Property Damage (DCPD)
    dcpd = cm.get("dcpd")
    if dcpd and dcpd.get("state") == "excluded":
        rows.append({
            "name": "Direct Compensation – Property Damage (DCPD)",
            "included": False,
            "excluded_label": "Declined (OPCF 49)",
            "detail": "—",
        })
    else:
        dcpd_ded = (dcpd or {}).get("deductible")
        rows.append({
            "name": "Direct Compensation – Property Damage (DCPD)",
            "included": True,
            "detail": _format_deductible(dcpd_ded if dcpd_ded is not None else 0),
        })

    # Uninsured Automobile
    rows.append({
        "name": "Uninsured Automobile",
        "included": True,
        "detail": "Statutory",
    })

    # Physical Damage: All Perils vs. Collision / Comprehensive / Specified Perils
    ap = cm.get("all_perils")
    coll = cm.get("collision")
    comp = cm.get("comprehensive")
    spec = cm.get("specified_perils")

    if _cov_included(ap):
        rows.append({
            "name": "All Perils",
            "included": True,
            "detail": _format_deductible(ap.get("deductible")),
        })
        rows.append({
            "name": "Collision or Upset",
            "included": False,
            "excluded_label": "Included in All Perils",
            "detail": "—",
        })
        rows.append({
            "name": "Comprehensive",
            "included": False,
            "excluded_label": "Included in All Perils",
            "detail": "—",
        })
    else:
        if _cov_included(coll):
            rows.append({
                "name": "Collision or Upset",
                "included": True,
                "detail": _format_deductible(coll.get("deductible")),
            })
        else:
            rows.append({
                "name": "Collision or Upset",
                "included": False,
                "excluded_label": "Not Included",
                "detail": "—",
            })

        if _cov_included(comp):
            rows.append({
                "name": "Comprehensive",
                "included": True,
                "detail": _format_deductible(comp.get("deductible")),
            })
        elif _cov_included(spec):
            rows.append({
                "name": "Specified Perils",
                "included": True,
                "detail": _format_deductible(spec.get("deductible")),
            })
        else:
            rows.append({
                "name": "Comprehensive",
                "included": False,
                "excluded_label": "Not Included",
                "detail": "—",
            })

    return rows


def _build_vehicle_endorsements(vehicle: dict[str, Any]) -> list[dict[str, str]]:
    """Build lender/dealership-relevant OPCF endorsements (excludes AF & MCP)."""
    cm = _cov_map(vehicle)
    rows: list[dict[str, str]] = []
    for cov_code, opcf_code, label, kind in _BINDER_ENDORSEMENTS:
        cov = cm.get(cov_code)
        if not _cov_included(cov):
            continue
        if kind == "limit":
            detail = _format_limit(cov.get("limit_amount"))
        elif kind == "months":
            raw_notes = str(cov.get("notes") or "").strip()
            if raw_notes and raw_notes.isdigit():
                detail = f"{int(raw_notes)} Months"
            elif raw_notes and not raw_notes.startswith("{"):
                detail = raw_notes
            else:
                detail = "Included"
        else:
            detail = "Included"
        rows.append({"code": opcf_code, "label": label, "detail": detail})

    if (cm.get("dcpd") or {}).get("state") == "excluded":
        rows.append({
            "code": "OPCF 49",
            "label": "Agreement Not to Recover for Loss or Damage (DCPD Waived)",
            "detail": "Included",
        })
    return rows


def _build_lienholder(vehicle: dict[str, Any]) -> dict[str, str] | None:
    name = (vehicle.get("lienholder_name") or "").strip()
    if not name:
        return None
    addr1 = str(vehicle.get("lienholder_address1") or vehicle.get("lienholder_address") or "").strip()
    addr2 = str(vehicle.get("lienholder_address2") or "").strip()
    street = ", ".join(p for p in (addr1, addr2) if p)
    city = (vehicle.get("lienholder_city") or "").strip()
    prov = (vehicle.get("lienholder_province") or "").strip().upper()
    postal = _fmt_postal(vehicle.get("lienholder_postal") or vehicle.get("lienholder_postal_code"))
    prov_post = " ".join(p for p in (prov, postal) if p)
    city_prov_postal = ", ".join(p for p in (city, prov_post) if p)
    address_line = ", ".join(p for p in (street, city_prov_postal) if p)
    return {"name": name, "address_line": address_line}


def build_auto_binder_payload(
    context: dict[str, Any],
    vehicles: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build normalized binder payload from rewrite build_document_context + selected vehicles."""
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

    vehicle_records: list[dict[str, Any]] = []
    for vehicle in vehicles:
        ymm = (vehicle.get("year_make_model") or "").strip() or " ".join(
            str(vehicle[k]).strip() for k in ("year", "make", "model") if vehicle.get(k) not in (None, "")
        )
        vin = (vehicle.get("vin") or "").strip() or "Pending Confirmation"
        ownership_raw = (vehicle.get("ownership") or "owned").strip().lower()
        ownership_label = {
            "owned": "Owned",
            "financed": "Financed",
            "leased": "Leased",
        }.get(ownership_raw, ownership_raw.title())

        vehicle_records.append({
            "year_make_model": ymm or "Vehicle Pending",
            "vin": vin,
            "ownership": ownership_label,
            "coverages": _build_vehicle_coverages(vehicle),
            "endorsements": _build_vehicle_endorsements(vehicle),
            "lienholder": _build_lienholder(vehicle),
        })

    return {
        "policy_number": (policy.get("policy_number") or "").strip() or "Pending Issuance",
        "insurance_company": (company.get("name") or "").strip() or "Insurer TBD",
        "effective_date": _fmt_date(policy.get("effective_date")),
        "expiry_date": _fmt_date(policy.get("expiry_date")),
        "issue_date": _fmt_date(issue_date_raw),
        "named_insured": (policy.get("named_insureds_display") or "").strip() or "Valued Client",
        "insured_address": mailing_addr,
        "broker": broker,
        "vehicles": vehicle_records,
    }


# ─── Two-Pass Canvas (Executive Navy Header & Footer on Every Page) ─────────
class _ExecutiveBinderCanvas(pdfcanvas.Canvas):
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
        brk = self.meta["broker"]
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
        self.drawRightString(PAGE_W - MARGIN_X, PAGE_H - 41, "TEMPORARY AUTOMOBILE INSURANCE BINDER (ONTARIO OAP 1)")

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
        line2 = "  ·  ".join(p for p in (f"{brk['name']} ({brk['title']})", brk["phone"], brk["email"]) if p)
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
            f"Confirmation of Automobile Insurance  ·  Page {page_num} of {total_pages}",
        )
        self.restoreState()


def _make_canvas_class(meta: dict[str, Any]):
    class BoundBinderCanvas(_ExecutiveBinderCanvas):
        pass

    BoundBinderCanvas.meta = meta
    return BoundBinderCanvas


# ─── ReportLab Document Builder ─────────────────────────────────────────────
def _make_styles() -> dict[str, ParagraphStyle]:
    return {
        "lbl_blue": ParagraphStyle("lb", fontName="Helvetica-Bold", fontSize=6.8, leading=9.0, textColor=BRAND_BLUE_DARK),
        "lbl": ParagraphStyle("l", fontName="Helvetica-Bold", fontSize=6.8, leading=9.0, textColor=TEXT_MUTED),
        "kpi_carrier": ParagraphStyle("kc", fontName="Helvetica-Bold", fontSize=10.4, leading=13.0, textColor=BRAND_NAVY),
        "kpi_policy": ParagraphStyle("kp", fontName="Helvetica-Bold", fontSize=11.4, leading=14.0, textColor=BRAND_BLUE_DARK),
        "kpi_date": ParagraphStyle("kd", fontName="Helvetica-Bold", fontSize=10.6, leading=13.2, textColor=BRAND_NAVY),
        "val": ParagraphStyle("v", fontName="Helvetica-Bold", fontSize=9.6, leading=12.2, textColor=TEXT_PRIMARY),
        "val_sm": ParagraphStyle("vs", fontName="Helvetica", fontSize=8.3, leading=10.8, textColor=TEXT_SECONDARY),
        "val_vin": ParagraphStyle("vv", fontName="Helvetica-Bold", fontSize=10.2, leading=13.0, textColor=BRAND_NAVY),
        "tbl_hdr": ParagraphStyle("th", fontName="Helvetica-Bold", fontSize=7.3, leading=9.5, textColor=WHITE),
        "tbl_hdr_c": ParagraphStyle("thc", fontName="Helvetica-Bold", fontSize=7.3, leading=9.5, textColor=WHITE, alignment=TA_CENTER),
        "tbl_hdr_r": ParagraphStyle("thr", fontName="Helvetica-Bold", fontSize=7.3, leading=9.5, textColor=WHITE, alignment=TA_RIGHT),
        "grp": ParagraphStyle("gr", fontName="Helvetica-Bold", fontSize=7.1, leading=9.2, textColor=BRAND_BLUE_DARK),
        "cell": ParagraphStyle("c", fontName="Helvetica", fontSize=8.1, leading=10.5, textColor=TEXT_PRIMARY),
        "cell_b": ParagraphStyle("cb", fontName="Helvetica-Bold", fontSize=8.1, leading=10.5, textColor=TEXT_PRIMARY),
        "cell_r_blue": ParagraphStyle("crb", fontName="Helvetica-Bold", fontSize=8.1, leading=10.5, textColor=BRAND_BLUE_DARK, alignment=TA_RIGHT),
        "cell_r_muted": ParagraphStyle("crm", fontName="Helvetica", fontSize=7.8, leading=10.2, textColor=TEXT_MUTED, alignment=TA_RIGHT),
        "cell_green": ParagraphStyle("cg", fontName="Helvetica-Bold", fontSize=7.6, leading=9.8, textColor=TEXT_GREEN, alignment=TA_CENTER),
        "cell_muted": ParagraphStyle("cm", fontName="Helvetica", fontSize=7.6, leading=9.8, textColor=TEXT_MUTED, alignment=TA_CENTER),
        "sig_name": ParagraphStyle("sn", fontName="Times-BoldItalic", fontSize=15.5, leading=18.5, textColor=BRAND_NAVY),
        "sig_sub": ParagraphStyle("ss", fontName="Helvetica", fontSize=7.5, leading=10.0, textColor=TEXT_MUTED),
        "legal": ParagraphStyle("lg", fontName="Helvetica", fontSize=6.9, leading=9.6, textColor=TEXT_MUTED),
    }


def _build_vehicle_binder_page(
    data: dict[str, Any],
    veh: dict[str, Any],
    st: dict[str, ParagraphStyle],
) -> list:
    story: list = []
    brk = data["broker"]
    lh = veh.get("lienholder")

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
        ("TOPPADDING", (0, 0), (-1, -1), 6.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6.5),
    ]))
    story.append(policy_bar)
    story.append(Spacer(1, 7))

    # 2. Named Insured & Mailing Address
    insured_card = Table(
        [[
            [
                Paragraph("NAMED INSURED", st["lbl_blue"]),
                Spacer(1, 1.5),
                Paragraph(_esc(data["named_insured"]), ParagraphStyle("ni", parent=st["val"], fontSize=11.2, leading=13.8)),
            ],
            [
                Paragraph("MAILING ADDRESS", st["lbl_blue"]),
                Spacer(1, 1.5),
                Paragraph(
                    _esc(data["insured_address"] or "On file with broker"),
                    ParagraphStyle("na", parent=st["val"], fontName="Helvetica", fontSize=8.9, leading=11.6),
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
        ("TOPPADDING", (0, 0), (-1, -1), 6.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6.5),
    ]))
    story.append(insured_card)
    story.append(Spacer(1, 7))

    # 3. Insured Vehicle Strip (Clean symmetrical border, no left blue bar, Helvetica-Bold VIN)
    veh_strip = Table(
        [[
            [
                Paragraph("INSURED VEHICLE (YEAR / MAKE / MODEL)", st["lbl_blue"]),
                Spacer(1, 1.5),
                Paragraph(_esc(veh["year_make_model"]), ParagraphStyle("ev", parent=st["val"], fontSize=10.2, leading=13.0)),
            ],
            [
                Paragraph("VEHICLE IDENTIFICATION NUMBER (VIN)", st["lbl_blue"]),
                Spacer(1, 1.5),
                Paragraph(_esc(veh["vin"]), st["val_vin"]),
            ],
            [
                Paragraph("OWNERSHIP", st["lbl_blue"]),
                Spacer(1, 1.5),
                Paragraph(_esc(veh["ownership"]), ParagraphStyle("eo", parent=st["val"], fontSize=9.6)),
            ],
        ]],
        colWidths=[CONTENT_W * 0.49, CONTENT_W * 0.36, CONTENT_W * 0.15],
    )
    veh_strip.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BG_BLUE_TINT),
        ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#A9D8EE")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 6.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6.5),
    ]))
    story.append(veh_strip)
    story.append(Spacer(1, 8))

    # 4. Unified Coverage & Endorsements Schedule (Navy #1B2430 header)
    total_rows = len(veh["coverages"]) + len(veh["endorsements"])
    row_pad_v = 3.2 if total_rows > 11 else 3.8

    sched_rows = [[
        Paragraph("SECTION / COVERAGE", st["tbl_hdr"]),
        Paragraph("STATUS", st["tbl_hdr_c"]),
        Paragraph("LIMIT / DEDUCTIBLE / TERM", st["tbl_hdr_r"]),
    ]]
    sched_styles: list[tuple] = [
        ("BACKGROUND", (0, 0), (-1, 0), BRAND_NAVY),
        ("BOX", (0, 0), (-1, -1), 0.7, BORDER_LIGHT),
        ("INNERGRID", (0, 1), (-1, -1), 0.4, BORDER_SUBTLE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8.5),
        ("TOPPADDING", (0, 0), (-1, 0), 5.0),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 5.0),
        ("TOPPADDING", (0, 1), (-1, -1), row_pad_v),
        ("BOTTOMPADDING", (0, 1), (-1, -1), row_pad_v),
    ]

    def add_group(title: str):
        idx = len(sched_rows)
        sched_rows.append([Paragraph(title, st["grp"]), "", ""])
        sched_styles.extend([
            ("SPAN", (0, idx), (-1, idx)),
            ("BACKGROUND", (0, idx), (-1, idx), BG_BLUE_TINT),
            ("TOPPADDING", (0, idx), (-1, idx), 3.6),
            ("BOTTOMPADDING", (0, idx), (-1, idx), 3.6),
        ])

    add_group("AUTOMOBILE COVERAGES (ONTARIO OAP 1)")
    for cov in veh["coverages"]:
        idx = len(sched_rows)
        status_label = "Included" if cov["included"] else (cov.get("excluded_label") or "Not Included")
        sched_rows.append([
            Paragraph(_esc(cov["name"]), st["cell_b"] if cov["included"] else st["cell"]),
            Paragraph(status_label, st["cell_green"] if cov["included"] else st["cell_muted"]),
            Paragraph(_esc(cov["detail"]), st["cell_r_blue"] if cov["included"] else st["cell_r_muted"]),
        ])
        sched_styles.append(("BACKGROUND", (0, idx), (-1, idx), WHITE if idx % 2 == 0 else BG_LIGHT))

    if veh["endorsements"]:
        add_group("APPLICABLE ENDORSEMENTS (OPCF)")
        for end in veh["endorsements"]:
            idx = len(sched_rows)
            sched_rows.append([
                Paragraph(f"<b>{_esc(end['code'])}</b>  —  {_esc(end['label'])}", st["cell"]),
                Paragraph("Included", st["cell_green"]),
                Paragraph(_esc(end["detail"]), st["cell_r_blue"]),
            ])
            sched_styles.append(("BACKGROUND", (0, idx), (-1, idx), WHITE if idx % 2 == 0 else BG_LIGHT))

    story.append(
        Table(sched_rows, colWidths=[CONTENT_W * 0.56, CONTENT_W * 0.16, CONTENT_W * 0.28], style=TableStyle(sched_styles))
    )
    story.append(Spacer(1, 8))

    # 5. Loss Payee / Lienholder / Lessor Box (Matching Navy #1B2430 header)
    if lh:
        included_opcf = {e["code"] for e in veh.get("endorsements") or []}
        if veh["ownership"].lower() == "leased":
            lh_hdr_right = "OPCF 5A APPLICABLE" if "OPCF 5A" in included_opcf else "LESSOR ON FILE"
        else:
            lh_hdr_right = "OPCF 23A APPLICABLE" if "OPCF 23A" in included_opcf else "LOSS PAYEE ON FILE"
        lh_body: list = [
            Paragraph(_esc(lh["name"]), ParagraphStyle("lcn", parent=st["val"], fontSize=10.0, leading=12.8)),
        ]
        if lh["address_line"]:
            lh_body.append(Paragraph(_esc(lh["address_line"]), st["val_sm"]))
        lh_cert = Table(
            [
                [
                    Paragraph("LOSS PAYEE / LIENHOLDER / LESSOR", ParagraphStyle("lch", fontName="Helvetica-Bold", fontSize=7.3, leading=9.4, textColor=WHITE)),
                    Paragraph(lh_hdr_right, ParagraphStyle("lcr", fontName="Helvetica-Bold", fontSize=6.9, leading=9.0, textColor=colors.HexColor("#7DD3FC"), alignment=TA_RIGHT)),
                ],
                [lh_body, ""],
            ],
            colWidths=[CONTENT_W * 0.65, CONTENT_W * 0.35],
        )
        lh_cert.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), BRAND_NAVY),
            ("SPAN", (0, 1), (1, 1)),
            ("BACKGROUND", (0, 1), (-1, 1), WHITE),
            ("BOX", (0, 0), (-1, -1), 0.7, BORDER_LIGHT),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, 0), 4.8),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 4.8),
            ("TOPPADDING", (0, 1), (-1, 1), 6.5),
            ("BOTTOMPADDING", (0, 1), (-1, 1), 6.5),
        ]))
        story.append(lh_cert)
    else:
        none_txt = (
            "Pending confirmation"
            if veh["ownership"].lower() in ("financed", "leased")
            else "None recorded (Vehicle Owned Outright)"
        )
        lh_none = Table(
            [[Paragraph(f"<b>LIENHOLDER / LESSOR:</b>  {none_txt}", st["val_sm"])]],
            colWidths=[CONTENT_W],
        )
        lh_none.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), BG_LIGHT),
            ("BOX", (0, 0), (-1, -1), 0.6, BORDER_LIGHT),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 6.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6.5),
        ]))
        story.append(lh_none)

    story.append(Spacer(1, 8))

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
        ("TOPPADDING", (0, 0), (-1, -1), 6.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6.5),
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
        ("TOPPADDING", (0, 0), (-1, -1), 6.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6.5),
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
    story.append(Spacer(1, 6))
    story.append(Paragraph(BINDER_LEGAL, st["legal"]))
    return story


def render_auto_binder(data: dict[str, Any]) -> BytesIO:
    """Render one or more selected Auto vehicles into an Executive Certificate Binder PDF stream."""
    vehicles = data.get("vehicles") or []
    if not vehicles:
        raise ValueError("At least one vehicle is required to render an Auto Binder.")
    styles = _make_styles()
    output = BytesIO()
    doc = SimpleDocTemplate(
        output,
        pagesize=letter,
        leftMargin=MARGIN_X,
        rightMargin=MARGIN_X,
        topMargin=85,
        bottomMargin=42,
        title=f"Auto Insurance Binder - {data['policy_number']}",
    )
    story: list = []
    for idx, vehicle in enumerate(vehicles):
        if idx > 0:
            story.append(PageBreak())
        story.extend(_build_vehicle_binder_page(data, vehicle, styles))

    doc.build(story, canvasmaker=_make_canvas_class(data))
    output.seek(0)
    return output


def _resolve_binder_category() -> models.DocumentCategory:
    configured = SettingsService.get("auto_binder_category_name", default="AUTO FORMS")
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
        "The auto-binder document category is unavailable. Ask an administrator to configure it.", 409,
    )


def generate_auto_binder(
    quote,
    vehicle_keys: list[str],
    *,
    revision=None,
    saved_quote: bool = False,
    version: int | None = None,
):
    """Generate and persist an Executive Certificate Auto Binder PDF for selected vehicles."""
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
                "The saved policy or quote changed. Reload the source and select vehicles again.", 409,
            )
    context = service.build_document_context(quote, revision, saved_quote=saved_quote)
    if context["contract_type"] != "auto":
        raise PolicyRewriteQuoteError("Auto binders are only available for Auto contracts.", 422)
    if not vehicle_keys or len(vehicle_keys) != len(set(vehicle_keys)):
        raise PolicyRewriteQuoteError("Select one or more distinct vehicles.", 422)

    vehicles = context["data"]["contract"]["vehicles"]
    by_key: dict[str, dict[str, Any]] = {}
    for asset, vehicle in zip(context["assets"]["vehicles"], vehicles, strict=True):
        key = asset["key"]
        if not key or key in by_key:
            raise PolicyRewriteQuoteError(
                "The saved vehicle identities are invalid. Correct the saved source before generating a binder.",
                409,
            )
        by_key[key] = vehicle
    if any(key not in by_key for key in vehicle_keys):
        raise PolicyRewriteQuoteError("Select vehicles from the chosen saved source.", 422)

    category = _resolve_binder_category()
    selected = [by_key[key] for key in vehicle_keys]
    payload = build_auto_binder_payload(context, selected)

    def _write_pdf(output_path: Path):
        stream = render_auto_binder(payload)
        Path(output_path).write_bytes(stream.getvalue())

    return service.store_document(
        quote,
        context,
        name="Auto Binder",
        category=category,
        render=_write_pdf,
        audit_changes={
            "document_kind": "auto_binder",
            "vehicle_keys": vehicle_keys,
            "vehicle_count": len(selected),
        },
    )

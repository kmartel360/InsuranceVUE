"""Landscape Monthly Producer Commission Statement PDF generator.

Builds a broker-facing monthly commission statement for a single payment month
(covering the prior calendar month's confirmed business plus manual payment-month
adjustments), including YoY prior-month comparison, category & insurer summaries,
FY-to-date totals, and an itemized ledger sorted alphabetically by Last, First
(entity name for commercial accounts).
"""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO
from typing import Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen import canvas as pdfcanvas
from reportlab.platypus import (
    HRFlowable,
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
from app.services.policy.rewrite_analytics import (
    _agent_name,
    _amount,
    _fiscal_transactions,
    adjustment_totals,
    earnings_month_detail,
)

# ─── Palette ("The Trusted Brokerage Desk") ─────────────────────────────────
NAVY_900 = colors.HexColor("#152638")
NAVY_700 = colors.HexColor("#2A3E54")
NAVY_400 = colors.HexColor("#687A8F")
INK_900 = colors.HexColor("#111827")
INK_700 = colors.HexColor("#374151")
INK_500 = colors.HexColor("#6B7280")
INK_400 = colors.HexColor("#9CA3AF")
BORDER = colors.HexColor("#E5E7EB")
BORDER_SOFT = colors.HexColor("#F1F5F9")
BG_SUBTLE = colors.HexColor("#F9FAFB")
BG_NAVY_TINT = colors.HexColor("#EEF2F6")
EMERALD_700 = colors.HexColor("#047857")
SKY_700 = colors.HexColor("#0369A1")
AMBER_700 = colors.HexColor("#B45309")
VIOLET_700 = colors.HexColor("#6D28D9")
RED_600 = colors.HexColor("#DC2626")
WHITE = colors.white

PAGE_W, PAGE_H = landscape(letter)  # 792 x 612 pt
MARGIN_X = 32
MARGIN_TOP = 48
MARGIN_BOTTOM = 40
# SimpleDocTemplate adds 6pt left/right internal frame padding by default
CONTENT_W = PAGE_W - 2 * MARGIN_X - 12  # 716 pt


# ─── Formatting Helpers ──────────────────────────────────────────────────────
def _esc(value: Any) -> str:
    if value is None:
        return ""
    return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _fmt_money(value: float | Decimal | int | None) -> str:
    if value is None:
        return "—"
    num = float(value)
    if num < 0:
        return f"-${abs(num):,.2f}"
    return f"${num:,.2f}"


def _fmt_signed(value: float | Decimal | int | None) -> str:
    if value is None:
        return "—"
    num = float(value)
    if num > 0:
        return f"+${num:,.2f}"
    if num < 0:
        return f"-${abs(num):,.2f}"
    return "$0.00"


def _fmt_month_label(ym: str) -> str:
    try:
        dt = datetime.strptime(ym, "%Y-%m")
        return dt.strftime("%B %Y")
    except ValueError:
        return ym


def _fmt_month_short(ym: str) -> str:
    try:
        dt = datetime.strptime(ym, "%Y-%m")
        return dt.strftime("%b %Y")
    except ValueError:
        return ym


def _fmt_rate(rate: float | None) -> str:
    if rate is None:
        return "—"
    pct = rate * 100.0 if rate <= 1.0 else rate
    return f"{pct:.1f}%"


def _safe_slug(text: str | None) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", (text or "Producer").strip()).strip("_")
    return cleaned[:40] or "Producer"


def _type_color_hex(tx_type: str | None) -> str:
    code = (tx_type or "").upper()
    if code == "NBS":
        return "#047857"
    if code == "RWL":
        return "#0369A1"
    if code.startswith("PCH"):
        return "#B45309"
    if code.startswith("XLC") or code == "ADJ":
        return "#DC2626"
    return "#374151"


# ─── Data Aggregator ─────────────────────────────────────────────────────────
def build_commission_statement_data(
    writing_user_id: int,
    payment_month: str,
    *,
    generated_on: date | None = None,
) -> dict[str, Any]:
    """Assemble all data needed for a landscape Monthly Commission Statement PDF."""
    year, month = map(int, payment_month.split("-"))
    gen_date = generated_on or date.today()

    detail = earnings_month_detail(writing_user_id, payment_month)
    transactions = detail["transactions"]
    adjustments = detail["adjustments"]

    # Prior year same payment month (Card #3 YoY comparison)
    prior_payment_month = f"{year - 1}-{month:02d}"
    prior_detail = earnings_month_detail(writing_user_id, prior_payment_month)
    prior_total = float(prior_detail["total_commission"])
    current_total = float(detail["total_commission"])
    has_prior = prior_total != 0.0 or len(prior_detail["transactions"]) > 0 or len(prior_detail["adjustments"]) > 0
    yoy_delta = round(current_total - prior_total, 2) if has_prior else None
    yoy_pct = round(((current_total - prior_total) / abs(prior_total)) * 100.0, 1) if (has_prior and prior_total != 0.0) else None

    # Producer / brokerage / branch metadata
    agent = db.session.get(models.User, writing_user_id)
    agent_name = _agent_name(agent) or "Producer"
    brokerage = db.session.get(models.Brokerage, agent.brokerage_id) if agent and agent.brokerage_id else None
    branch = db.session.get(models.Branch, agent.branch_id) if agent and agent.branch_id else None

    # Category summary & insurer summary
    cat_defs = [
        ("nbs", "New Business (NBS)"),
        ("rwl", "Renewals (RWL)"),
        ("pch", "Policy Changes (PCH / PCH_REV)"),
        ("xlc", "Cancellations & Returns (XLC / ADJ)"),
    ]
    categories = {
        key: {"label": label, "count": 0, "premium": Decimal("0"), "gross_commission": Decimal("0"), "commission": Decimal("0")}
        for key, label in cat_defs
    }
    by_company: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"count": 0, "premium": Decimal("0"), "gross_commission": Decimal("0"), "commission": Decimal("0")}
    )

    total_premium = Decimal("0")
    total_gross = Decimal("0")
    new_biz_comm = Decimal("0")
    renewal_comm = Decimal("0")
    reconciled_count = 0

    for row in transactions:
        prem = _amount(row.get("premium"))
        gross = _amount(row.get("gross_commission"))
        comm = _amount(row.get("commission"))
        tx_type = str(row.get("transaction_type") or "").upper()

        total_premium += prem
        total_gross += gross
        if row.get("is_renewal"):
            renewal_comm += comm
        else:
            new_biz_comm += comm
        if row.get("reconciled"):
            reconciled_count += 1

        if tx_type == "NBS":
            cat_key = "nbs"
        elif tx_type == "RWL":
            cat_key = "rwl"
        elif tx_type.startswith("PCH"):
            cat_key = "pch"
        else:
            cat_key = "xlc"
        categories[cat_key]["count"] += 1
        categories[cat_key]["premium"] += prem
        categories[cat_key]["gross_commission"] += gross
        categories[cat_key]["commission"] += comm

        comp_name = row.get("company_name") or "Unassigned"
        by_company[comp_name]["count"] += 1
        by_company[comp_name]["premium"] += prem
        by_company[comp_name]["gross_commission"] += gross
        by_company[comp_name]["commission"] += comm

    sorted_companies = sorted(
        (
            {
                "name": name,
                "count": vals["count"],
                "premium": round(float(vals["premium"]), 2),
                "gross_commission": round(float(vals["gross_commission"]), 2),
                "commission": round(float(vals["commission"]), 2),
            }
            for name, vals in by_company.items()
        ),
        key=lambda r: r["commission"],
        reverse=True,
    )
    if len(sorted_companies) > 5:
        top_companies = sorted_companies[:4]
        rest = sorted_companies[4:]
        top_companies.append(
            {
                "name": f"Other ({len(rest)} insurers)",
                "count": sum(r["count"] for r in rest),
                "premium": round(sum(r["premium"] for r in rest), 2),
                "gross_commission": round(sum(r["gross_commission"] for r in rest), 2),
                "commission": round(sum(r["commission"] for r in rest), 2),
                "is_other": True,
            }
        )
    else:
        top_companies = sorted_companies

    # FY-to-Date summary (Jan..payment_month of `year`, covering Dec (year-1)..statement_month)
    ytd_payment_months = [f"{year}-{m:02d}" for m in range(1, month + 1)]
    ytd_statement_months = {f"{year - 1}-12"} | {f"{year}-{m:02d}" for m in range(1, month)}
    ytd_rows = _fiscal_transactions(writing_user_id, ytd_statement_months)
    ytd_new_biz = sum((_amount(r["commission"]) for r in ytd_rows if not r["is_renewal"]), Decimal("0"))
    ytd_renewal = sum((_amount(r["commission"]) for r in ytd_rows if r["is_renewal"]), Decimal("0"))
    ytd_adj_map = adjustment_totals(ytd_payment_months)
    ytd_adj = sum(ytd_adj_map.values(), Decimal("0"))
    ytd_total = ytd_new_biz + ytd_renewal + ytd_adj

    tx_comm_total = Decimal(str(detail["transaction_commission"]))
    nb_pct = round((float(new_biz_comm) / float(tx_comm_total)) * 100.0, 1) if tx_comm_total != 0 else 0.0
    rwl_pct = round((float(renewal_comm) / float(tx_comm_total)) * 100.0, 1) if tx_comm_total != 0 else 0.0
    eff_net_rate = round((float(tx_comm_total) / float(total_premium)) * 100.0, 2) if total_premium > 0 else 0.0

    return {
        "payment_month": payment_month,
        "payment_month_label": _fmt_month_label(payment_month),
        "statement_month": detail["statement_month"],
        "statement_month_label": _fmt_month_label(detail["statement_month"]),
        "fiscal_year": year,
        "generated_on": gen_date.isoformat(),
        "producer": {
            "id": writing_user_id,
            "name": agent_name,
            "brokerage_name": brokerage.name if brokerage else None,
            "branch_name": branch.name if branch else None,
        },
        "summary": {
            "total_commission": round(current_total, 2),
            "transaction_commission": round(float(detail["transaction_commission"]), 2),
            "adjustment": round(float(detail["adjustment"]), 2),
            "new_business": round(float(new_biz_comm), 2),
            "renewal": round(float(renewal_comm), 2),
            "new_business_pct": nb_pct,
            "renewal_pct": rwl_pct,
            "total_premium": round(float(total_premium), 2),
            "total_gross_commission": round(float(total_gross), 2),
            "effective_net_rate": eff_net_rate,
            "transaction_count": len(transactions),
            "reconciled_count": reconciled_count,
            "carrier_count": len(by_company),
            "prior_payment_month": prior_payment_month,
            "prior_month_short": _fmt_month_short(prior_payment_month),
            "has_prior": has_prior,
            "prior_total": round(prior_total, 2),
            "yoy_delta": yoy_delta,
            "yoy_pct": yoy_pct,
        },
        "categories": [
            {
                "label": c["label"],
                "count": c["count"],
                "premium": round(float(c["premium"]), 2),
                "gross_commission": round(float(c["gross_commission"]), 2),
                "commission": round(float(c["commission"]), 2),
            }
            for c in categories.values()
        ],
        "companies_summary": top_companies,
        "adjustments": adjustments,
        "ytd": {
            "fiscal_year": year,
            "months_count": month,
            "period_label": f"Paid Jan {year} – {_fmt_month_short(payment_month)} (Statements Dec {year - 1} – {_fmt_month_short(detail['statement_month'])})",
            "new_business": round(float(ytd_new_biz), 2),
            "renewal": round(float(ytd_renewal), 2),
            "adjustment": round(float(ytd_adj), 2),
            "total": round(float(ytd_total), 2),
        },
        "transactions": transactions,
    }


# ─── Numbered Landscape Canvas ───────────────────────────────────────────────
class _StatementCanvas(pdfcanvas.Canvas):
    def __init__(self, *args, meta: dict[str, str], **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict[str, Any]] = []
        self._meta = meta

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved_page_states)
        for idx, state in enumerate(self._saved_page_states, start=1):
            self.__dict__.update(state)
            self._draw_chrome(idx, total)
            super().showPage()
        super().save()

    def _draw_chrome(self, page_num: int, total_pages: int):
        self.saveState()
        if page_num > 1:
            self.setStrokeColor(BORDER)
            self.setLineWidth(0.6)
            self.line(MARGIN_X, PAGE_H - 34, PAGE_W - MARGIN_X, PAGE_H - 34)
            self.setFont("Helvetica-Bold", 8)
            self.setFillColor(NAVY_900)
            self.drawString(
                MARGIN_X,
                PAGE_H - 27,
                f"PRODUCER COMMISSION STATEMENT — {self._meta['payment_month_label'].upper()} PAYOUT",
            )
            self.setFont("Helvetica", 8)
            self.setFillColor(INK_500)
            self.drawRightString(
                PAGE_W - MARGIN_X,
                PAGE_H - 27,
                f"{self._meta['producer']}  |  Statement Period: {self._meta['statement_month_label']}",
            )

        self.setStrokeColor(BORDER)
        self.setLineWidth(0.6)
        self.line(MARGIN_X, 28, PAGE_W - MARGIN_X, 28)
        self.setFont("Helvetica", 7.3)
        self.setFillColor(INK_400)
        self.drawString(
            MARGIN_X,
            18,
            f"InsureManager  ·  Producer Commission Statement — {self._meta['payment_month_label']} ({self._meta['statement_month_label']} Business)",
        )
        self.setFont("Helvetica-Bold", 7.5)
        self.setFillColor(INK_500)
        self.drawRightString(PAGE_W - MARGIN_X, 18, f"Page {page_num} of {total_pages}")
        self.restoreState()


# ─── PDF Renderer ────────────────────────────────────────────────────────────
def render_commission_statement_pdf(statement: dict[str, Any]) -> tuple[BytesIO, str]:
    """Render the Landscape Monthly Producer Commission Statement PDF."""
    buf = BytesIO()
    producer = statement.get("producer") or {}
    summary = statement["summary"]
    ytd = statement["ytd"]
    gen_dt = datetime.strptime(statement["generated_on"][:10], "%Y-%m-%d")
    gen_label = f"{gen_dt.strftime('%b')} {gen_dt.day}, {gen_dt.year}"

    styles = {
        "bk": ParagraphStyle("bk", fontName="Helvetica-Bold", fontSize=7.5, leading=10, textColor=colors.HexColor("#94A3B8")),
        "bt": ParagraphStyle("bt", fontName="Helvetica-Bold", fontSize=16.5, leading=20, textColor=WHITE),
        "bs": ParagraphStyle("bs", fontName="Helvetica", fontSize=8.8, leading=12, textColor=colors.HexColor("#CBD5E1")),
        "bm": ParagraphStyle("bm", fontName="Helvetica", fontSize=8, leading=11.5, textColor=colors.HexColor("#E2E8F0"), alignment=TA_RIGHT),
        "sec": ParagraphStyle("sec", fontName="Helvetica-Bold", fontSize=10, leading=13, textColor=NAVY_900, spaceBefore=10, spaceAfter=3),
        "sec_sub": ParagraphStyle("secsub", fontName="Helvetica", fontSize=7.8, leading=10.5, textColor=INK_500, spaceAfter=5),
        "kl": ParagraphStyle("kl", fontName="Helvetica-Bold", fontSize=6.8, leading=9, textColor=INK_500),
        "kv": ParagraphStyle("kv", fontName="Helvetica-Bold", fontSize=13, leading=15.5, textColor=INK_900),
        "kv_g": ParagraphStyle("kvg", fontName="Helvetica-Bold", fontSize=13.5, leading=16, textColor=EMERALD_700),
        "kv_n": ParagraphStyle("kvn", fontName="Helvetica-Bold", fontSize=12, leading=15, textColor=NAVY_900),
        "kv_r": ParagraphStyle("kvr", fontName="Helvetica-Bold", fontSize=13, leading=15.5, textColor=RED_600),
        "ks": ParagraphStyle("ks", fontName="Helvetica", fontSize=7.2, leading=9.5, textColor=INK_500),
        "th": ParagraphStyle("th", fontName="Helvetica-Bold", fontSize=7.2, leading=9.5, textColor=INK_500),
        "th_r": ParagraphStyle("thr", fontName="Helvetica-Bold", fontSize=7.2, leading=9.5, textColor=INK_500, alignment=TA_RIGHT),
        "th_c": ParagraphStyle("thc", fontName="Helvetica-Bold", fontSize=7.2, leading=9.5, textColor=INK_500, alignment=TA_CENTER),
        "td": ParagraphStyle("td", fontName="Helvetica", fontSize=7.8, leading=10, textColor=INK_700),
        "td_b": ParagraphStyle("tdb", fontName="Helvetica-Bold", fontSize=7.8, leading=10, textColor=INK_900),
        "td_m": ParagraphStyle("tdm", fontName="Helvetica", fontSize=7.5, leading=10, textColor=INK_500),
        "td_r": ParagraphStyle("tdr", fontName="Helvetica", fontSize=7.8, leading=10, textColor=INK_700, alignment=TA_RIGHT),
        "td_rb": ParagraphStyle("tdrb", fontName="Helvetica-Bold", fontSize=7.8, leading=10, textColor=INK_900, alignment=TA_RIGHT),
        "td_rn": ParagraphStyle("tdrn", fontName="Helvetica-Bold", fontSize=7.8, leading=10, textColor=NAVY_900, alignment=TA_RIGHT),
        "td_rneg": ParagraphStyle("tdrneg", fontName="Helvetica-Bold", fontSize=7.8, leading=10, textColor=RED_600, alignment=TA_RIGHT),
        "td_mr": ParagraphStyle("tdmr", fontName="Helvetica", fontSize=7.5, leading=10, textColor=INK_500, alignment=TA_RIGHT),
        "td_c": ParagraphStyle("tdc", fontName="Helvetica-Bold", fontSize=7.5, leading=10, textColor=INK_700, alignment=TA_CENTER),
        "td_v": ParagraphStyle("tdv", fontName="Helvetica-Bold", fontSize=7.8, leading=10, textColor=VIOLET_700, alignment=TA_RIGHT),
        "grand_l": ParagraphStyle("gl", fontName="Helvetica-Bold", fontSize=9, leading=11.5, textColor=WHITE),
        "grand_r": ParagraphStyle("gr", fontName="Helvetica-Bold", fontSize=9.5, leading=11.5, textColor=WHITE, alignment=TA_RIGHT),
    }

    def section_heading(title: str, subtitle: str | None = None) -> list[Any]:
        elems: list[Any] = [
            Paragraph(_esc(title), styles["sec"]),
            HRFlowable(width="100%", thickness=0.7, color=BORDER, spaceBefore=0, spaceAfter=4),
        ]
        if subtitle:
            elems.append(Paragraph(_esc(subtitle), styles["sec_sub"]))
        return elems

    def styled_table(data: list[list[Any]], col_widths: list[float], *, tight: bool = False) -> Table:
        pad_v = 3.6 if tight else 4.8
        tbl = Table(data, colWidths=col_widths, repeatRows=1)
        cmds: list[Any] = [
            ("BACKGROUND", (0, 0), (-1, 0), BG_SUBTLE),
            ("LINEBELOW", (0, 0), (-1, 0), 0.9, BORDER),
            ("LINEBELOW", (0, 1), (-1, -1), 0.4, BORDER_SOFT),
            ("TOPPADDING", (0, 0), (-1, -1), pad_v),
            ("BOTTOMPADDING", (0, 0), (-1, -1), pad_v),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]
        for row_idx in range(2, len(data), 2):
            cmds.append(("BACKGROUND", (0, row_idx), (-1, row_idx), BG_SUBTLE))
        tbl.setStyle(TableStyle(cmds))
        return tbl

    story: list[Any] = []

    # ── 1. Header Banner ─────────────────────────────────────────────────────
    org_bits = [b for b in (producer.get("brokerage_name"), producer.get("branch_name")) if b]
    org_line = "  ·  ".join(org_bits) if org_bits else "Brokerage Commission Ledger"
    banner = Table(
        [
            [
                [
                    Paragraph("PRODUCER COMMISSION STATEMENT", styles["bk"]),
                    Spacer(1, 2),
                    Paragraph(f"{_esc(statement['payment_month_label'])} Payout Statement", styles["bt"]),
                    Spacer(1, 2),
                    Paragraph(_esc(f"{producer.get('name', 'Producer')}  —  {org_line}"), styles["bs"]),
                ],
                [
                    Paragraph(f"<b>Payment Month:</b> {_esc(statement['payment_month_label'])}", styles["bm"]),
                    Paragraph(f"<b>Statement Period:</b> {_esc(statement['statement_month_label'])} Business", styles["bm"]),
                    Paragraph(
                        f"<b>Reconciled:</b> {summary['reconciled_count']} / {summary['transaction_count']}  ·  Generated {_esc(gen_label)}",
                        styles["bm"],
                    ),
                ],
            ]
        ],
        colWidths=[CONTENT_W * 0.58, CONTENT_W * 0.42],
    )
    banner.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY_900),
                ("TOPPADDING", (0, 0), (-1, -1), 12),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
                ("LEFTPADDING", (0, 0), (-1, -1), 16),
                ("RIGHTPADDING", (0, 0), (-1, -1), 16),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ROUNDEDCORNERS", [7, 7, 7, 7]),
            ]
        )
    )
    story.append(banner)
    story.append(Spacer(1, 10))

    # ── 2. 4-Card Payout Summary Strip (with Card #3 = vs. Prior Year) ──────
    kpi_w = CONTENT_W / 4.0

    def kpi_box(label: str, value: str, sub: str, val_style: str = "kv") -> Table:
        inner = Table(
            [
                [Paragraph(_esc(label.upper()), styles["kl"])],
                [Paragraph(_esc(value), styles[val_style])],
                [Paragraph(_esc(sub), styles["ks"])],
            ],
            colWidths=[kpi_w - 16],
        )
        inner.setStyle(
            TableStyle(
                [
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 1),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                ]
            )
        )
        return inner

    if summary["has_prior"] and summary["yoy_pct"] is not None:
        yoy_sign = "+" if summary["yoy_pct"] > 0 else ""
        yoy_val = f"{yoy_sign}{summary['yoy_pct']:.1f}%"
        yoy_style = "kv_g" if summary["yoy_pct"] >= 0 else "kv_r"
        yoy_sub = f"{summary['prior_month_short']}: {_fmt_money(summary['prior_total'])} ({_fmt_signed(summary['yoy_delta'])})"
    elif summary["has_prior"]:
        yoy_val = _fmt_signed(summary["yoy_delta"])
        yoy_style = "kv_g" if (summary["yoy_delta"] or 0) >= 0 else "kv_r"
        yoy_sub = f"{summary['prior_month_short']}: {_fmt_money(summary['prior_total'])}"
    else:
        yoy_val = "—"
        yoy_style = "kv"
        yoy_sub = f"No prior-year data ({summary['prior_month_short']})"

    adj_sub = (
        f"Txns {_fmt_money(summary['transaction_commission'])} + Adj. {_fmt_signed(summary['adjustment'])}"
        if summary["adjustment"] != 0
        else f"{summary['transaction_count']} confirmed ledger transactions"
    )
    kpi_row = Table(
        [
            [
                kpi_box("Total Net Payable", _fmt_money(summary["total_commission"]), adj_sub, "kv_g"),
                kpi_box(
                    "New Business vs. Renewals",
                    f"{_fmt_money(summary['new_business'])} / {_fmt_money(summary['renewal'])}",
                    f"{summary['new_business_pct']:.1f}% New Biz · {summary['renewal_pct']:.1f}% Renewals",
                    "kv_n",
                ),
                kpi_box("vs. Prior Year (Same Month)", yoy_val, yoy_sub, yoy_style),
                kpi_box(
                    "Net Written Premium",
                    _fmt_money(summary["total_premium"]),
                    f"{summary['transaction_count']} txns · {summary['effective_net_rate']:.2f}% effective net rate",
                ),
            ]
        ],
        colWidths=[kpi_w, kpi_w, kpi_w, kpi_w],
        hAlign="LEFT",
    )
    kpi_row.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, 0), BG_NAVY_TINT),
                ("BACKGROUND", (1, 0), (-1, 0), WHITE),
                ("BOX", (0, 0), (0, 0), 0.75, NAVY_400),
                ("BOX", (1, 0), (1, 0), 0.75, BORDER),
                ("BOX", (2, 0), (2, 0), 0.75, BORDER),
                ("BOX", (3, 0), (3, 0), 0.75, BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(kpi_row)
    story.append(Spacer(1, 8))

    # ── 3. Side-by-Side Summaries: Transaction Category + Insurer ────────────
    left_w = CONTENT_W * 0.54 - 6
    right_w = CONTENT_W * 0.46 - 6

    cat_rows = [
        [
            Paragraph("1. Summary by Transaction Category", styles["th"]),
            Paragraph("Txns", styles["th_r"]),
            Paragraph("Written Prem.", styles["th_r"]),
            Paragraph("Gross Comm.", styles["th_r"]),
            Paragraph("Producer Net", styles["th_r"]),
        ]
    ]
    for cat in statement["categories"]:
        neg_p = cat["premium"] < 0
        neg_g = cat["gross_commission"] < 0
        neg_c = cat["commission"] < 0
        cat_rows.append(
            [
                Paragraph(_esc(cat["label"]), styles["td_b"]),
                Paragraph(str(cat["count"]), styles["td_r"]),
                Paragraph(_fmt_money(cat["premium"]), styles["td_rneg" if neg_p else "td_r"]),
                Paragraph(_fmt_money(cat["gross_commission"]), styles["td_rneg" if neg_g else "td_r"]),
                Paragraph(_fmt_money(cat["commission"]), styles["td_rneg" if neg_c else "td_rn"]),
            ]
        )
    cat_rows.append(
        [
            Paragraph("Transaction Subtotal", styles["td_b"]),
            Paragraph(str(summary["transaction_count"]), styles["td_rb"]),
            Paragraph(_fmt_money(summary["total_premium"]), styles["td_rb"]),
            Paragraph(_fmt_money(summary["total_gross_commission"]), styles["td_rb"]),
            Paragraph(_fmt_money(summary["transaction_commission"]), styles["td_rn"]),
        ]
    )
    cat_tbl = styled_table(cat_rows, [left_w - 230, 34, 68, 64, 64], tight=True)
    cat_tbl.setStyle(
        TableStyle(
            [
                ("LINEABOVE", (0, -1), (-1, -1), 0.9, NAVY_700),
                ("BACKGROUND", (0, -1), (-1, -1), BG_NAVY_TINT),
            ]
        )
    )

    comp_rows = [
        [
            Paragraph("2. Summary by Insurance Company", styles["th"]),
            Paragraph("Txns", styles["th_r"]),
            Paragraph("Premium", styles["th_r"]),
            Paragraph("Producer Net", styles["th_r"]),
        ]
    ]
    for c in statement["companies_summary"]:
        name_style = styles["td_m"] if c.get("is_other") else styles["td_b"]
        comp_rows.append(
            [
                Paragraph(_esc(c["name"]), name_style),
                Paragraph(str(c["count"]), styles["td_r"]),
                Paragraph(_fmt_money(c["premium"]), styles["td_r"]),
                Paragraph(_fmt_money(c["commission"]), styles["td_rn"]),
            ]
        )
    if not statement["companies_summary"]:
        comp_rows.append([Paragraph("No confirmed transactions this month.", styles["td_m"]), "", "", ""])
    comp_rows.append(
        [
            Paragraph(f"All Carriers ({summary['carrier_count']})", styles["td_b"]),
            Paragraph(str(summary["transaction_count"]), styles["td_rb"]),
            Paragraph(_fmt_money(summary["total_premium"]), styles["td_rb"]),
            Paragraph(_fmt_money(summary["transaction_commission"]), styles["td_rn"]),
        ]
    )
    comp_tbl = styled_table(comp_rows, [right_w - 172, 34, 70, 68], tight=True)
    comp_tbl.setStyle(
        TableStyle(
            [
                ("LINEABOVE", (0, -1), (-1, -1), 0.9, NAVY_700),
                ("BACKGROUND", (0, -1), (-1, -1), BG_NAVY_TINT),
            ]
        )
    )

    two_col = Table([[cat_tbl, comp_tbl]], colWidths=[left_w + 6, right_w + 6], hAlign="LEFT")
    two_col.setStyle(
        TableStyle(
            [
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (0, 0), 6),
                ("LEFTPADDING", (1, 0), (1, 0), 6),
                ("RIGHTPADDING", (1, 0), (1, 0), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(two_col)
    story.append(Spacer(1, 8))

    # ── 4. Manual Payment-Month Adjustments ──────────────────────────────────
    story.extend(
        section_heading(
            "3. Manual Payment-Month Adjustments",
            f"Applied to {statement['payment_month_label']} payout only (outside individual policy ledgers).",
        )
    )
    adj_rows = [
        [
            Paragraph("Description", styles["th"]),
            Paragraph("Amount", styles["th_r"]),
        ]
    ]
    if statement["adjustments"]:
        for adj in statement["adjustments"]:
            amt = float(adj["amount"])
            amt_style = styles["td_v"] if amt >= 0 else styles["td_rneg"]
            adj_rows.append(
                [
                    Paragraph(_esc(adj.get("description") or "Manual payment-month adjustment"), styles["td_b"]),
                    Paragraph(_fmt_signed(amt), amt_style),
                ]
            )
        adj_rows.append(
            [
                Paragraph(f"Total Manual Adjustments ({len(statement['adjustments'])})", styles["td_b"]),
                Paragraph(_fmt_signed(summary["adjustment"]), styles["td_rb"]),
            ]
        )
    else:
        adj_rows.append(
            [
                Paragraph("No manual adjustments for this payment month.", styles["td_m"]),
                Paragraph("$0.00", styles["td_mr"]),
            ]
        )
    adj_tbl = styled_table(adj_rows, [CONTENT_W - 120, 120], tight=True)
    if statement["adjustments"]:
        adj_tbl.setStyle(
            TableStyle(
                [
                    ("LINEABOVE", (0, -1), (-1, -1), 0.85, NAVY_700),
                    ("BACKGROUND", (0, -1), (-1, -1), BG_NAVY_TINT),
                ]
            )
        )
    story.append(adj_tbl)
    story.append(Spacer(1, 8))

    # ── 5. Fiscal Year-to-Date Summary ───────────────────────────────────────
    story.extend(
        section_heading(
            f"4. Fiscal Year {ytd['fiscal_year']} Year-to-Date Summary",
            ytd["period_label"],
        )
    )
    ytd_w = CONTENT_W / 4.0
    ytd_tbl = Table(
        [
            [
                [
                    Paragraph("YTD NEW BUSINESS", styles["kl"]),
                    Paragraph(_fmt_money(ytd["new_business"]), styles["kv"]),
                ],
                [
                    Paragraph("YTD RENEWALS", styles["kl"]),
                    Paragraph(_fmt_money(ytd["renewal"]), styles["kv"]),
                ],
                [
                    Paragraph("YTD MANUAL ADJUSTMENTS", styles["kl"]),
                    Paragraph(_fmt_signed(ytd["adjustment"]), styles["kv"]),
                ],
                [
                    Paragraph(f"TOTAL PAID FY {ytd['fiscal_year']} YTD", styles["kl"]),
                    Paragraph(_fmt_money(ytd["total"]), styles["kv_g"]),
                ],
            ]
        ],
        colWidths=[ytd_w] * 4,
    )
    ytd_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), BG_SUBTLE),
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER),
                ("LINEBEFORE", (1, 0), (-1, -1), 0.5, BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    story.append(ytd_tbl)

    # ── 6. Page 2+: Itemized Commission Detail Ledger (Sorted Last, First) ──
    story.append(PageBreak())
    story.extend(
        section_heading(
            "5. Itemized Commission Detail",
            f"Sorted alphabetically by Last Name, First Name (Entity Name for Commercial) · {summary['transaction_count']} confirmed transaction(s).",
        )
    )

    # 11 columns across 716 pt — no Split column, keeps Gross Comm. and Rec.
    detail_widths = [134, 72, 88, 84, 54, 36, 62, 38, 58, 56, 34]
    detail_rows = [
        [
            Paragraph("Client", styles["th"]),
            Paragraph("Policy #", styles["th"]),
            Paragraph("Insurer", styles["th"]),
            Paragraph("Line of Business", styles["th"]),
            Paragraph("Eff. Date", styles["th"]),
            Paragraph("Type", styles["th_c"]),
            Paragraph("Premium", styles["th_r"]),
            Paragraph("Rate", styles["th_r"]),
            Paragraph("Gross Comm.", styles["th_r"]),
            Paragraph("Producer Net", styles["th_r"]),
            Paragraph("Rec.", styles["th_c"]),
        ]
    ]

    for tx in statement["transactions"]:
        client_label = tx.get("client_sort_name") or tx.get("client_name") or "—"
        tx_type = str(tx.get("transaction_type") or "—").upper()
        type_color = _type_color_hex(tx_type)
        prem = float(tx.get("premium") or 0.0)
        gross = tx.get("gross_commission")
        gross_f = float(gross) if gross is not None else None
        comm = float(tx.get("commission") or 0.0)
        rec_mark = (
            '<font color="#047857"><b>✓</b></font>'
            if tx.get("reconciled")
            else '<font color="#9CA3AF">—</font>'
        )
        detail_rows.append(
            [
                Paragraph(_esc(client_label), styles["td_b"]),
                Paragraph(_esc(tx.get("policy_number") or "—"), styles["td"]),
                Paragraph(_esc(tx.get("company_name") or "—"), styles["td"]),
                Paragraph(_esc(tx.get("lob_name") or "—"), styles["td_m"]),
                Paragraph(_esc(tx.get("effective_date") or "—"), styles["td_m"]),
                Paragraph(f'<font color="{type_color}"><b>{_esc(tx_type)}</b></font>', styles["td_c"]),
                Paragraph(_fmt_money(prem), styles["td_rneg" if prem < 0 else "td_rb"]),
                Paragraph(_fmt_rate(tx.get("commission_rate")), styles["td_mr"]),
                Paragraph(
                    _fmt_money(gross_f),
                    styles["td_rneg" if (gross_f is not None and gross_f < 0) else "td_r"],
                ),
                Paragraph(_fmt_money(comm), styles["td_rneg" if comm < 0 else "td_rn"]),
                Paragraph(rec_mark, styles["td_c"]),
            ]
        )

    if not statement["transactions"]:
        detail_rows.append(
            [Paragraph("No confirmed transactions for this statement period.", styles["td_m"]), "", "", "", "", "", "", "", "", "", ""]
        )

    detail_rows.append(
        [
            Paragraph(f"Transaction Subtotal ({summary['transaction_count']} txns)", styles["td_b"]),
            Paragraph("", styles["td"]),
            Paragraph("", styles["td"]),
            Paragraph("", styles["td"]),
            Paragraph("", styles["td"]),
            Paragraph("", styles["td"]),
            Paragraph(_fmt_money(summary["total_premium"]), styles["td_rb"]),
            Paragraph("", styles["td"]),
            Paragraph(_fmt_money(summary["total_gross_commission"]), styles["td_rb"]),
            Paragraph(_fmt_money(summary["transaction_commission"]), styles["td_rn"]),
            Paragraph(f"{summary['reconciled_count']}/{summary['transaction_count']}", styles["td_c"]),
        ]
    )

    detail_tbl = styled_table(detail_rows, detail_widths, tight=True)
    detail_tbl.setStyle(
        TableStyle(
            [
                ("LINEABOVE", (0, -1), (-1, -1), 0.9, NAVY_700),
                ("BACKGROUND", (0, -1), (-1, -1), BG_NAVY_TINT),
                ("SPAN", (0, -1), (5, -1)),
            ]
        )
    )
    story.append(detail_tbl)
    story.append(Spacer(1, 10))

    # ── 7. Final Net Commission Payable Reconciliation Box ───────────────────
    payout_box = Table(
        [
            [
                Paragraph("Confirmed Transaction Commission", styles["td_m"]),
                Paragraph(_fmt_money(summary["transaction_commission"]), styles["td_rb"]),
            ],
            [
                Paragraph(f"Manual Payment-Month Adjustments ({len(statement['adjustments'])})", styles["td_m"]),
                Paragraph(
                    _fmt_signed(summary["adjustment"]),
                    styles["td_v" if summary["adjustment"] >= 0 else "td_rneg"],
                ),
            ],
            [
                Paragraph("Total Net Commission Payable", styles["grand_l"]),
                Paragraph(_fmt_money(summary["total_commission"]), styles["grand_r"]),
            ],
        ],
        colWidths=[195, 110],
        hAlign="RIGHT",
    )
    payout_box.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER),
                ("LINEBELOW", (0, 0), (-1, 1), 0.45, BORDER_SOFT),
                ("BACKGROUND", (0, 0), (-1, 1), WHITE),
                ("BACKGROUND", (0, 2), (-1, 2), NAVY_900),
                ("TOPPADDING", (0, 0), (-1, -1), 5.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5.5),
                ("LEFTPADDING", (0, 0), (-1, -1), 9),
                ("RIGHTPADDING", (0, 0), (-1, -1), 9),
            ]
        )
    )
    story.append(KeepTogether([payout_box]))

    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(letter),
        leftMargin=MARGIN_X,
        rightMargin=MARGIN_X,
        topMargin=MARGIN_TOP,
        bottomMargin=MARGIN_BOTTOM,
        title=f"Commission Statement — {statement['payment_month_label']}",
        author=producer.get("brokerage_name") or "InsureManager",
    )
    meta = {
        "payment_month_label": statement["payment_month_label"],
        "statement_month_label": statement["statement_month_label"],
        "producer": producer.get("name") or "Producer",
    }
    doc.build(story, canvasmaker=lambda *a, **kw: _StatementCanvas(*a, meta=meta, **kw))
    buf.seek(0)

    slug = _safe_slug(producer.get("name"))
    filename = f"Commission_Statement_{slug}_{statement['payment_month']}.pdf"
    return buf, filename

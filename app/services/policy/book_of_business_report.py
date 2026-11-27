"""Buyer-focused Book of Business Portfolio & Valuation PDF Report.

Aggregates anonymized portfolio quality, carrier concentration, line-of-business
mix, account bundling/stickiness, concentration risk, geographic footprint,
tenure seasoning, and 12-month renewal seasonality into an executive ReportLab
PDF suitable for prospective acquirers, valuation analysts, or lenders.
"""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO
from typing import Any

import sqlalchemy as sa
from dateutil.relativedelta import relativedelta
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import letter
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
from app.services.policy.rewrite_analytics import _agent_name, _amount, _in_force_quotes

# ─── Palette (aligned with DESIGN.md "The Trusted Brokerage Desk") ───────────
NAVY_900 = colors.HexColor("#152638")
NAVY_700 = colors.HexColor("#2A3E54")
NAVY_500 = colors.HexColor("#4B6075")
NAVY_400 = colors.HexColor("#687A8F")
SLATE_ACCENT = colors.HexColor("#6B7280")
INK_900 = colors.HexColor("#111827")
INK_700 = colors.HexColor("#374151")
INK_500 = colors.HexColor("#6B7280")
INK_400 = colors.HexColor("#9CA3AF")
BORDER = colors.HexColor("#E5E7EB")
BORDER_SOFT = colors.HexColor("#F1F5F9")
BG_SUBTLE = colors.HexColor("#F9FAFB")
BG_NAVY_TINT = colors.HexColor("#EEF2F6")
EMERALD_700 = colors.HexColor("#047857")
EMERALD_600 = colors.HexColor("#059669")
EMERALD_BG = colors.HexColor("#ECFDF5")
AMBER_700 = colors.HexColor("#B45309")
AMBER_500 = colors.HexColor("#F59E0B")
AMBER_BG = colors.HexColor("#FFFBEB")
AMBER_BORDER = colors.HexColor("#FDE68A")
WHITE = colors.white

PAGE_W, PAGE_H = letter
MARGIN_X = 36
MARGIN_TOP = 54
MARGIN_BOTTOM = 44
# SimpleDocTemplate uses 6pt internal left/right frame padding by default.
CONTENT_W = PAGE_W - 2 * MARGIN_X - 12


# ─── Formatting Helpers ──────────────────────────────────────────────────────
def _esc(text: Any) -> str:
    if text is None:
        return ""
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _fmt_money(value: float | Decimal | int | None, *, cents: bool = False) -> str:
    if value is None:
        return "—"
    num = float(value)
    if cents:
        return f"${num:,.2f}"
    return f"${round(num):,.0f}"


def _fmt_pct(part: float | Decimal, total: float | Decimal, *, decimals: int = 1) -> str:
    t = float(total)
    if t <= 0:
        return f"{0.0:.{decimals}f}%"
    return f"{(float(part) / t) * 100:.{decimals}f}%"


def _fmt_date(iso_date: str | date | None) -> str:
    if not iso_date:
        return "—"
    dt = iso_date if isinstance(iso_date, date) else date.fromisoformat(str(iso_date)[:10])
    return f"{dt.strftime('%b')} {dt.day}, {dt.year}"


def _safe_filename_slug(name: str | None) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", (name or "Broker").strip()).strip("_")
    return cleaned[:40] or "Broker"


def _round2(value: Decimal | float) -> float:
    return round(float(value), 2)


# ─── Data Aggregator (Buyer Due-Diligence Payload) ───────────────────────────
def build_book_of_business_report_data(
    writing_user_id: int,
    *,
    active_only: bool = True,
    segment: str = "all",
    today: date | None = None,
) -> dict[str, Any]:
    """Assemble anonymized buyer-grade Book of Business valuation & portfolio metrics."""
    as_of = today or date.today()
    window_start = as_of - relativedelta(years=1)
    seg_filter = segment if segment in ("all", "personal", "commercial") else "all"

    agent = db.session.get(models.User, writing_user_id)
    agent_name = _agent_name(agent) or "Producer"
    brokerage = db.session.get(models.Brokerage, agent.brokerage_id) if agent and agent.brokerage_id else None
    branch = db.session.get(models.Branch, agent.branch_id) if agent and agent.branch_id else None

    quotes = _in_force_quotes(writing_user_id, as_of, active_only=active_only)
    line_ids = {q.line_of_business_id for q in quotes if q.line_of_business_id}
    company_ids = {q.insurance_company_id for q in quotes if q.insurance_company_id}
    customer_codes = {q.client_customer_code for q in quotes if q.client_customer_code}

    line_by_id = (
        {
            row.id: row
            for row in db.session.execute(
                sa.select(models.LineOfBusiness).where(models.LineOfBusiness.id.in_(line_ids))
            )
            .scalars()
            .all()
        }
        if line_ids
        else {}
    )
    company_by_id = (
        {
            row.id: row
            for row in db.session.execute(
                sa.select(models.InsuranceCompany).where(
                    models.InsuranceCompany.id.in_(company_ids)
                )
            )
            .scalars()
            .all()
        }
        if company_ids
        else {}
    )
    account_by_code = (
        {
            row.customer_code: row
            for row in db.session.execute(
                sa.select(models.Account).where(
                    models.Account.customer_code.in_(customer_codes)
                )
            )
            .scalars()
            .all()
        }
        if customer_codes
        else {}
    )

    if seg_filter != "all":
        quotes = [
            q
            for q in quotes
            if (line_by_id.get(q.line_of_business_id) is not None)
            and line_by_id[q.line_of_business_id].business_segment == seg_filter
        ]

    quote_ids = [q.id for q in quotes]
    confirmed_rows: dict[int, list[Any]] = defaultdict(list)
    pending_tx_count = 0

    if quote_ids:
        policy_txs = db.session.execute(
            sa.select(models.PolicyRewriteTransaction).where(
                models.PolicyRewriteTransaction.quote_id.in_(quote_ids),
                models.PolicyRewriteTransaction.effective_date <= as_of,
            )
        ).scalars().all()
        lifecycle_txs = db.session.execute(
            sa.select(models.PolicyRewriteLifecycleTransaction).where(
                models.PolicyRewriteLifecycleTransaction.quote_id.in_(quote_ids),
                models.PolicyRewriteLifecycleTransaction.effective_date <= as_of,
            )
        ).scalars().all()
        for tx in (*policy_txs, *lifecycle_txs):
            if tx.status == "confirmed":
                confirmed_rows[tx.quote_id].append(tx)
            elif tx.status == "pending":
                pending_tx_count += 1

    # Accumulators
    companies_map: dict[int | None, dict[str, Any]] = {}
    lobs_map: dict[str, dict[str, Any]] = {}
    accounts_map: dict[str, dict[str, Any]] = {}
    segments_map: dict[str, dict[str, Any]] = {
        "personal": {
            "policies": 0,
            "accounts": set(),
            "premium": Decimal("0"),
            "gross_commission": Decimal("0"),
            "agent_commission": Decimal("0"),
        },
        "commercial": {
            "policies": 0,
            "accounts": set(),
            "premium": Decimal("0"),
            "gross_commission": Decimal("0"),
            "agent_commission": Decimal("0"),
        },
    }

    # Next 12 calendar months renewal calendar (starting from current month)
    month_start = as_of.replace(day=1)
    calendar_months = [(month_start + relativedelta(months=i)).strftime("%Y-%m") for i in range(12)]
    renewal_calendar: dict[str, dict[str, Any]] = {
        m: {
            "month": m,
            "label": datetime.strptime(m, "%Y-%m").strftime("%b %Y"),
            "policies": 0,
            "premium": Decimal("0"),
            "gross_commission": Decimal("0"),
        }
        for m in calendar_months
    }
    renewal_windows = {
        "days_0_30": {"policies": 0, "premium": Decimal("0")},
        "days_31_60": {"policies": 0, "premium": Decimal("0")},
        "days_61_90": {"policies": 0, "premium": Decimal("0")},
    }

    total_premium = Decimal("0")
    total_gross = Decimal("0")
    total_agent = Decimal("0")
    total_brokerage = Decimal("0")
    total_branch = Decimal("0")

    for quote in quotes:
        company = company_by_id.get(quote.insurance_company_id)
        lob = line_by_id.get(quote.line_of_business_id)
        account = account_by_code.get(quote.client_customer_code)

        company_id = company.id if company else None
        company_name = company.name if company else "Unassigned"
        lob_name = lob.name if lob else "Unassigned"
        biz_segment = lob.business_segment if lob else None

        txs = confirmed_rows[quote.id]
        premium = _amount(quote.premium) + sum(
            (_amount(tx.premium) for tx in txs if tx.transaction_type in ("PCH", "PCH_REV")),
            Decimal("0"),
        )
        gross_comm = sum((_amount(tx.gross_commission) for tx in txs), Decimal("0"))
        agent_comm = sum((_amount(tx.agent_amount) for tx in txs), Decimal("0"))
        brok_comm = sum((_amount(tx.brokerage_amount) for tx in txs), Decimal("0"))
        branch_comm = sum((_amount(tx.branch_amount) for tx in txs), Decimal("0"))

        total_premium += premium
        total_gross += gross_comm
        total_agent += agent_comm
        total_brokerage += brok_comm
        total_branch += branch_comm

        # Company bucket
        c_bucket = companies_map.setdefault(
            company_id,
            {
                "id": company_id,
                "name": company_name,
                "policies": 0,
                "premium": Decimal("0"),
                "gross_commission": Decimal("0"),
                "agent_commission": Decimal("0"),
                "segments": set(),
                "lobs": {},
            },
        )
        c_bucket["policies"] += 1
        c_bucket["premium"] += premium
        c_bucket["gross_commission"] += gross_comm
        c_bucket["agent_commission"] += agent_comm
        if biz_segment:
            c_bucket["segments"].add(biz_segment)

        c_lob = c_bucket["lobs"].setdefault(
            lob_name,
            {
                "name": lob_name,
                "segment": biz_segment,
                "policies": 0,
                "premium": Decimal("0"),
                "gross_commission": Decimal("0"),
                "agent_commission": Decimal("0"),
            },
        )
        c_lob["policies"] += 1
        c_lob["premium"] += premium
        c_lob["gross_commission"] += gross_comm
        c_lob["agent_commission"] += agent_comm

        # Cross-carrier LOB rollup
        l_bucket = lobs_map.setdefault(
            lob_name,
            {
                "name": lob_name,
                "segment": biz_segment,
                "carriers": set(),
                "policies": 0,
                "premium": Decimal("0"),
                "gross_commission": Decimal("0"),
                "agent_commission": Decimal("0"),
            },
        )
        l_bucket["carriers"].add(company_name)
        l_bucket["policies"] += 1
        l_bucket["premium"] += premium
        l_bucket["gross_commission"] += gross_comm
        l_bucket["agent_commission"] += agent_comm

        # Segment summary
        if biz_segment in segments_map:
            seg = segments_map[biz_segment]
            seg["policies"] += 1
            seg["premium"] += premium
            seg["gross_commission"] += gross_comm
            seg["agent_commission"] += agent_comm
            if quote.client_customer_code:
                seg["accounts"].add(quote.client_customer_code)

        # Account rollup (anonymized for buyer due diligence)
        acct_code = quote.client_customer_code or f"q-{quote.id}"
        acct_entry = accounts_map.setdefault(
            acct_code,
            {
                "customer_type": (account.customer_type if account and account.customer_type else biz_segment or "personal"),
                "city": (account.city or "").strip() if account else "",
                "province": (account.province or "").strip().upper() if account else "",
                "created_at": account.created_at if account and account.created_at else None,
                "earliest_start": quote.start_date,
                "policies": 0,
                "premium": Decimal("0"),
                "gross_commission": Decimal("0"),
                "agent_commission": Decimal("0"),
                "lobs": set(),
            },
        )
        acct_entry["policies"] += 1
        acct_entry["premium"] += premium
        acct_entry["gross_commission"] += gross_comm
        acct_entry["agent_commission"] += agent_comm
        acct_entry["lobs"].add(lob_name)
        if quote.start_date and (acct_entry["earliest_start"] is None or quote.start_date < acct_entry["earliest_start"]):
            acct_entry["earliest_start"] = quote.start_date

        # Renewal windows & 12-month expiration calendar
        if quote.expiry_date is not None and quote.expiry_date >= as_of:
            days_out = (quote.expiry_date - as_of).days
            if 0 <= days_out <= 30:
                renewal_windows["days_0_30"]["policies"] += 1
                renewal_windows["days_0_30"]["premium"] += premium
            elif 31 <= days_out <= 60:
                renewal_windows["days_31_60"]["policies"] += 1
                renewal_windows["days_31_60"]["premium"] += premium
            elif 61 <= days_out <= 90:
                renewal_windows["days_61_90"]["policies"] += 1
                renewal_windows["days_61_90"]["premium"] += premium

            exp_ym = quote.expiry_date.strftime("%Y-%m")
            if exp_ym in renewal_calendar:
                renewal_calendar[exp_ym]["policies"] += 1
                renewal_calendar[exp_ym]["premium"] += premium
                renewal_calendar[exp_ym]["gross_commission"] += gross_comm

    # Finalize carrier rows
    companies_list: list[dict[str, Any]] = []
    for c in companies_map.values():
        lob_rows = sorted(
            (
                {
                    "name": l["name"],
                    "segment": l["segment"],
                    "policies": l["policies"],
                    "premium": _round2(l["premium"]),
                    "gross_commission": _round2(l["gross_commission"]),
                    "agent_commission": _round2(l["agent_commission"]),
                }
                for l in c["lobs"].values()
            ),
            key=lambda r: r["premium"],
            reverse=True,
        )
        companies_list.append(
            {
                "id": c["id"],
                "name": c["name"],
                "segments": sorted(c["segments"]),
                "policies": c["policies"],
                "premium": _round2(c["premium"]),
                "gross_commission": _round2(c["gross_commission"]),
                "agent_commission": _round2(c["agent_commission"]),
                "lobs": lob_rows,
            }
        )
    companies_list.sort(key=lambda r: r["premium"], reverse=True)

    # Finalize LOB rollup
    lobs_list = sorted(
        (
            {
                "name": l["name"],
                "segment": l["segment"],
                "carrier_count": len(l["carriers"]),
                "policies": l["policies"],
                "premium": _round2(l["premium"]),
                "gross_commission": _round2(l["gross_commission"]),
                "agent_commission": _round2(l["agent_commission"]),
            }
            for l in lobs_map.values()
        ),
        key=lambda r: r["premium"],
        reverse=True,
    )

    # Account bundling / stickiness tiers
    bundling_tiers = [
        {"label": "Single-Policy (Mono-line)", "accounts": 0, "policies": 0, "premium": Decimal("0")},
        {"label": "2 Policies (Bundled)", "accounts": 0, "policies": 0, "premium": Decimal("0")},
        {"label": "3+ Policies (Multi-Line)", "accounts": 0, "policies": 0, "premium": Decimal("0")},
    ]
    tenure_tiers = [
        {"label": "Under 1 Year", "accounts": 0, "premium": Decimal("0")},
        {"label": "1 – 3 Years", "accounts": 0, "premium": Decimal("0")},
        {"label": "3 – 5 Years", "accounts": 0, "premium": Decimal("0")},
        {"label": "5+ Years", "accounts": 0, "premium": Decimal("0")},
    ]
    geo_map: dict[str, dict[str, Any]] = {}

    account_list = list(accounts_map.values())
    for acct in account_list:
        p_count = acct["policies"]
        tier_idx = 0 if p_count <= 1 else (1 if p_count == 2 else 2)
        bundling_tiers[tier_idx]["accounts"] += 1
        bundling_tiers[tier_idx]["policies"] += p_count
        bundling_tiers[tier_idx]["premium"] += acct["premium"]

        ref_date = acct["created_at"] or acct["earliest_start"] or as_of
        if isinstance(ref_date, datetime):
            ref_date = ref_date.date()
        age_years = max(0.0, (as_of - ref_date).days / 365.25)
        t_idx = 0 if age_years < 1 else (1 if age_years < 3 else (2 if age_years < 5 else 3))
        tenure_tiers[t_idx]["accounts"] += 1
        tenure_tiers[t_idx]["premium"] += acct["premium"]

        city_label = acct["city"]
        prov_label = acct["province"]
        geo_key = (
            f"{city_label}, {prov_label}"
            if city_label and prov_label
            else (city_label or prov_label or "Unspecified")
        )
        g = geo_map.setdefault(
            geo_key,
            {"location": geo_key, "accounts": 0, "policies": 0, "premium": Decimal("0")},
        )
        g["accounts"] += 1
        g["policies"] += p_count
        g["premium"] += acct["premium"]

    # Anonymized Top 10 Accounts & concentration metrics
    accounts_by_prem = sorted(account_list, key=lambda a: a["premium"], reverse=True)
    top_accounts_anon = []
    for idx, acct in enumerate(accounts_by_prem[:10], start=1):
        loc = (
            f"{acct['city']}, {acct['province']}"
            if acct["city"] and acct["province"]
            else (acct["city"] or acct["province"] or "—")
        )
        top_accounts_anon.append(
            {
                "rank": idx,
                "label": f"Account #{idx}",
                "segment": "Commercial" if acct["customer_type"] == "commercial" else "Personal",
                "location": loc,
                "policies": acct["policies"],
                "lob_count": len(acct["lobs"]),
                "premium": _round2(acct["premium"]),
                "gross_commission": _round2(acct["gross_commission"]),
            }
        )

    top1_prem = accounts_by_prem[0]["premium"] if accounts_by_prem else Decimal("0")
    top5_prem = sum((a["premium"] for a in accounts_by_prem[:5]), Decimal("0"))
    top10_prem = sum((a["premium"] for a in accounts_by_prem[:10]), Decimal("0"))
    top3_carrier_prem = sum((Decimal(str(c["premium"])) for c in companies_list[:3]), Decimal("0"))
    top5_carrier_prem = sum((Decimal(str(c["premium"])) for c in companies_list[:5]), Decimal("0"))

    geo_sorted = sorted(geo_map.values(), key=lambda g: g["premium"], reverse=True)
    geo_top = [
        {
            "location": g["location"],
            "accounts": g["accounts"],
            "policies": g["policies"],
            "premium": _round2(g["premium"]),
        }
        for g in geo_sorted[:8]
    ]
    if len(geo_sorted) > 8:
        rest_geo = geo_sorted[8:]
        geo_top.append(
            {
                "location": f"Other ({len(rest_geo)} locations)",
                "accounts": sum(g["accounts"] for g in rest_geo),
                "policies": sum(g["policies"] for g in rest_geo),
                "premium": _round2(sum((g["premium"] for g in rest_geo), Decimal("0"))),
            }
        )

    total_policies = len(quotes)
    unique_accounts = len(account_list)
    bundled_accounts = bundling_tiers[1]["accounts"] + bundling_tiers[2]["accounts"]
    bundled_premium = bundling_tiers[1]["premium"] + bundling_tiers[2]["premium"]

    return {
        "as_of": as_of.isoformat(),
        "date_range": {"from": window_start.isoformat(), "to": as_of.isoformat()},
        "active_only": active_only,
        "segment_filter": seg_filter,
        "producer": {
            "id": writing_user_id,
            "name": agent_name,
            "brokerage_name": brokerage.name if brokerage else None,
            "branch_name": branch.name if branch else None,
        },
        "summary": {
            "total_policies": total_policies,
            "unique_accounts": unique_accounts,
            "policies_per_account": round(total_policies / unique_accounts, 2) if unique_accounts else 0.0,
            "bundled_accounts": bundled_accounts,
            "bundled_accounts_pct": round((bundled_accounts / unique_accounts) * 100, 1) if unique_accounts else 0.0,
            "bundled_premium_pct": round((float(bundled_premium) / float(total_premium)) * 100, 1) if total_premium > 0 else 0.0,
            "total_premium": _round2(total_premium),
            "avg_premium_per_policy": _round2(total_premium / total_policies) if total_policies else 0.0,
            "avg_premium_per_account": _round2(total_premium / unique_accounts) if unique_accounts else 0.0,
            "total_gross_commission": _round2(total_gross),
            "total_agent_commission": _round2(total_agent),
            "total_house_share": _round2(total_brokerage + total_branch),
            "avg_gross_commission_per_account": _round2(total_gross / unique_accounts) if unique_accounts else 0.0,
            "effective_gross_rate": round((float(total_gross) / float(total_premium)) * 100, 2) if total_premium > 0 else 0.0,
            "effective_agent_rate": round((float(total_agent) / float(total_premium)) * 100, 2) if total_premium > 0 else 0.0,
            "carrier_count": len(companies_list),
            "lob_count": len(lobs_list),
            "top3_carrier_pct": round((float(top3_carrier_prem) / float(total_premium)) * 100, 1) if total_premium > 0 else 0.0,
            "top5_carrier_pct": round((float(top5_carrier_prem) / float(total_premium)) * 100, 1) if total_premium > 0 else 0.0,
            "top1_account_pct": round((float(top1_prem) / float(total_premium)) * 100, 1) if total_premium > 0 else 0.0,
            "top5_accounts_pct": round((float(top5_prem) / float(total_premium)) * 100, 1) if total_premium > 0 else 0.0,
            "top10_accounts_pct": round((float(top10_prem) / float(total_premium)) * 100, 1) if total_premium > 0 else 0.0,
            "pending_transactions": pending_tx_count,
        },
        "segments": {
            key: {
                "policies": seg["policies"],
                "unique_accounts": len(seg["accounts"]),
                "premium": _round2(seg["premium"]),
                "gross_commission": _round2(seg["gross_commission"]),
                "agent_commission": _round2(seg["agent_commission"]),
            }
            for key, seg in segments_map.items()
        },
        "bundling_tiers": [
            {
                "label": t["label"],
                "accounts": t["accounts"],
                "policies": t["policies"],
                "premium": _round2(t["premium"]),
            }
            for t in bundling_tiers
        ],
        "tenure_tiers": [
            {
                "label": t["label"],
                "accounts": t["accounts"],
                "premium": _round2(t["premium"]),
            }
            for t in tenure_tiers
        ],
        "top_accounts_anonymized": top_accounts_anon,
        "geographic_footprint": geo_top,
        "renewal_windows": {
            k: {"policies": v["policies"], "premium": _round2(v["premium"])}
            for k, v in renewal_windows.items()
        },
        "renewal_calendar": [
            {
                "month": row["month"],
                "label": row["label"],
                "policies": row["policies"],
                "premium": _round2(row["premium"]),
                "gross_commission": _round2(row["gross_commission"]),
            }
            for row in renewal_calendar.values()
        ],
        "companies": companies_list,
        "lines_of_business": lobs_list,
    }


# ─── ReportLab Vector Graphics Helpers ───────────────────────────────────────
def _stacked_split_bar(personal_pct: float, commercial_pct: float, width: float = CONTENT_W) -> Drawing:
    h = 14
    d = Drawing(width, h)
    d.add(Rect(0, 2, width, 10, fillColor=BORDER, strokeColor=None, rx=5, ry=5))
    p_w = max(0.0, min(width, width * (personal_pct / 100.0)))
    c_w = max(0.0, min(width - p_w, width * (commercial_pct / 100.0)))
    if p_w > 0:
        d.add(Rect(0, 2, p_w, 10, fillColor=NAVY_700, strokeColor=None, rx=4, ry=4))
    if c_w > 0:
        d.add(Rect(p_w, 2, c_w, 10, fillColor=EMERALD_600, strokeColor=None, rx=4, ry=4))
    return d


def _inline_bar(pct_value: float, max_pct: float = 100.0, width: float = 76, fill=NAVY_400) -> Drawing:
    d = Drawing(width, 9)
    d.add(Rect(0, 1.5, width, 6, fillColor=BORDER_SOFT, strokeColor=None, rx=3, ry=3))
    ratio = (pct_value / max_pct) if max_pct > 0 else 0.0
    bar_w = max(0.0, min(width, width * ratio))
    if bar_w > 0.5:
        d.add(Rect(0, 1.5, max(2.5, bar_w), 6, fillColor=fill, strokeColor=None, rx=3, ry=3))
    return d


def _seasonality_bar_chart(calendar_rows: list[dict[str, Any]], width: float = CONTENT_W) -> Drawing:
    """Clean 12-month vertical bar chart for upcoming expiration seasonality."""
    chart_h = 88
    pad_left = 40
    pad_right = 8
    pad_bottom = 18
    pad_top = 15
    plot_w = width - pad_left - pad_right
    plot_h = chart_h - pad_bottom - pad_top

    d = Drawing(width, chart_h)
    max_prem = max((r["premium"] for r in calendar_rows), default=0.0) or 1.0

    # Gridlines (0%, 50%, 100%)
    for frac in (0.0, 0.5, 1.0):
        y = pad_bottom + plot_h * frac
        d.add(Rect(pad_left, y, plot_w, 0.5, fillColor=BORDER, strokeColor=None))
        label_val = max_prem * frac
        lbl = f"${label_val / 1000:.0f}k" if label_val >= 1000 else f"${label_val:.0f}"
        d.add(String(pad_left - 5, y - 2.5, lbl, fontName="Helvetica", fontSize=6.5, fillColor=INK_400, textAnchor="end"))

    n = max(1, len(calendar_rows))
    slot_w = plot_w / n
    bar_w = min(26, slot_w * 0.58)

    for idx, row in enumerate(calendar_rows):
        cx = pad_left + slot_w * idx + slot_w / 2.0
        bx = cx - bar_w / 2.0
        bh = (row["premium"] / max_prem) * plot_h if row["premium"] > 0 else 0.0
        bar_color = AMBER_500 if idx == 0 else (NAVY_700 if idx < 3 else NAVY_400)
        if bh > 0:
            d.add(Rect(bx, pad_bottom, bar_w, max(2.0, bh), fillColor=bar_color, strokeColor=None, rx=2, ry=2))
            if row["policies"] > 0:
                d.add(
                    String(
                        cx,
                        pad_bottom + max(2.0, bh) + 3.5,
                        str(row["policies"]),
                        fontName="Helvetica-Bold",
                        fontSize=6.5,
                        fillColor=INK_700,
                        textAnchor="middle",
                    )
                )
        short_lbl = row["label"].split(" ")[0]
        d.add(
            String(
                cx,
                pad_bottom - 10,
                short_lbl,
                fontName="Helvetica",
                fontSize=7,
                fillColor=INK_500,
                textAnchor="middle",
            )
        )
    return d


# ─── Numbered Canvas with Executive Header / Footer ──────────────────────────
class _BookReportCanvas(pdfcanvas.Canvas):
    def __init__(self, *args, report_meta: dict[str, str], **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict[str, Any]] = []
        self._meta = report_meta

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total_pages = len(self._saved_page_states)
        for idx, state in enumerate(self._saved_page_states, start=1):
            self.__dict__.update(state)
            self._draw_chrome(idx, total_pages)
            super().showPage()
        super().save()

    def _draw_chrome(self, page_num: int, total_pages: int):
        self.saveState()
        # Running top header on page 2+
        if page_num > 1:
            self.setStrokeColor(BORDER)
            self.setLineWidth(0.6)
            self.line(MARGIN_X, PAGE_H - 36, PAGE_W - MARGIN_X, PAGE_H - 36)
            self.setFont("Helvetica-Bold", 8)
            self.setFillColor(NAVY_900)
            self.drawString(MARGIN_X, PAGE_H - 29, "BOOK OF BUSINESS — PORTFOLIO & VALUATION REPORT")
            self.setFont("Helvetica", 8)
            self.setFillColor(INK_500)
            self.drawRightString(
                PAGE_W - MARGIN_X,
                PAGE_H - 29,
                f"{self._meta['producer']}  |  As of {self._meta['as_of']}",
            )

        # Running footer on every page
        self.setStrokeColor(BORDER)
        self.setLineWidth(0.6)
        self.line(MARGIN_X, 32, PAGE_W - MARGIN_X, 32)
        self.setFont("Helvetica", 7.2)
        self.setFillColor(INK_400)
        self.drawString(
            MARGIN_X,
            21,
            "CONFIDENTIAL — Anonymized portfolio summary prepared for brokerage valuation & acquisition due diligence.",
        )
        self.setFont("Helvetica-Bold", 7.5)
        self.setFillColor(INK_500)
        self.drawRightString(PAGE_W - MARGIN_X, 21, f"Page {page_num} of {total_pages}")
        self.restoreState()


# ─── PDF Renderer ────────────────────────────────────────────────────────────
def render_book_of_business_pdf(report: dict[str, Any]) -> tuple[BytesIO, str]:
    """Render the buyer-grade Book of Business PDF from aggregated report data."""
    buf = BytesIO()
    producer = report.get("producer") or {}
    summary = report["summary"]
    as_of_fmt = _fmt_date(report["as_of"])
    scope_label = (
        "In-Force Policies as of Today"
        if report.get("active_only", True)
        else "Trailing 12-Month Policy Terms"
    )
    seg_filter = report.get("segment_filter", "all")
    if seg_filter == "personal":
        scope_label += " · Personal Lines Only"
    elif seg_filter == "commercial":
        scope_label += " · Commercial Lines Only"

    styles = {
        "banner_kicker": ParagraphStyle("bk", fontName="Helvetica-Bold", fontSize=7.5, leading=10, textColor=colors.HexColor("#94A3B8")),
        "banner_title": ParagraphStyle("bt", fontName="Helvetica-Bold", fontSize=17, leading=21, textColor=WHITE),
        "banner_sub": ParagraphStyle("bs", fontName="Helvetica", fontSize=8.8, leading=12.5, textColor=colors.HexColor("#CBD5E1")),
        "banner_meta": ParagraphStyle("bm", fontName="Helvetica", fontSize=8, leading=11.5, textColor=colors.HexColor("#E2E8F0"), alignment=TA_RIGHT),
        "section": ParagraphStyle("sec", fontName="Helvetica-Bold", fontSize=10.5, leading=14, textColor=NAVY_900, spaceBefore=12, spaceAfter=4),
        "section_sub": ParagraphStyle("secsub", fontName="Helvetica", fontSize=8, leading=11, textColor=INK_500, spaceAfter=6),
        "kpi_label": ParagraphStyle("kl", fontName="Helvetica-Bold", fontSize=6.8, leading=9, textColor=INK_500),
        "kpi_val": ParagraphStyle("kv", fontName="Helvetica-Bold", fontSize=13.5, leading=16, textColor=INK_900),
        "kpi_val_green": ParagraphStyle("kvg", fontName="Helvetica-Bold", fontSize=13.5, leading=16, textColor=EMERALD_700),
        "kpi_val_navy": ParagraphStyle("kvn", fontName="Helvetica-Bold", fontSize=13.5, leading=16, textColor=NAVY_900),
        "kpi_sub": ParagraphStyle("ks", fontName="Helvetica", fontSize=7.2, leading=9.5, textColor=INK_500),
        "th": ParagraphStyle("th", fontName="Helvetica-Bold", fontSize=7.2, leading=9.5, textColor=INK_500),
        "th_r": ParagraphStyle("thr", fontName="Helvetica-Bold", fontSize=7.2, leading=9.5, textColor=INK_500, alignment=TA_RIGHT),
        "td": ParagraphStyle("td", fontName="Helvetica", fontSize=8, leading=10.5, textColor=INK_700),
        "td_b": ParagraphStyle("tdb", fontName="Helvetica-Bold", fontSize=8, leading=10.5, textColor=INK_900),
        "td_r": ParagraphStyle("tdr", fontName="Helvetica", fontSize=8, leading=10.5, textColor=INK_700, alignment=TA_RIGHT),
        "td_rb": ParagraphStyle("tdrb", fontName="Helvetica-Bold", fontSize=8, leading=10.5, textColor=INK_900, alignment=TA_RIGHT),
        "td_rn": ParagraphStyle("tdrn", fontName="Helvetica-Bold", fontSize=8, leading=10.5, textColor=NAVY_900, alignment=TA_RIGHT),
        "td_m": ParagraphStyle("tdm", fontName="Helvetica", fontSize=7.5, leading=10, textColor=INK_500),
        "td_mr": ParagraphStyle("tdmr", fontName="Helvetica", fontSize=7.5, leading=10, textColor=INK_500, alignment=TA_RIGHT),
        "note": ParagraphStyle("note", fontName="Helvetica", fontSize=7.6, leading=11, textColor=INK_700),
        "callout_title": ParagraphStyle("ct", fontName="Helvetica-Bold", fontSize=8.2, leading=11, textColor=NAVY_900),
        "callout_body": ParagraphStyle("cb", fontName="Helvetica", fontSize=7.8, leading=11, textColor=INK_700),
    }

    def section_heading(title: str, subtitle: str | None = None) -> list[Any]:
        elems: list[Any] = [
            Paragraph(_esc(title), styles["section"]),
            HRFlowable(width="100%", thickness=0.75, color=BORDER, spaceBefore=0, spaceAfter=4),
        ]
        if subtitle:
            elems.append(Paragraph(_esc(subtitle), styles["section_sub"]))
        return elems

    def styled_table(data: list[list[Any]], col_widths: list[float], *, compact: bool = False, tight: bool = False) -> Table:
        pad_v = 3.2 if tight else (4.5 if compact else 6)
        tbl = Table(data, colWidths=col_widths, repeatRows=1)
        style_cmds: list[Any] = [
            ("BACKGROUND", (0, 0), (-1, 0), BG_SUBTLE),
            ("LINEBELOW", (0, 0), (-1, 0), 0.9, BORDER),
            ("LINEBELOW", (0, 1), (-1, -1), 0.45, BORDER_SOFT),
            ("TOPPADDING", (0, 0), (-1, -1), pad_v),
            ("BOTTOMPADDING", (0, 0), (-1, -1), pad_v),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]
        for row_idx in range(2, len(data), 2):
            style_cmds.append(("BACKGROUND", (0, row_idx), (-1, row_idx), BG_SUBTLE))
        tbl.setStyle(TableStyle(style_cmds))
        return tbl

    story: list[Any] = []

    # ── 1. Executive Header Banner ───────────────────────────────────────────
    org_bits = [b for b in (producer.get("brokerage_name"), producer.get("branch_name")) if b]
    org_line = "  ·  ".join(org_bits) if org_bits else "Brokerage Portfolio Report"
    banner_left = [
        Paragraph("CONFIDENTIAL PORTFOLIO &amp; VALUATION PROSPECTUS", styles["banner_kicker"]),
        Spacer(1, 3),
        Paragraph("Book of Business Report", styles["banner_title"]),
        Spacer(1, 3),
        Paragraph(_esc(f"{producer.get('name', 'Producer')}  —  {org_line}"), styles["banner_sub"]),
    ]
    banner_right = [
        Paragraph(f"<b>As-Of Date:</b> {_esc(as_of_fmt)}", styles["banner_meta"]),
        Paragraph(f"<b>Scope:</b> {_esc(scope_label)}", styles["banner_meta"]),
        Paragraph("<b>PII Status:</b> Anonymized (Buyer-Ready)", styles["banner_meta"]),
    ]
    banner = Table([[banner_left, banner_right]], colWidths=[CONTENT_W * 0.62, CONTENT_W * 0.38])
    banner.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY_900),
                ("TOPPADDING", (0, 0), (-1, -1), 14),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
                ("LEFTPADDING", (0, 0), (-1, -1), 16),
                ("RIGHTPADDING", (0, 0), (-1, -1), 16),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ROUNDEDCORNERS", [8, 8, 8, 8]),
            ]
        )
    )
    story.append(banner)
    story.append(Spacer(1, 10))

    # ── 2. Executive KPI Grid (2 rows × 3 cards = 6 buyer-critical metrics) ──
    kpi_w = CONTENT_W / 3

    def kpi_cell(label: str, value: str, sub: str, val_style: str = "kpi_val") -> Table:
        inner = Table(
            [
                [Paragraph(_esc(label.upper()), styles["kpi_label"])],
                [Paragraph(_esc(value), styles[val_style])],
                [Paragraph(_esc(sub), styles["kpi_sub"])],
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

    kpi_grid = Table(
        [
            [
                kpi_cell(
                    "In-Force Written Premium",
                    _fmt_money(summary["total_premium"]),
                    f"Avg {_fmt_money(summary['avg_premium_per_policy'])} / policy · {_fmt_money(summary['avg_premium_per_account'])} / acct",
                    "kpi_val_green",
                ),
                kpi_cell(
                    "Gross Brokerage Commission",
                    _fmt_money(summary["total_gross_commission"]),
                    f"{summary['effective_gross_rate']:.2f}% effective gross rate · {_fmt_money(summary['avg_gross_commission_per_account'])} / acct",
                    "kpi_val_navy",
                ),
                kpi_cell(
                    "Confirmed Producer Share",
                    _fmt_money(summary["total_agent_commission"]),
                    f"{summary['effective_agent_rate']:.2f}% net rate · House share {_fmt_money(summary['total_house_share'])}",
                ),
            ],
            [
                kpi_cell(
                    "Policies & Unique Accounts",
                    f"{summary['total_policies']:,}  /  {summary['unique_accounts']:,}",
                    f"{summary['policies_per_account']:.2f} policies per account",
                ),
                kpi_cell(
                    "Account Bundling (Stickiness)",
                    f"{summary['bundled_accounts_pct']:.1f}%",
                    f"{summary['bundled_accounts']:,} multi-policy accts ({summary['bundled_premium_pct']:.1f}% of premium)",
                    "kpi_val_navy",
                ),
                kpi_cell(
                    "Carrier & Account Concentration",
                    f"{summary['carrier_count']} Carriers",
                    f"Top 3 carriers: {summary['top3_carrier_pct']:.1f}% · Top 10 accts: {summary['top10_accounts_pct']:.1f}%",
                ),
            ],
        ],
        colWidths=[kpi_w, kpi_w, kpi_w],
        hAlign="LEFT",
    )
    kpi_grid.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), WHITE),
                ("BOX", (0, 0), (0, 0), 0.75, BORDER),
                ("BOX", (1, 0), (1, 0), 0.75, BORDER),
                ("BOX", (2, 0), (2, 0), 0.75, BORDER),
                ("BOX", (0, 1), (0, 1), 0.75, BORDER),
                ("BOX", (1, 1), (1, 1), 0.75, BORDER),
                ("BOX", (2, 1), (2, 1), 0.75, BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(kpi_grid)

    if summary.get("pending_transactions", 0) > 0:
        story.append(Spacer(1, 6))
        notice = Table(
            [
                [
                    Paragraph(
                        f"<b>Financial Completeness Note:</b> {summary['pending_transactions']} policy transaction(s) in this window are currently "
                        "<b>pending financial confirmation</b> and are excluded from confirmed commission totals above (written premiums are included).",
                        styles["note"],
                    )
                ]
            ],
            colWidths=[CONTENT_W],
        )
        notice.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), AMBER_BG),
                    ("BOX", (0, 0), (-1, -1), 0.75, AMBER_BORDER),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 9),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                ]
            )
        )
        story.append(notice)

    # ── 3. Personal vs Commercial Portfolio Split ────────────────────────────
    story.extend(
        section_heading(
            "1. Portfolio Composition — Personal vs. Commercial",
            "Split of written premium, confirmed commissions, account density, and average policy size.",
        )
    )
    p_seg = report["segments"]["personal"]
    c_seg = report["segments"]["commercial"]
    seg_total_prem = p_seg["premium"] + c_seg["premium"]
    p_pct = (p_seg["premium"] / seg_total_prem * 100) if seg_total_prem > 0 else 0.0
    c_pct = (c_seg["premium"] / seg_total_prem * 100) if seg_total_prem > 0 else 0.0

    story.append(_stacked_split_bar(p_pct, c_pct))
    story.append(Spacer(1, 6))

    seg_rows = [
        [
            Paragraph("Segment", styles["th"]),
            Paragraph("Accounts", styles["th_r"]),
            Paragraph("Policies", styles["th_r"]),
            Paragraph("Pol / Acct", styles["th_r"]),
            Paragraph("Written Premium", styles["th_r"]),
            Paragraph("Share", styles["th_r"]),
            Paragraph("Avg / Policy", styles["th_r"]),
            Paragraph("Gross Comm.", styles["th_r"]),
            Paragraph("Producer Net", styles["th_r"]),
        ]
    ]
    for label, seg_data in (("Personal Lines", p_seg), ("Commercial Lines", c_seg)):
        avg_p = seg_data["premium"] / seg_data["policies"] if seg_data["policies"] else 0.0
        pol_acct = seg_data["policies"] / seg_data["unique_accounts"] if seg_data["unique_accounts"] else 0.0
        seg_rows.append(
            [
                Paragraph(label, styles["td_b"]),
                Paragraph(f"{seg_data['unique_accounts']:,}", styles["td_r"]),
                Paragraph(f"{seg_data['policies']:,}", styles["td_r"]),
                Paragraph(f"{pol_acct:.2f}", styles["td_r"]),
                Paragraph(_fmt_money(seg_data["premium"]), styles["td_rb"]),
                Paragraph(_fmt_pct(seg_data["premium"], seg_total_prem), styles["td_r"]),
                Paragraph(_fmt_money(avg_p), styles["td_r"]),
                Paragraph(_fmt_money(seg_data["gross_commission"]), styles["td_rn"]),
                Paragraph(_fmt_money(seg_data["agent_commission"]), styles["td_r"]),
            ]
        )
    seg_rows.append(
        [
            Paragraph("Total Portfolio", styles["td_b"]),
            Paragraph(f"{summary['unique_accounts']:,}", styles["td_rb"]),
            Paragraph(f"{summary['total_policies']:,}", styles["td_rb"]),
            Paragraph(f"{summary['policies_per_account']:.2f}", styles["td_rb"]),
            Paragraph(_fmt_money(summary["total_premium"]), styles["td_rb"]),
            Paragraph("100.0%", styles["td_rb"]),
            Paragraph(_fmt_money(summary["avg_premium_per_policy"]), styles["td_rb"]),
            Paragraph(_fmt_money(summary["total_gross_commission"]), styles["td_rn"]),
            Paragraph(_fmt_money(summary["total_agent_commission"]), styles["td_rb"]),
        ]
    )
    seg_tbl = styled_table(seg_rows, [100, 46, 46, 46, 72, 42, 58, 60, 58], compact=True)
    seg_tbl.setStyle(
        TableStyle(
            [
                ("LINEABOVE", (0, -1), (-1, -1), 0.9, NAVY_700),
                ("BACKGROUND", (0, -1), (-1, -1), BG_NAVY_TINT),
            ]
        )
    )
    story.append(seg_tbl)

    # ── 4. Account Quality: Bundling & Tenure Side-by-Side ───────────────────
    story.extend(
        section_heading(
            "2. Account Quality — Bundling Density, Seasoning & Concentration Risk",
            "Multi-policy households and seasoned accounts retain at substantially higher rates post-acquisition.",
        )
    )

    bund_rows = [
        [
            Paragraph("Bundling Tier", styles["th"]),
            Paragraph("Accts", styles["th_r"]),
            Paragraph("% Accts", styles["th_r"]),
            Paragraph("Premium", styles["th_r"]),
            Paragraph("% Prem", styles["th_r"]),
        ]
    ]
    for tier in report["bundling_tiers"]:
        bund_rows.append(
            [
                Paragraph(_esc(tier["label"]), styles["td"]),
                Paragraph(f"{tier['accounts']:,}", styles["td_r"]),
                Paragraph(_fmt_pct(tier["accounts"], summary["unique_accounts"]), styles["td_mr"]),
                Paragraph(_fmt_money(tier["premium"]), styles["td_rb"]),
                Paragraph(_fmt_pct(tier["premium"], summary["total_premium"]), styles["td_r"]),
            ]
        )
    half_w = (CONTENT_W - 12) / 2
    bund_tbl = styled_table(bund_rows, [half_w - 168, 34, 42, 50, 42], compact=True)

    ten_rows = [
        [
            Paragraph("Client Tenure", styles["th"]),
            Paragraph("Accts", styles["th_r"]),
            Paragraph("% Accts", styles["th_r"]),
            Paragraph("Premium", styles["th_r"]),
            Paragraph("% Prem", styles["th_r"]),
        ]
    ]
    for tier in report["tenure_tiers"]:
        ten_rows.append(
            [
                Paragraph(_esc(tier["label"]), styles["td"]),
                Paragraph(f"{tier['accounts']:,}", styles["td_r"]),
                Paragraph(_fmt_pct(tier["accounts"], summary["unique_accounts"]), styles["td_mr"]),
                Paragraph(_fmt_money(tier["premium"]), styles["td_rb"]),
                Paragraph(_fmt_pct(tier["premium"], summary["total_premium"]), styles["td_r"]),
            ]
        )
    ten_tbl = styled_table(ten_rows, [half_w - 168, 34, 42, 50, 42], compact=True)

    side_by_side = Table([[bund_tbl, ten_tbl]], colWidths=[half_w, half_w], hAlign="LEFT")
    side_by_side.setStyle(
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
    story.append(side_by_side)
    story.append(Spacer(1, 8))

    # Concentration callout + Top 10 Anonymized Accounts + Geographic Footprint
    conc_callout = Table(
        [
            [
                Paragraph(
                    f"<b>Account Concentration Risk Summary:</b>  "
                    f"Largest single account = <b>{summary['top1_account_pct']:.1f}%</b> of premium  |  "
                    f"Top 5 accounts = <b>{summary['top5_accounts_pct']:.1f}%</b>  |  "
                    f"Top 10 accounts = <b>{summary['top10_accounts_pct']:.1f}%</b>  "
                    "(lower single-account concentration reduces post-acquisition retention risk).",
                    styles["note"],
                )
            ]
        ],
        colWidths=[CONTENT_W],
    )
    conc_callout.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), BG_NAVY_TINT),
                ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 9),
                ("RIGHTPADDING", (0, 0), (-1, -1), 9),
            ]
        )
    )
    story.append(conc_callout)
    story.append(Spacer(1, 8))

    # Page 2: Top 10 Anonymized Accounts + Geography + 12-Month Expiration Calendar
    story.append(PageBreak())
    story.extend(
        section_heading(
            "3. Top 10 Accounts (Anonymized) & Geographic Footprint",
            "Client identities are withheld for initial buyer evaluation; full policy schedules are available in data-room due diligence.",
        )
    )

    top_acct_rows = [
        [
            Paragraph("Account", styles["th"]),
            Paragraph("Segment", styles["th"]),
            Paragraph("Location", styles["th"]),
            Paragraph("Pol.", styles["th_r"]),
            Paragraph("Premium", styles["th_r"]),
            Paragraph("% Book", styles["th_r"]),
            Paragraph("Gross Comm.", styles["th_r"]),
        ]
    ]
    for acct in report["top_accounts_anonymized"]:
        top_acct_rows.append(
            [
                Paragraph(_esc(acct["label"]), styles["td_b"]),
                Paragraph(_esc(acct["segment"]), styles["td"]),
                Paragraph(_esc(acct["location"]), styles["td_m"]),
                Paragraph(str(acct["policies"]), styles["td_r"]),
                Paragraph(_fmt_money(acct["premium"]), styles["td_rb"]),
                Paragraph(_fmt_pct(acct["premium"], summary["total_premium"]), styles["td_r"]),
                Paragraph(_fmt_money(acct["gross_commission"]), styles["td_rn"]),
            ]
        )
    if len(top_acct_rows) == 1:
        top_acct_rows.append([Paragraph("No accounts in selected scope.", styles["td_m"]), "", "", "", "", "", ""])
    story.append(styled_table(top_acct_rows, [76, 68, 124, 34, 76, 54, 96], tight=True))
    story.append(Spacer(1, 6))

    geo_rows = [
        [
            Paragraph("Primary Geographic Footprint", styles["th"]),
            Paragraph("Accounts", styles["th_r"]),
            Paragraph("Policies", styles["th_r"]),
            Paragraph("Written Premium", styles["th_r"]),
            Paragraph("Share of Book", styles["th_r"]),
            Paragraph("", styles["th"]),
        ]
    ]
    max_geo_pct = max(
        ((g["premium"] / summary["total_premium"]) * 100 if summary["total_premium"] > 0 else 0.0 for g in report["geographic_footprint"]),
        default=1.0,
    )
    for g in report["geographic_footprint"]:
        g_pct = (g["premium"] / summary["total_premium"] * 100) if summary["total_premium"] > 0 else 0.0
        geo_rows.append(
            [
                Paragraph(_esc(g["location"]), styles["td_b"]),
                Paragraph(f"{g['accounts']:,}", styles["td_r"]),
                Paragraph(f"{g['policies']:,}", styles["td_r"]),
                Paragraph(_fmt_money(g["premium"]), styles["td_rb"]),
                Paragraph(f"{g_pct:.1f}%", styles["td_r"]),
                _inline_bar(g_pct, max(max_geo_pct, 1.0), width=80, fill=NAVY_400),
            ]
        )
    story.append(styled_table(geo_rows, [164, 54, 54, 92, 72, 92], tight=True))

    # ── 5. 12-Month Expiration / Renewal Seasonality ─────────────────────────
    story.extend(
        section_heading(
            "4. Upcoming 12-Month Renewal Calendar & Cash-Flow Seasonality",
            "Monthly distribution of expiring policies and written premium (policy counts shown above each bar).",
        )
    )
    rw = report["renewal_windows"]
    rw_tbl = Table(
        [
            [
                Paragraph(
                    f"<b>Next 30 Days:</b> {rw['days_0_30']['policies']} policies · {_fmt_money(rw['days_0_30']['premium'])}",
                    styles["td_b"],
                ),
                Paragraph(
                    f"<b>31 – 60 Days:</b> {rw['days_31_60']['policies']} policies · {_fmt_money(rw['days_31_60']['premium'])}",
                    styles["td"],
                ),
                Paragraph(
                    f"<b>61 – 90 Days:</b> {rw['days_61_90']['policies']} policies · {_fmt_money(rw['days_61_90']['premium'])}",
                    styles["td"],
                ),
            ]
        ],
        colWidths=[CONTENT_W / 3] * 3,
    )
    rw_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, 0), AMBER_BG),
                ("BACKGROUND", (1, 0), (2, 0), BG_SUBTLE),
                ("BOX", (0, 0), (0, 0), 0.75, AMBER_BORDER),
                ("BOX", (1, 0), (1, 0), 0.6, BORDER),
                ("BOX", (2, 0), (2, 0), 0.6, BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(rw_tbl)
    story.append(Spacer(1, 6))
    story.append(_seasonality_bar_chart(report["renewal_calendar"]))
    story.append(Spacer(1, 4))

    # Compact 2-column (6+6 months) renewal table so it fits crisply on Page 2
    cal_rows = report["renewal_calendar"]
    cal_table_data = [
        [
            Paragraph("Month", styles["th"]),
            Paragraph("Pol.", styles["th_r"]),
            Paragraph("Premium", styles["th_r"]),
            Paragraph("%", styles["th_r"]),
            Paragraph("Month", styles["th"]),
            Paragraph("Pol.", styles["th_r"]),
            Paragraph("Premium", styles["th_r"]),
            Paragraph("%", styles["th_r"]),
        ]
    ]
    for i in range(6):
        left = cal_rows[i]
        right = cal_rows[i + 6]
        cal_table_data.append(
            [
                Paragraph(left["label"], styles["td_b"]),
                Paragraph(str(left["policies"]), styles["td_r"]),
                Paragraph(_fmt_money(left["premium"]), styles["td_r"]),
                Paragraph(_fmt_pct(left["premium"], summary["total_premium"]), styles["td_mr"]),
                Paragraph(right["label"], styles["td_b"]),
                Paragraph(str(right["policies"]), styles["td_r"]),
                Paragraph(_fmt_money(right["premium"]), styles["td_r"]),
                Paragraph(_fmt_pct(right["premium"], summary["total_premium"]), styles["td_mr"]),
            ]
        )
    cal_tbl = styled_table(cal_table_data, [68, 34, 86, 46, 68, 34, 86, 46], tight=True)
    cal_tbl.setStyle(TableStyle([("LINEBEFORE", (4, 0), (4, -1), 0.75, BORDER)]))
    story.append(cal_tbl)

    # ── 6. Carrier Concentration & Full Underwriting Partner Schedule ────────
    story.append(PageBreak())
    story.extend(
        section_heading(
            "5. Carrier Portfolio & Underwriting Concentration",
            f"All {summary['carrier_count']} active carriers sorted by written premium. "
            f"Top 3 carriers represent {summary['top3_carrier_pct']:.1f}% of book; Top 5 represent {summary['top5_carrier_pct']:.1f}%.",
        )
    )

    carrier_rows = [
        [
            Paragraph("Insurance Company", styles["th"]),
            Paragraph("Seg.", styles["th"]),
            Paragraph("Policies", styles["th_r"]),
            Paragraph("Written Prem.", styles["th_r"]),
            Paragraph("Avg / Pol.", styles["th_r"]),
            Paragraph("Gross Comm.", styles["th_r"]),
            Paragraph("Gross %", styles["th_r"]),
            Paragraph("Agent Net", styles["th_r"]),
            Paragraph("Share", styles["th_r"]),
        ]
    ]
    for c in report["companies"]:
        seg_tag = (
            "P / C"
            if ("personal" in c["segments"] and "commercial" in c["segments"])
            else ("Comm." if "commercial" in c["segments"] else ("Pers." if "personal" in c["segments"] else "—"))
        )
        avg_p = c["premium"] / c["policies"] if c["policies"] else 0.0
        g_rate = (c["gross_commission"] / c["premium"] * 100) if c["premium"] > 0 else 0.0
        carrier_rows.append(
            [
                Paragraph(_esc(c["name"]), styles["td_b"]),
                Paragraph(seg_tag, styles["td_m"]),
                Paragraph(f"{c['policies']:,}", styles["td_r"]),
                Paragraph(_fmt_money(c["premium"]), styles["td_rb"]),
                Paragraph(_fmt_money(avg_p), styles["td_mr"]),
                Paragraph(_fmt_money(c["gross_commission"]), styles["td_rn"]),
                Paragraph(f"{g_rate:.1f}%", styles["td_mr"]),
                Paragraph(_fmt_money(c["agent_commission"]), styles["td_r"]),
                Paragraph(_fmt_pct(c["premium"], summary["total_premium"]), styles["td_rb"]),
            ]
        )
    carrier_rows.append(
        [
            Paragraph(f"Total ({summary['carrier_count']} Carriers)", styles["td_b"]),
            Paragraph("", styles["td"]),
            Paragraph(f"{summary['total_policies']:,}", styles["td_rb"]),
            Paragraph(_fmt_money(summary["total_premium"]), styles["td_rb"]),
            Paragraph(_fmt_money(summary["avg_premium_per_policy"]), styles["td_rb"]),
            Paragraph(_fmt_money(summary["total_gross_commission"]), styles["td_rn"]),
            Paragraph(f"{summary['effective_gross_rate']:.1f}%", styles["td_rb"]),
            Paragraph(_fmt_money(summary["total_agent_commission"]), styles["td_rb"]),
            Paragraph("100.0%", styles["td_rb"]),
        ]
    )
    c_tbl = styled_table(carrier_rows, [118, 34, 42, 70, 52, 64, 48, 58, 42], compact=True)
    c_tbl.setStyle(
        TableStyle(
            [
                ("LINEABOVE", (0, -1), (-1, -1), 0.9, NAVY_700),
                ("BACKGROUND", (0, -1), (-1, -1), BG_NAVY_TINT),
            ]
        )
    )
    story.append(c_tbl)

    # ── 7. Cross-Carrier Line of Business Breakdown ──────────────────────────
    story.append(Spacer(1, 10))
    story.extend(
        section_heading(
            "6. Cross-Carrier Line of Business Breakdown",
            "Consolidated product mix across all underwriting partners.",
        )
    )
    lob_rows = [
        [
            Paragraph("Line of Business", styles["th"]),
            Paragraph("Segment", styles["th"]),
            Paragraph("Carriers", styles["th_r"]),
            Paragraph("Policies", styles["th_r"]),
            Paragraph("Written Prem.", styles["th_r"]),
            Paragraph("Avg / Pol.", styles["th_r"]),
            Paragraph("Gross Comm.", styles["th_r"]),
            Paragraph("Agent Net", styles["th_r"]),
            Paragraph("Share", styles["th_r"]),
        ]
    ]
    for l in report["lines_of_business"]:
        seg_lbl = "Commercial" if l["segment"] == "commercial" else ("Personal" if l["segment"] == "personal" else "—")
        avg_p = l["premium"] / l["policies"] if l["policies"] else 0.0
        lob_rows.append(
            [
                Paragraph(_esc(l["name"]), styles["td_b"]),
                Paragraph(seg_lbl, styles["td_m"]),
                Paragraph(str(l["carrier_count"]), styles["td_r"]),
                Paragraph(f"{l['policies']:,}", styles["td_r"]),
                Paragraph(_fmt_money(l["premium"]), styles["td_rb"]),
                Paragraph(_fmt_money(avg_p), styles["td_mr"]),
                Paragraph(_fmt_money(l["gross_commission"]), styles["td_rn"]),
                Paragraph(_fmt_money(l["agent_commission"]), styles["td_r"]),
                Paragraph(_fmt_pct(l["premium"], summary["total_premium"]), styles["td_rb"]),
            ]
        )
    story.append(styled_table(lob_rows, [120, 52, 42, 42, 70, 52, 60, 52, 38], compact=True))

    # ── 8. Detailed Insurer × LOB Placement Schedule ─────────────────────────
    if report["companies"]:
        story.append(PageBreak())
        story.extend(
            section_heading(
                "7. Detailed Placement Schedule — Insurer by Line of Business",
                "Line-by-line placement per carrier to evaluate appointment transferability and volume commitments.",
            )
        )
        matrix_rows = [
            [
                Paragraph("Insurer / Line of Business", styles["th"]),
                Paragraph("Policies", styles["th_r"]),
                Paragraph("Written Premium", styles["th_r"]),
                Paragraph("Avg / Policy", styles["th_r"]),
                Paragraph("Gross Comm.", styles["th_r"]),
                Paragraph("Agent Net", styles["th_r"]),
                Paragraph("% of Carrier", styles["th_r"]),
            ]
        ]
        company_header_indices: list[int] = []
        for c in report["companies"]:
            company_header_indices.append(len(matrix_rows))
            avg_c = c["premium"] / c["policies"] if c["policies"] else 0.0
            matrix_rows.append(
                [
                    Paragraph(f"{_esc(c['name'])}  <font size='7' color='#6B7280'>({_fmt_pct(c['premium'], summary['total_premium'])} of book)</font>", styles["td_b"]),
                    Paragraph(f"{c['policies']:,}", styles["td_rb"]),
                    Paragraph(_fmt_money(c["premium"]), styles["td_rb"]),
                    Paragraph(_fmt_money(avg_c), styles["td_mr"]),
                    Paragraph(_fmt_money(c["gross_commission"]), styles["td_rn"]),
                    Paragraph(_fmt_money(c["agent_commission"]), styles["td_rb"]),
                    Paragraph("100.0%", styles["td_rb"]),
                ]
            )
            for lob in c["lobs"]:
                avg_l = lob["premium"] / lob["policies"] if lob["policies"] else 0.0
                matrix_rows.append(
                    [
                        Paragraph(f"&nbsp;&nbsp;&nbsp;&nbsp;{_esc(lob['name'])}", styles["td"]),
                        Paragraph(f"{lob['policies']:,}", styles["td_r"]),
                        Paragraph(_fmt_money(lob["premium"]), styles["td_r"]),
                        Paragraph(_fmt_money(avg_l), styles["td_mr"]),
                        Paragraph(_fmt_money(lob["gross_commission"]), styles["td_r"]),
                        Paragraph(_fmt_money(lob["agent_commission"]), styles["td_r"]),
                        Paragraph(_fmt_pct(lob["premium"], c["premium"]), styles["td_mr"]),
                    ]
                )

        m_tbl = Table(matrix_rows, colWidths=[180, 44, 76, 56, 66, 56, 50], repeatRows=1)
        m_style: list[Any] = [
            ("BACKGROUND", (0, 0), (-1, 0), BG_SUBTLE),
            ("LINEBELOW", (0, 0), (-1, 0), 0.9, BORDER),
            ("LINEBELOW", (0, 1), (-1, -1), 0.4, BORDER_SOFT),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]
        for idx in company_header_indices:
            m_style.append(("BACKGROUND", (0, idx), (-1, idx), BG_NAVY_TINT))
            m_style.append(("LINEABOVE", (0, idx), (-1, idx), 0.65, BORDER))
        m_tbl.setStyle(TableStyle(m_style))
        story.append(m_tbl)

    # ── 9. Methodology & Data Governance Notes ───────────────────────────────
    story.append(Spacer(1, 10))
    method_block = KeepTogether(
        [
            *section_heading("8. Methodology, Basis of Presentation & Confidentiality"),
            Paragraph(
                "• <b>In-Force Scope:</b> Includes issued policy terms active as of the report date (excluding superseded prior renewal terms and active un-restored cancellations). "
                "When run in Trailing 12 Months mode, includes terms expiring within the preceding 12-month window.",
                styles["note"],
            ),
            Spacer(1, 3),
            Paragraph(
                "• <b>Written Premium &amp; Commissions:</b> Written premium reflects opening term premium adjusted for confirmed mid-term policy changes (PCH / PCH_REV) effective on or before the as-of date. "
                "Gross Commission represents total insurer commission generated by the portfolio; Confirmed Producer Share represents net agent commission after brokerage/branch splits from confirmed commission ledgers.",
                styles["note"],
            ),
            Spacer(1, 3),
            Paragraph(
                "• <b>Anonymization &amp; Due Diligence:</b> All policyholder names, policy numbers, and contact details are omitted from this prospectus. "
                "Individual policy schedules, commission statements, and carrier agreement verifications can be provided during formal acquisition due diligence.",
                styles["note"],
            ),
        ]
    )
    story.append(method_block)

    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=MARGIN_X,
        rightMargin=MARGIN_X,
        topMargin=MARGIN_TOP,
        bottomMargin=MARGIN_BOTTOM,
        title=f"Book of Business Report — {producer.get('name', 'Producer')}",
        author=producer.get("brokerage_name") or "InsureManager",
    )
    meta = {"producer": producer.get("name") or "Producer", "as_of": as_of_fmt}
    doc.build(story, canvasmaker=lambda *a, **kw: _BookReportCanvas(*a, report_meta=meta, **kw))
    buf.seek(0)

    slug = _safe_filename_slug(producer.get("name"))
    scope_tag = "InForce" if report.get("active_only", True) else "Trailing12m"
    seg_tag = f"_{seg_filter.capitalize()}" if seg_filter != "all" else ""
    filename = f"Book_of_Business_{slug}_{scope_tag}{seg_tag}_{report['as_of']}.pdf"
    return buf, filename

"""Built-in CSIO Commercial Vehicle Supplement (CA3101e) pure-PDF generator."""

from __future__ import annotations

import io
import math
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

import sqlalchemy as sa
from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

import models
from app.extensions import db
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.services.policy.rewrite_documents import service
from app.services.policy.rewrite_documents.auto_quote_proposal import _esc, _fmt_limit, _to_float
from app.utils.core.settings_service import SettingsService, app_now

MASTER_PATH = Path(__file__).with_name("assets") / "csio_cvs_ca3101e.pdf"
DEFAULT_BROKERAGE_NAME = "All-Risks Insurance Brokers Limited"
_PAGE_WIDTH, _PAGE_HEIGHT = 612.0, 792.0
_FONT_REG = "Helvetica"
_FONT_BOLD = "Helvetica-Bold"
_FALLBACK_CATEGORIES = ("APPLICATION", "COMMERCIAL", "GENERAL FORMS", "General Documents")

_OPERATION_LABELS = {
    "artisan": "Artisan / Tradesperson",
    "general_contractor": "General Contractor",
    "road_construction": "Road Construction",
    "private_carrier": "Private Carrier",
    "contract_carrier": "Contract Carrier",
    "common_carrier": "Common Carrier",
    "courier": "Courier / Messenger",
    "wholesale_delivery": "Wholesale Delivery",
    "retail_delivery": "Retail Delivery",
    "pickup_customer_goods": "Pick Up / Deliver Customer Goods",
    "landscaping_snow": "Landscaping / Snow Removal",
    "towing": "Towing / Recovery",
    "farm": "Farm",
    "leased_to_others": "Leased / Rented to Others",
    "other": "Other",
}

_USE_LABELS = {
    "pleasure": "Pleasure",
    "commute": "Commute",
    "business": "Business",
    "farm": "Farm",
}


def _clean(value: Any) -> str:
    return " ".join(str(value or "").split())


def _fmt_slash_date(raw: Any) -> str:
    if raw is None:
        return ""
    if isinstance(raw, date):
        return raw.strftime("%Y/%m/%d")
    text = str(raw).strip()
    if len(text) >= 10 and text[4] == "-" and text[7] == "-":
        return f"{text[:4]}/{text[5:7]}/{text[8:10]}"
    return text


def _fmt_money(raw: Any) -> str:
    if raw is None or raw == "":
        return ""
    val = _to_float(raw)
    if val is None:
        return _clean(raw)
    if abs(val - round(val)) < 1e-6:
        return _fmt_limit(val).lstrip("$")
    return f"{val:,.2f}"


def _wrap_lines_all(text: str, max_width: float, font_name: str, font_size: float) -> list[str]:
    cleaned = " ".join(str(text or "").split())
    if not cleaned:
        return []
    words = cleaned.split()
    lines: list[str] = []
    current: list[str] = []
    for word in words:
        candidate = " ".join([*current, word])
        if current and stringWidth(candidate, font_name, font_size) > max_width:
            lines.append(" ".join(current))
            current = [word]
        else:
            current.append(word)
    if current:
        lines.append(" ".join(current))
    return lines


def _wrap_lines(text: str, max_width: float, font_name: str, font_size: float, max_lines: int) -> list[str]:
    return _wrap_lines_all(text, max_width, font_name, font_size)[:max_lines]


@lru_cache(maxsize=1)
def _master_pdf_bytes() -> bytes:
    return MASTER_PATH.read_bytes()


@lru_cache(maxsize=1)
def _master_geometry() -> tuple[
    dict[tuple[int, str], tuple[float, float, float, float]],
    dict[tuple[int, str, str], tuple[float, float, float, float]],
]:
    """Read text-field and button-state bounding boxes from the CSIO CA3101e master PDF."""
    reader = PdfReader(io.BytesIO(_master_pdf_bytes()))
    text_boxes: dict[tuple[int, str], tuple[float, float, float, float]] = {}
    button_boxes: dict[tuple[int, str, str], tuple[float, float, float, float]] = {}
    for page_idx, page in enumerate(reader.pages):
        for ref in page.get("/Annots") or []:
            w = ref.get_object()
            parent = w.get("/Parent")
            p = parent.get_object() if parent else None
            name = str(w.get("/T") or (p.get("/T") if p else ""))
            ft = str(w.get("/FT") or (p.get("/FT") if p else ""))
            if not name or name in {"Reset", "mhanna"}:
                continue
            raw_rect = [float(x) for x in w.get("/Rect", [0, 0, 0, 0])]
            rect = (
                min(raw_rect[0], raw_rect[2]),
                min(raw_rect[1], raw_rect[3]),
                max(raw_rect[0], raw_rect[2]),
                max(raw_rect[1], raw_rect[3]),
            )
            if ft == "/Tx":
                text_boxes[(page_idx, name)] = rect
            elif ft == "/Btn":
                ap = w.get("/AP", {}).get("/N", {})
                states = [str(k).lstrip("/") for k in ap.keys() if str(k) != "/Off"] if hasattr(ap, "keys") else []
                for state in states:
                    button_boxes[(page_idx, name, state)] = rect
    return text_boxes, button_boxes


def _draw_text_in_box(
    c: rl_canvas.Canvas,
    rect: tuple[float, float, float, float],
    text: str,
    *,
    bold: bool = False,
    base_size: float = 7.8,
    min_size: float = 4.0,
    center: bool = False,
) -> None:
    cleaned = _clean(text)
    if not cleaned:
        return
    x1, y1, x2, y2 = rect
    box_w = max(4.0, (x2 - x1) - 2.4)
    box_h = max(4.0, y2 - y1)
    font = _FONT_BOLD if bold else _FONT_REG
    size = min(base_size, max(min_size, box_h - 2.2))
    width = stringWidth(cleaned, font, size)
    if width > box_w:
        size = max(min_size, math.floor(size * (box_w / width) * 100) / 100)
        if stringWidth(cleaned, font, size) > box_w:
            lo, hi = 1, len(cleaned)
            while lo < hi:
                mid = (lo + hi + 1) // 2
                if stringWidth(cleaned[:mid], font, size) <= box_w:
                    lo = mid
                else:
                    hi = mid - 1
            cleaned = cleaned[:lo]
    c.setFont(font, size)
    baseline = y1 + (box_h - size * 0.72) / 2
    if center:
        c.drawCentredString((x1 + x2) / 2, baseline, cleaned)
    else:
        c.drawString(x1 + 1.2, baseline, cleaned)


def _draw_check_in_box(c: rl_canvas.Canvas, rect: tuple[float, float, float, float]) -> None:
    x1, y1, x2, y2 = rect
    size = max(6.0, min(9.0, (y2 - y1) * 0.95))
    c.setFont(_FONT_BOLD, size)
    baseline = y1 + ((y2 - y1) - size * 0.72) / 2
    c.drawCentredString((x1 + x2) / 2, baseline, "X")


def _build_sheet_fields(
    context: dict[str, Any],
    vehicle_chunk: list[tuple[int, dict[str, Any]]],
    *,
    sheet_index: int,
    sheet_count: int,
) -> tuple[dict[tuple[int, str], str], list[tuple[int, str, str]], list[tuple[str, str]]]:
    data = context["data"]
    policy = data["policy"]
    contract = data["contract"]
    cvs = contract.get("commercial_vehicle_supplement") or {}
    fleet = contract.get("fleet_schedule") or {}
    fleet_summary = contract.get("fleet_summary") or {}
    address = data["addresses"]["mailing"]

    texts: dict[tuple[int, str], str] = {}
    checks: list[tuple[int, str, str]] = []
    overflow_sections: list[tuple[str, str]] = []

    def put(page_idx: int, name: str, value: Any) -> None:
        cleaned = _clean(value)
        if cleaned:
            texts[(page_idx, name)] = cleaned

    def check(page_idx: int, name: str, state: str) -> None:
        checks.append((page_idx, name, state))

    def check_yn(page_idx: int, name: str, value: bool | None) -> None:
        if value is True:
            check(page_idx, name, "Y")
        elif value is False:
            check(page_idx, name, "N")

    # --- Page 1 Header ---
    put(0, "INSURANCE COMP", data["company"].get("name"))
    put(0, "POL/BINDER NUMBER", policy.get("policy_number"))
    put(0, "Name1page1", policy.get("named_insureds_display"))
    addr_line = ", ".join(
        part
        for part in (
            _clean(address.get("address1")),
            _clean(address.get("address2")),
            _clean(address.get("city")),
            " ".join(p for p in (_clean(address.get("province")), _clean(address.get("postal_code"))) if p),
        )
        if part
    )
    put(0, "Address1", addr_line)
    broker_name = _clean(policy.get("broker_name")) or _clean(policy.get("brokerage_name")) or DEFAULT_BROKERAGE_NAME
    put(0, "BROKER NAME", broker_name)
    put(0, "BrClientID", policy.get("account_customer_code"))

    # --- Section 1: Business of Insured ---
    op_labels = [_OPERATION_LABELS.get(op, op) for op in (cvs.get("operation_types") or [])]
    if cvs.get("other_operation_details"):
        op_labels.append(str(cvs["other_operation_details"]))
    bus_parts = []
    if cvs.get("nature_of_business"):
        bus_parts.append(str(cvs["nature_of_business"]))
    if op_labels:
        bus_parts.append("Operations: " + ", ".join(op_labels))
    bus_text = " — ".join(bus_parts)
    all_bus_lines = _wrap_lines_all(bus_text, 385.0, _FONT_REG, 7.6)
    bus_lines = all_bus_lines[:5]
    if len(all_bus_lines) > 5:
        bus_lines = [*all_bus_lines[:4], f"{all_bus_lines[4][:70]} (cont. on attached sheet)"]
        if sheet_index == 0:
            overflow_sections.append(("Section 1 — Business of Insured (Full Details)", bus_text))
    bus_field_names = ("Bus_of_insured", "Bus_of_insured2", "Bus_of_insured3", "Bus_of_insured4", "Bus_of_insured5")
    for idx, line in enumerate(bus_lines):
        put(0, bus_field_names[idx], line)

    put(0, "IBC_Code", cvs.get("ibc_industry_code"))
    # Verified right-column Section 1 positions:
    # BrContactNo -> N.S.C. #, BrSubContactNo -> R.I.N. #, GroupName -> C.V.O.R. #,
    # GroupID -> Years of Experience, CompClientID -> Year Business Started
    put(0, "BrContactNo", cvs.get("nsc_number"))
    put(0, "BrSubContactNo", cvs.get("rin_number"))
    put(0, "GroupName", cvs.get("cvor_number"))
    if cvs.get("years_in_business") is not None:
        put(0, "GroupID", str(cvs["years_in_business"]))
    if cvs.get("year_business_started") is not None:
        put(0, "CompClientID", str(cvs["year_business_started"]))

    # --- Section 2: Garaging Locations (Loc 1..4) ---
    garaging_list = [g for g in (cvs.get("garaging_location_list") or []) if _clean(g)]
    if not garaging_list and _clean(cvs.get("garaging_locations")):
        garaging_list = [part.strip() for part in str(cvs["garaging_locations"]).split(";") if part.strip()]
    if not garaging_list and addr_line:
        garaging_list = [addr_line]
    for idx, loc_addr in enumerate(garaging_list[:4], start=1):
        put(0, f"Loc{idx}", str(idx))
        put(0, f"Garaging_Addr{idx}", loc_addr)

    # --- Section 3: Per-Vehicle Columns (1..4 per sheet) ---
    ops_set = set(cvs.get("operation_types") or [])
    commodities = [c.strip() for c in str(cvs.get("commodities_hauled") or "").split(",") if c.strip()]
    us_dest_lines = _wrap_lines(str(cvs.get("us_destinations") or ""), 96.0, _FONT_REG, 7.0, 3)
    us_trips_mo = None
    if cvs.get("us_trips_per_year") is not None:
        trips_yr = _to_float(cvs["us_trips_per_year"])
        if trips_yr is not None:
            us_trips_mo = str(max(1, round(trips_yr / 12))) if trips_yr > 0 else "0"

    equipment_rows = list(cvs.get("mounted_equipment") or [])
    normal_pct = None
    if cvs.get("pct_trips_within_40km") is not None or cvs.get("pct_trips_41_to_80km") is not None:
        p1 = _to_float(cvs.get("pct_trips_within_40km")) or 0.0
        p2 = _to_float(cvs.get("pct_trips_41_to_80km")) or 0.0
        normal_pct = f"{p1 + p2:g}"
    max_pct = None
    if cvs.get("pct_trips_81_to_160km") is not None or cvs.get("pct_trips_over_160km") is not None:
        p3 = _to_float(cvs.get("pct_trips_81_to_160km")) or 0.0
        p4 = _to_float(cvs.get("pct_trips_over_160km")) or 0.0
        max_pct = f"{p3 + p4:g}"

    for col_idx, (unit_num, vehicle) in enumerate(vehicle_chunk, start=1):
        unit_label = str(unit_num)
        year_str = str(vehicle.get("year") or "")
        make_model = _clean(f"{vehicle.get('make') or ''} {vehicle.get('model') or ''}")
        put(0, f"AutoNo{col_idx}", unit_label)
        put(0, f"AutoYear{col_idx}", year_str)
        put(0, f"Automake{col_idx}", make_model)

        # Primary business use
        primary_use = (
            _clean(cvs.get("nature_of_business"))
            or (", ".join(op_labels[:2]))
            or _USE_LABELS.get(str(vehicle.get("use_code") or ""), "")
        )
        put(0, f"AutoBusUse{col_idx}", primary_use)
        put(0, f"AutoLocNo{col_idx}", "1" if garaging_list else "")

        pleasure_pct = vehicle.get("pleasure_pct")
        pleasure_val = _to_float(pleasure_pct)
        pleasure_yes = (
            True
            if (pleasure_val is not None and pleasure_val > 0) or cvs.get("artisan_pleasure_use") is True
            else (False if cvs.get("artisan_pleasure_use") is False else None)
        )
        check_yn(0, f"AutoPleasere{col_idx}", pleasure_yes)
        if pleasure_val is not None:
            put(0, f"AutoPleasurePerc{col_idx}", f"{pleasure_val:g}")

        if cvs.get("artisan_sites_per_day") is not None:
            put(0, f"AutoArtisanUse{col_idx}", str(cvs["artisan_sites_per_day"]))

        check_yn(0, f"AutoHauling{col_idx}", cvs.get("pulls_trailers"))
        check_yn(0, f"AutoTrain{col_idx}", cvs.get("trailer_train"))

        # Commodities carried (up to 3 rows per column: MerchCarried{row}{col})
        for row_idx, item in enumerate(commodities[:3], start=1):
            put(0, f"MerchCarried{row_idx}{col_idx}", item)
            if len(commodities) == 1:
                put(0, f"MerchPerc{row_idx}{col_idx}", "100")

        # Wholesale / Retail delivery checkboxes (Delivered{col}1 -> W, Delivered{col} -> R)
        if "wholesale_delivery" in ops_set:
            check(0, f"Delivered{col_idx}1", "W")
        if "retail_delivery" in ops_set:
            check(0, f"Delivered{col_idx}", "R")

        # Hauling for others frequency (N = Never, O = Other)
        if cvs.get("hauling_for_others") is False:
            check(0, f"HaulingOthers{col_idx}", "N")
        elif cvs.get("hauling_for_others") is True:
            check(0, f"HaulingOthers{col_idx}", "O")
            if cvs.get("hauling_for_others_details"):
                put(0, f"HaulingOthersText{col_idx}", cvs["hauling_for_others_details"])

        # Radius
        norm_km = vehicle.get("normal_radius") if vehicle.get("normal_radius") is not None else cvs.get("normal_radius_km")
        max_km = vehicle.get("max_radius") if vehicle.get("max_radius") is not None else cvs.get("max_radius_km")
        if norm_km is not None:
            put(0, f"Normal{col_idx}", str(norm_km))
        if normal_pct is not None:
            put(0, f"TotalTrips{col_idx}", normal_pct)
        if max_km is not None:
            put(0, f"Max{col_idx}", str(max_km))
        if max_pct is not None:
            put(0, f"MaxTotalTrips{col_idx}", max_pct)

        # U.S.A. Exposure
        check_yn(0, f"USExp{col_idx}", cvs.get("us_travel"))
        if cvs.get("us_travel"):
            # USExpCommDestin rows for col 1..4 are col, col+4, col+8
            for line_idx, dest_line in enumerate(us_dest_lines[:3]):
                put(0, f"USExpCommDestin{col_idx + line_idx * 4}", dest_line)
            if cvs.get("us_max_distance_from_border_km") is not None:
                put(0, f"KBFromBorder{col_idx}", str(cvs["us_max_distance_from_border_km"]))
            if us_trips_mo is not None:
                put(0, f"USExpTrips{col_idx}", us_trips_mo)

        # --- Page 2 Top: Machinery & Equipment + Special/Seasonal Use per column ---
        put(1, f"MEAutoNo{col_idx}", unit_label)
        put(1, f"MEAutoYear{col_idx}", year_str)
        put(1, f"MEAutomake{col_idx}", make_model)

        # Match mounted equipment row for this unit
        eq_idx = unit_num - 1
        if eq_idx < len(equipment_rows):
            eq = equipment_rows[eq_idx]
            desc_lines = _wrap_lines(str(eq.get("description") or ""), 94.0, _FONT_REG, 7.0, 3)
            for l_idx, dline in enumerate(desc_lines[:3]):
                put(1, f"MEDescribe{col_idx + l_idx * 4}", dline)
            check_yn(1, f"Exclude{col_idx}", eq.get("opcf_30_excluded"))
            if eq.get("ownership") == "owned":
                check(1, f"Owned{col_idx}", "Y")
            elif eq.get("ownership") == "leased":
                check(1, f"Owned{col_idx}", "N")
            if eq.get("value") is not None:
                put(1, f"MEValue{col_idx}", _fmt_money(eq["value"]))

        # Special / Seasonal Use: Special{col}1='1' (Special), Special{col}2='2' (Seasonal), Special{col}='3' (None)
        if cvs.get("snow_removal") is True:
            check(1, f"Special{col_idx}2", "2")
            put(1, f"MEUse{col_idx}", _clean(cvs.get("snow_removal_details")) or "Snow removal / road salting")
        elif cvs.get("snow_removal") is False:
            check(1, f"Special{col_idx}", "3")

    # --- Page 2 Section 4: Filings Required (4 rows) ---
    filings = list(cvs.get("filings") or [])
    if not filings and (cvs.get("us_filing_required") or cvs.get("us_dot_or_mc_number")):
        filings = [{
            "auto_no": "ALL" if len(contract.get("vehicles") or []) > 1 else "1",
            "jurisdiction": cvs.get("us_destinations") or "U.S.A.",
            "us_dot_number": cvs.get("us_dot_or_mc_number"),
            "docket_number": None,
            "filing_type": "US Filing" if cvs.get("us_filing_required") else None,
            "filing_name": policy.get("named_insureds_display"),
        }]
    for idx, filing in enumerate(filings[:4], start=1):
        put(1, f"FilingsAutoNo{idx}", filing.get("auto_no"))
        put(1, f"FilingsList{idx}", filing.get("jurisdiction"))
        put(1, f"USDot{idx}", filing.get("us_dot_number"))
        put(1, f"Docket{idx}", filing.get("docket_number"))
        put(1, f"TypeofFilling{idx}", filing.get("filing_type"))
        put(1, f"FillingName{idx}", filing.get("filing_name"))

    # --- Page 2 Section 5: Non-Owned Vehicles / Trailers ---
    check_yn(1, "Liability1", cvs.get("liability_assumed_under_contract"))
    needs_27b = cvs.get("needs_opcf_27b")
    if needs_27b is None and cvs.get("non_owned_auto_exposure") is not None:
        needs_27b = cvs.get("non_owned_auto_exposure")
    check_yn(1, "NonOwned1", needs_27b)

    for idx, row in enumerate((cvs.get("non_owned_vehicles") or [])[:3], start=1):
        put(1, f"NonOwnedVehType{idx}", row.get("vehicle_type"))
        if row.get("avg_count") is not None:
            put(1, f"AvgNoOfvehicles{idx}", str(row["avg_count"]))
        if row.get("avg_value") is not None:
            put(1, f"AvegareValue{idx}", _fmt_money(row["avg_value"]))
        if row.get("max_count") is not None:
            put(1, f"MaxNoOfvehicles{idx}", str(row["max_count"]))
        if row.get("most_expensive_value") is not None:
            put(1, f"MostExpValue{idx}", _fmt_money(row["most_expensive_value"]))

    public_flag = cvs.get("public_transportation")
    if public_flag is None:
        if any(
            cvs.get(k) is True
            for k in ("carries_passengers_for_hire", "emergency_or_municipal_use", "driving_school_use")
        ):
            public_flag = True
        elif all(
            cvs.get(k) is False
            for k in ("carries_passengers_for_hire", "emergency_or_municipal_use", "driving_school_use")
        ):
            public_flag = False
    check_yn(1, "Public1", public_flag)

    # --- Page 2 Section 6: Remarks (Remarks1..Remarks16) ---
    remark_chunks: list[str] = []
    if sheet_count > 1:
        remark_chunks.append(f"Schedule Sheet {sheet_index + 1} of {sheet_count} (Total Fleet Units: {len(contract.get('vehicles') or [])}).")
    if cvs.get("cvor_safety_rating"):
        rating = str(cvs["cvor_safety_rating"]).replace("_", " ").title()
        viol = f" (Violation Rate: {cvs['cvor_violation_rate_pct']}%)" if cvs.get("cvor_violation_rate_pct") is not None else ""
        remark_chunks.append(f"CVOR Safety Rating: {rating}{viol}.")
    if cvs.get("dangerous_goods"):
        dg = _clean(cvs.get("dangerous_goods_details")) or "Yes"
        exp = " [Includes Explosives/Radioactive]" if cvs.get("explosives_or_radioactive") else ""
        remark_chunks.append(f"Dangerous Goods (TDG): {dg}{exp}.")
    if cvs.get("leased_or_rented_to_others"):
        remark_chunks.append(f"Leased/Rented to Others: {_clean(cvs.get('leased_or_rented_details')) or 'Yes'}.")
    if cvs.get("trailer_details"):
        remark_chunks.append(f"Trailers: {_clean(cvs['trailer_details'])}.")
    if cvs.get("driver_control_notes"):
        remark_chunks.append(f"Driver Controls: {_clean(cvs['driver_control_notes'])}.")
    if cvs.get("non_owned_auto_details"):
        remark_chunks.append(f"Non-Owned Auto: {_clean(cvs['non_owned_auto_details'])}.")
    if cvs.get("five_year_loss_summary"):
        remark_chunks.append(f"5-Year Loss Summary: {_clean(cvs['five_year_loss_summary'])}.")
    if cvs.get("specialty_use_details"):
        remark_chunks.append(f"Specialty Use: {_clean(cvs['specialty_use_details'])}.")
    if fleet:
        basis_map = {
            "opcf_21b_blanket": "OPCF 21B Blanket Basis",
            "opcf_21a_monthly_reporting": "OPCF 21A Monthly Reporting",
            "scheduled": "Scheduled Fleet",
        }
        basis_txt = basis_map.get(str(fleet.get("endorsement_basis") or ""), "")
        lr = _to_float(fleet_summary.get("aggregate_loss_ratio_pct"))
        lr_txt = f", Aggregate Loss Ratio: {lr:.1f}%" if lr is not None else ""
        if basis_txt or lr_txt:
            remark_chunks.append(f"Fleet Schedule: {basis_txt or 'Fleet'}{lr_txt}.")
        if fleet.get("notes"):
            remark_chunks.append(f"Fleet Notes: {_clean(fleet['notes'])}.")
    if cvs.get("additional_notes"):
        remark_chunks.append(_clean(cvs["additional_notes"]))

    all_remark_lines: list[str] = []
    for chunk in remark_chunks:
        all_remark_lines.extend(_wrap_lines_all(chunk, 565.0, _FONT_REG, 7.6))
    remark_lines = all_remark_lines[:16]
    if len(all_remark_lines) > 16:
        remark_lines = [*all_remark_lines[:15], "Additional remarks continued on attached continuation sheet."]
        if sheet_index == 0:
            overflow_sections.append(("Section 6 — Remarks (Full Continuation)", "\n".join(remark_chunks)))
    for idx, line in enumerate(remark_lines[:16], start=1):
        put(1, f"Remarks{idx}", line)

    gen_date = _fmt_slash_date(policy.get("generation_date") or app_now().date())
    put(1, "date1", gen_date)

    return texts, checks, overflow_sections


def _render_overlay_page(
    page_idx: int,
    texts: dict[tuple[int, str], str],
    checks: list[tuple[int, str, str]],
    text_boxes: dict[tuple[int, str], tuple[float, float, float, float]],
    button_boxes: dict[tuple[int, str, str], tuple[float, float, float, float]],
) -> bytes:
    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=(_PAGE_WIDTH, _PAGE_HEIGHT))
    c.setFillColorRGB(0, 0, 0)

    for (p_idx, name), value in texts.items():
        if p_idx != page_idx:
            continue
        rect = text_boxes.get((p_idx, name))
        if rect is None:
            continue
        bold = name in {"POL/BINDER NUMBER", "INSURANCE COMP", "Name1page1"}
        center = name.startswith(("Loc", "AutoNo", "AutoYear", "MEAutoNo", "MEAutoYear", "FilingsAutoNo"))
        _draw_text_in_box(c, rect, value, bold=bold, center=center)

    for p_idx, name, state in checks:
        if p_idx != page_idx:
            continue
        rect = button_boxes.get((p_idx, name, state))
        if rect is not None:
            _draw_check_in_box(c, rect)

    c.save()
    return buf.getvalue()


def _render_continuation_pages(
    policy: dict[str, Any],
    overflow_sections: list[tuple[str, str]],
) -> list:
    if not overflow_sections:
        return []
    title_style = ParagraphStyle("CvsContTitle", fontName=_FONT_BOLD, fontSize=11, leading=14, spaceAfter=6)
    head_style = ParagraphStyle("CvsContHead", fontName=_FONT_BOLD, fontSize=9, leading=12, spaceBefore=8, spaceAfter=3)
    body_style = ParagraphStyle("CvsContBody", fontName=_FONT_REG, fontSize=8.5, leading=11.5)
    policy_no = _clean(policy.get("policy_number")) or "Pending"
    insured = _clean(policy.get("named_insureds_display")) or "Named Insured"
    story = [
        Paragraph(f"CSIO Commercial Vehicle Supplement (CA3101e) — Continuation", title_style),
        Paragraph(f"<b>Named Insured:</b> {_esc(insured)} &nbsp;&nbsp;|&nbsp;&nbsp; <b>Policy #:</b> {_esc(policy_no)}", body_style),
        Spacer(1, 8),
    ]
    for heading, content in overflow_sections:
        story.append(Paragraph(_esc(heading), head_style))
        for line in content.splitlines():
            if line.strip():
                story.append(Paragraph(_esc(line), body_style))
                story.append(Spacer(1, 3))
    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=(_PAGE_WIDTH, _PAGE_HEIGHT), leftMargin=42, rightMargin=42, topMargin=42, bottomMargin=42).build(story)
    buf.seek(0)
    return list(PdfReader(buf).pages)


def render_commercial_vehicle_supplement(context: dict[str, Any]) -> io.BytesIO:
    """Render a flattened, pure-PDF CSIO Commercial Vehicle Supplement (CA3101e)."""
    text_boxes, button_boxes = _master_geometry()
    master_bytes = _master_pdf_bytes()
    vehicles = list(context["data"]["contract"].get("vehicles") or [])
    indexed = list(enumerate(vehicles, start=1))
    chunks = [indexed[i : i + 4] for i in range(0, len(indexed), 4)] or [[]]

    writer = PdfWriter()
    overflow_sections: list[tuple[str, str]] = []
    for sheet_idx, chunk in enumerate(chunks):
        texts, checks, sheet_overflow = _build_sheet_fields(
            context, chunk, sheet_index=sheet_idx, sheet_count=len(chunks),
        )
        overflow_sections.extend(sheet_overflow)
        master = PdfReader(io.BytesIO(master_bytes))
        for page_idx in (0, 1):
            page = writer.add_page(master.pages[page_idx])
            if "/Annots" in page:
                del page[NameObject("/Annots")]
            overlay_bytes = _render_overlay_page(page_idx, texts, checks, text_boxes, button_boxes)
            overlay_page = PdfReader(io.BytesIO(overlay_bytes)).pages[0]
            page.merge_page(overlay_page)

    for cont_page in _render_continuation_pages(context["data"]["policy"], overflow_sections):
        writer.add_page(cont_page)

    if "/AcroForm" in writer._root_object:
        del writer._root_object[NameObject("/AcroForm")]
    policy_no = _clean(context["data"]["policy"].get("policy_number"))
    title = f"CSIO Commercial Vehicle Supplement - {policy_no}" if policy_no else "CSIO Commercial Vehicle Supplement"
    writer.add_metadata({"/Title": title})

    output = io.BytesIO()
    writer.write(output)
    output.seek(0)
    return output


def _resolve_cvs_category() -> models.DocumentCategory:
    configured = SettingsService.get("cvs_document_category_name", default="APPLICATION")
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
        "No active client document category is available for saving the Commercial Vehicle Supplement.", 409,
    )


def generate_commercial_vehicle_supplement(
    quote,
    *,
    revision=None,
    saved_quote: bool = False,
    version: int | None = None,
):
    """Generate and persist a flattened CSIO Commercial Vehicle Supplement (CA3101e) PDF."""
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
                "The saved policy or quote changed. Reload the source and try again.", 409,
            )
    context = service.build_document_context(quote, revision, saved_quote=saved_quote)
    if context["contract_type"] != "auto":
        raise PolicyRewriteQuoteError(
            "Commercial Vehicle Supplements are only available for Auto / Fleet policies.", 422,
        )

    category = _resolve_cvs_category()

    def _write_pdf(output_path: Path):
        stream = render_commercial_vehicle_supplement(context)
        Path(output_path).write_bytes(stream.getvalue())

    return service.store_document(
        quote,
        context,
        name="CSIO Commercial Vehicle Supplement",
        category=category,
        render=_write_pdf,
        audit_changes={
            "document_kind": "commercial_vehicle_supplement",
            "vehicle_count": len(context["data"]["contract"].get("vehicles") or []),
        },
    )

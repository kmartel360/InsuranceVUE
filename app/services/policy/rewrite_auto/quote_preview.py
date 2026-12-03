"""Read-only Applied Auto quote preview owned by the policy rewrite.

Entered vehicle data supplies identity/use/history. The first detailed carrier
printout supplies rated coverage and premiums, never the comparison summary.
Absent optional coverages are declined; missing required evidence stays unknown.
"""

from contextlib import nullcontext
import json
import re
from datetime import date
from decimal import Decimal, InvalidOperation

import pdfplumber

from app.services.policy.rewrite_lines.base import add_months
from .applied_systems_auto_extractor import (
    AppliedSystemsExtractor, _parse_date, _parse_vehicle_page,
)
from .coverage_catalogue import get_coverage_catalogue
from .pak_catalogue import extract_endorsement_packages


_NUMBER = r"\d[\d,]*(?:\.\d+)?(?:[ \t]*[MK]\b)?"
_MAX_PARSED_AMOUNT = Decimal("1000000000000")
_DETAIL = re.compile(
    r"^([\w][\w '&.\-]*)\n(?:[\w\-]+[ \t]*\|[ \t]*)?"
    r"(?:New Business|Renewal(?: Business)?|Policy Change|Endorsement)\s*\|\s*"
    r"Effective Date:\s*(\d{2}/\d{2}/\d{4})", re.M | re.I,
)
_VEHICLE_FOOTER = re.compile(r"^(\d+)\s+of\s+\d+\s*\|\s*(\d{4})\s+(.+)$", re.M)
_SOURCE_VEHICLE = re.compile(r"Vehicle\s+(\d+)\s+of\s+\d+\s*\|", re.I)
_LEASE_ENDORSEMENT = (
    r"^#?(?:OPCF[ \t]*)?"
    r"(?:5A\b|5[ \t]+Rent[ \t]+or[ \t]+Lease[ \t]+Inc\.(?=[ \t]|$))"
)


def _amount(raw):
    if raw is None:
        return None
    value = raw.strip().upper().replace(",", "").replace("$", "").replace(" ", "")
    if not value:
        return None
    multiplier = 1000000 if value.endswith("M") else 1000 if value.endswith("K") else 1
    number_part = value.rstrip("MK")
    if not number_part:
        return None
    try:
        numeric = Decimal(number_part) * multiplier
    except InvalidOperation:
        return None
    if not numeric.is_finite() or abs(numeric) > _MAX_PARSED_AMOUNT:
        return None
    return float(numeric)


def _parse_non_negative_int(raw):
    if not raw:
        return None
    cleaned = raw.replace(",", "").strip()
    return int(cleaned) if cleaned.isdigit() else None


def _first_amount(text, pattern):
    match = re.search(pattern + rf"[ \t]+\(?\$?({_NUMBER})", text, re.I | re.M)
    return _amount(match.group(1)) if match else None


_BENEFIT_NONE_VALUES = {
    "additional_catastrophic": {"med_rehab_catastrophic": False},
    "income_replacement": {"income_replacement": "none"},
    "non_earner": {"non_earner": "none"},
    "caregiver": {"caregiver": "none", "caregiver_condition": None},
    "housekeeping": {"housekeeping": "none", "housekeeping_condition": None},
    "dependant_care": {"dependant_care": "none"},
    "death": {"death_benefit": "none"},
    "funeral": {"funeral": "none"},
    "lost_education": {"lost_education": "none"},
    "visitors_expenses": {"visitors_expenses": False},
    "personal_items": {"personal_items": False},
    "indexation": {"indexation": False},
}


def _unselected_benefit_defaults(catalogue):
    """Map omitted optional benefits to none without overriding required benefits."""
    defaults = {
        "med_rehab_upgrade": "none",
    }
    if catalogue:
        for benefit in catalogue["benefits"]:
            if not benefit["required"]:
                defaults.update(_BENEFIT_NONE_VALUES.get(benefit["code"], {}))
    else:
        for values in _BENEFIT_NONE_VALUES.values():
            defaults.update(values)
    return defaults


def _operator_column_count(text):
    """Count rated operator columns between 'Operator' and 'TOTALS'."""
    match = re.search(r"^Operator[ \t]+(.+?)[ \t]+TOTALS\b", text, re.M | re.I)
    if not match:
        return 1
    tokens = [tok for tok in match.group(1).split() if tok.strip()]
    return max(1, len(tokens))


_TRAILING_WRAP = re.compile(
    r"(?:[ \t]+(?:\)|etc\.\)|\(Increased\)|Rehabilitation,\s*and Attendant Care(?:\s*\(Increased\))?))+[ \t]*$",
    re.I,
)


def _line_premium(line, operator_count=1):
    """Extract the TOTALS column premium from a single carrier breakdown row."""
    cleaned = _TRAILING_WRAP.sub("", line).strip()
    if not cleaned:
        return None
    if re.search(r"(?:^|[ \t])Inc\.(?:[ \t]+Inc\.)+[ \t]*$", cleaned, re.I):
        return 0.0
    # Scan backwards for contiguous numeric/currency tokens at the end of the line,
    # stopping at non-premium tokens (e.g. "M", "K", "Ded.", "(75)*", "/").
    tokens = cleaned.split()
    trailing = []
    for tok in reversed(tokens):
        if re.fullmatch(r"\$?\d[\d,]*(?:\.\d{2})?", tok):
            parsed = _amount(tok)
            if parsed is None:
                break
            trailing.append(parsed)
        else:
            break
    trailing.reverse()
    if len(trailing) < 2:
        return None
    # Guard against limit ratios like "250 / 50" when no premiums follow.
    max_cols = min(len(trailing), operator_count + 1)
    for k in range(max_cols, 1, -1):
        cols = trailing[-k:]
        # Make sure the first column of this candidate isn't immediately preceded by "/"
        prefix_idx = len(tokens) - k - 1
        if prefix_idx >= 0 and tokens[prefix_idx] == "/":
            continue
        if abs(sum(cols[:-1]) - cols[-1]) < 0.01:
            return round(cols[-1], 2)
    return None


def _pattern_premium(text, pattern, operator_count=1):
    """Return the first rated TOTALS premium matching a line-start pattern."""
    best = None
    for match in re.finditer(pattern + r"[^\n]*", text, re.M | re.I):
        value = _line_premium(match.group(0), operator_count)
        if value is not None:
            if value > 0:
                return value
            if best is None:
                best = value
    return best


def _coverage_rows(text, *, rated, warnings, catalogue=None, extract_premiums=False,
                   endorsement_packages=None):
    # Continuations may break a benefit label across lines.
    text = re.sub(r"\n(?:Rehabilitation,\s*and Attendant Care|etc\.)", " ", text)
    text = re.sub(
        rf"(^[ \t]*(?:-\s*)?Death[^/\n]*/[ \t]*)([^\n]*)\n[ \t]*(\$?{_NUMBER})[ \t]*$",
        r"\1\3 \2", text, flags=re.M | re.I,
    )
    op_cols = _operator_column_count(text) if extract_premiums else 1
    rows = {}

    def put(code, *, limit=None, deductible=None, included=True, notes=None,
            quoted_premium=None, quoted_premium_breakdown=None):
        rows[code] = {
            "coverage_code": code, "limit_amount": limit, "deductible": deductible,
            "quoted_premium": quoted_premium if included else None,
            "quoted_premium_breakdown": quoted_premium_breakdown if included else None,
            "is_waived": not included, "endorsements": [], "notes": notes,
        }

    for code, pattern, kind in [
        ("tpl", r"^Bodily Injury", "limit"),
        ("dcpd", r"^Direct Compensation(?:\s*-\s*Property Damage)?", "deductible"),
        ("collision", r"^Collision", "deductible"),
        ("all_perils", r"^All Perils", "deductible"),
        ("comprehensive", r"^Comprehensive", "deductible"),
        ("specified_perils", r"^Specified Perils", "deductible"),
        ("loss_of_use", r"^#?20A?\s+Loss of Use", "limit"),
        ("opcf27", r"^#?27\s+(?:Liab to Unowned Veh\.?|Non-Owned Automobile)", "limit"),
        ("opcf_44", r"^#?44(?:R)?\s+Family Protection", "limit"),
    ]:
        value = _first_amount(text, pattern)
        if value is not None:
            prem = _pattern_premium(text, pattern, op_cols) if extract_premiums else None
            breakdown = None
            if code == "tpl" and extract_premiums:
                bi_prem = prem
                pd_prem = _pattern_premium(text, r"^Property Damage", op_cols)
                if bi_prem is not None or pd_prem is not None:
                    prem = round((bi_prem or 0.0) + (pd_prem or 0.0), 2)
                    breakdown = {}
                    if bi_prem is not None:
                        breakdown["bodily_injury"] = bi_prem
                    if pd_prem is not None:
                        breakdown["property_damage"] = pd_prem
            put(code, **{kind: value}, quoted_premium=prem, quoted_premium_breakdown=breakdown)
    for code, pattern in [
        ("uninsured", r"^Uninsured Automobile"),
        ("opcf_5a", _LEASE_ENDORSEMENT),
        ("opcf_23a", r"^#?(?:OPCF\s*)?23A\b"),
        ("opcf48", r"^#?(?:OPCF\s*)?48\b"),
        ("accident_forgiveness", r"^(?:Accident Waiver|Forgive\s*&\s*Forget)"),
        ("conviction_protection", r"^(?:Minor Conviction Protection|Conviction Free)"),
    ]:
        if re.search(pattern, text, re.M | re.I):
            prem = _pattern_premium(text, pattern, op_cols) if extract_premiums else None
            put(code, quoted_premium=prem)
    for code, decline_pattern in [
        (
            "accident_forgiveness",
            r"(?:Accident Waiver|Claims Forgiveness|Forgive\s*&\s*Forget)[^\n]*\b(?:not (?:supported|offered|available)|ineligible)\b"
            r"|ineligible for (?:Claims Forgiveness|Accident (?:Waiver|Forgiveness))\b"
            r"|^Accident Waiver[ \t]+N/A\b",
        ),
        (
            "conviction_protection",
            r"(?:Minor Conviction Protection|Conviction Free)[^\n]*\b(?:not (?:supported|offered|available)|ineligible)\b"
            r"|^Minor Conviction Protection[ \t]+N/A\b",
        ),
        (
            "loss_of_use",
            r"(?:OPCF\s*20\b|#?20\s+Loss of Use)[^\n]*\bnot (?:supported|offered|available)\b"
            r"|^#?20\s+Loss of Use[ \t]+N/A\b",
        ),
    ]:
        if re.search(decline_pattern, text, re.M | re.I):
            put(code, included=False)
    if re.search(
        r"^(?:#?(?:OPCF[ \t]*)?49\b|Direct Compensation[^\n]*\b(?:Declined|Opt[- ]?out)\b)",
        text, re.M | re.I,
    ):
        put("dcpd", included=False, notes=json.dumps({"catalogue_dcpd_selection": "declined"}))
    duration = re.search(r"^(?:#?43[AR]?|OPCF\s*43[AR]?)\b.*?(\d+)\s*months", text, re.M | re.I)
    if duration:
        opcf43_prem = _pattern_premium(text, r"^(?:#?43[AR]?|OPCF\s*43[AR]?)\b", op_cols) if extract_premiums else None
        put("opcf_43", notes=duration.group(1), quoted_premium=opcf43_prem)
    elif re.search(r"^(?:#?43[AR]?|OPCF\s*43[AR]?)\s+(?:Limited\s+)?(?:Waiver|Removing)\s+(?:of\s+)?Depreciation", text, re.M | re.I):
        opcf43_prem = _pattern_premium(text, r"^(?:#?43[AR]?|OPCF\s*43[AR]?)\b", op_cols) if extract_premiums else None
        put("opcf_43", quoted_premium=opcf43_prem)

    # Ensure coverages bundled in a recognized carrier PAK are marked included
    # even when the carrier printout omits individual sub-endorsement rows.
    for pack in endorsement_packages or []:
        for cov_code in pack.get("coverage_codes") or []:
            if cov_code == "loss_of_use" and rows.get("dcpd", {}).get("is_waived"):
                continue
            if cov_code not in rows:
                put(cov_code)

    ab = _unselected_benefit_defaults(catalogue)
    ab_breakdown = {}
    for field, pattern, allowed in [
        ("income_replacement", r"^(?:-\s*)?Income Replacement", {400: "400", 600: "600", 800: "800", 1000: "1000"}),
        ("non_earner", r"^(?:-\s*)?Non-Earner", {185: "185"}),
        ("funeral", r"^(?:-\s*)?Funeral", {6000: "6000", 8000: "8000"}),
        # Ontario Dependant Care is $75 first / $25 each additional up to $150/week;
        # carriers like Pembridge print "(75)*" and Applied summaries print "(75)".
        ("dependant_care", r"^(?:-\s*)?Dependant Care", {75: "150", 150: "150"}),
    ]:
        value = _first_amount(text, pattern)
        if value in allowed:
            ab[field] = allowed[value]
        elif value is not None:
            # Keep source amounts in the note object. The controlled editor shows
            # unfamiliar recorded values instead of coercing them to a preset.
            ab[field] = str(int(value)) if value.is_integer() else str(value)
            warnings.append(f"Review unfamiliar {field.replace('_', ' ')} amount: {value:g}.")
        if extract_premiums and value is not None:
            b_prem = _pattern_premium(text, pattern, op_cols)
            if b_prem is not None:
                ab_breakdown[field] = b_prem
    lost_ed = re.search(r"^(?:-\s*)?Lost Education(?:al)? Expenses(.*)$", text, re.M | re.I)
    if lost_ed:
        tail_amounts = [
            val for m in re.finditer(rf"\(?\$?({_NUMBER})", lost_ed.group(1))
            if (val := _amount(m.group(1))) is not None
        ]
        # Standard Ontario Lost Education is $15,000. Carriers such as Pembridge omit the
        # limit column and print only PRIN. and TOTALS premiums (e.g. "1 1"), while
        # entered summaries may print "(0)".
        if (
            not tail_amounts
            or tail_amounts[0] == 15000
            or (len(tail_amounts) == 1 and tail_amounts[0] == 0)
            or (rated and len(tail_amounts) == 2 and tail_amounts[0] == tail_amounts[1] and tail_amounts[0] < 1000)
        ):
            ab["lost_education"] = "15k"
        else:
            value = tail_amounts[0]
            ab["lost_education"] = str(int(value)) if value.is_integer() else str(value)
            warnings.append(f"Review unfamiliar lost education amount: {value:g}.")
        if extract_premiums:
            b_prem = _line_premium(lost_ed.group(0), op_cols)
            if b_prem is not None:
                ab_breakdown["lost_education"] = b_prem
    death = re.search(rf"^(?:-\s*)?Death[ \t]+\(?\$?({_NUMBER})(?:[ \t]*/[ \t]*\$?({_NUMBER}))?", text, re.M | re.I)
    if death:
        spouse = _amount(death.group(1))
        dependant = _amount(death.group(2))
        if spouse is not None and dependant is not None:
            ab["death_benefit"] = f"{spouse / 1000:g}k_{dependant / 1000:g}k"
        elif spouse is not None:
            ab["source_death_spouse_amount"] = spouse
            warnings.append("Death benefit dependant amount is not recorded; confirm the pair.")
        if extract_premiums:
            b_prem = _pattern_premium(text, r"^(?:-\s*)?Death\b", op_cols)
            if b_prem is not None:
                ab_breakdown["death_benefit"] = b_prem
    for field, pattern in [
        ("visitors_expenses", r"^(?:-\s*)?Expenses of Visitors"),
        ("personal_items", r"^(?:-\s*)?Damage to (?:Personal Items|Clothing)"),
        ("indexation", r"^(?:-\s*)?Indexation"),
        ("med_rehab_catastrophic", r"^(?:-\s*)?(?:Additional )?Catastrophic Impairment"),
    ]:
        if re.search(pattern, text, re.M | re.I):
            ab[field] = True
            if extract_premiums:
                b_prem = _pattern_premium(text, pattern, op_cols)
                if b_prem is not None:
                    ab_breakdown[field] = b_prem
    medical = _first_amount(text, r"^(?:-\s*)?Medical,\s*Rehabilitation and Attendant Care")
    if medical is not None:
        ab["med_rehab_upgrade"] = {65000: "none", 130000: "130k", 1000000: "1m"}.get(medical, str(medical))
        if extract_premiums:
            b_prem = _pattern_premium(text, r"^(?:-\s*)?Medical,\s*Rehabilitation and Attendant Care", op_cols)
            if b_prem is not None:
                ab_breakdown["med_rehab_upgrade"] = b_prem
    for field, label, value in [
        ("caregiver", "Caregiver", "250_50"),
        ("housekeeping", r"Housekeeping\s*&?\s*Home Maintenance Expense", "100"),
    ]:
        match = re.search(rf"^(?:-\s*)?{label}([^\n]*)(?:\n(\(Impairment\)|\(Catastrophic Only\)))?", text, re.M | re.I)
        if match:
            ab[field] = value
            detail = match.group(0).lower()
            if "catastrophic only" in detail:
                ab[field + "_condition"] = "catastrophic_only"
            elif "impairment" in detail:
                ab[field + "_condition"] = "impairment"
            if extract_premiums:
                b_prem = _pattern_premium(text, rf"^(?:-\s*)?{label}", op_cols)
                if b_prem is not None:
                    ab_breakdown[field] = b_prem
    if re.search(r"^Accident Benefits\b", text, re.M | re.I) or ab:
        ab_total = None
        if extract_premiums:
            ab_base = _pattern_premium(text, r"^Accident Benefits\b", op_cols)
            opt_total_match = re.search(
                r"^Optional Accident Benefits\s*\(\s*Total\s*\$?([\d,]+(?:\.\d{2})?)\s*\)",
                text, re.M | re.I,
            )
            opt_total = _amount(opt_total_match.group(1)) if opt_total_match else None
            if opt_total is None and ab_breakdown:
                opt_total = round(sum(ab_breakdown.values()), 2)
            ordered_ab = {}
            if ab_base is not None:
                ordered_ab["base"] = ab_base
            if opt_total is not None:
                ordered_ab["optional_total"] = opt_total
            ordered_ab.update(ab_breakdown)
            ab_breakdown = ordered_ab
            if ab_base is not None or opt_total is not None:
                ab_total = round((ab_base or 0.0) + (opt_total or 0.0), 2)
        put(
            "accident_benefits",
            notes=json.dumps(ab),
            quoted_premium=ab_total,
            quoted_premium_breakdown=ab_breakdown or None,
        )
    if rated:
        # A complete carrier coverage table is evidence that unlisted physical
        # damage is not selected. Other omitted fields are not defaulted.
        for code in ("collision", "all_perils", "comprehensive", "specified_perils"):
            if code not in rows:
                put(code, included=False)
    return list(rows.values())


def _column_values(words, labels):
    """Values immediately above a label row, assigned by actual x positions."""
    if not labels:
        return {}
    first_candidates = [word for word in words if word["text"] == labels[0]]
    starts = None
    for first in first_candidates:
        top = first["top"]
        row = [first]
        for label in labels[1:]:
            match = next(
                (word for word in words if word["text"] == label and abs(word["top"] - top) <= 2),
                None,
            )
            if match is None:
                row = None
                break
            row.append(match)
        if row is not None:
            starts = row
            break
    if not starts:
        return {}
    top = starts[0]["top"]
    above = [word for word in words if 2 < top - word["top"] < 18]
    return {
        label: " ".join(word["text"] for word in above
                       if start["x0"] - 2 <= word["x0"] <
                       (starts[index + 1]["x0"] - 2 if index + 1 < len(starts) else float("inf")))
        for index, (label, start) in enumerate(zip(labels, starts))
    }


def build_auto_quote_preview(extracted, pdf_path, *, pdf=None):
    pages = extracted["metadata"]["pages_text"]
    detailed = [(index, match) for index, text in enumerate(pages) if (match := _DETAIL.search(text))]
    warnings = []
    if not extracted["vehicles"] and not extracted["drivers"]:
        raise ValueError("No vehicles or drivers found. Use an Applied text-layer Auto quote PDF.")
    if len(detailed) > 1:
        warnings.append("Multiple detailed carrier quotes found. The first detailed carrier quote is selected; review the carrier.")
    selected = detailed[0] if detailed else None
    if not selected:
        warnings.append("No detailed carrier quote found. Entered coverages are shown; rated selections and premiums need review.")
    selected_pages = pages[selected[0]:detailed[1][0] if len(detailed) > 1 else len(pages)] if selected else []
    breakdown_start = re.compile(r"Class/Liability/Collision|^Coverages\s+Limit/Ded\.", re.M)
    rates_header = re.compile(r"^Effective Date\s+Book\s+Territory\b", re.M)
    blocks = {}
    pending = ""
    for text in selected_pages:
        if _SOURCE_VEHICLE.search(text) or re.search(r"Driver\s+\d+\s+of\s+\d+\s*\|", text):
            continue
        footer = _VEHICLE_FOOTER.search(text)
        if footer:
            key = int(footer.group(1))
            blocks[key] = pending + "\n" + text
            pending = ""
        elif blocks:
            last_key = next(reversed(blocks))
            starts_new_vehicle = (
                bool(breakdown_start.search(blocks[last_key]) and breakdown_start.search(text))
                or bool(rates_header.search(blocks[last_key]) and rates_header.search(text))
            )
            if not starts_new_vehicle:
                blocks[last_key] += "\n" + text
            else:
                pending += "\n" + text
        else:
            pending += "\n" + text
    if pending:
        warnings.append("Some carrier detail could not be matched to a vehicle; review the source PDF.")
    effective = _parse_date(selected[1].group(2)) if selected else None
    if not effective:
        for text in pages:
            match = re.search(r"Effective Date:\s*(\d{2}/\d{2}/\d{4})", text)
            if match:
                effective = _parse_date(match.group(1))
                break
    catalogue = None
    if effective and date.fromisoformat(effective) >= date(2016, 6, 1):
        catalogue = get_coverage_catalogue(date.fromisoformat(effective))
    else:
        warnings.append("Confirm a supported effective date before editing imported coverages.")
    vehicles = []
    words_cache = {}
    pdf_ctx = nullcontext(pdf) if pdf is not None else pdfplumber.open(pdf_path)
    with pdf_ctx as active_pdf:
        def page_words(idx):
            if idx not in words_cache:
                words_cache[idx] = active_pdf.pages[idx].extract_words()
            return words_cache[idx]

        vehicle_pages = [(i, text) for i, text in enumerate(pages) if _SOURCE_VEHICLE.search(text)]
        for order, (page_index, text) in enumerate(vehicle_pages):
            number = int(_SOURCE_VEHICLE.search(text).group(1))
            # Coverages may continue before the next driver header on a page.
            end = vehicle_pages[order + 1][0] if order + 1 < len(vehicle_pages) else len(pages)
            entered = text
            for following in pages[page_index + 1:end]:
                prefix = re.split(r"Driver\s+\d+\s+of\s+\d+\s*\|", following, maxsplit=1)[0]
                if re.search(r"Disclaimer|Company 12 Months|Vehicles TOTALS", prefix):
                    break
                entered += "\n" + prefix
                if prefix != following:
                    break
            base = _parse_vehicle_page(entered)
            words = page_words(page_index)
            use = _column_values(words, ["Primary", "Annual", "Business", "Daily"])
            leased_cols = _column_values(words, ["Garaging", "Single", "MVD", "Leased", "Cylinders"])
            leased_val = (leased_cols.get("Leased") or "").strip().lower()
            ownership = (
                "leased" if leased_val == "yes"
                else "owned" if leased_val == "no"
                else base.get("ownership")
            )
            rated = blocks.get(number)
            if rated:
                footer = _VEHICLE_FOOTER.search(rated)
                expected = f'{base["make"]} {base["model"]}'.casefold()
                actual = re.sub(r"\s*\(\d+\)\s*$", "", footer.group(3)).casefold() if footer else ""
                if not footer or int(footer.group(2)) != base["year"] or actual != expected:
                    warnings.append(f"Vehicle {number}: rated vehicle identity does not match the entered vehicle; rated values were not applied.")
                    rated = None
            if selected and not rated:
                warnings.append(f"Vehicle {number}: no matching rated detail; entered coverages need review.")
            complete_table = bool(
                rated
                and re.search(r"Class/Liability/Collision|^Coverages\s+Limit/Ded\.", rated, re.M)
                and re.search(r"^Total Premium", rated, re.M)
            )
            if rated and not complete_table:
                warnings.append(f"Vehicle {number}: incomplete carrier coverage table; verify coverage selections against the quote.")
            source_text = rated or entered
            op_cols = _operator_column_count(source_text) if rated else 1
            endorsement_packages, raw_packages, pak_sublines = extract_endorsement_packages(
                source_text,
                op_cols=op_cols,
                extract_premiums=bool(rated),
                line_premium_fn=_line_premium,
            )
            coverages = _coverage_rows(
                source_text, rated=complete_table, warnings=warnings, catalogue=catalogue,
                extract_premiums=bool(rated), endorsement_packages=endorsement_packages,
            )
            if catalogue:
                present = {row["coverage_code"] for row in coverages}
                for definition in catalogue["coverages"]:
                    code = definition["code"]
                    if code in present:
                        continue
                    if code == "accident_benefits":
                        coverages.append({
                            "coverage_code": code, "limit_amount": None, "deductible": None,
                            "quoted_premium": None, "quoted_premium_breakdown": None,
                            "is_waived": False, "endorsements": [],
                            "notes": json.dumps(_unselected_benefit_defaults(catalogue)),
                        })
                    elif code == "dcpd" or definition["required"]:
                        coverages.append({
                            "coverage_code": code, "limit_amount": None, "deductible": None,
                            "quoted_premium": None, "quoted_premium_breakdown": None,
                            "is_waived": True, "is_unrecorded": True,
                            "endorsements": [], "notes": None,
                        })
                    else:
                        coverages.append({
                            "coverage_code": code, "limit_amount": None, "deductible": None,
                            "quoted_premium": None, "quoted_premium_breakdown": None,
                            "is_waived": True, "endorsements": [], "notes": None,
                        })
            rating = re.search(r"Class/Liability/Collision\s+([\w]+)/([\w]+)/([\w]+)", rated or "")
            premiums = re.findall(r"^Total Premium\s+\$(\d[\d,]*(?:\.\d{2})?)", rated or "", re.M)
            roles = re.findall(r"^(.+?)\s*\((Prn|Sec|Occ|Exc)\)\s*$", entered, re.M | re.I)
            business_km = _parse_non_negative_int(use.get("Business"))
            vehicles.append({
                **{key: base.get(key) for key in ("year", "make", "model", "vin", "purchase_date", "purchase_condition", "km_at_purchase")},
                "ownership": ownership,
                "source_vehicle_number": number, "trim": None,
                "use_code": use.get("Primary", "").lower() or None,
                "annual_km": _parse_non_negative_int(use.get("Annual")),
                "km_one_way": _parse_non_negative_int(use.get("Daily")),
                "business_km": business_km if business_km is not None else 0,
                "class_rating": rating.group(1) if rating else None,
                "liability_star": rating.group(2) if rating else None,
                "collision_star": rating.group(3) if rating else None,
                "vehicle_premium": _amount(premiums[-1]) if premiums else None,
                "coverages": coverages,
                "driver_roles": [{"name": name.strip(), "role": {"prn": "principal", "sec": "secondary", "occ": "occasional", "exc": "excluded"}[role.lower()]} for name, role in roles],
                "source": "carrier_detail" if rated else "entered",
                "packages": raw_packages,
                "endorsement_packages": endorsement_packages,
            })
            unsupported = [
                line.strip()
                for line_idx, line in enumerate(source_text.splitlines())
                if line_idx not in pak_sublines
                and re.match(r"^(?:#|OPCF\s*)\d+", line, re.I)
                and not re.match(_LEASE_ENDORSEMENT, line, re.I)
                and not re.match(r"^(?:#|OPCF\s*)?(?:5A|20A?|23A|27|28A|43[AR]?|44R?|47R|48|49)\b", line, re.I)
            ]
            if unsupported:
                warnings.append(f"Vehicle {number}: unrecognized endorsements require manual review: {'; '.join(unsupported)}.")
        drivers = []
        for source in extracted["drivers"]:
            driver = {key: value for key, value in source.items() if key not in ("id", "license_number")}
            driver.update({"licence_number": source.get("license_number"), "licence_class": None,
                           "licence_province": None, "role": None, "suspensions": []})
            name = f'{source["first_name"]} {source["last_name"]}'.casefold()
            for index, text in enumerate(pages):
                sections = [
                    section for section in re.split(r"(?=Driver\s+\d+\s+of\s+\d+\s*\|)", text, flags=re.I)
                    if re.match(r"Driver\s+\d+\s+of\s+\d+\s*\|", section, re.I)
                ]
                matched = [
                    (sec_idx, section) for sec_idx, section in enumerate(sections)
                    if (header := re.match(r"Driver\s+\d+\s+of\s+\d+\s*\|\s*(.+)", section, re.I))
                    and header.group(1).strip().casefold() == name
                ]
                if not matched:
                    continue
                sec_idx, section = matched[0]
                for line in section.splitlines():
                    match = re.search(r"\b(G1|G2|G|M1|M2|M)\s+\d{2}/\d{2}/\d{4}", line)
                    if match:
                        driver["licence_class"] = match.group(1)
                all_words = page_words(index)
                header_tops = sorted(
                    word["top"] for word_i, word in enumerate(all_words)
                    if word["text"] == "Driver"
                    and word_i + 2 < len(all_words)
                    and all_words[word_i + 1]["text"].isdigit()
                    and all_words[word_i + 2]["text"].lower() == "of"
                    and abs(all_words[word_i + 1]["top"] - word["top"]) < 2
                )
                if len(header_tops) == len(sections):
                    y_min = header_tops[sec_idx] - 2
                    y_max = header_tops[sec_idx + 1] - 2 if sec_idx + 1 < len(header_tops) else float("inf")
                    words = [word for word in all_words if y_min <= word["top"] < y_max]
                else:
                    words = all_words
                number = next((word for word in words if word["text"] == "Number"), None)
                licence = " ".join(word["text"] for word in words if number and 2 < number["top"] - word["top"] < 18)
                province = re.search(r"\b(ON|QC|BC|AB|MB|SK|NB|NS|PE|NL|NT|NU|YT)\b", licence)
                driver["licence_province"] = province.group(1) if province else None
                suspension = re.search(r"\bSuspensions\n(.*?)(?:\nDisclaimer|$)", section, re.S)
                if suspension:
                    for match in re.finditer(r"^(.+?)\s+(\d{2}/\d{2}/\d{4})\s+(\d+)\s+(\d{2}/\d{2}/\d{4})$", suspension.group(1), re.M):
                        driver["suspensions"].append({"description": match.group(1), "date": _parse_date(match.group(2)), "duration_months": int(match.group(3)), "reinstate_date": _parse_date(match.group(4))})
                for claim in driver["claims"]:
                    claim.pop("id", None)
                    claim["source_charge"] = "Yes" if claim.get("at_fault") is True else "No" if claim.get("at_fault") is False else None
                    claim["payments"] = {}
                    vehicle_name = re.search(r"\(([^()]*)\)$", claim.get("description") or "")
                    claim["vehicle_involved"] = vehicle_name.group(1) if vehicle_name else None
                    if vehicle_name:
                        claim["description"] = claim["description"][:vehicle_name.start()].strip()
                payment_labels = [word for word in words if word["text"] == "TP/BI$"]
                for claim, label in zip(driver["claims"], payment_labels):
                    payment_words = [word for word in words if abs(word["top"] - label["top"]) < 2 or 2 < label["top"] - word["top"] < 18]
                    amounts = _column_values(payment_words, ["TP/BI$", "TP/PD$", "AB$", "Coll$", "Other"])
                    claim["payments"] = {key: _amount(raw) if raw else None for key, raw in zip(("tp_bi", "tp_pd", "ab", "collision", "other_pd"), amounts.values())}
                for entry in driver["convictions"]:
                    entry.pop("id", None)
                    if entry.get("severity"):
                        entry["severity"] = entry["severity"].title()
                    speed = re.search(
                        rf"^{re.escape(entry.get('conviction_type') or '')}\s+\d{{2}}/\d{{2}}/\d{{4}}\s+(\d+)\s+(?:Minor|Major|Criminal)\s*$",
                        section, re.M | re.I,
                    )
                    if speed:
                        entry["speed_kmh"] = int(speed.group(1))
                for entry in driver["lapses"]:
                    entry.pop("id", None)
                break
            roles = {entry["role"] for vehicle in vehicles for entry in vehicle["driver_roles"] if entry["name"].casefold() == name}
            driver["role"] = next(iter(roles)) if len(roles) == 1 else None
            drivers.append(driver)
    prospect = extracted.get("prospect_info") or {}
    first = re.sub(r"^(?:Mr|Mrs|Ms|Miss|Dr)\.?\s+", "", prospect.get("first_name") or "", flags=re.I)
    last = prospect.get("last_name") or ""
    if re.match(r"^(?:Mr|Mrs|Ms|Miss|Dr)\.?$", first, re.I):
        parts = last.split(maxsplit=1)
        first, last = parts[0] if parts else "", parts[1] if len(parts) > 1 else ""
    total = re.search(r"^Total Premium\s+\$(\d[\d,]*(?:\.\d{2})?)\s*$", selected_pages[0], re.M) if selected_pages else None
    expiry = None
    term = re.search(r"^(6|12) Months? Premium\b", selected_pages[0], re.M | re.I) if selected_pages else None
    if effective and term:
        expiry = add_months(date.fromisoformat(effective), int(term.group(1))).isoformat()
    return {
        "schema_version": 2, "catalogue_version": catalogue["catalogue_version"] if catalogue else None,
        "insured_name": " ".join(part for part in (first, last) if part) or None,
        "effective_date": effective, "expiry_date": expiry,
        "carrier": selected[1].group(1).strip() if selected else None,
        "premium": _amount(total.group(1)) if total else None,
        "vehicles": vehicles, "drivers": drivers, "warnings": list(dict.fromkeys(warnings)),
        "applicant_contact": {
            "phones": prospect.get("phones") or [],
            "emails": prospect.get("emails") or [],
            "addresses": [{
                "type": "mailing", "is_primary": True,
                "address1": prospect.get("address") or "",
                "address2": prospect.get("address2"),
                "city": prospect.get("city") or "",
                "province": prospect.get("province") or "",
                "postal_code": prospect.get("postal_code") or "",
            }] if prospect.get("address") else [],
        },
    }


def parse_auto_quote_preview(pdf_path):
    from pdfminer.pdfparser import PDFSyntaxError
    from pdfminer.pdfdocument import PDFPasswordIncorrect
    from pdfplumber.utils.exceptions import PdfminerException

    try:
        with pdfplumber.open(pdf_path) as pdf:
            extracted = AppliedSystemsExtractor(pdf_path).extract_all(pdf=pdf)
            return build_auto_quote_preview(extracted, pdf_path, pdf=pdf)
    except (PDFSyntaxError, PDFPasswordIncorrect, PdfminerException) as exc:
        raise ValueError("The PDF is unreadable or password protected. Upload an unlocked text-layer Auto quote PDF.") from exc

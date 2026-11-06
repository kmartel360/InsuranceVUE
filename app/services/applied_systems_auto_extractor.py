"""Applied Systems (TAM/Epic) Auto Coverage PDF Extractor
=======================================================
Parses the standard Applied Systems auto-coverage quote document (the
"Coverage" printout that brokers generate from TAM/Epic).

Required print format
---------------------
Print the Applied Systems Coverage report using "Microsoft Print to PDF"
(or any PDF printer that preserves the text layer, e.g. pdfFactory Pro).
Do NOT use screen-capture / "Save as Image" methods -- those produce raster-
only PDFs with no text layer and cannot be parsed.

Applied Systems layout
-----------------------
Values appear on the line ABOVE the corresponding label row:

    10/01/1988  Single  Female  Applicant
    Birth Date  Marital Status  Gender  Relationship to Applicant

Supported pages
---------------
- Vehicle page  starts with:  "Vehicle N of N | ..."
- Driver page   starts with:  "Driver N of N | ..."
All other pages (summary, rate breakdown, MVR, etc.) are skipped.

Requires: pdfplumber  (pip install pdfplumber)
"""

import re
import uuid
from datetime import datetime
from typing import Dict, List, Optional

import pdfplumber


# --- Helpers ------------------------------------------------------------------

def _uid() -> str:
    return f"pdf-{uuid.uuid4().hex[:8]}"


def _parse_date(raw: str) -> Optional[str]:
    """MM/DD/YYYY -> YYYY-MM-DD.  Also accepts YYYY-MM-DD already."""
    if not raw:
        return None
    raw = raw.strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}$", raw):
        return raw
    m = re.match(r"^(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})$", raw)
    if m:
        month, day, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= month <= 12 and 1 <= day <= 31:
            return f"{year:04d}-{month:02d}-{day:02d}"
    return None


def _parse_int(raw: str) -> Optional[int]:
    cleaned = re.sub(r"[^0-9]", "", raw or "")
    return int(cleaned) if cleaned else None


def _dates_in_line(line: str) -> List[str]:
    """Return all MM/DD/YYYY dates found in a line, in order."""
    return re.findall(r"\b\d{1,2}/\d{1,2}/\d{4}\b", line)


def _non_empty(text: str) -> List[str]:
    return [l for l in text.splitlines() if l.strip()]


def _extract_pages(pdf_path: str) -> List[str]:
    """Extract per-page text using pdfplumber (text-layer PDFs only)."""
    with pdfplumber.open(pdf_path) as pdf:
        return [
            page.extract_text(x_tolerance=3, y_tolerance=3) or ""
            for page in pdf.pages
        ]


# --- Vehicle page parser ------------------------------------------------------

def _parse_vehicle_page(text: str) -> Dict:
    vehicle: Dict = {
        "id": _uid(),
        "year": None, "make": "", "model": "", "vin": "",
        "purchase_date": None, "purchase_condition": None, "km_at_purchase": None,
        "ownership": "owned",
        "lienholder_id": None, "lienholder_name": None,
        "lienholder_address1": None, "lienholder_address2": None,
        "lienholder_city": None, "lienholder_province": None, "lienholder_postal_code": None,
        "liability_limit": None,
        "dcpd_deductible": None,
        "collision_all_perils_type": None, "collision_all_perils_deductible": None,
        "comp_specified_type": None, "comp_specified_deductible": None,
        "opcf_5a": False, "opcf_20": False, "opcf_20_limit": None,
        "opcf_23a": False, "opcf_43": False, "opcf_43_months": None,
        "opcf_44": False, "accident_waiver": False, "minor_conviction_protection": False,
        "accident_benefits": {
            "medical_rehab_optional_tier": None,
            "catastrophic_impairment_benefit": False,
            "income_replacement_benefit": False,
            "income_replacement_weekly_amount": None,
            "non_earner_benefit": False,
            "non_earner_benefit_weekly_amount": None,
            "caregiver_benefit": False,
            "caregiver_benefit_weekly_amount": None,
            "dependant_care_benefit": False,
            "dependant_care_benefit_weekly_amount": None,
            "death_benefit": False,
            "death_benefit_amount": None,
            "funeral_benefit": False,
            "funeral_benefit_amount": None,
            "lost_educational_expenses_benefit": False,
            "lost_educational_expenses_amount": None,
            "visitor_expenses_benefit": False,
            "housekeeping_home_maintenance_benefit": False,
            "housekeeping_home_maintenance_weekly_amount": None,
            "damage_to_clothing_benefit": False,
            "indexation_benefit": False,
        },
    }

    lines = _non_empty(text)

    # Header: "Vehicle 1 of 1 | Private Passenger - 2016 FORD FIESTA ST 5DR (370000)"
    for line in lines:
        hm = re.search(
            r"Vehicle\s+\d+\s+of\s+\d+\s*\|[^-]+-\s*(\d{4})\s+(.+)",
            line, re.IGNORECASE
        )
        if hm:
            vehicle["year"] = int(hm.group(1))
            rest = re.sub(r"\s*\(\d+\)\s*$", "", hm.group(2).strip())
            parts = rest.split()
            vehicle["make"] = parts[0].title() if parts else ""
            vehicle["model"] = " ".join(parts[1:]) if len(parts) > 1 else ""
            break

    # VIN (17-char alphanumeric, no I/O/Q)
    vin_m = re.search(r"\b([A-HJ-NPR-Z0-9]{17})\b", text, re.IGNORECASE)
    if vin_m:
        vehicle["vin"] = vin_m.group(1).upper()

    # Leased
    # Label row: "Garaging Location  Single Vehicle  MVD  Leased  Cylinders"
    # Value row (lines[i-1]): "MISSISSAUGA L5B0M3  No  No  4"
    # Yes/No token sequence maps to: Single Vehicle, MVD, Leased
    for i, line in enumerate(lines):
        if re.search(r"\bLeased\b", line, re.IGNORECASE) and "Garaging" in line and i > 0:
            yes_no = [t for t in lines[i - 1].split() if t.lower() in ("yes", "no")]
            if len(yes_no) >= 3 and yes_no[2].lower() == "yes":
                vehicle["ownership"] = "leased"
            elif len(yes_no) == 2 and yes_no[1].lower() == "yes":
                vehicle["ownership"] = "leased"
            elif len(yes_no) == 1 and yes_no[0].lower() == "yes":
                vehicle["ownership"] = "leased"
            break

    # Purchase row: "Used  08/08/2025  26248  ..."
    row_m = re.search(r"\b(Used|New|Demo)\b\s+(\d{1,2}/\d{2}/\d{4})\s+(\d+)", text, re.IGNORECASE)
    if row_m:
        vehicle["purchase_condition"] = row_m.group(1).lower()
        vehicle["purchase_date"] = _parse_date(row_m.group(2))
        vehicle["km_at_purchase"] = int(row_m.group(3))

    # Coverages section
    cov_start = text.lower().find("coverages")
    cov_text = text[cov_start:] if cov_start != -1 else text

    bi_m = re.search(r"Bodily Injury\s*\(?([\d,]+)\)?", cov_text, re.IGNORECASE)
    if bi_m:
        vehicle["liability_limit"] = _parse_int(bi_m.group(1))

    dcpd_m = re.search(r"Direct Compensation\s*\(?([\d,]+)\)?", cov_text, re.IGNORECASE)
    if dcpd_m:
        vehicle["dcpd_deductible"] = _parse_int(dcpd_m.group(1))

    ap_m = re.search(r"All Perils\s*\(?([\d,]+)\)?", cov_text, re.IGNORECASE)
    if ap_m:
        vehicle["collision_all_perils_type"] = "all_perils"
        vehicle["collision_all_perils_deductible"] = _parse_int(ap_m.group(1))

    if vehicle["collision_all_perils_type"] is None:
        coll_m = re.search(r"\bCollision\b\s*\(?([\d,]+)\)?", cov_text, re.IGNORECASE)
        if coll_m:
            vehicle["collision_all_perils_type"] = "collision"
            vehicle["collision_all_perils_deductible"] = _parse_int(coll_m.group(1))

    comp_m = re.search(r"\bComprehensive\b\s*\(?([\d,]+)\)?", cov_text, re.IGNORECASE)
    if comp_m:
        vehicle["comp_specified_type"] = "comprehensive"
        vehicle["comp_specified_deductible"] = _parse_int(comp_m.group(1))

    if vehicle["comp_specified_type"] is None:
        sp_m = re.search(r"Specified Perils\s*\(?([\d,]+)\)?", cov_text, re.IGNORECASE)
        if sp_m:
            vehicle["comp_specified_type"] = "specified_perils"
            vehicle["comp_specified_deductible"] = _parse_int(sp_m.group(1))

    if re.search(r"#?5[Aa]\b|Permission to Rent or Lease", cov_text, re.IGNORECASE):
        vehicle["opcf_5a"] = True

    opcf20_m = re.search(r"#?20\s+Loss\s+of\s+Use\s*\(?([\d,]+)\)?", cov_text, re.IGNORECASE)
    if opcf20_m:
        vehicle["opcf_20"] = True
        vehicle["opcf_20_limit"] = _parse_int(opcf20_m.group(1))

    if re.search(r"#?23[Aa]\b", cov_text, re.IGNORECASE):
        vehicle["opcf_23a"] = True

    opcf43_m = re.search(r"#?43\b.*?(24|36|48|60)\s*months?", cov_text, re.IGNORECASE | re.DOTALL)
    if opcf43_m:
        vehicle["opcf_43"] = True
        vehicle["opcf_43_months"] = int(opcf43_m.group(1))
    elif re.search(r"#?43\b|Limited Waiver of Depreciation", cov_text, re.IGNORECASE):
        vehicle["opcf_43"] = True

    if re.search(r"#?44\b|Family Protection", cov_text, re.IGNORECASE):
        vehicle["opcf_44"] = True

    if re.search(r"Accident Waiver|Forgive\s*&?\s*Forget", cov_text, re.IGNORECASE):
        vehicle["accident_waiver"] = True

    if re.search(r"Minor Conviction Protection|Conviction Free", cov_text, re.IGNORECASE):
        vehicle["minor_conviction_protection"] = True

    # ── Optional Accident Benefits (SABS, O.Reg 34/10 as amended) ──────────
    # Applied Systems prints these as "- Label (amount)" or "- Label" lines
    # under an "Optional Accident Benefits" heading. Standard Medical/Rehab/
    # Attendant Care ($65,000) is mandatory and not tracked as an option here.
    ab = vehicle["accident_benefits"]

    mrac_m = re.search(
        r"Medical,\s*Rehabilitation and Attendant Care\s*\(?([\d,]+)\)?",
        cov_text, re.IGNORECASE,
    )
    if mrac_m:
        amount = _parse_int(mrac_m.group(1))
        ab["medical_rehab_optional_tier"] = "1m_2m" if amount and amount >= 500_000 else "130k"

    if re.search(r"Catastrophic Impairment", cov_text, re.IGNORECASE):
        ab["catastrophic_impairment_benefit"] = True

    ir_m = re.search(r"Income Replacement\s*\(?([\d,]+)\)?", cov_text, re.IGNORECASE)
    if ir_m:
        ab["income_replacement_benefit"] = True
        ab["income_replacement_weekly_amount"] = _parse_int(ir_m.group(1))

    ne_m = re.search(r"Non-Earner\s*\(?([\d,]+)\)?", cov_text, re.IGNORECASE)
    if ne_m:
        ab["non_earner_benefit"] = True
        ab["non_earner_benefit_weekly_amount"] = _parse_int(ne_m.group(1))

    cg_m = re.search(r"Caregiver.*?\(?([\d,]+)\)?\s*$", cov_text, re.IGNORECASE | re.MULTILINE)
    if cg_m:
        ab["caregiver_benefit"] = True
        ab["caregiver_benefit_weekly_amount"] = _parse_int(cg_m.group(1))

    dc_m = re.search(r"Dependant Care\s*\(?([\d,]+)\)?", cov_text, re.IGNORECASE)
    if dc_m:
        ab["dependant_care_benefit"] = True
        ab["dependant_care_benefit_weekly_amount"] = _parse_int(dc_m.group(1))

    death_m = re.search(r"[-\u2022]\s*Death\s*\(?([\d,]+)\)?", cov_text, re.IGNORECASE)
    if death_m:
        ab["death_benefit"] = True
        ab["death_benefit_amount"] = _parse_int(death_m.group(1))

    funeral_m = re.search(r"Funeral\s*\(?([\d,]+)\)?", cov_text, re.IGNORECASE)
    if funeral_m:
        ab["funeral_benefit"] = True
        ab["funeral_benefit_amount"] = _parse_int(funeral_m.group(1))

    lee_m = re.search(r"Lost Education(?:al)? Expenses\s*\(?([\d,]+)\)?", cov_text, re.IGNORECASE)
    if lee_m:
        ab["lost_educational_expenses_benefit"] = True
        ab["lost_educational_expenses_amount"] = _parse_int(lee_m.group(1))

    if re.search(r"Expenses of Visitors", cov_text, re.IGNORECASE):
        ab["visitor_expenses_benefit"] = True

    hk_m = re.search(
        r"Housekeeping\s*&?\s*Home Maintenance\s*Expense.*?\(?([\d,]+)\)?",
        cov_text, re.IGNORECASE,
    )
    if hk_m:
        ab["housekeeping_home_maintenance_benefit"] = True
        ab["housekeeping_home_maintenance_weekly_amount"] = _parse_int(hk_m.group(1))

    if re.search(r"Damage to Personal Items|Damage to Clothing", cov_text, re.IGNORECASE):
        ab["damage_to_clothing_benefit"] = True

    if re.search(r"Indexation", cov_text, re.IGNORECASE):
        ab["indexation_benefit"] = True

    # Enforce mandatory endorsements
    if vehicle["ownership"] == "leased":
        vehicle["opcf_5a"] = True
    if vehicle["ownership"] == "financed":
        vehicle["opcf_23a"] = True

    return vehicle


# --- Driver page parser -------------------------------------------------------

def _parse_driver_page(text: str) -> Dict:
    driver: Dict = {
        "id": _uid(),
        "first_name": "", "last_name": "",
        "relationship": None, "marital_status": None, "gender": None,
        "license_number": None, "date_of_birth": None, "retired": False,
        "g1_date": None, "g2_date": None, "g_date": None,
        "drivers_training": False, "drivers_training_date": None,
        "occupation": None,
        "current_carrier": None,
        "continuously_insured_since": None, "current_company_since": None,
        "claims": [], "convictions": [], "lapses": [],
    }

    lines = _non_empty(text)

    # Header: "Driver 1 of 1 | Monica Szymenko"
    for line in lines:
        hm = re.match(r"Driver\s+\d+\s+of\s+\d+\s*\|\s*(.+)", line, re.IGNORECASE)
        if hm:
            parts = hm.group(1).strip().split()
            if len(parts) >= 2:
                driver["first_name"] = parts[0].title()
                driver["last_name"] = " ".join(parts[1:]).title()
            elif parts:
                driver["first_name"] = parts[0].title()
            break

    # DOB / Marital Status / Gender / Relationship
    # Value row is directly above the label row:
    #   10/01/1988  Single  Female  Applicant
    #   Birth Date  Marital Status  Gender  Relationship to Applicant
    for i, line in enumerate(lines):
        if re.search(r"Birth\s+Date", line, re.IGNORECASE) and i > 0:
            val_line = lines[i - 1]
            dates = _dates_in_line(val_line)
            if dates:
                driver["date_of_birth"] = _parse_date(dates[0])
            for tok in val_line.split():
                if tok.title() in ("Single", "Married", "Common-law",
                                   "Divorced", "Widowed", "Separated"):
                    driver["marital_status"] = tok.title()
                if tok.title() in ("Male", "Female"):
                    driver["gender"] = tok.title()
            rm = re.search(
                r"\b(Applicant|Insured|Spouse|Child|Parent|Sibling|Other)\b",
                val_line, re.IGNORECASE
            )
            if rm:
                driver["relationship"] = (
                    "Self" if rm.group(1).lower() in ("applicant", "insured")
                    else rm.group(1).title()
                )
            break

    # Licence Class + G/G2/G1 dates
    # Value row directly above "Date G" label row:
    #   No  No  G  08/20/2008  10/05/2005  10/05/2004
    #   Driver Training  ...  Licence Class  Date G  Date G2  Date G1
    for i, line in enumerate(lines):
        if re.search(r"Date\s+G\b", line, re.IGNORECASE) and i > 0:
            val_line = lines[i - 1]
            dates = _dates_in_line(val_line)
            if len(dates) >= 1:
                driver["g_date"] = _parse_date(dates[0])
            if len(dates) >= 2:
                driver["g2_date"] = _parse_date(dates[1])
            if len(dates) >= 3:
                driver["g1_date"] = _parse_date(dates[2])
            if val_line.split() and val_line.split()[0].lower() == "yes":
                driver["drivers_training"] = True
            break

    # Licence Number
    # Value row directly above "Licence Number" label: "S97725625886001  ON"
    # Ontario format: 1 letter + 14 digits, stored as XXXXX-XXXXX-XXXXX
    for i, line in enumerate(lines):
        if re.search(r"Licen[sc]e\s+Number", line, re.IGNORECASE) and i > 0:
            lic_m = re.search(r"([A-Z][0-9]{14})", lines[i - 1], re.IGNORECASE)
            if lic_m:
                lic = lic_m.group(1).upper()
                driver["license_number"] = f"{lic[0:5]}-{lic[5:10]}-{lic[10:15]}"
            break

    # Continuously insured since
    # Value row directly above "Date Insured" label:
    #   03/02/2010  Dominion of Canada  06/17/2022
    #   Date Insured  Current Carrier  Date with Brokerage  ...
    for i, line in enumerate(lines):
        if re.search(r"Date\s+Insured", line, re.IGNORECASE) and i > 0:
            dates = _dates_in_line(lines[i - 1])
            if dates:
                driver["continuously_insured_since"] = _parse_date(dates[0])
            break

    # Current company since (second date on the same value row)
    for i, line in enumerate(lines):
        if re.search(r"Date\s+with\s+(Company|Brokerage)", line, re.IGNORECASE) and i > 0:
            dates = _dates_in_line(lines[i - 1])
            if len(dates) >= 2:
                driver["current_company_since"] = _parse_date(dates[1])
            elif len(dates) == 1 and not driver["continuously_insured_since"]:
                driver["current_company_since"] = _parse_date(dates[0])
            break

    # Retired
    # Label row: "Applicant lives with Parents  Student Away at School (km)  Retired"
    # Value row: "No  Yes"  -- "Retired" is always the rightmost field,
    # so its value is the last Yes/No token on the value row.
    # Match the specific label row (must also contain "Applicant" and "Parents")
    # to avoid false match on the occupation row which may also contain "Retired".
    for i, line in enumerate(lines):
        if (re.search(r"\bRetired\b", line, re.IGNORECASE)
                and re.search(r"Applicant.*Parents", line, re.IGNORECASE)
                and i > 0):
            for tok in reversed(lines[i - 1].split()):
                if tok.lower() in ("yes", "no"):
                    driver["retired"] = tok.lower() == "yes"
                    break
            break

    # Occupation
    # Value row directly above "Licence Number  Licence Province  Occupation" label:
    #   S97725625886001  ON  <occupation>
    # The occupation is whatever comes after the province token (if present)
    for i, line in enumerate(lines):
        if re.search(r"Licen[sc]e\s+Number.*Occupation", line, re.IGNORECASE) and i > 0:
            parts = lines[i - 1].split()
            # Remove licence (15-char) and province (2-char) tokens
            remaining = [p for p in parts if not re.match(r"[A-Z][0-9]{14}", p, re.IGNORECASE)
                         and not re.match(r"^[A-Z]{2}$", p)]
            if remaining:
                driver["occupation"] = " ".join(remaining).title()
            break

    # Current carrier
    # Value row above "Date Insured  Current Carrier  ...":
    #   03/02/2010  Dominion of Canada  06/17/2022
    # Non-date, non-year tokens between the two dates = carrier name
    for i, line in enumerate(lines):
        if re.search(r"Current\s+Carrier", line, re.IGNORECASE) and i > 0:
            val_line = lines[i - 1]
            dates = _dates_in_line(val_line)
            if len(dates) >= 1:
                # Remove all date tokens and grab the middle text
                carrier = val_line
                for d in dates:
                    carrier = carrier.replace(d, "")
                carrier = carrier.strip()
                if carrier:
                    driver["current_carrier"] = carrier
            break

    driver["claims"] = _parse_claims_section(text)
    driver["convictions"] = _parse_convictions_section(text)
    driver["lapses"] = _parse_lapses_section(text)
    return driver


def _parse_claims_section(text: str) -> List[Dict]:
    """
    Parse the Claims section of an Applied Systems driver page.

    Text-layer format (one data line then one label line):
        Non-resp Direct Compensation  10/26/2018  No  2016 FORD FIESTA ST 5DR
        Description  Date  Charge  Vehicle Involved
    """
    claims = []

    m = re.search(r"\bClaims\b", text, re.IGNORECASE)
    if not m:
        return claims

    claims_lines = _non_empty(text[m.start():])

    for i, line in enumerate(claims_lines):
        # Label row pattern: "Description  Date  Charge  Vehicle Involved"
        if re.search(r"Description\s+Date\s+Charge\s+Vehicle\s+Involved", line, re.IGNORECASE):
            if i == 0:
                continue
            data_line = claims_lines[i - 1]
            # Skip if the previous line is also a label
            if re.search(r"^Claims$|Description\s+Date", data_line, re.IGNORECASE):
                continue
            # Parse: <description>  <MM/DD/YYYY>  <Yes|No>  <vehicle>
            dm = re.search(
                r"^(.+?)\s+(\d{1,2}/\d{2}/\d{4})\s+(Yes|No)\s+(.+?)\s*$",
                data_line, re.IGNORECASE
            )
            if dm:
                claims.append({
                    "id": _uid(),
                    "date": _parse_date(dm.group(2)),
                    "at_fault": dm.group(3).lower() == "yes",
                    "description": f"{dm.group(1).strip()} ({dm.group(4).strip()})",
                })
            else:
                # Fallback: store the raw line as description
                claims.append({
                    "id": _uid(),
                    "date": None,
                    "at_fault": None,
                    "description": data_line,
                })

    return claims


def _parse_convictions_section(text: str) -> List[Dict]:
    """
    Parse the Convictions section of an Applied Systems driver page.

    Text-layer format (one data line then one label line):
        Speeding  06/02/2026  20  Minor
        Description  Date  km/h  Severity

        Stop sign  06/11/2026  Minor
        Description  Date  km/h  Severity
    """
    convictions = []

    m = re.search(r"\bConvictions\b", text, re.IGNORECASE)
    if not m:
        return convictions

    conv_lines = _non_empty(text[m.start():])

    for i, line in enumerate(conv_lines):
        if re.search(r"Description\s+Date.*Severity", line, re.IGNORECASE):
            if i == 0:
                continue
            data_line = conv_lines[i - 1]
            if re.search(r"^Convictions$|Description\s+Date", data_line, re.IGNORECASE):
                continue
            # Parse: <description> <MM/DD/YYYY> [<km/h number>] <Minor|Major|Criminal>
            dm = re.search(
                r"^(.+?)\s+(\d{1,2}/\d{2}/\d{4})(?:\s+\d+)?\s+(Minor|Major|Criminal)\s*$",
                data_line, re.IGNORECASE
            )
            if dm:
                severity_raw = dm.group(3).upper()
                convictions.append({
                    "id": _uid(),
                    "date": _parse_date(dm.group(2)),
                    "conviction_type": dm.group(1).strip(),
                    "severity": severity_raw,
                })
            else:
                convictions.append({
                    "id": _uid(),
                    "date": None,
                    "conviction_type": data_line,
                    "severity": None,
                })

    return convictions


def _parse_lapses_section(text: str) -> List[Dict]:
    """
    Parse the Lapses section of an Applied Systems driver page.

    Text-layer format (one data line then one label line):
        Cancelled due to Defaulting Policy Payment  01/11/2026  4  07/13/2026
        Description  Date  Duration months  Re-Instate Date
    """
    lapses = []

    m = re.search(r"\bLapses\b", text, re.IGNORECASE)
    if not m:
        return lapses

    lapse_lines = _non_empty(text[m.start():])

    for i, line in enumerate(lapse_lines):
        # Label row pattern: "Description  Date  Duration months  Re-Instate Date"
        if re.search(r"Description\s+Date\s+Duration", line, re.IGNORECASE):
            if i == 0:
                continue
            data_line = lapse_lines[i - 1]
            if re.search(r"^Lapses$|Description\s+Date", data_line, re.IGNORECASE):
                continue
            # Parse: <description>  <MM/DD/YYYY>  <duration>  <MM/DD/YYYY>
            dm = re.search(
                r"^(.+?)\s+(\d{1,2}/\d{2}/\d{4})\s+(\d+)\s+(\d{1,2}/\d{2}/\d{4})\s*$",
                data_line, re.IGNORECASE
            )
            if dm:
                lapses.append({
                    "id": _uid(),
                    "description": dm.group(1).strip(),
                    "date": _parse_date(dm.group(2)),
                    "duration_months": int(dm.group(3)),
                    "reinstate_date": _parse_date(dm.group(4)),
                })
            else:
                # Fallback: no reinstate date (still active lapse)
                dm2 = re.search(
                    r"^(.+?)\s+(\d{1,2}/\d{2}/\d{4})\s+(\d+)\s*$",
                    data_line, re.IGNORECASE
                )
                if dm2:
                    lapses.append({
                        "id": _uid(),
                        "description": dm2.group(1).strip(),
                        "date": _parse_date(dm2.group(2)),
                        "duration_months": int(dm2.group(3)),
                        "reinstate_date": None,
                    })

    return lapses


class AppliedSystemsExtractor:
    """Extracts OntarioVehicle and OntarioDriver records from an Applied Systems
    auto-coverage printout PDF (text-layer format, printed via Microsoft Print
    to PDF or equivalent).
    """

    def __init__(self, pdf_path: str):
        self.pdf_path = pdf_path

    def extract_all(self) -> Dict:
        pages = _extract_pages(self.pdf_path)
        vehicles: List[Dict] = []
        drivers: List[Dict] = []
        pending_vehicle_text: Optional[str] = None

        def flush_pending_vehicle():
            nonlocal pending_vehicle_text
            if pending_vehicle_text is not None:
                vehicles.append(_parse_vehicle_page(pending_vehicle_text))
                pending_vehicle_text = None

        for page_text in pages:
            if not page_text:
                continue

            if re.search(r"Vehicle\s+\d+\s+of\s+\d+", page_text, re.IGNORECASE):
                flush_pending_vehicle()
                pending_vehicle_text = page_text

            elif re.search(r"Driver\s+\d+\s+of\s+\d+", page_text, re.IGNORECASE):
                flush_pending_vehicle()
                # A single PDF page may contain multiple driver sections.
                # Split on each "Driver N of N |" header so each section is
                # parsed independently.
                sections = re.split(
                    r"(?=Driver\s+\d+\s+of\s+\d+\s*\|)",
                    page_text,
                    flags=re.IGNORECASE
                )
                for section in sections:
                    section = section.strip()
                    if re.search(r"Driver\s+\d+\s+of\s+\d+", section, re.IGNORECASE):
                        drivers.append(_parse_driver_page(section))

            elif pending_vehicle_text is not None:
                # Continuation page: a vehicle's coverage list (e.g. optional
                # accident benefits) spilled onto the next PDF page with no
                # "Vehicle N of N" header of its own.
                pending_vehicle_text += "\n" + page_text

        flush_pending_vehicle()

        prospect_info = _extract_prospect_info(pages)
        quoted_premiums = _extract_quoted_premiums(pages)

        return {
            "vehicles": vehicles,
            "drivers": drivers,
            "prospect_info": prospect_info,
            "quoted_premiums": quoted_premiums,
            "metadata": {
                "source": "applied_systems_auto",
                "extracted_at": datetime.now().isoformat(),
                "page_count": len(pages),
                "pages_text": pages,
            },
        }


# ─── Prospect contact info extractor ─────────────────────────────────────────

def _extract_prospect_info(pages: List[str]) -> Dict:
    """Extract the applicant's contact details from the summary page.

    The first page of an Applied Systems printout has the layout::

        Brokerage Name
        Brokerage Address Line 1
        Brokerage City, Prov PostalCode   ApplicantFullName
        Phone: (brokerage) Fax: (brokerage)
        Home: (applicant-phone)
        APPLICANT ADDRESS LINE
        CITY, PROVINCE POSTAL
        applicant@email.com
        Policy Information
        ...
        Applicant Information
        Applicant Full Name
        Salutation  First Name  Middle  Last Name  Suffix
    """
    info: Dict = {
        "first_name": None,
        "last_name": None,
        "address": None,
        "address2": None,
        "city": None,
        "province": None,
        "postal_code": None,
        "phones": [],
        "emails": [],
    }

    # Use the first page that contains "Applicant Information"
    target_page = None
    for page in pages:
        if re.search(r"Applicant\s+Information", page, re.IGNORECASE):
            target_page = page
            break
    if not target_page:
        return info

    lines = [l.strip() for l in target_page.split("\n") if l.strip()]

    # ── Name: prefer the "Applicant Information" block ────────────────────────
    for i, line in enumerate(lines):
        if re.search(r"Applicant\s+Information", line, re.IGNORECASE):
            for j in range(i + 1, min(i + 5, len(lines))):
                candidate = lines[j]
                # Skip label rows
                if re.search(r"Salutation|First\s+Name|Middle|Last\s+Name|Suffix", candidate, re.IGNORECASE):
                    continue
                # Skip co-applicant header
                if re.search(r"Co.Applicant", candidate, re.IGNORECASE):
                    break
                parts = candidate.split()
                if len(parts) >= 1:
                    info["first_name"] = parts[0].title()
                    if len(parts) >= 2:
                        info["last_name"] = " ".join(parts[1:]).title()
                    break
            break

    # Only the applicant header follows the brokerage's Phone/Fax row.
    # Scanning the whole page can mistake broker/insurer contact data for theirs.
    fax_i = next(
        (i for i, line in enumerate(lines) if re.search(r"Fax\s*:", line, re.IGNORECASE)),
        None,
    )
    contact_lines = []
    if fax_i is not None:
        for line in lines[fax_i + 1:]:
            if re.search(r"(?:Policy|Applicant|Co.Applicant)\s+Information", line, re.IGNORECASE):
                break
            contact_lines.append(line)

    # ── Phones: lines matching "Home/Cell/Mobile/Work: number" ───────────────
    for line in contact_lines:
        # Brokerage "Phone:" lines have "Fax:" on the same line — skip them
        if re.search(r"Fax\s*:", line, re.IGNORECASE):
            continue
        m = re.match(
            r"^(Home|Cell|Mobile|Work|Business|Other)\s*:?\s*(.+)$",
            line, re.IGNORECASE
        )
        if m:
            phone_type = m.group(1).lower()
            raw = m.group(2).strip()
            # Extract just the phone digits
            digits = re.sub(r"\D", "", raw)
            if len(digits) >= 10:
                # Format as (XXX)XXX-XXXX
                if len(digits) == 11 and digits[0] == "1":
                    digits = digits[1:]
                if len(digits) == 10:
                    formatted = f"({digits[:3]}){digits[3:6]}-{digits[6:]}"
                else:
                    formatted = raw
                info["phones"].append({"type": phone_type, "number": formatted})

    # ── Email ─────────────────────────────────────────────────────────────────
    for line in contact_lines:
        m = re.search(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b", line)
        if m:
            info["emails"].append({"type": "home", "email": m.group()})

    # ── Address block: lines between phone and email ──────────────────────────
    # Identify the index ranges of applicant phone and email lines
    phone_idx = None
    email_idx = None
    for i, line in enumerate(contact_lines):
        if re.search(r"Fax\s*:", line, re.IGNORECASE):
            continue
        if re.match(r"^(Home|Cell|Mobile|Work|Business)\s*:?", line, re.IGNORECASE):
            if phone_idx is None:
                phone_idx = i
        if re.search(r"@", line):
            email_idx = i
            break

    if phone_idx is not None and email_idx is not None and phone_idx < email_idx:
        addr_lines = contact_lines[phone_idx + 1 : email_idx]
        for addr_line in addr_lines:
            if re.match(r"^\d+\s+.{4,}", addr_line) and not info["address"]:
                info["address"] = addr_line.strip()
                continue
            city_m = re.match(
                r"^([A-Za-z][A-Za-z '\-]+),\s*([A-Z]{2})\s+([A-Z]\d[A-Z]\s*\d[A-Z]\d)$",
                addr_line.strip(), re.IGNORECASE
            )
            if city_m:
                info["city"] = city_m.group(1).strip().title()
                info["province"] = city_m.group(2).upper()
                info["postal_code"] = city_m.group(3).upper()
                pc = re.sub(r"\s+", "", info["postal_code"])
                if len(pc) == 6:
                    info["postal_code"] = f"{pc[:3]} {pc[3:]}"

    # Fallback: use Fax: / Policy Information as boundaries when no personal phone/email
    if not info["address"]:
        fax_i = next(
            (i for i, ln in enumerate(lines) if re.search(r"Fax\s*:", ln, re.IGNORECASE)),
            None,
        )
        if fax_i is not None:
            pi_i = next(
                (i for i, ln in enumerate(lines[fax_i + 1 :], fax_i + 1)
                 if re.search(r"Policy\s+Information", ln, re.IGNORECASE)),
                None,
            )
            if pi_i is not None:
                for al in lines[fax_i + 1 : pi_i]:
                    if re.search(r"@", al):
                        continue
                    if re.match(r"^\d+\s+.{4,}", al) and not info["address"]:
                        info["address"] = al.strip()
                        continue
                    cm = re.match(
                        r"^([A-Za-z][A-Za-z '\-]+),\s*([A-Z]{2})\s+([A-Z]\d[A-Z]\s*\d[A-Z]\d)$",
                        al.strip(), re.IGNORECASE,
                    )
                    if cm and not info["city"]:
                        info["city"] = cm.group(1).strip().title()
                        info["province"] = cm.group(2).upper()
                        pc = re.sub(r"\s+", "", cm.group(3).upper())
                        info["postal_code"] = f"{pc[:3]} {pc[3:]}" if len(pc) == 6 else pc

    if info["address"]:
        address_index = next(
            (i for i, line in enumerate(contact_lines) if line == info["address"]), None,
        )
        if address_index is not None and address_index + 1 < len(contact_lines):
            candidate = contact_lines[address_index + 1]
            if re.match(r"^(?:Unit|Suite|Apt\.?|Apartment|#)\s*\S+", candidate, re.IGNORECASE):
                info["address2"] = candidate

    return info


# ─── Quoted premium extractor ─────────────────────────────────────────────────

# Matches a carrier rate-breakdown page header, e.g.:
#   Echelon
#   0854-031 | New Business | Effective Date: 07/29/2026
# The carrier name doesn't always contain the literal words "Insurance Company"
# (e.g. "Echelon"), so this pattern is used as a fallback carrier detector.
_CARRIER_HEADER_RE = re.compile(
    r"^([A-Za-z][\w '&\-\.]*)\s*\n\s*[\w\-]+\s*\|\s*"
    r"(?:New Business|Renewal|Renewal Business|Policy Change|Endorsement)\s*\|\s*Effective\s+Date",
    re.IGNORECASE | re.MULTILINE
)


def _extract_quoted_premiums(pages: List[str]) -> List[Dict]:
    """Extract carrier name, total premium, and effective date from carrier
    rate-breakdown pages (the pages that follow the vehicle/driver pages)."""
    results = []

    for page in pages:
        has_insurance_co = re.search(r"Insurance\s+Compan", page, re.IGNORECASE)
        header_match = _CARRIER_HEADER_RE.search(page)

        # Carrier breakdown pages contain "Total Premium" plus either a literal
        # "Insurance Company" label or a carrier-name/"New Business|Renewal"
        # header block (real-world layout variant, e.g. "Echelon").
        if not (re.search(r"Total\s+Premium", page, re.IGNORECASE) and
                (has_insurance_co or header_match)):
            continue

        quote: Dict = {
            "carrier": None,
            "total_premium": None,
            "effective_date": None,
        }

        # Carrier name: line containing "Insurance Company/Co."
        for line in (l.strip() for l in page.split("\n") if l.strip()):
            if re.search(r"Insurance\s+Compan", line, re.IGNORECASE):
                quote["carrier"] = line.strip()
                break

        if quote["carrier"] is None and header_match:
            quote["carrier"] = header_match.group(1).strip()

        # Effective date: "Effective Date: MM/DD/YYYY"
        eff_m = re.search(r"Effective\s+Date\s*:?\s*(\d{2}/\d{2}/\d{4})", page, re.IGNORECASE)
        if eff_m:
            try:
                from datetime import datetime as _dt
                d = _dt.strptime(eff_m.group(1), "%m/%d/%Y")
                quote["effective_date"] = d.strftime("%Y-%m-%d")
            except ValueError:
                pass

        # Total premium: single-value "Total Premium $3,747.00" summary line
        # (the multi-column row "Total Premium $3,002.00 $745.00 $3,747.00" has
        # extra dollar amounts after the first — exclude those by matching EOL)
        prem_m = re.search(
            r"Total\s+Premium\s+\$([\d,]+\.\d{2})\s*$",
            page, re.IGNORECASE | re.MULTILINE
        )
        if not prem_m:
            # fallback: "Annual Premium $3,747.00" single-value line
            prem_m = re.search(
                r"Annual\s+Premium\s+\$([\d,]+\.\d{2})\s*$",
                page, re.IGNORECASE | re.MULTILINE
            )
        if prem_m:
            try:
                quote["total_premium"] = float(prem_m.group(1).replace(",", ""))
            except ValueError:
                pass

        if quote["carrier"] or quote["total_premium"]:
            results.append(quote)

    return results

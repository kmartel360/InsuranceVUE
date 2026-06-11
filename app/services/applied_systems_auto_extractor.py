"""
Applied Systems (TAM/Epic) Auto Coverage PDF Extractor
=======================================================
Parses the standard Applied Systems auto-coverage quote document (the
"Coverage" printout that brokers generate from TAM/Epic).

Applied Systems layout quirk
-----------------------------
Tables are rendered with VALUES on one line and LABELS on the next line.
For example:
    10/01/1988   Single   Female   Applicant
    Birth Date   Marital Status   Gender   Relationship to Applicant

This means almost every field must be extracted by finding the label and
then looking at the line ABOVE it for the value.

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

try:
    import pdfplumber
    _PDFPLUMBER = True
except ImportError:
    _PDFPLUMBER = False

try:
    from PyPDF2 import PdfReader
    _PYPDF2 = True
except ImportError:
    _PYPDF2 = False



# ─── Helpers ──────────────────────────────────────────────────────────────────

def _uid() -> str:
    return f"pdf-{uuid.uuid4().hex[:8]}"


def _parse_date(raw: str) -> Optional[str]:
    """MM/DD/YYYY → YYYY-MM-DD.  Also accepts YYYY-MM-DD already."""
    if not raw:
        return None
    raw = raw.strip()
    if re.match(r'^\d{4}-\d{2}-\d{2}$', raw):
        return raw
    m = re.match(r'^(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})$', raw)
    if m:
        month, day, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= month <= 12 and 1 <= day <= 31:
            return f"{year:04d}-{month:02d}-{day:02d}"
    return None


def _parse_int(raw: str) -> Optional[int]:
    cleaned = re.sub(r'[^0-9]', '', raw or '')
    return int(cleaned) if cleaned else None


def _dates_in_line(line: str) -> List[str]:
    """Return all MM/DD/YYYY dates found in a line, in order."""
    return re.findall(r'\b\d{1,2}/\d{1,2}/\d{4}\b', line)


def _extract_pages(pdf_path: str) -> List[str]:
    """Return list of per-page text strings.  Uses pdfplumber first."""
    if _PDFPLUMBER:
        pages = []
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                pages.append(page.extract_text(x_tolerance=3, y_tolerance=3) or "")
        return pages
    if _PYPDF2:
        reader = PdfReader(pdf_path)
        return [p.extract_text() or "" for p in reader.pages]
    raise RuntimeError("Install pdfplumber:  pip install pdfplumber")


def _value_line_above(lines: List[str], label_fragment: str) -> Optional[str]:
    """
    Applied Systems puts the label row BELOW the value row.
    Return the line immediately above the first line containing label_fragment.
    """
    for i, line in enumerate(lines):
        if label_fragment.lower() in line.lower() and i > 0:
            return lines[i - 1]
    return None


# ─── Vehicle page parser ──────────────────────────────────────────────────────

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
    }

    lines = [l for l in text.splitlines() if l.strip()]

    # ── Header: "Vehicle 1 of 1 | Private Passenger - 2016 FORD FIESTA ST 5DR (370000)"
    header_m = re.search(
        r'Vehicle\s+\d+\s+of\s+\d+\s*\|[^-]+-\s*(\d{4})\s+([A-Z]+)\s+(.+?)(?:\s*\(\d+\))?$',
        text, re.MULTILINE | re.IGNORECASE
    )
    if header_m:
        vehicle["year"] = int(header_m.group(1))
        vehicle["make"] = header_m.group(2).title()
        vehicle["model"] = header_m.group(3).strip()

    # ── VIN  (17-char, no I/O/Q)
    vin_m = re.search(r'\b([A-HJ-NPR-Z0-9]{17})\b', text, re.IGNORECASE)
    if vin_m:
        vehicle["vin"] = vin_m.group(1).upper()

    # ── Leased: value appears ABOVE "Leased" label
    # Label row: "Garaging Location  Single Vehicle MVD  Leased  Cylinders"
    # Value row: "MISSISSAUGA L5B0M3  No  No  4"
    for i, line in enumerate(lines):
        if re.search(r'\bLeased\b', line, re.IGNORECASE) and i > 0:
            label_tokens = line.split()
            val_tokens = lines[i - 1].split()
            for j, tok in enumerate(label_tokens):
                if tok.lower() == 'leased' and j < len(val_tokens):
                    if val_tokens[j].lower() == 'yes':
                        vehicle["ownership"] = "leased"
                    break
            break

    # ── Purchase row: "Used  08/08/2025  26248  ..."
    row_m = re.search(r'\b(Used|New|Demo)\b\s+(\d{1,2}/\d{2}/\d{4})\s+(\d+)', text, re.IGNORECASE)
    if row_m:
        vehicle["purchase_condition"] = row_m.group(1).lower()
        vehicle["purchase_date"] = _parse_date(row_m.group(2))
        vehicle["km_at_purchase"] = int(row_m.group(3))

    # ── Coverages section (from "Coverages" heading to end of page)
    cov_start = text.lower().find('coverages')
    cov_text = text[cov_start:] if cov_start != -1 else text

    # Liability — "Bodily Injury (1,000,000)"
    bi_m = re.search(r'Bodily Injury\s*\(?([\d,]+)\)?', cov_text, re.IGNORECASE)
    if bi_m:
        vehicle["liability_limit"] = _parse_int(bi_m.group(1))

    # DCPD — "Direct Compensation (0)"
    dcpd_m = re.search(r'Direct Compensation\s*\(?([\d,]+)\)?', cov_text, re.IGNORECASE)
    if dcpd_m:
        vehicle["dcpd_deductible"] = _parse_int(dcpd_m.group(1))

    # All Perils — "All Perils (1,000)"
    ap_m = re.search(r'All Perils\s*\(?([\d,]+)\)?', cov_text, re.IGNORECASE)
    if ap_m:
        vehicle["collision_all_perils_type"] = "all_perils"
        vehicle["collision_all_perils_deductible"] = _parse_int(ap_m.group(1))

    # Collision (only if All Perils not found)
    if vehicle["collision_all_perils_type"] is None:
        coll_m = re.search(r'\bCollision\b\s*\(?([\d,]+)\)?', cov_text, re.IGNORECASE)
        if coll_m:
            vehicle["collision_all_perils_type"] = "collision"
            vehicle["collision_all_perils_deductible"] = _parse_int(coll_m.group(1))

    # Comprehensive
    comp_m = re.search(r'\bComprehensive\b\s*\(?([\d,]+)\)?', cov_text, re.IGNORECASE)
    if comp_m:
        vehicle["comp_specified_type"] = "comprehensive"
        vehicle["comp_specified_deductible"] = _parse_int(comp_m.group(1))

    # Specified Perils
    if vehicle["comp_specified_type"] is None:
        sp_m = re.search(r'Specified Perils\s*\(?([\d,]+)\)?', cov_text, re.IGNORECASE)
        if sp_m:
            vehicle["comp_specified_type"] = "specified_perils"
            vehicle["comp_specified_deductible"] = _parse_int(sp_m.group(1))

    # Endorsements
    if re.search(r'#?5[Aa]\b|Permission to Rent or Lease', cov_text, re.IGNORECASE):
        vehicle["opcf_5a"] = True

    opcf20_m = re.search(r'#?20\s+Loss\s+of\s+Use\s*\(?([\d,]+)\)?', cov_text, re.IGNORECASE)
    if opcf20_m:
        vehicle["opcf_20"] = True
        vehicle["opcf_20_limit"] = _parse_int(opcf20_m.group(1))

    if re.search(r'#?23[Aa]\b', cov_text, re.IGNORECASE):
        vehicle["opcf_23a"] = True

    opcf43_m = re.search(r'#?43\b.*?(24|36|48|60)\s*months?', cov_text, re.IGNORECASE | re.DOTALL)
    if opcf43_m:
        vehicle["opcf_43"] = True
        vehicle["opcf_43_months"] = int(opcf43_m.group(1))
    elif re.search(r'#?43\b|Limited Waiver of Depreciation', cov_text, re.IGNORECASE):
        vehicle["opcf_43"] = True

    if re.search(r'#?44\b|Family Protection', cov_text, re.IGNORECASE):
        vehicle["opcf_44"] = True

    if re.search(r'Accident Waiver|Forgive\s*&?\s*Forget', cov_text, re.IGNORECASE):
        vehicle["accident_waiver"] = True

    if re.search(r'Minor Conviction Protection|Conviction Free', cov_text, re.IGNORECASE):
        vehicle["minor_conviction_protection"] = True

    # Always enforce required endorsements
    if vehicle["ownership"] == "leased":
        vehicle["opcf_5a"] = True
    if vehicle["ownership"] == "financed":
        vehicle["opcf_23a"] = True

    return vehicle


# ─── Driver page parser ───────────────────────────────────────────────────────

def _parse_driver_page(text: str) -> Dict:
    driver: Dict = {
        "id": _uid(),
        "first_name": "", "last_name": "",
        "relationship": None, "marital_status": None, "gender": None,
        "license_number": None, "date_of_birth": None, "retired": False,
        "g1_date": None, "g2_date": None, "g_date": None,
        "drivers_training": False, "drivers_training_date": None,
        "continuously_insured_since": None, "current_company_since": None,
        "claims": [], "convictions": [],
    }

    lines = [l for l in text.splitlines() if l.strip()]

    # ── Header: "Driver 1 of 1 | Monica Szymenko"
    header_m = re.search(r'Driver\s+\d+\s+of\s+\d+\s*\|\s*(.+)', text, re.IGNORECASE)
    if header_m:
        parts = header_m.group(1).strip().split()
        if len(parts) >= 2:
            driver["first_name"] = parts[0].title()
            driver["last_name"] = " ".join(parts[1:]).title()
        elif parts:
            driver["first_name"] = parts[0].title()

    # ── DOB / Marital Status / Gender / Relationship
    # Applied Systems value line is ABOVE the label line:
    #   10/01/1988   Single   Female   Applicant
    #   Birth Date   Marital Status   Gender   Relationship to Applicant
    for i, line in enumerate(lines):
        if re.search(r'Birth\s+Date', line, re.IGNORECASE) and i > 0:
            val_line = lines[i - 1]
            dates = _dates_in_line(val_line)
            if dates:
                driver["date_of_birth"] = _parse_date(dates[0])
            # Non-date tokens = marital status, gender, relationship
            non_date = [t for t in val_line.split() if not re.match(r'^\d{1,2}/\d{1,2}/\d{4}$', t)]
            for tok in non_date:
                if tok.title() in ('Single', 'Married', 'Common-law', 'Divorced', 'Widowed', 'Separated'):
                    driver["marital_status"] = tok.title()
                if tok.title() in ('Male', 'Female', 'Non-binary'):
                    driver["gender"] = tok.title()
            rel_m = re.search(r'\b(Applicant|Spouse|Child|Parent|Sibling|Other)\b', val_line, re.IGNORECASE)
            if rel_m:
                driver["relationship"] = "Self" if rel_m.group(1).lower() == "applicant" else rel_m.group(1).title()
            break

    # Fallbacks
    if not driver["gender"]:
        gm = re.search(r'\b(Male|Female)\b', text, re.IGNORECASE)
        if gm:
            driver["gender"] = gm.group(1).title()
    if not driver["marital_status"]:
        msm = re.search(r'\b(Single|Married|Common-law|Divorced|Widowed|Separated)\b', text, re.IGNORECASE)
        if msm:
            driver["marital_status"] = msm.group(1).title()

    # ── Licence Class dates (G, G2, G1)
    # Value line ABOVE the label line that contains "Date G":
    #   No   No   G   08/20/2008   10/05/2005   10/05/2004
    #   Driver Training  Driver Training Date  Out of Province  Licence Class  Date G  Date G2  Date G1
    for i, line in enumerate(lines):
        if re.search(r'Date\s+G\b', line, re.IGNORECASE) and i > 0:
            val_line = lines[i - 1]
            dates = _dates_in_line(val_line)
            if len(dates) >= 1:
                driver["g_date"] = _parse_date(dates[0])
            if len(dates) >= 2:
                driver["g2_date"] = _parse_date(dates[1])
            if len(dates) >= 3:
                driver["g1_date"] = _parse_date(dates[2])
            # Driver Training: first token in value line ("No" or "Yes")
            val_tokens = val_line.split()
            if val_tokens and val_tokens[0].lower() == 'yes':
                driver["drivers_training"] = True
            break

    # ── Licence Number
    # Value line ABOVE "Licence Number" label; Ontario: 1 letter + 14 digits = 15 chars
    for i, line in enumerate(lines):
        if re.search(r'Licen[sc]e\s+Number', line, re.IGNORECASE) and i > 0:
            val_line = lines[i - 1]
            lic_m = re.search(r'\b([A-Z]\d{14})\b', val_line, re.IGNORECASE)
            if lic_m:
                raw = lic_m.group(1).upper()
                driver["license_number"] = f"{raw[0:5]}-{raw[5:10]}-{raw[10:15]}"
            break

    if not driver["license_number"]:
        lic_m2 = re.search(r'\b([A-Z]\d{14})\b', text, re.IGNORECASE)
        if lic_m2:
            raw = lic_m2.group(1).upper()
            driver["license_number"] = f"{raw[0:5]}-{raw[5:10]}-{raw[10:15]}"

    # ── Continuously insured since / current company since
    # Value line ABOVE "Date Insured":
    #   03/02/2010   Dominion of Canada   06/17/2022
    #   Date Insured   Current Carrier   Date with Company   ...
    for i, line in enumerate(lines):
        if re.search(r'Date\s+Insured', line, re.IGNORECASE) and i > 0:
            val_line = lines[i - 1]
            dates = _dates_in_line(val_line)
            if dates:
                driver["continuously_insured_since"] = _parse_date(dates[0])
            break

    for i, line in enumerate(lines):
        if re.search(r'Date\s+with\s+Company', line, re.IGNORECASE) and i > 0:
            val_line = lines[i - 1]
            dates = _dates_in_line(val_line)
            # "Date with Company" is the second date on the row (after "Date Insured")
            if len(dates) >= 2:
                driver["current_company_since"] = _parse_date(dates[1])
            elif len(dates) == 1 and not driver["continuously_insured_since"]:
                driver["current_company_since"] = _parse_date(dates[0])
            break

    # ── Retired
    for i, line in enumerate(lines):
        if re.search(r'\bRetired\b', line, re.IGNORECASE) and i > 0:
            label_tokens = line.split()
            val_tokens = lines[i - 1].split()
            for j, tok in enumerate(label_tokens):
                if tok.lower() == 'retired' and j < len(val_tokens):
                    driver["retired"] = val_tokens[j].lower() == 'yes'
                    break
            break

    # ── Claims
    driver["claims"] = _parse_claims_section(text)

    return driver


def _parse_claims_section(text: str) -> List[Dict]:
    """
    Parse the Claims section of an Applied Systems driver page.

    Layout (values first, then label row below):
        Non-resp Direct Compensation    10/26/2018    No    2016 FORD FIESTA ST 5DR
        Description    Date    Charge    Vehicle Involved
    """
    claims = []

    # Find the Claims section heading
    claims_idx = text.lower().rfind('\nclaims\n')
    if claims_idx == -1:
        claims_idx = text.lower().rfind('\nclaims ')
    if claims_idx == -1:
        return claims

    claims_text = text[claims_idx:]

    # Each claim is a data row followed by a label row ("Description  Date  Charge  ...")
    # Pattern: description (2+ spaces) MM/DD/YYYY (2+ spaces) Yes|No (2+ spaces) vehicle
    for m in re.finditer(
        r'^(?!Description\b)(.+?)\s{2,}(\d{1,2}/\d{2}/\d{4})\s{2,}(Yes|No)\s{2,}(.+?)$',
        claims_text, re.MULTILINE | re.IGNORECASE
    ):
        description = m.group(1).strip()
        if not description or description.lower() in ('description',):
            continue
        date_str = _parse_date(m.group(2).strip())
        at_fault = m.group(3).strip().lower() == 'yes'
        vehicle_desc = m.group(4).strip()
        claims.append({
            "id": _uid(),
            "date": date_str or m.group(2).strip(),
            "at_fault": at_fault,
            "description": f"{description} ({vehicle_desc})" if vehicle_desc else description,
        })

    return claims


# ─── Main extractor ───────────────────────────────────────────────────────────

class AppliedSystemsExtractor:
    """
    Extracts OntarioVehicle and OntarioDriver records from an Applied Systems
    auto-coverage printout PDF.
    """

    def __init__(self, pdf_path: str):
        self.pdf_path = pdf_path

    def extract_all(self) -> Dict:
        pages = _extract_pages(self.pdf_path)
        vehicles = []
        drivers = []

        for page_text in pages:
            if not page_text:
                continue

            if re.search(r'Vehicle\s+\d+\s+of\s+\d+', page_text, re.IGNORECASE):
                vehicles.append(_parse_vehicle_page(page_text))

            elif re.search(r'Driver\s+\d+\s+of\s+\d+', page_text, re.IGNORECASE):
                drivers.append(_parse_driver_page(page_text))

        return {
            "vehicles": vehicles,
            "drivers": drivers,
            "metadata": {
                "source": "applied_systems_auto",
                "extracted_at": datetime.now().isoformat(),
                "page_count": len(pages),
            },
        }


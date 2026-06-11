"""
Applied Systems (TAM/Epic) PDF Extractor
=========================================
Parses the standard Applied Systems coverage quote document (the multipage
"Coverage" printout that brokers generate from TAM/Epic) and returns data
structured exactly as the frontend OntarioVehicle / OntarioDriver types expect.

Supported document sections:
  - Vehicle page  ("Vehicle N of N | ...")
  - Driver page   ("Driver N of N | ...")

Requires: pdfplumber (pip install pdfplumber)
"""

import re
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Tuple

try:
    import pdfplumber
    _PDFPLUMBER_AVAILABLE = True
except ImportError:
    _PDFPLUMBER_AVAILABLE = False

try:
    from PyPDF2 import PdfReader
    _PYPDF2_AVAILABLE = True
except ImportError:
    _PYPDF2_AVAILABLE = False


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _uid() -> str:
    return f"pdf-{uuid.uuid4().hex[:8]}"


def _parse_date(raw: str) -> Optional[str]:
    """Convert any common date string to YYYY-MM-DD.  Returns None if unparseable."""
    if not raw:
        return None
    raw = raw.strip()
    # Already YYYY-MM-DD
    if re.match(r'^\d{4}-\d{2}-\d{2}$', raw):
        return raw
    # MM/DD/YYYY or DD/MM/YYYY (Applied Systems uses MM/DD/YYYY)
    m = re.match(r'^(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})$', raw)
    if m:
        month, day, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= month <= 12 and 1 <= day <= 31:
            return f"{year:04d}-{month:02d}-{day:02d}"
    return None


def _parse_int(raw: str) -> Optional[int]:
    if not raw:
        return None
    cleaned = re.sub(r'[^0-9]', '', raw)
    return int(cleaned) if cleaned else None


def _extract_text_from_pdf(pdf_path: str) -> List[str]:
    """Return list of page texts, trying pdfplumber first, falling back to PyPDF2."""
    if _PDFPLUMBER_AVAILABLE:
        pages = []
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                pages.append(page.extract_text(x_tolerance=3, y_tolerance=3) or "")
        return pages
    elif _PYPDF2_AVAILABLE:
        reader = PdfReader(pdf_path)
        return [p.extract_text() or "" for p in reader.pages]
    else:
        raise RuntimeError("No PDF library available. Install pdfplumber: pip install pdfplumber")


# ─── Vehicle Parser ───────────────────────────────────────────────────────────

def _parse_vehicle_page(text: str) -> Optional[Dict]:
    """Parse a single Applied Systems vehicle page into an OntarioVehicle dict."""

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

    lines = [l.strip() for l in text.splitlines() if l.strip()]

    # ── Header: "Vehicle 1 of 1 | Private Passenger - 2016 FORD FIESTA ST 5DR (370000)"
    header_m = re.search(
        r'Vehicle\s+\d+\s+of\s+\d+\s*\|\s*.+?-\s*(\d{4})\s+([A-Z]+(?:\s+[A-Z]+)?)\s+(.+?)(?:\s*\(\d+\))?$',
        text, re.MULTILINE | re.IGNORECASE
    )
    if header_m:
        vehicle["year"] = int(header_m.group(1))
        vehicle["make"] = header_m.group(2).title()
        vehicle["model"] = header_m.group(3).strip()

    # ── VIN  (17-char alphanumeric, no I/O/Q)
    vin_m = re.search(r'\b([A-HJ-NPR-Z0-9]{17})\b', text, re.IGNORECASE)
    if vin_m:
        vehicle["vin"] = vin_m.group(1).upper()

    # ── Leased field: look for "Leased" label followed by Yes/No on same or next token
    leased_m = re.search(r'Leased\s+(Yes|No)', text, re.IGNORECASE)
    if leased_m:
        vehicle["ownership"] = "leased" if leased_m.group(1).lower() == "yes" else "owned"

    # ── Purchase Condition
    if re.search(r'\bUsed\b', text, re.IGNORECASE):
        vehicle["purchase_condition"] = "used"
    elif re.search(r'\bNew\b', text, re.IGNORECASE):
        vehicle["purchase_condition"] = "new"
    elif re.search(r'\bDemo\b', text, re.IGNORECASE):
        vehicle["purchase_condition"] = "demo"

    # ── Purchase Date  (look for date near "Purchase Date" label)
    pd_m = re.search(r'(?:Purchase Date|Purchase\s+Date)\D{0,10}(\d{1,2}/\d{1,2}/\d{4})', text, re.IGNORECASE)
    if pd_m:
        vehicle["purchase_date"] = _parse_date(pd_m.group(1))
    else:
        # Fallback: find a date in the purchase row by looking for date pattern near "km at Purchase"
        # The row typically reads: "Used  MM/DD/YYYY  NNNNN  ..."
        row_m = re.search(r'\b(Used|New|Demo)\b\s+(\d{2}/\d{2}/\d{4})\s+(\d+)', text, re.IGNORECASE)
        if row_m:
            vehicle["purchase_condition"] = row_m.group(1).lower()
            vehicle["purchase_date"] = _parse_date(row_m.group(2))
            vehicle["km_at_purchase"] = int(row_m.group(3))

    # ── km at Purchase  (if not already set)
    if vehicle["km_at_purchase"] is None:
        km_m = re.search(r'km\s+at\s+Purchase\D{0,5}(\d+)', text, re.IGNORECASE)
        if km_m:
            vehicle["km_at_purchase"] = _parse_int(km_m.group(1))

    # ── Coverages section
    cov_m = re.search(r'Coverages\s*\n(.+?)(?:\n\n|\Z)', text, re.IGNORECASE | re.DOTALL)
    cov_text = cov_m.group(1) if cov_m else text  # fall back to full text if section not isolated

    # Liability
    bi_m = re.search(r'Bodily Injury\s*\(?([\d,]+)\)?', cov_text, re.IGNORECASE)
    if bi_m:
        vehicle["liability_limit"] = _parse_int(bi_m.group(1))

    # DCPD
    dcpd_m = re.search(r'Direct Compensation\s*\(?([\d,]+)\)?', cov_text, re.IGNORECASE)
    if dcpd_m:
        vehicle["dcpd_deductible"] = _parse_int(dcpd_m.group(1))

    # All Perils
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

    # OPCF 5A
    if re.search(r'#?5[Aa]\b|Permission to Rent or Lease', cov_text, re.IGNORECASE):
        vehicle["opcf_5a"] = True

    # OPCF 20
    opcf20_m = re.search(r'#?20\s+Loss\s+of\s+Use\s*\(?([\d,]+)\)?', cov_text, re.IGNORECASE)
    if opcf20_m:
        vehicle["opcf_20"] = True
        vehicle["opcf_20_limit"] = _parse_int(opcf20_m.group(1))

    # OPCF 23A
    if re.search(r'#?23[Aa]\b', cov_text, re.IGNORECASE):
        vehicle["opcf_23a"] = True

    # OPCF 43
    opcf43_m = re.search(r'#?43\b.*?\(?(24|36|48|60)\s+months?\)?', cov_text, re.IGNORECASE)
    if opcf43_m:
        vehicle["opcf_43"] = True
        vehicle["opcf_43_months"] = int(opcf43_m.group(1))
    elif re.search(r'#?43\b|Limited Waiver of Depreciation', cov_text, re.IGNORECASE):
        vehicle["opcf_43"] = True

    # OPCF 44
    if re.search(r'#?44\b|Family Protection', cov_text, re.IGNORECASE):
        vehicle["opcf_44"] = True

    # Accident Waiver
    if re.search(r'Accident Waiver|Forgive\s*&?\s*Forget', cov_text, re.IGNORECASE):
        vehicle["accident_waiver"] = True

    # Minor Conviction Protection
    if re.search(r'Minor Conviction Protection|Conviction Free', cov_text, re.IGNORECASE):
        vehicle["minor_conviction_protection"] = True

    return vehicle


# ─── Driver Parser ────────────────────────────────────────────────────────────

def _parse_driver_page(text: str) -> Optional[Dict]:
    """Parse a single Applied Systems driver page into an OntarioDriver dict."""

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

    # ── Header: "Driver 1 of 1 | Monica Szymenko"
    header_m = re.search(r'Driver\s+\d+\s+of\s+\d+\s*\|\s*(.+)', text, re.IGNORECASE)
    if header_m:
        name = header_m.group(1).strip()
        parts = name.split()
        if len(parts) >= 2:
            driver["first_name"] = parts[0].title()
            driver["last_name"] = " ".join(parts[1:]).title()
        elif parts:
            driver["first_name"] = parts[0].title()

    # ── DOB  MM/DD/YYYY  (first date on driver page is usually DOB)
    dob_m = re.search(r'Birth Date.*?(\d{1,2}/\d{1,2}/\d{4})', text, re.IGNORECASE)
    if dob_m:
        driver["date_of_birth"] = _parse_date(dob_m.group(1))
    else:
        # Fallback: first date pattern on page
        any_date = re.search(r'\b(\d{1,2}/\d{1,2}/\d{4})\b', text)
        if any_date:
            driver["date_of_birth"] = _parse_date(any_date.group(1))

    # ── Marital Status
    ms_m = re.search(r'\b(Single|Married|Common-law|Divorced|Widowed|Separated)\b', text, re.IGNORECASE)
    if ms_m:
        driver["marital_status"] = ms_m.group(1).title()

    # ── Gender
    gender_m = re.search(r'\b(Male|Female|Non-binary)\b', text, re.IGNORECASE)
    if gender_m:
        driver["gender"] = gender_m.group(1).title()

    # ── Relationship to Applicant
    rel_m = re.search(
        r'Relationship to Applicant.*?\n(.*?)\n',
        text, re.IGNORECASE | re.DOTALL
    )
    # More robust: look for label in same region
    rel_keyword_m = re.search(
        r'\b(Applicant|Spouse|Child|Parent|Sibling|Other)\b.*?Relationship',
        text, re.IGNORECASE
    )
    if not rel_keyword_m:
        rel_keyword_m = re.search(
            r'Relationship[^\n]*\n([^\n]+)',
            text, re.IGNORECASE
        )
    # Applied Systems uses "Applicant" for the named insured (= Self)
    if re.search(r'\bApplicant\b', text, re.IGNORECASE):
        driver["relationship"] = "Self"
    elif re.search(r'\bSpouse\b', text, re.IGNORECASE):
        driver["relationship"] = "Spouse"
    elif re.search(r'\bChild\b', text, re.IGNORECASE):
        driver["relationship"] = "Child"
    elif re.search(r'\bParent\b', text, re.IGNORECASE):
        driver["relationship"] = "Parent"

    # ── Driver Training
    if re.search(r'Driver Training\s+(Yes)\b', text, re.IGNORECASE):
        driver["drivers_training"] = True
        dt_date_m = re.search(r'Driver Training Date.*?(\d{1,2}/\d{1,2}/\d{4})', text, re.IGNORECASE)
        if dt_date_m:
            driver["drivers_training_date"] = _parse_date(dt_date_m.group(1))

    # ── Licence Class dates  (G, G2, G1)
    # Applied Systems layout: "G    DATE_G   DATE_G2   DATE_G1"  
    # Look for dates associated with G labels
    g_date_m = re.search(r'\bDate\s+G\b[^\n]*?(\d{1,2}/\d{1,2}/\d{4})', text, re.IGNORECASE)
    if g_date_m:
        driver["g_date"] = _parse_date(g_date_m.group(1))

    g2_date_m = re.search(r'Date\s*G2\b[^\n]*?(\d{1,2}/\d{1,2}/\d{4})', text, re.IGNORECASE)
    if g2_date_m:
        driver["g2_date"] = _parse_date(g2_date_m.group(1))

    g1_date_m = re.search(r'Date\s*G1\b[^\n]*?(\d{1,2}/\d{1,2}/\d{4})', text, re.IGNORECASE)
    if g1_date_m:
        driver["g1_date"] = _parse_date(g1_date_m.group(1))

    # Alternate pattern: "G  08/20/2008  10/05/2005  10/05/2004"  → G, G2, G1
    alt_g_m = re.search(
        r'\bG\b\s+(\d{1,2}/\d{1,2}/\d{4})\s+(\d{1,2}/\d{1,2}/\d{4})\s+(\d{1,2}/\d{1,2}/\d{4})',
        text, re.IGNORECASE
    )
    if alt_g_m:
        driver["g_date"] = driver["g_date"] or _parse_date(alt_g_m.group(1))
        driver["g2_date"] = driver["g2_date"] or _parse_date(alt_g_m.group(2))
        driver["g1_date"] = driver["g1_date"] or _parse_date(alt_g_m.group(3))

    # ── Licence Number  (Ontario: alphanumeric, 15 chars)
    lic_m = re.search(r'Licen[sc]e\s+Number\D{0,5}([A-Z0-9]{9,16})', text, re.IGNORECASE)
    if lic_m:
        raw_lic = lic_m.group(1).strip()
        # Format as A####-#####-##### if 15 chars
        if len(raw_lic) == 15:
            driver["license_number"] = f"{raw_lic[0:5]}-{raw_lic[5:10]}-{raw_lic[10:15]}"
        else:
            driver["license_number"] = raw_lic

    # ── Continuously insured since / current company since
    # "Date Insured" = continuously insured since
    di_m = re.search(r'Date Insured\D{0,5}(\d{1,2}/\d{1,2}/\d{4})', text, re.IGNORECASE)
    if di_m:
        driver["continuously_insured_since"] = _parse_date(di_m.group(1))
    # "Date with Company" = current company since
    dc_m = re.search(r'Date with\s+Company\D{0,5}(\d{1,2}/\d{1,2}/\d{4})', text, re.IGNORECASE)
    if dc_m:
        driver["current_company_since"] = _parse_date(dc_m.group(1))

    # ── Claims
    driver["claims"] = _parse_claims(text)

    return driver


def _parse_claims(text: str) -> List[Dict]:
    """Parse the Claims section of an Applied Systems driver page."""
    claims = []

    # Find the claims section
    claims_section_m = re.search(r'\bClaims\b\s*\n(.+?)(?:\n\n\n|\Z)', text, re.IGNORECASE | re.DOTALL)
    if not claims_section_m:
        return claims

    claims_text = claims_section_m.group(1)

    # Each claim block:
    #   Description    MM/DD/YYYY    Yes/No    Vehicle...
    #   [amounts row]
    # Pattern: description  date  charge(yes/no)  vehicle
    claim_m_iter = re.finditer(
        r'^(.+?)\s+(\d{1,2}/\d{1,2}/\d{4})\s+(Yes|No)\s+(.+?)$',
        claims_text, re.IGNORECASE | re.MULTILINE
    )
    for m in claim_m_iter:
        description = m.group(1).strip()
        date_str = m.group(2).strip()
        charge = m.group(3).strip().lower()
        vehicle_desc = m.group(4).strip()

        # Skip header-like rows
        if description.lower() in ('description', 'charge', ''):
            continue

        claims.append({
            "id": _uid(),
            "date": _parse_date(date_str) or date_str,
            "at_fault": charge == "yes",
            "description": description + (f" — {vehicle_desc}" if vehicle_desc else ""),
        })

    return claims


# ─── Main Extractor ───────────────────────────────────────────────────────────

class AppliedSystemsExtractor:
    """
    Extracts OntarioVehicle and OntarioDriver records from an Applied Systems
    Coverage printout PDF.
    """

    def __init__(self, pdf_path: str):
        self.pdf_path = pdf_path
        self.pages: List[str] = []

    def extract_all(self) -> Dict:
        self.pages = _extract_text_from_pdf(self.pdf_path)

        vehicles = []
        drivers = []

        for page_text in self.pages:
            if not page_text:
                continue

            if re.search(r'Vehicle\s+\d+\s+of\s+\d+', page_text, re.IGNORECASE):
                v = _parse_vehicle_page(page_text)
                if v and v.get("vin") or v.get("make"):
                    vehicles.append(v)

            if re.search(r'Driver\s+\d+\s+of\s+\d+', page_text, re.IGNORECASE):
                d = _parse_driver_page(page_text)
                if d and (d.get("first_name") or d.get("last_name")):
                    drivers.append(d)

        return {
            "vehicles": vehicles,
            "drivers": drivers,
            "metadata": {
                "source": "applied_systems",
                "extracted_at": datetime.now().isoformat(),
                "page_count": len(self.pages),
            }
        }

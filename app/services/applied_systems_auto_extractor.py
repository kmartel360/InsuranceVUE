"""Applied Systems (TAM/Epic) Auto Coverage PDF Extractor
=======================================================
Parses the standard Applied Systems auto-coverage quote document (the
"Coverage" printout that brokers generate from TAM/Epic).

Applied Systems PDF format
--------------------------
These PDFs are image-based -- every page is a single raster image with no
text layer.  Text is extracted via pytesseract OCR on the embedded images.

After OCR, values typically appear on the line BEFORE the corresponding label
row.  For most fields lines[i-1] is the value.  The "Birth Date" section is
an exception: due to Applied Systems page layout the DOB / marital status
values appear several lines ABOVE the label (separated by the driver header
and a membership section label).  The parser searches backwards through all
non-empty lines to find the first line containing a date.

Supported pages
---------------
- Vehicle page  starts with:  "Vehicle N of N | ..."
- Driver page   starts with:  "Driver N of N | ..."
All other pages (summary, rate breakdown, MVR, etc.) are skipped.

Requires: pdfplumber  +  pytesseract  +  Pillow  +  tesseract binary
"""

import io
import logging
import os
import re
import shutil
import uuid
from datetime import datetime
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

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


# --- OCR helpers --------------------------------------------------------------

def _find_tesseract() -> Optional[str]:
    """Locate the tesseract binary on common install paths."""
    cmd = shutil.which("tesseract")
    if cmd:
        return cmd
    for p in [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        "/usr/bin/tesseract",
        "/usr/local/bin/tesseract",
    ]:
        if os.path.exists(p):
            return p
    return None


def _ocr_page(page) -> str:
    """OCR a single pdfplumber page using its first embedded image stream."""
    try:
        import pytesseract
        from PIL import Image

        tesseract = _find_tesseract()
        if not tesseract:
            logger.warning("tesseract binary not found -- OCR skipped")
            return ""
        pytesseract.pytesseract.tesseract_cmd = tesseract

        if not page.images:
            return ""
        img_data = page.images[0]["stream"].get_data()
        pil_img = Image.open(io.BytesIO(img_data))
        return pytesseract.image_to_string(pil_img)
    except Exception as e:
        logger.warning(f"OCR failed for page: {e}")
        return ""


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
    """
    Extract per-page text from a PDF.
    Applied Systems PDFs are image-based, so we OCR the embedded page images.
    Falls back to pdfplumber text extraction for pages that have real text.
    """
    pages: List[str] = []

    if not _PDFPLUMBER:
        if _PYPDF2:
            reader = PdfReader(pdf_path)
            return [p.extract_text() or "" for p in reader.pages]
        raise RuntimeError("Install pdfplumber: pip install pdfplumber")

    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text(x_tolerance=3, y_tolerance=3) or ""
            if len(text.strip()) > 20:
                pages.append(text)
                continue
            pages.append(_ocr_page(page))

    return pages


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

    # VIN (17-char alphanumeric; broad [A-Z0-9] to handle OCR noise)
    vin_m = re.search(r"\b([A-Z0-9]{17})\b", text, re.IGNORECASE)
    if vin_m:
        candidate = vin_m.group(1).upper()
        if len(set(candidate)) > 3:
            vehicle["vin"] = candidate

    # Leased
    # Label row: "Garaging Location  Single Vehicle  MVD  Leased  Cylinders"
    # Value row (lines[i-1]): "MISSISSAUGA L5BOM3  No  No  4"
    for i, line in enumerate(lines):
        if re.search(r"\bLeased\b", line, re.IGNORECASE) and "Garaging" in line and i > 0:
            val_line = lines[i - 1]
            yes_no = [t for t in val_line.split() if t.lower() in ("yes", "no")]
            # Label sequence: Single Vehicle, MVD, Leased -> yes_no indices 0, 1, 2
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
        "continuously_insured_since": None, "current_company_since": None,
        "claims": [], "convictions": [],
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
    # Applied Systems quirk: in OCR output the DOB values appear BEFORE the driver
    # header and several lines BEFORE the "Birth Date" label row.
    # Strategy: find "Birth Date" label, search BACKWARDS for first line with a date.
    for i, line in enumerate(lines):
        if re.search(r"Birth\s+Date", line, re.IGNORECASE):
            for j in range(i - 1, -1, -1):
                if re.search(r"\d{1,2}/\d{1,2}/\d{4}", lines[j]):
                    val_line = lines[j]
                    dates = _dates_in_line(val_line)
                    if dates:
                        driver["date_of_birth"] = _parse_date(dates[0])
                    non_date = [t for t in val_line.split()
                                if not re.match(r"^\d{1,2}/\d{1,2}/\d{4}$", t)]
                    for tok in non_date:
                        if tok.title() in ("Single", "Married", "Common-law",
                                           "Divorced", "Widowed", "Separated"):
                            driver["marital_status"] = tok.title()
                        if tok.title() in ("Male", "Female"):
                            driver["gender"] = tok.title()
                    rm = re.search(
                        r"\b(Applicant|Spouse|Child|Parent|Sibling|Other)\b",
                        val_line, re.IGNORECASE
                    )
                    if rm:
                        driver["relationship"] = (
                            "Self" if rm.group(1).lower() == "applicant"
                            else rm.group(1).title()
                        )
                    if not driver["relationship"]:
                        for k in range(j + 1, i):
                            rm2 = re.fullmatch(
                                r"\s*(Applicant|Spouse|Child|Parent|Sibling|Other)\s*",
                                lines[k], re.IGNORECASE
                            )
                            if rm2:
                                driver["relationship"] = (
                                    "Self" if rm2.group(1).lower() == "applicant"
                                    else rm2.group(1).title()
                                )
                                break
                    break
            break

    if not driver["gender"]:
        gm = re.search(r"\b(Male|Female)\b", text, re.IGNORECASE)
        if gm:
            driver["gender"] = gm.group(1).title()
    if not driver["marital_status"]:
        msm = re.search(r"\b(Single|Married|Common-law|Divorced|Widowed|Separated)\b",
                        text, re.IGNORECASE)
        if msm:
            driver["marital_status"] = msm.group(1).title()

    # Licence Class + G/G2/G1 dates
    # Value line is directly above the label line containing "Date G"
    # Value: "No  G  08/20/2008  10/05/2005  10/05/2004"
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
            val_tokens = val_line.split()
            if val_tokens and val_tokens[0].lower() == "yes":
                driver["drivers_training"] = True
            break

    # Licence Number
    # Value line directly above "Licence Number" label
    # OCR often produces a leading "$" instead of the first letter (e.g. "S")
    for i, line in enumerate(lines):
        if re.search(r"Licen[sc]e\s+Number", line, re.IGNORECASE) and i > 0:
            raw = lines[i - 1].strip()
            cleaned = re.sub(r"^[^A-Z0-9]+", "", raw.upper())
            lic_m = re.search(r"([A-Z][0-9]{14})", cleaned)
            if lic_m:
                lic = lic_m.group(1)
                driver["license_number"] = f"{lic[0:5]}-{lic[5:10]}-{lic[10:15]}"
            elif len(cleaned) >= 5:
                driver["license_number"] = cleaned[:15]
            break

    if not driver["license_number"]:
        lic_m2 = re.search(r"([A-Z][0-9]{14})", text.upper())
        if lic_m2:
            lic = lic_m2.group(1)
            driver["license_number"] = f"{lic[0:5]}-{lic[5:10]}-{lic[10:15]}"

    # Continuously insured since
    for i, line in enumerate(lines):
        if re.search(r"Date\s+Insured", line, re.IGNORECASE) and i > 0:
            dates = _dates_in_line(lines[i - 1])
            if dates:
                driver["continuously_insured_since"] = _parse_date(dates[0])
            break

    # Current company since
    for i, line in enumerate(lines):
        if re.search(r"Date\s+with\s+(Company|Brokerage)", line, re.IGNORECASE) and i > 0:
            dates = _dates_in_line(lines[i - 1])
            if len(dates) >= 2:
                driver["current_company_since"] = _parse_date(dates[1])
            elif len(dates) == 1 and not driver["continuously_insured_since"]:
                driver["current_company_since"] = _parse_date(dates[0])
            break

    # Retired
    for i, line in enumerate(lines):
        if re.search(r"\bRetired\b", line, re.IGNORECASE) and i > 0:
            label_toks = line.split()
            val_toks = lines[i - 1].split()
            for j, tok in enumerate(label_toks):
                if tok.lower() == "retired" and j < len(val_toks):
                    driver["retired"] = val_toks[j].lower() == "yes"
                    break
            break

    driver["claims"] = _parse_claims_section(text)
    return driver


def _parse_claims_section(text: str) -> List[Dict]:
    """
    Parse the Claims section of an Applied Systems driver page (OCR output).

    OCR layout (Applied Systems does not include dates on the description line):
        Non-resp Direct Compensation
        2016 FORD FIESTA ST 5DR
        Description  Vehicle Involved
        Fire  2016 FORD FIESTA ST 5DR
        Description  Vehicle Involved

    Each "Description  Vehicle Involved" label row marks the end of a claim.
    """
    claims = []

    claims_idx = -1
    for pattern in [r"\nClaims\n", r"\nClaims\s", r"\bClaims\b"]:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            claims_idx = m.start()
            break
    if claims_idx == -1:
        return claims

    claims_text = text[claims_idx:]
    claims_lines = _non_empty(claims_text)

    for i, line in enumerate(claims_lines):
        if re.search(r"Description\s+Vehicle\s+Involved", line, re.IGNORECASE):
            desc_parts = []
            for j in range(i - 1, max(i - 4, -1), -1):
                prev = claims_lines[j]
                if re.search(r"Description\s+Vehicle\s+Involved", prev, re.IGNORECASE):
                    break
                if re.search(r"^\s*Claims\s*$", prev, re.IGNORECASE):
                    break
                desc_parts.insert(0, prev)
            description = " | ".join(desc_parts) if desc_parts else "Claim"
            claims.append({
                "id": _uid(),
                "date": None,
                "at_fault": None,
                "description": description,
            })

    return claims


# --- Main extractor -----------------------------------------------------------

class AppliedSystemsExtractor:
    """
    Extracts OntarioVehicle and OntarioDriver records from an Applied Systems
    auto-coverage printout PDF.
    """

    def __init__(self, pdf_path: str):
        self.pdf_path = pdf_path

    def extract_all(self) -> Dict:
        pages = _extract_pages(self.pdf_path)
        vehicles: List[Dict] = []
        drivers: List[Dict] = []

        for page_text in pages:
            if not page_text:
                continue
            if re.search(r"Vehicle\s+\d+\s+of\s+\d+", page_text, re.IGNORECASE):
                vehicles.append(_parse_vehicle_page(page_text))
            elif re.search(r"Driver\s+\d+\s+of\s+\d+", page_text, re.IGNORECASE):
                drivers.append(_parse_driver_page(page_text))

        return {
            "vehicles": vehicles,
            "drivers": drivers,
            "metadata": {
                "source": "applied_systems_auto",
                "extracted_at": datetime.now().isoformat(),
                "page_count": len(pages),
                "pages_text": pages,
            },
        }

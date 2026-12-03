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
from datetime import date, datetime
from typing import Dict, List, Optional

import pdfplumber


MAX_PDF_PAGES = 100
MAX_EXTRACTED_CHARS = 2_000_000
MAX_VEHICLE_CONTINUATION_PAGES = 5


# --- Helpers ------------------------------------------------------------------

def _uid() -> str:
    return f"pdf-{uuid.uuid4().hex[:8]}"


def _parse_date(raw: str) -> Optional[str]:
    """MM/DD/YYYY -> YYYY-MM-DD.  Also accepts YYYY-MM-DD already."""
    if not raw:
        return None
    raw = raw.strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}$", raw):
        try:
            return date.fromisoformat(raw).isoformat()
        except ValueError:
            return None
    m = re.match(r"^(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})$", raw)
    if m:
        month, day, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            return date(year, month, day).isoformat()
        except ValueError:
            return None
    return None


def _dates_in_line(line: str) -> List[str]:
    """Return all MM/DD/YYYY dates found in a line, in order."""
    return re.findall(r"\b\d{1,2}/\d{1,2}/\d{4}\b", line)


def _non_empty(text: str) -> List[str]:
    return [l for l in text.splitlines() if l.strip()]


def _extract_pages(pdf_path: str, *, pdf=None) -> List[str]:
    """Extract per-page text using pdfplumber (text-layer PDFs only)."""
    def _read_pages(handle) -> List[str]:
        if len(handle.pages) > MAX_PDF_PAGES:
            raise ValueError(
                f"Auto quote PDF exceeds the maximum supported page count ({MAX_PDF_PAGES})."
            )
        pages: List[str] = []
        total_chars = 0
        for page in handle.pages:
            page_text = page.extract_text(x_tolerance=3, y_tolerance=3) or ""
            total_chars += len(page_text)
            if total_chars > MAX_EXTRACTED_CHARS:
                raise ValueError("Auto quote PDF text exceeds the maximum supported size.")
            pages.append(page_text)
        return pages

    if pdf is not None:
        return _read_pages(pdf)
    with pdfplumber.open(pdf_path) as opened:
        return _read_pages(opened)


# --- Vehicle page parser ------------------------------------------------------

def _parse_vehicle_page(text: str) -> Dict:
    vehicle: Dict = {
        "id": _uid(),
        "year": None, "make": "", "model": "", "vin": "",
        "purchase_date": None, "purchase_condition": None, "km_at_purchase": None,
        "ownership": None,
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
    # Value row (lines[i-1]): "MISSISSAUGA L5B0M3  Yes  No  No  4"
    # Require all 3 Yes/No tokens (Single Vehicle, MVD, Leased) before inferring
    # ownership from text order alone; quote_preview refines via x-coordinates.
    for i, line in enumerate(lines):
        if re.search(r"\bLeased\b", line, re.IGNORECASE) and "Garaging" in line and i > 0:
            yes_no = [t for t in lines[i - 1].split() if t.lower() in ("yes", "no")]
            if len(yes_no) >= 3:
                vehicle["ownership"] = "leased" if yes_no[2].lower() == "yes" else "owned"
            break

    # Purchase row: "Used  08/08/2025  26248  ..."
    row_m = re.search(r"\b(Used|New|Demo)\b\s+(\d{1,2}/\d{2}/\d{4})\s+(\d+)", text, re.IGNORECASE)
    if row_m:
        vehicle["purchase_condition"] = row_m.group(1).lower()
        vehicle["purchase_date"] = _parse_date(row_m.group(2))
        vehicle["km_at_purchase"] = int(row_m.group(3))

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

    def extract_all(self, *, pdf=None) -> Dict:
        pages = _extract_pages(self.pdf_path, pdf=pdf)
        vehicles: List[Dict] = []
        drivers: List[Dict] = []
        pending_vehicle_text: Optional[str] = None
        continuation_pages = 0

        def flush_pending_vehicle():
            nonlocal pending_vehicle_text, continuation_pages
            if pending_vehicle_text is not None:
                vehicles.append(_parse_vehicle_page(pending_vehicle_text))
                pending_vehicle_text = None
                continuation_pages = 0

        for page_text in pages:
            if not page_text:
                continue

            if re.search(r"Vehicle\s+\d+\s+of\s+\d+", page_text, re.IGNORECASE):
                flush_pending_vehicle()
                pending_vehicle_text = page_text
                continuation_pages = 0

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

            elif pending_vehicle_text is not None and continuation_pages < MAX_VEHICLE_CONTINUATION_PAGES:
                # Continuation page: a vehicle's coverage list spilled onto the
                # next PDF page with no "Vehicle N of N" header of its own.
                pending_vehicle_text += "\n" + page_text
                continuation_pages += 1

        flush_pending_vehicle()

        prospect_info = _extract_prospect_info(pages)

        return {
            "vehicles": vehicles,
            "drivers": drivers,
            "prospect_info": prospect_info,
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

    # ── Phones: lines matching "Home/Cell/Mobile/Work: number" ───────────────
    for line in lines:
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
    for line in lines:
        m = re.search(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b", line)
        if m:
            info["emails"].append({"type": "home", "email": m.group()})

    # ── Address block: lines between phone and email ──────────────────────────
    # Identify the index ranges of applicant phone and email lines
    phone_idx = None
    email_idx = None
    for i, line in enumerate(lines):
        if re.search(r"Fax\s*:", line, re.IGNORECASE):
            continue
        if re.match(r"^(Home|Cell|Mobile|Work|Business)\s*:?", line, re.IGNORECASE):
            if phone_idx is None:
                phone_idx = i
        if re.search(r"@", line):
            email_idx = i
            break

    if phone_idx is not None and email_idx is not None and phone_idx < email_idx:
        addr_lines = lines[phone_idx + 1 : email_idx]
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

    return info

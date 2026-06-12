"""Applied Systems Home Property PDF Extractor
=============================================
Parses the Applied Systems homeowners / tenants / condo coverage printout.

Required print format
---------------------
Print using "Microsoft Print to PDF" (or any PDF printer that preserves the
text layer).  Screenshot / raster-image PDFs cannot be parsed.

Applied Systems layout
-----------------------
Values appear on the line ABOVE the corresponding label row.

Pages parsed
------------
- Page 1: client / insured info
- Page 2: dwelling + core coverages
- Page 3: extended water coverages
All other pages (rate summary, carrier breakdowns) are skipped.

Requires: pdfplumber  (pip install pdfplumber)
"""

import re
import uuid
from typing import Any, Dict, List, Optional

import pdfplumber


# --- Helpers ------------------------------------------------------------------

def _uid() -> str:
    return f"pdf-{uuid.uuid4().hex[:8]}"


def _parse_date(raw: str) -> Optional[str]:
    """MM/DD/YYYY → YYYY-MM-DD.  Passes through YYYY-MM-DD unchanged."""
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


def _parse_currency(raw: str) -> Optional[int]:
    """'$1,550,850' or '1550850' → int.  Returns None for N/A / Max / Inc."""
    if not raw or raw.strip() in ("", "N/A", "Max", "Inc.", "Limit"):
        return None
    cleaned = re.sub(r"[^0-9]", "", raw)
    return int(cleaned) if cleaned else None


def _non_empty_lines(text: str) -> List[str]:
    return [ln for ln in text.splitlines() if ln.strip()]


def _extract_pages(pdf_path: str) -> List[str]:
    """Open a text-layer PDF with pdfplumber and return per-page text."""
    with pdfplumber.open(pdf_path) as pdf:
        return [
            page.extract_text(x_tolerance=3, y_tolerance=3) or ""
            for page in pdf.pages
        ]


# --- Page 1: insured info -----------------------------------------------------

def _parse_page1(text: str) -> Dict[str, Any]:
    """Extract insured / co-insured / policy info from page 1."""
    lines = _non_empty_lines(text)
    result: Dict[str, Any] = {
        "insured_name": None,
        "insured_dob": None,
        "insured_gender": None,
        "insured_retired": False,
        "insured_occupation": None,
        "co_insured_name": None,
        "co_insured_dob": None,
        "co_insured_gender": None,
        "current_property_insurer": None,
        "property_insured_since": None,
    }

    # Insured: label = "Name Date of birth Gender Retired Occupation"
    for i, line in enumerate(lines):
        if (
            "Name" in line
            and "Date of birth" in line
            and "Gender" in line
            and "Retired" in line
            and "Occupation" in line
            and i > 0
        ):
            data = lines[i - 1]
            m = re.match(
                r"^(.*?)\s+(\d{1,2}/\d{1,2}/\d{4})\s+(Male|Female|Non-Binary|Other)\s+(Yes|No)\s+(.+)$",
                data,
            )
            if m:
                result["insured_name"] = m.group(1).strip()
                result["insured_dob"] = _parse_date(m.group(2))
                result["insured_gender"] = m.group(3)
                result["insured_retired"] = m.group(4) == "Yes"
                result["insured_occupation"] = m.group(5).strip()
            break

    # Co-insured: label = "Name Date of birth Gender" (no Retired / Occupation)
    for i, line in enumerate(lines):
        if (
            "Name" in line
            and "Date of birth" in line
            and "Gender" in line
            and "Retired" not in line
            and "Occupation" not in line
            and i > 0
        ):
            prev = lines[i - 1]
            # Only treat as co-insured data if the line actually contains a date
            if re.search(r"\d{1,2}/\d{1,2}/\d{4}", prev):
                m = re.match(
                    r"^(.*?)(\d{1,2}/\d{1,2}/\d{4})\s+(Male|Female|Non-Binary|Other)",
                    prev,
                )
                if m:
                    name_part = m.group(1).strip()
                    result["co_insured_name"] = name_part if name_part else None
                    result["co_insured_dob"] = _parse_date(m.group(2))
                    result["co_insured_gender"] = m.group(3)
            break

    # Policy dates: label contains "Insured Since" and "Property - Insured Since"
    for i, line in enumerate(lines):
        if "Insured Since" in line and "Property - Insured Since" in line and i > 0:
            data = lines[i - 1]
            dates = re.findall(r"\d{1,2}/\d{1,2}/\d{4}", data)
            if dates:
                result["property_insured_since"] = _parse_date(dates[-1])
            break

    # Current property insurer: label "Property - Current Insurer"
    # Data row format: "<insurer name> Yes|No ..."
    for i, line in enumerate(lines):
        if "Property - Current Insurer" in line and i > 0:
            data = lines[i - 1]
            m = re.match(r"^(.*?)\s+(?:Yes|No)\b", data)
            if m:
                insurer = m.group(1).strip()
                # "New Business" means no prior property insurer
                result["current_property_insurer"] = (
                    insurer if insurer and insurer != "New Business" else None
                )
            break

    return result


# --- Pages 2 + 3: dwelling & coverages ----------------------------------------

def _parse_coverage_pages(combined_text: str) -> Dict[str, Any]:
    """
    Parse pages 2 and 3 (combined) for dwelling details and coverage fields.
    Pages are concatenated so that data split across the page boundary
    (e.g., tenants sump-pump row on page 3) is handled transparently.
    """
    lines = _non_empty_lines(combined_text)
    result: Dict[str, Any] = {
        # Policy identity
        "policy_type": None,
        "location": None,
        # Core coverages
        "coverage_type": None,
        "single_limit": False,
        "rccc_included": False,
        "dwelling_amount": None,       # Homeowners / Condo
        "contents_amount": None,       # Tenants / Condo
        "deductible": None,
        "liability_amount": None,
        # Dwelling facts
        "year_built": None,
        "structure_type": None,
        "construction": None,
        "total_living_area_sqft": None,
        "num_storeys": None,
        "num_full_baths": None,
        "num_half_baths": None,
        # Security
        "burglar_alarm": None,
        "fire_alarm": None,
        "dead_bolt_locks": False,
        "sump_pump": False,
        "backflow_valve": None,
        # Extended water coverages
        "sewer_backup_amount": None,
        "sewer_backup_deductible": None,
        "overland_water_amount": None,
        "overland_water_deductible": None,
        "ground_water_amount": None,
        "ground_water_deductible": None,
        "above_ground_water_amount": None,
        "above_ground_water_deductible": None,
        "claim_free_protection": False,
    }

    # ── Policy type ──────────────────────────────────────────────────────────
    # "Primary Dwelling - Homeowners" / "Primary Dwelling - Tenants"
    for line in lines:
        m = re.match(r"Primary Dwelling\s*-\s*(\w+)", line)
        if m:
            result["policy_type"] = m.group(1)
            break

    # ── Location ─────────────────────────────────────────────────────────────
    # e.g. "47 RYLAND TERR, OAKVILLE - L6J7R1 Within 150 metres ..."
    for line in lines:
        m = re.match(r"^(.+?)\s+Within\s+\d+\s+metres", line)
        if m:
            result["location"] = m.group(1).strip()
            break

    # ── Coverage type + single_limit + dwelling/contents amount ──────────────
    # Label row: "Coverage Type Single Limit G.B.R.C. Dwelling Value Dwelling"
    #         or "Coverage Type Single Limit Contents Amount Contents"
    # Data row above: "All Risk / All Risk Yes Yes $1,550,850 $1,550,850"
    #             or "All Risks No $30,000 $30,000"
    for i, line in enumerate(lines):
        if "Coverage Type" in line and "Single Limit" in line and i > 0:
            data = lines[i - 1]
            # coverage_type = everything before first Yes/No token
            m = re.match(r"^(.*?)\s+(Yes|No)\b", data)
            if m:
                result["coverage_type"] = m.group(1).strip()
                result["single_limit"] = m.group(2) == "Yes"
            # First dollar amount is either dwelling value or contents amount
            amounts = re.findall(r"\$[\d,]+", data)
            if amounts:
                val = _parse_currency(amounts[0])
                if "Dwelling" in line and "Contents" not in line:
                    result["dwelling_amount"] = val
                else:
                    result["contents_amount"] = val
            break

    # ── Deductible + liability ────────────────────────────────────────────────
    # Homeowners label: "Outbuildings Contents Deductible Liability"
    #                   data: "Limit Limit $1,000 $2,000,000"
    # Tenants label:    "Deductible Liability"
    #                   data: "$1,000 $1,000,000"
    for i, line in enumerate(lines):
        if "Deductible" in line and "Liability" in line and "Amount" not in line and i > 0:
            data = lines[i - 1]
            amounts = re.findall(r"\$[\d,]+", data)
            if len(amounts) >= 2:
                result["deductible"] = _parse_currency(amounts[-2])
                result["liability_amount"] = _parse_currency(amounts[-1])
            break

    # ── RCC (Replacement Cost Contents) ──────────────────────────────────────
    for i, line in enumerate(lines):
        if "R.C.C. Included" in line and i > 0:
            result["rccc_included"] = lines[i - 1].strip().startswith("Yes")
            break

    # ── Year built + structure type ───────────────────────────────────────────
    # Label: "Owner Occupied Year Dwelling Occupied Since Number of Number of Structure"
    # Data:  "Yes 1993 08/08/2005 0 1 Detached"
    #     or "Yes No 2024 06/01/2026 1 High Rise Apartment"
    for i, line in enumerate(lines):
        if "Owner Occupied" in line and "Year" in line and i > 0:
            data = lines[i - 1]
            # First 4-digit year that isn't part of a date (no slashes around it)
            for token in data.split():
                if re.match(r"^(19|20)\d{2}$", token):
                    result["year_built"] = int(token)
                    break
            # Structure type = all tokens after the last 1-2 digit number
            m = re.search(r"\b\d{1,2}\b\s+([A-Za-z].+)$", data)
            if m:
                result["structure_type"] = m.group(1).strip()
            break

    # ── Construction type ─────────────────────────────────────────────────────
    # Label: "Construction ... Exterior Finish ..."
    # Data:  "Frame (Wood) No No 1 ..."  or  "Fire Resistive 1 ..."
    for i, line in enumerate(lines):
        if "Construction" in line and "Exterior Finish" in line and i > 0:
            data = lines[i - 1]
            m = re.match(r"^(.*?)\s+(?:Yes|No|\d)", data)
            if m:
                result["construction"] = m.group(1).strip()
            break

    # ── Total living area + storeys ───────────────────────────────────────────
    # Label: "... Number of Total Living Area" + "Renovated Storeys" continuation
    # Data:  "1993 100% 100 AMP Copper Breakers 2 3691 sq. ft."
    for i, line in enumerate(lines):
        if "Total Living Area" in line and i > 0:
            data = lines[i - 1]
            # "<storeys> <area> sq. ft." at end of line
            m = re.search(r"(\d+)\s+(\d+)\s+sq\.\s*ft\.", data)
            if m:
                result["num_storeys"] = int(m.group(1))
                result["total_living_area_sqft"] = int(m.group(2))
            else:
                m2 = re.search(r"(\d+)\s+sq\.\s*ft\.", data)
                if m2:
                    result["total_living_area_sqft"] = int(m2.group(1))
            break

    # ── Baths ─────────────────────────────────────────────────────────────────
    # Label: "Basement Area Finished Basement Number of Full Baths Number of Half Baths"
    # Data:  "1400 sq. ft. 50% 4 1"  /  "0 sq. ft. 0% 1 0"
    for i, line in enumerate(lines):
        if "Number of Full Baths" in line and "Number of Half Baths" in line and i > 0:
            data = lines[i - 1]
            nums = re.findall(r"\b(\d+)\b", data)
            if len(nums) >= 2:
                result["num_full_baths"] = int(nums[-2])
                result["num_half_baths"] = int(nums[-1])
            break

    # ── Security: burglar alarm / fire alarm / dead bolt ─────────────────────
    # Label: "Burglar Alarm Fire Alarm Number of Smoke Detectors ... Dead Bolt Locks"
    # Data:  "None None 2 1 None Yes"  /  "None None 1 1 Full Yes"
    for i, line in enumerate(lines):
        if "Burglar Alarm" in line and "Dead Bolt Locks" in line and i > 0:
            data = lines[i - 1]
            tokens = data.split()
            if len(tokens) >= 1:
                result["burglar_alarm"] = tokens[0] if tokens[0] != "None" else None
            if len(tokens) >= 2:
                result["fire_alarm"] = tokens[1] if tokens[1] != "None" else None
            # Dead bolt is the last Yes/No token
            result["dead_bolt_locks"] = tokens[-1] == "Yes" if tokens else False
            break

    # ── Sump pump + backflow valve ────────────────────────────────────────────
    # Label: "Alarmed Sump Pump Sump Pump Pit Backup / Backflow Valve Type Auxiliary Power"
    # Data:  "No Yes None Submersible (Electric) None"  /  "No No"
    for i, line in enumerate(lines):
        if "Sump Pump" in line and "Backflow" in line and i > 0:
            data = lines[i - 1]
            tokens = data.split()
            if len(tokens) >= 2:
                result["sump_pump"] = tokens[1] == "Yes"
            # Backflow valve type is tokens[3:-1] (between Sump Pump Pit and Auxiliary Power)
            if len(tokens) > 4:
                middle = tokens[3:-1]
                if middle and middle[0] != "None":
                    result["backflow_valve"] = " ".join(middle)
            break

    # ── Extended water coverages ──────────────────────────────────────────────
    # Pattern:  data line
    #           <Coverage Name>
    #           Amount Deductible
    water_map = {
        "Sewer Backup":              ("sewer_backup_amount",       "sewer_backup_deductible"),
        "Overland Water":            ("overland_water_amount",     "overland_water_deductible"),
        "Ground Water":              ("ground_water_amount",       "ground_water_deductible"),
        "Above Ground Water Damage": ("above_ground_water_amount", "above_ground_water_deductible"),
    }
    for i, line in enumerate(lines):
        coverage_name = line.strip()
        if coverage_name in water_map and i > 0 and i + 1 < len(lines):
            # Confirm the line after is the label row
            if "Amount" in lines[i + 1] and "Deductible" in lines[i + 1]:
                amt_key, ded_key = water_map[coverage_name]
                data = lines[i - 1]
                amounts = re.findall(r"\$[\d,]+", data)
                if len(amounts) >= 2:
                    result[amt_key] = _parse_currency(amounts[0])
                    result[ded_key] = _parse_currency(amounts[1])
                elif len(amounts) == 1:
                    if data.strip().startswith("Max"):
                        # "Max $1,000" means no fixed amount, only a deductible
                        result[ded_key] = _parse_currency(amounts[0])
                    else:
                        result[amt_key] = _parse_currency(amounts[0])

    # ── Claim free protection ─────────────────────────────────────────────────
    for line in lines:
        if "Claim Free Protection" in line:
            result["claim_free_protection"] = True
            break

    return result


# --- Pages 5 + 6: carrier quote breakdown ------------------------------------

# Tokens that represent monetary values, "Inc." or "N/A" in a coverage row.
_MONETARY_TOKEN = re.compile(
    r"^(\$-?[\d,]+(?:\.\d+)?|N/A|Inc\.|Inc)$"
)


def _parse_monetary(raw: str) -> Optional[int]:
    """'$1,550,850' → 1550850.  '$-48' → -48.  Returns None for N/A / Inc."""
    if not raw or raw in ("N/A", "Inc.", "Inc"):
        return None
    cleaned = re.sub(r"[^0-9\-]", "", raw)
    return int(cleaned) if cleaned else None


def _split_coverage_row(line: str):
    """
    Split a coverage row into (name, deductible, amount, premium).

    Applied Systems rows look like one of:
      Residence $1,550,850 $1,756
      Outbuildings $232,628 Inc.
      Overland Water (Flood & Surface Water) Coverage $1,000 $156,000 $257
      Sewer Backup N/A N/A
      Ground Water Inc.
      Claim Free Protection N/A $45
      Guaranteed Building Replacement Cost Inc.

    Strategy: strip trailing monetary/Inc/N/A tokens (up to 3) from the right.
    The number of trailing tokens determines deductible/amount/premium slots:
      3 trailing → deductible, amount, premium
      2 trailing → amount, premium
      1 trailing → premium only
    """
    tokens = line.split()
    trailing: List[str] = []
    while tokens and _MONETARY_TOKEN.match(tokens[-1]):
        trailing.insert(0, tokens.pop())
        if len(trailing) == 3:
            break

    name = " ".join(tokens).strip()
    deductible = amount = premium = None

    if len(trailing) == 3:
        deductible = _parse_monetary(trailing[0])
        amount = _parse_monetary(trailing[1])
        premium = _parse_monetary(trailing[2])
    elif len(trailing) == 2:
        amount = _parse_monetary(trailing[0])
        premium = _parse_monetary(trailing[1])
    elif len(trailing) == 1:
        premium = _parse_monetary(trailing[0])

    return name, deductible, amount, premium


# Lines that mark the end of a coverage section or should be skipped entirely.
_SKIP_PATTERNS = re.compile(
    r"^(Annual Premium|Applied Ref|Provided by|Prepared |"
    r"Discounts\s*-|Legal Liability$|nwodkaerB|slatoT|setaR|GSM|"
    r"[■•]\s|Properties Address|All-Risks|Phone:|Home:|Fax:|"
    r"\d{2}/\d{2}/\d{4}.*Rates Effective|"
    r"Coverage Deductible Amount Premium)",
    re.IGNORECASE,
)

# Lines that are discount entries (percentage or dollar offset with %)
_DISCOUNT_PATTERN = re.compile(r"%\s+\$-[\d,]+$")


def _parse_quote_pages(combined_text: str) -> Dict[str, Any]:
    """
    Parse pages 5 + 6 (carrier breakdown) to extract:
    - Carrier name
    - Annual / total premiums
    - Full list of quoted coverage line items
    """
    lines = _non_empty_lines(combined_text)

    result: Dict[str, Any] = {
        "quoted_carrier": None,
        "quoted_annual_premium": None,
        "quoted_tax_amount": None,
        "quoted_total_premium": None,
        "quoted_coverages": [],
    }

    # ── Carrier name ─────────────────────────────────────────────────────────
    # Applied Systems prints the carrier name on a line that is immediately
    # followed by a line containing "New Business" or "Renewal" + "Effective Date"
    for i, line in enumerate(lines):
        if (
            ("New Business" in line or "Renewal" in line)
            and "Effective Date" in line
            and i > 0
        ):
            candidate = lines[i - 1].strip()
            # Skip brokerage header lines (contain "Phone:", "Fax:", addresses)
            if candidate and not re.search(r"Phone:|Fax:|^\d|Street|Avenue|Drive|Suite", candidate):
                result["quoted_carrier"] = candidate
            break

    # ── Annual premium / tax / total ─────────────────────────────────────────
    for line in lines:
        m = re.match(r"^Annual Premium\s+(\$[\d,]+)$", line.strip())
        if m and result["quoted_annual_premium"] is None:
            result["quoted_annual_premium"] = _parse_monetary(m.group(1))
            continue
        m = re.match(r"^8%\s+Tax Applied\s+(\$[\d,.]+)$", line.strip())
        if m:
            # Store as float (cents possible)
            cleaned = re.sub(r"[^0-9.]", "", m.group(1))
            result["quoted_tax_amount"] = float(cleaned) if cleaned else None
            continue
        m = re.match(r"^Total Premium\s+(\$[\d,]+(?:\.\d+)?)$", line.strip())
        if m:
            cleaned = re.sub(r"[^0-9.]", "", m.group(1))
            result["quoted_total_premium"] = float(cleaned) if cleaned else None

    # ── Coverage line items ───────────────────────────────────────────────────
    # Collect lines that appear after ANY "Coverage Deductible Amount Premium"
    # header and before the LAST "Annual Premium $..." stop line.
    in_table = False
    coverages: List[Dict[str, Any]] = []

    for line in lines:
        stripped = line.strip()

        if stripped == "Coverage Deductible Amount Premium":
            in_table = True
            continue

        if in_table:
            # Stop at Annual Premium summary or other markers
            if re.match(r"^Annual Premium\s+\$", stripped):
                in_table = False
                continue

            if _SKIP_PATTERNS.search(stripped):
                continue

            # Skip pure-text section headers (no monetary tokens at all)
            if not re.search(r"\$[\d,]|N/A|Inc\.", stripped):
                continue

            # Skip discount lines (e.g. "CAA Member 10% $-18")
            if _DISCOUNT_PATTERN.search(stripped):
                continue

            # Skip "Extended Coverages $302" / "Claim Forgiveness $20" summary lines
            # that appear ABOVE the per-item breakdown — they're section totals.
            # Heuristic: if the name is one of these known section labels, skip.
            lower = stripped.lower()
            if lower.startswith("extended coverages"):
                continue

            name, ded, amt, prem = _split_coverage_row(stripped)
            if not name:
                continue

            coverages.append({
                "name": name,
                "deductible": ded,
                "amount": amt,
                "premium": prem,
            })

    result["quoted_coverages"] = coverages
    return result


# --- Public extractor ---------------------------------------------------------

class AppliedSystemsHomeExtractor:
    """
    Extract homeowners / tenants / condo coverage data from an Applied Systems PDF.

    Usage::

        from app.services.applied_systems_home_extractor import AppliedSystemsHomeExtractor

        result = AppliedSystemsHomeExtractor('homeowners.pdf').extract_all()
        # result is a dict with all HomePolicy fields plus a 'metadata' key
    """

    def __init__(self, pdf_path: str):
        self.pdf_path = pdf_path

    def extract_all(self) -> Dict[str, Any]:
        pages = _extract_pages(self.pdf_path)

        if len(pages) < 3:
            return {
                "error": (
                    "PDF has fewer than 3 pages; expected an Applied Systems "
                    "home coverage printout (print with Microsoft Print to PDF)."
                ),
                "metadata": {"pages": len(pages)},
            }

        page1_data = _parse_page1(pages[0])

        # Combine pages 2 and 3: tenants PDFs can have data at the start of
        # page 3 that belongs to the page-2 sump-pump / preventative-measures row.
        combined_dwelling = pages[1] + "\n" + pages[2]
        dwelling_data = _parse_coverage_pages(combined_dwelling)

        # Parse the carrier quote breakdown from the last 2 pages (pages 5 + 6).
        # If the PDF has fewer than 5 pages, skip gracefully.
        quote_data: Dict[str, Any] = {
            "quoted_carrier": None,
            "quoted_annual_premium": None,
            "quoted_tax_amount": None,
            "quoted_total_premium": None,
            "quoted_coverages": [],
        }
        if len(pages) >= 5:
            combined_quote = "\n".join(pages[4:])
            quote_data = _parse_quote_pages(combined_quote)

        result: Dict[str, Any] = {
            "id": _uid(),
            **page1_data,
            **dwelling_data,
            **quote_data,
            "metadata": {
                "pages_text": [p[:3000] for p in pages[:3]],
            },
        }
        return result

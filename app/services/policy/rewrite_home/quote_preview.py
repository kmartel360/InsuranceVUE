"""Read-only Applied Systems Home quote extraction for the policy rewrite."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
import hashlib
import math
import re
from typing import Any

import pdfplumber
import pytesseract
from pytesseract import Output


PARSER_VERSION = 1
OCR_DPI = 300
MAX_PDF_PAGES = 100
MAX_OCR_PAGES = 15
MAX_EXTRACTED_CHARS = 2_000_000
MAX_OCR_IMAGE_PIXELS = 25_000_000
MAX_PARSED_AMOUNT = Decimal("1000000000000")
MAX_METRES_TO_HYDRANT = 100_000.0
MAX_KM_TO_FIREHALL = 10_000.0
_DATE = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")
_MONEY = re.compile(r"^\$?\s*(-?[\d,]+(?:\.\d{1,2})?)\s*$")
_POSTAL = re.compile(r"\b([A-Z]\d[A-Z])\s*(\d[A-Z]\d)\b", re.I)
_POLICY_TYPES = {
    "homeowner": "homeowner",
    "homeowners": "homeowner",
    "condo": "condo",
    "condos": "condo",
    "condominium": "condo",
    "condominiums": "condo",
    "tenant": "tenant",
    "tenants": "tenant",
}
_COVERAGE_CODES = (
    ("detached_structures", ("outbuildings", "detached structures")),
    ("dwelling", ("residence", "dwelling", "building coverage")),
    ("contents", ("all risk contents", "contents")),
    ("additional_living", ("additional living", "loss of use")),
    ("liability", ("personal insurance", "personal liability", "legal liability")),
    ("contingent_liability", ("contingent liability",)),
    ("improvements", ("improvements", "betterments")),
    ("loss_assessment", ("loss assessment", "condominium deductible assessment")),
    ("unit_owners_protection", ("unit owners protection", "unit owner's protection")),
    ("sewer_backup", ("sewer backup",)),
    ("overland_water", ("overland water",)),
    ("ground_water", ("ground water",)),
    ("above_ground_water", ("above ground water",)),
    ("service_line", ("service line",)),
    ("bylaws", ("by-laws", "bylaws", "by laws")),
    ("claim_free_protection", ("claim free protection", "claims forgiveness")),
)


@dataclass
class PageContent:
    number: int
    text: str
    words: list[dict[str, Any]]
    method: str
    ocr_confidence: float | None = None


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def _money(value: str | None, *, allow_negative: bool = True) -> float | None:
    if not value:
        return None
    match = _MONEY.match(value.strip().replace(",", ""))
    if not match:
        return None
    try:
        dec = Decimal(match.group(1))
    except InvalidOperation:
        return None
    if not dec.is_finite() or abs(dec) > MAX_PARSED_AMOUNT:
        return None
    if not allow_negative and dec < 0:
        return None
    amount = float(dec)
    return amount if math.isfinite(amount) else None


def _date(value: str | None) -> str | None:
    if not value:
        return None
    match = _DATE.search(value)
    if not match:
        return None
    month, day, year = (int(part) for part in match.groups())
    try:
        return datetime(year, month, day).date().isoformat()
    except ValueError:
        return None


def _word_lines(words: list[dict[str, Any]], tolerance: float = 3.0) -> list[list[dict[str, Any]]]:
    lines: list[list[dict[str, Any]]] = []
    for word in sorted(words, key=lambda item: (float(item["top"]), float(item["x0"]))):
        top = float(word["top"])
        if not lines or abs(top - float(lines[-1][0]["top"])) > tolerance:
            lines.append([word])
        else:
            lines[-1].append(word)
    return [sorted(line, key=lambda item: float(item["x0"])) for line in lines]


def _ocr_page(page, number: int) -> PageContent:
    width_pt = float(getattr(page, "width", 0) or 0)
    height_pt = float(getattr(page, "height", 0) or 0)
    if width_pt <= 0 or height_pt <= 0:
        raise ValueError(f"Page {number} has invalid dimensions.")
    dpi = OCR_DPI
    est_pixels = (width_pt * dpi / 72.0) * (height_pt * dpi / 72.0)
    if est_pixels > MAX_OCR_IMAGE_PIXELS:
        # Clamp DPI for oversized MediaBox pages; reject absurdly huge dimensions.
        scale_down = math.sqrt(MAX_OCR_IMAGE_PIXELS / est_pixels)
        dpi = int(dpi * scale_down)
        if dpi < 72:
            raise ValueError(f"Page {number} exceeds maximum supported page dimensions for OCR.")
    image = page.to_image(resolution=dpi).original
    data = pytesseract.image_to_data(image, config="--psm 6", output_type=Output.DICT, timeout=30)
    scale = 72 / dpi
    words: list[dict[str, Any]] = []
    grouped: dict[tuple[str, str, str, str], list[str]] = {}
    confidences = []
    for index, raw in enumerate(data.get("text", [])):
        text = _clean(str(raw))
        try:
            confidence = float(data.get("conf", [])[index])
        except (IndexError, TypeError, ValueError):
            confidence = 0
        if not text or confidence < 0:
            continue
        confidences.append(confidence)
        left = float(data["left"][index]) * scale
        top = float(data["top"][index]) * scale
        width = float(data["width"][index]) * scale
        height = float(data["height"][index]) * scale
        words.append({"text": text, "x0": left, "x1": left + width, "top": top, "bottom": top + height})
        key = tuple(str(data.get(field, [""] * len(data["text"]))[index]) for field in (
            "block_num", "par_num", "line_num", "page_num",
        ))
        grouped.setdefault(key, []).append(text)
    text = "\n".join(_clean(" ".join(row)) for row in grouped.values())
    average_confidence = sum(confidences) / len(confidences) if confidences else None
    return PageContent(number=number, text=text, words=words, method="ocr", ocr_confidence=average_confidence)


def _read_pages(pdf_path: str) -> list[PageContent]:
    try:
        pdf = pdfplumber.open(pdf_path)
    except Exception as error:
        raise ValueError("Could not open this PDF. Choose a readable Applied Systems Home quote.") from error

    pages: list[PageContent] = []
    ocr_count = 0
    total_chars = 0
    with pdf:
        if len(pdf.pages) > MAX_PDF_PAGES:
            raise ValueError(f"PDF exceeds the maximum supported {MAX_PDF_PAGES} pages.")
        for number, page in enumerate(pdf.pages, start=1):
            text = page.extract_text(x_tolerance=3, y_tolerance=3) or ""
            if len(text.strip()) >= 24:
                total_chars += len(text)
                if total_chars > MAX_EXTRACTED_CHARS:
                    raise ValueError("PDF text exceeds the maximum supported size.")
                pages.append(PageContent(
                    number=number,
                    text=text,
                    words=page.extract_words(x_tolerance=2, y_tolerance=2),
                    method="text",
                ))
                continue
            ocr_count += 1
            if ocr_count > MAX_OCR_PAGES:
                raise ValueError(f"PDF exceeds the maximum supported {MAX_OCR_PAGES} image-only OCR pages.")
            try:
                content = _ocr_page(page, number)
            except pytesseract.TesseractNotFoundError as error:
                raise ValueError(
                    f"Page {number} is image-only, but OCR is unavailable. Use the application image with Tesseract installed."
                ) from error
            except ValueError:
                raise
            except Exception as error:
                raise ValueError(f"Could not read image-only page {number} with OCR.") from error
            total_chars += len(content.text)
            if total_chars > MAX_EXTRACTED_CHARS:
                raise ValueError("PDF text exceeds the maximum supported size.")
            pages.append(content)
    if not pages or not any(content.text.strip() for content in pages):
        raise ValueError("No readable text was found in this PDF, including after OCR.")
    return pages


def _policy_type(text: str) -> str | None:
    for line in text.splitlines():
        match = re.search(r"Primary\s+(?:Dwelling\s*)?[-–:]\s*(.+)$", line, re.I)
        if not match:
            continue
        label = _clean(match.group(1)).lower()
        for marker, policy_type in _POLICY_TYPES.items():
            if re.search(rf"\b{re.escape(marker)}\b", label):
                return policy_type
    return None


def _risk_location(text: str) -> dict[str, str | None]:
    result: dict[str, str | None] = {
        "risk_address": None,
        "risk_city": None,
        "risk_province": None,
        "risk_postal_code": None,
    }
    match = re.search(r"^(.+?)\s+Within\s+\d+\s+metres", text, re.I | re.M)
    if not match:
        return result
    location = _clean(match.group(1))
    postal = _POSTAL.search(location)
    if postal:
        result["risk_postal_code"] = f"{postal.group(1).upper()} {postal.group(2).upper()}"
        location = _clean(location[:postal.start()] + location[postal.end():])
    location = re.sub(r"\s+-\s*$", "", location)
    address, separator, city_region = location.rpartition(",")
    if separator:
        result["risk_address"] = _clean(address)
        city_parts = city_region.strip().split()
        if city_parts:
            if len(city_parts[-1]) == 2 and city_parts[-1].isalpha():
                result["risk_province"] = city_parts.pop().upper()
            result["risk_city"] = " ".join(city_parts) or None
    else:
        result["risk_address"] = location
    if result["risk_postal_code"]:
        normalized_postal = re.sub(r"\s+", "", result["risk_postal_code"]).upper()
        for line in text.splitlines():
            line_postal = _POSTAL.search(line)
            if not line_postal:
                continue
            candidate_postal = (line_postal.group(1) + line_postal.group(2)).upper()
            if candidate_postal != normalized_postal:
                continue
            province = re.search(rf"\b([A-Z]{{2}})\s+{re.escape(line_postal.group(0))}\b", line, re.I)
            if province:
                result["risk_province"] = province.group(1).upper()
                break
    return result


def _prior_line(lines: list[str], predicate) -> tuple[str | None, str | None]:
    for index, line in enumerate(lines):
        if predicate(line) and index:
            return lines[index - 1], line
    return None, None


def _property_details(pages: list[PageContent]) -> dict[str, Any]:
    text = "\n".join(page.text for page in pages)
    lines = [_clean(line) for line in text.splitlines() if _clean(line)]
    result: dict[str, Any] = {
        **_risk_location(text),
        "year_built": None,
        "construction_type": None,
        "roof_type": None,
        "roof_year": None,
        "square_footage": None,
        "num_stories": None,
        "num_full_baths": None,
        "num_half_baths": None,
        "occupancy_type": None,
        "structure_type": None,
        "dwelling_occupied_since": None,
        "mortgage_count": None,
        "family_count": None,
        "number_of_units": None,
        "in_law_suite": None,
        "basement_present": None,
        "garage_type": None,
        "garage_spaces": None,
        "basement_area_sqft": None,
        "finished_basement_percent": None,
        "metres_to_hydrant": None,
        "kilometres_to_firehall": None,
    }

    location_match = re.search(
        r"Within\s+(\d+(?:\.\d+)?)\s+metres.*?Within\s+(\d+(?:\.\d+)?)\s+kilometres",
        text,
        re.I | re.S,
    )
    if location_match:
        try:
            hydrant = float(location_match.group(1))
            firehall = float(location_match.group(2))
        except ValueError:
            hydrant = firehall = float("nan")
        if math.isfinite(hydrant) and 0 <= hydrant <= MAX_METRES_TO_HYDRANT:
            result["metres_to_hydrant"] = hydrant
        if math.isfinite(firehall) and 0 <= firehall <= MAX_KM_TO_FIREHALL:
            result["kilometres_to_firehall"] = firehall

    value, _ = _prior_line(lines, lambda line: "Owner Occupied" in line and "Structure" in line)
    if value:
        match = re.search(
            r"\b(Yes|No)\s+(?:(?:Yes|No)\s+)?((?:1[6-9]|20)\d{2})\s+"
            r"(\d{1,2}/\d{1,2}/\d{4})\s+(\d+)\s+(\d+)\s+(.+)$",
            value,
            re.I,
        )
        if match:
            owner, year, occupied_since, mortgages, families, structure = match.groups()
            result["occupancy_type"] = "owner_occupied" if owner.lower() == "yes" else "tenant_occupied"
            result["year_built"] = int(year)
            result["dwelling_occupied_since"] = _date(occupied_since)
            result["mortgage_count"] = int(mortgages)
            result["family_count"] = int(families)
            result["structure_type"] = _clean(structure)
        else:
            year_match = re.search(r"\b((?:1[6-9]|20)\d{2})\b", value)
            if year_match:
                result["year_built"] = int(year_match.group(1))

    value, _ = _prior_line(lines, lambda line: "Construction" in line and "Exterior Finish" in line)
    if value:
        match = re.match(r"^(.+?)\s+(?:Yes|No|\d+)(?:\s|$)", value)
        if match:
            result["construction_type"] = _clean(match.group(1))
        flags = re.match(r"^.+?\s+(Yes|No)\s+(Yes|No)\s+(\d+)\b", value, re.I)
        if flags:
            result["in_law_suite"] = flags.group(1).lower() == "yes"
            result["basement_present"] = flags.group(2).lower() == "yes"
            result["number_of_units"] = int(flags.group(3))
        garage = re.search(r"\b(Built[- ]in|Attached|Detached|None)\s+(\d+)\s*$", value, re.I)
        if garage:
            result["garage_type"] = _clean(garage.group(1))
            result["garage_spaces"] = int(garage.group(2))

    value, _ = _prior_line(lines, lambda line: "Year of Roof" in line and "Type of Roof" in line)
    if value:
        year = re.match(r"^(\d{4})\s+", value)
        if year:
            result["roof_year"] = int(year.group(1))
        roof = re.search(r"\d{4}\s+\d+%\s+(.+?)\s+(?:Pitched|Flat|Low Slope|Unknown)\b", value, re.I)
        if roof:
            result["roof_type"] = _clean(roof.group(1))

    value, _ = _prior_line(lines, lambda line: "Total Living Area" in line)
    if value:
        area = re.search(r"(\d+)\s+sq\.\s*ft\.", value, re.I)
        if area:
            result["square_footage"] = int(area.group(1))
        stores = re.search(r"\b(\d+)\s+\d+\s+sq\.\s*ft\.", value, re.I)
        if stores:
            result["num_stories"] = int(stores.group(1))

    value, _ = _prior_line(lines, lambda line: "Number of Full Baths" in line and "Number of Half Baths" in line)
    if value:
        numbers = re.findall(r"\b\d+\b", value)
        if len(numbers) >= 2:
            result["num_full_baths"] = int(numbers[-2])
            result["num_half_baths"] = int(numbers[-1])

    value, _ = _prior_line(lines, lambda line: "Basement Area" in line and "Finished Basement" in line)
    if value:
        area = re.search(r"(\d+)\s+sq\.\s*ft\.", value, re.I)
        finished = re.search(r"\b(\d+)%", value)
        if area:
            result["basement_area_sqft"] = int(area.group(1))
        if finished:
            result["finished_basement_percent"] = int(finished.group(1))

    return result


def _coverage_code(label: str) -> str:
    normalized = _clean(label).lower()
    for code, names in _COVERAGE_CODES:
        if any(normalized == name or normalized.startswith(name + " ") for name in names):
            return code
    slug = re.sub(r"[^a-z0-9]+", "_", normalized).strip("_") or "unclassified"
    if len(slug) > 94:
        digest = hashlib.sha1(normalized.encode("utf-8")).hexdigest()[:8]
        slug = f"{slug[:85]}_{digest}"
    return f"other:{slug}"


def _base_coverage_facts(pages: list[PageContent]) -> dict[str, Any]:
    lines = [_clean(line) for page in pages for line in page.text.splitlines() if _clean(line)]
    result = {
        "coverage_type": None,
        "single_limit": None,
        "replacement_cost_guaranteed": None,
        "dwelling_limit": None,
        "contents_limit": None,
        "base_deductible": None,
        "water_damage_deductible": None,
        "liability_limit": None,
    }
    for index, line in enumerate(lines):
        if "Coverage Type" not in line or "Single Limit" not in line or index == 0:
            continue
        data = lines[index - 1]
        flags = re.findall(r"\b(Yes|No)\b", data, re.I)
        amounts = [_money(value) for value in re.findall(r"\$\s*[\d,]+(?:\.\d{1,2})?", data)]
        result["coverage_type"] = _clean(re.split(r"\s+(?:Yes|No)\b", data, maxsplit=1, flags=re.I)[0]) or None
        if flags:
            result["single_limit"] = flags[0].lower() == "yes"
        if len(flags) > 1:
            result["replacement_cost_guaranteed"] = flags[1].lower() == "yes"
        if amounts:
            if "Dwelling" in line and "Contents" not in line:
                result["dwelling_limit"] = amounts[-1]
            elif "Contents" in line:
                result["contents_limit"] = amounts[-1]
        break

    for index, line in enumerate(lines):
        if not all(label in line for label in ("Outbuildings", "Contents", "Deductible", "Liability")) or index == 0:
            continue
        data = lines[index - 1]
        amounts = [_money(value) for value in re.findall(r"\$\s*[\d,]+(?:\.\d{1,2})?", data)]
        if amounts:
            result["base_deductible"] = amounts[-1]
        break

    for line in lines:
        match = re.search(
            r"\bwater\s+damage\s+deductible\b\s*:?\s*\$?\s*([\d,]+(?:\.\d{1,2})?)",
            line,
            re.I,
        )
        if match:
            result["water_damage_deductible"] = _money(match.group(1))
            break
    return result


def _coverage_rows(page: PageContent) -> list[dict[str, Any]]:
    lines = _word_lines(page.words)
    header_index = None
    starts: list[float] = []
    for index, words in enumerate(lines):
        positions: dict[str, float] = {}
        for word in words:
            token = str(word["text"]).strip(" :").lower()
            if token in {"coverage", "deductible", "amount", "premium"}:
                positions.setdefault(token, float(word["x0"]))
        if all(key in positions for key in ("coverage", "deductible", "amount", "premium")):
            header_index = index
            starts = [positions[key] for key in ("coverage", "deductible", "amount", "premium")]
            break
    if header_index is None:
        return []

    rows = []
    for words in lines[header_index + 1:]:
        cells = [[], [], [], []]
        boundaries = [(starts[index] + starts[index + 1]) / 2 for index in range(len(starts) - 1)]
        for word in words:
            x = float(word["x0"])
            column = sum(x >= boundary for boundary in boundaries)
            cells[column].append(str(word["text"]))
        coverage, deductible, amount, premium = (_clean(" ".join(cell)) for cell in cells)
        if coverage.lower().startswith("annual premium"):
            break
        if not coverage or coverage.lower() in {"coverage", "discounts"}:
            continue
        if not any((deductible, amount, premium)):
            continue
        if coverage.lower().startswith("extended coverages"):
            continue
        unavailable = any(value.lower() in {"n/a", "na"} for value in (deductible, amount, premium))
        included = any(value.lower().startswith("inc") for value in (deductible, amount, premium))
        parsed_deductible = _money(deductible, allow_negative=False)
        parsed_amount = _money(amount, allow_negative=False)
        parsed_premium = _money(premium, allow_negative=False)
        if included or any(value is not None for value in (parsed_deductible, parsed_amount, parsed_premium)):
            status = "included"
        elif unavailable:
            status = "unavailable"
        else:
            status = "unknown"
        clean_label = re.sub(r"\s*-\s*\$\s*[\d,]+(?:\.\d{1,2})?\s*$", "", coverage).strip()[:160]
        rows.append({
            "code": _coverage_code(clean_label),
            "label": clean_label,
            "status": status,
            "limit_amount": parsed_amount,
            "deductible": parsed_deductible,
            "premium": parsed_premium,
            "source_pages": [page.number],
        })
    return rows


def _merge_coverage_rows(pages: list[PageContent]) -> list[dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}
    for page in pages:
        for row in _coverage_rows(page):
            current = merged.get(row["code"])
            if current is None:
                merged[row["code"]] = row
                continue
            for key in ("limit_amount", "deductible", "premium"):
                if current[key] is None and row[key] is not None:
                    current[key] = row[key]
            if row["status"] == "included":
                current["status"] = "included"
            current["source_pages"] = sorted(set(current["source_pages"] + row["source_pages"]))
    return list(merged.values())


def _quote_facts(pages: list[PageContent]) -> dict[str, Any]:
    text = "\n".join(page.text for page in pages)
    lines = [_clean(line) for line in text.splitlines() if _clean(line)]
    carrier = None
    effective_date = None
    named_carriers = set()
    for line in lines:
        match = re.search(
            r"\b([A-Z][A-Za-z&'.-]*(?:\s+[A-Z][A-Za-z&'.-]*){0,2}\s+Insurance\s+Company)\b",
            line,
        )
        if match:
            named_carriers.add(_clean(match.group(1)))
    if len(named_carriers) == 1:
        carrier = named_carriers.pop()
    for index, line in enumerate(lines):
        if not re.search(r"(?:New Business|Renewal)", line, re.I):
            continue
        date_match = re.search(r"(?:Effective Date|Policy Effective)\s*:?\s*(\d{1,2}/\d{1,2}/\d{4})", line, re.I)
        if not date_match:
            continue
        effective_date = _date(date_match.group(1))
        if carrier is None and index:
            candidate = lines[index - 1]
            if re.search(r"(?:New Business|Renewal)", candidate, re.I):
                candidate = lines[index - 2] if index > 1 else ""
            candidate = candidate.strip(" ;,|:-")
            words = candidate.split()
            noisy = any(len(word.strip(".,;:'\"()[]{}")) == 1 for word in words)
            if (
                candidate
                and len(words) <= 4
                and not noisy
                and not re.search(r"^(?:\d|Policy Change|Disclaimer:)", candidate, re.I)
            ):
                carrier = candidate
        break

    def amount_for(pattern: str) -> float | None:
        match = re.search(pattern + r"[^\n]*?(\$\s*[\d,]+(?:\.\d{1,2})?)", text, re.I)
        return _money(match.group(1)) if match else None

    expiry_match = re.search(r"(?:Expiry|Expiration) Date\s*:?\s*(\d{1,2}/\d{1,2}/\d{4})", text, re.I)
    return {
        "carrier": carrier,
        "effective_date": effective_date,
        "expiry_date": _date(expiry_match.group(1)) if expiry_match else None,
        "annual_premium": amount_for(r"Annual Premium\s*"),
        "tax_amount": amount_for(r"\d+(?:\.\d+)?%\s*Tax Applied\s*"),
        "total_premium": amount_for(r"Total Premium\s*"),
    }


def build_home_quote_preview(pages: list[PageContent]) -> dict[str, Any]:
    text = "\n".join(page.text for page in pages)
    policy_type = _policy_type(text)
    quote = _quote_facts(pages)
    property_details = _property_details(pages)
    base_coverages = _base_coverage_facts(pages)
    property_details.update(base_coverages)
    coverages = _merge_coverage_rows(pages)
    by_code = {row["code"]: row for row in coverages}
    if property_details["dwelling_limit"] is None:
        property_details["dwelling_limit"] = (by_code.get("dwelling") or {}).get("limit_amount")
    if property_details["contents_limit"] is None:
        property_details["contents_limit"] = (by_code.get("contents") or {}).get("limit_amount")
    liability_from_row = (by_code.get("liability") or {}).get("limit_amount")
    if liability_from_row is not None:
        property_details["liability_limit"] = liability_from_row
    warnings = []
    ocr_pages = [page.number for page in pages if page.method == "ocr"]
    if ocr_pages:
        warnings.append(f"OCR was used on page(s) {', '.join(map(str, ocr_pages))}; review extracted values against the PDF.")
        empty_ocr_pages = [str(page.number) for page in pages if page.method == "ocr" and not page.text.strip()]
        if empty_ocr_pages:
            warnings.append(f"No text could be read from OCR page(s) {', '.join(empty_ocr_pages)}.")
        low_confidence_pages = [
            str(page.number) for page in pages
            if page.method == "ocr" and page.ocr_confidence is not None and page.ocr_confidence < 70
        ]
        if low_confidence_pages:
            warnings.append(f"OCR confidence is low on page(s) {', '.join(low_confidence_pages)}; review those pages carefully.")
    if policy_type is None:
        warnings.append("Could not identify Homeowner, Condo, or Tenant policy type.")
    if quote["carrier"] is None:
        warnings.append("Could not identify a rated carrier; choose the carrier manually.")
    if quote["effective_date"] is None:
        warnings.append("Effective date was not found; enter it from the source quote.")
    if quote["expiry_date"] is None:
        warnings.append("Expiry date was not found; enter the term end date. No term length was assumed.")
    if quote["annual_premium"] is None:
        warnings.append("Annual premium was not found.")
    if not coverages:
        warnings.append("No structured carrier coverage table was found; review coverages manually.")
    if any(row["code"].startswith("other:") for row in coverages):
        warnings.append("Some carrier coverage labels could not be classified; review the original labels and amounts.")
    missing_property = [key for key in ("year_built", "construction_type", "square_footage") if property_details[key] is None]
    if missing_property:
        warnings.append("Some property details need review: " + ", ".join(missing_property) + ".")

    return {
        "schema_version": PARSER_VERSION,
        "line_of_business": "home",
        "policy_type": policy_type,
        "property": property_details,
        "term": {"effective_date": quote["effective_date"], "expiry_date": quote["expiry_date"]},
        "carrier": quote["carrier"],
        "premium": {
            "annual": quote["annual_premium"],
            "tax": quote["tax_amount"],
            "total": quote["total_premium"],
        },
        "coverages": coverages,
        "warnings": warnings,
        "metadata": {
            "parser_version": PARSER_VERSION,
            "pages": [
                {
                    "number": page.number,
                    "method": page.method,
                    "text_chars": len(page.text),
                    **({"ocr_confidence": page.ocr_confidence} if page.ocr_confidence is not None else {}),
                }
                for page in pages
            ],
        },
    }


def parse_home_quote_preview(pdf_path: str) -> dict[str, Any]:
    """Extract a reviewable Home/Condo/Tenant preview without writing policy data."""
    return build_home_quote_preview(_read_pages(pdf_path))
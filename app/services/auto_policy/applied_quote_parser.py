"""
Parser for Applied Rating Services quote PDFs.
Extracts carrier name, class/star ratings, and vehicle total premium
from the carrier detail pages of an Applied quote printout.

Per-coverage and per-AB-option premiums are intentionally not stored;
only the vehicle-level total (which is allowed to go stale) is captured.
"""
import re
from typing import Optional
import pdfplumber


def _to_float(val: Optional[str]) -> Optional[float]:
    if val is None:
        return None
    cleaned = re.sub(r'[$,\s]', '', str(val))
    try:
        return float(cleaned)
    except ValueError:
        return None


def parse_applied_quote(filepath: str) -> dict:
    """
    Parse an Applied Rating Services quote PDF.

    Returns:
        {
            'carrier': str | None,
            'vehicles': [
                {
                    'class_rating': str | None,
                    'liability_star': str | None,
                    'collision_star': str | None,
                    'vehicle_premium': float | None,
                }
            ]
        }
    """
    carrier: Optional[str] = None
    vehicle_premium: Optional[float] = None
    class_rating: Optional[str] = None
    liability_star: Optional[str] = None
    collision_star: Optional[str] = None

    with pdfplumber.open(filepath) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ''
            lines = [l.strip() for l in text.split('\n') if l.strip()]

            # Carrier name: line immediately before "| New Business | ..." etc.
            if carrier is None:
                for i, line in enumerate(lines):
                    if re.search(r'\|\s*(New Business|Renewal|Re-Write|Rewrite)\s*\|', line, re.I):
                        if i > 0:
                            candidate = lines[i - 1]
                            if not re.search(r'(Insurance Brokers|Phone:|Fax:|Street|Avenue|Drive)', candidate, re.I):
                                carrier = candidate
                        break

            for table in page.extract_tables():
                # ── Vehicle total: 2-col table with "Vehicles | TOTALS" header ──
                for i, row in enumerate(table):
                    if (row and len(row) >= 2
                            and str(row[0] or '').strip() == 'Vehicles'
                            and str(row[1] or '').strip() == 'TOTALS'):
                        # Next rows are vehicle lines; grab the first dollar amount
                        for vrow in table[i + 1:]:
                            if not vrow or not vrow[0]:
                                continue
                            label = str(vrow[0]).strip()
                            # Stop at summary rows
                            if any(label.startswith(s) for s in ('Annual Premium', 'Total Premium', '0% Tax')):
                                break
                            val = _to_float(vrow[1] if len(vrow) > 1 else None)
                            if val is not None and vehicle_premium is None:
                                vehicle_premium = val
                        break

                # ── Class / star rating from 4-col operator breakdown table ──
                for i, row in enumerate(table):
                    if (row and len(row) >= 3
                            and str(row[0] or '').strip() == 'Operator'
                            and any('PRIN.' in str(c or '') for c in row)):
                        for brow in table[i + 1:]:
                            if not brow or not brow[0]:
                                continue
                            if str(brow[0]).strip().startswith('Class/Liability/Collision'):
                                rating = str(brow[2] or '').strip()
                                parts = rating.split('/')
                                if len(parts) >= 3:
                                    class_rating   = parts[0].strip()
                                    liability_star = parts[1].strip()
                                    collision_star = parts[2].strip()
                                break
                        break

    veh: dict = {'class_rating': class_rating, 'liability_star': liability_star,
                 'collision_star': collision_star, 'vehicle_premium': vehicle_premium}

    return {'carrier': carrier, 'vehicles': [veh]}


"""
Parser for Applied Rating Services quote PDFs.
Extracts the full policy summary: insured name, effective date, vehicles
(year/make/model/trim/VIN/use/annual_km/coverages), drivers (name/DOB/licence/role),
carrier name, class/star ratings, and vehicle total premiums.
"""
import re
import json
from typing import Optional
import pdfplumber


def _to_float(val) -> Optional[float]:
    if val is None:
        return None
    cleaned = re.sub(r'[$,\s]', '', str(val))
    try:
        return float(cleaned)
    except ValueError:
        return None


def _parse_date_mdy(s: str) -> Optional[str]:
    """Convert MM/DD/YYYY to YYYY-MM-DD."""
    m = re.match(r'(\d{2})/(\d{2})/(\d{4})', s.strip())
    if m:
        return f"{m.group(3)}-{m.group(1)}-{m.group(2)}"
    return None


def _parse_coverages(coverage_text: str) -> list:
    """
    Parse the Coverages text block from a vehicle page into coverage dicts.
    AB sub-options are stored as JSON in the notes field of the AB coverage.
    """
    coverages = []
    ab = {
        'med_rehab_upgrade': 'none',
        'med_rehab_catastrophic': False,
        'income_replacement': 'none',
        'non_earner': 'none',
        'caregiver': 'none',
        'caregiver_condition': None,
        'lost_education': 'none',
        'housekeeping': 'none',
        'housekeeping_condition': None,
        'death_benefit': 'none',
        'funeral': 'none',
        'dependant_care': 'none',
        'visitors_expenses': False,
        'personal_items': False,
        'indexation': False,
        'opcf48': False,
    }
    in_optional_ab = False

    for raw_line in coverage_text.split('\n'):
        line = raw_line.strip().lstrip('- ').strip()
        if not line:
            continue

        if 'Optional Accident Benefits' in line:
            in_optional_ab = True
            continue

        if not in_optional_ab:
            m = re.match(r'Bodily Injury\s*\(([^)]+)\)', line, re.I)
            if m:
                coverages.append({'coverage_code': 'tpl', 'limit_amount': _to_float(m.group(1)), 'deductible': None, 'is_waived': False, 'endorsements': []})
                continue
            m = re.match(r'Direct Compensation(?:[^(]*)?\(([^)]+)\)', line, re.I)
            if m:
                ded = _to_float(m.group(1))
                coverages.append({'coverage_code': 'dcpd', 'limit_amount': None, 'deductible': ded if ded and ded > 0 else None, 'is_waived': False, 'endorsements': []})
                continue
            if re.match(r'Accident Benefits', line, re.I):
                coverages.append({'coverage_code': 'accident_benefits', '_ab': True, 'limit_amount': None, 'deductible': None, 'is_waived': False, 'endorsements': []})
                continue
            m = re.match(r'All Perils\s*\(([^)]+)\)', line, re.I)
            if m:
                coverages.append({'coverage_code': 'all_perils', 'limit_amount': None, 'deductible': _to_float(m.group(1)), 'is_waived': False, 'endorsements': []})
                continue
            m = re.match(r'Collision\s*\(([^)]+)\)', line, re.I)
            if m:
                coverages.append({'coverage_code': 'collision', 'limit_amount': None, 'deductible': _to_float(m.group(1)), 'is_waived': False, 'endorsements': []})
                continue
            m = re.match(r'Comprehensive\s*\(([^)]+)\)', line, re.I)
            if m:
                coverages.append({'coverage_code': 'comprehensive', 'limit_amount': None, 'deductible': _to_float(m.group(1)), 'is_waived': False, 'endorsements': []})
                continue
            if re.match(r'Uninsured Automobile', line, re.I):
                coverages.append({'coverage_code': 'uninsured', 'limit_amount': None, 'deductible': None, 'is_waived': False, 'endorsements': []})
                continue
            m = re.match(r'(?:#?20\s*)?Loss of Use\s*\(([^)]+)\)', line, re.I)
            if m:
                coverages.append({'coverage_code': 'loss_of_use', 'limit_amount': _to_float(m.group(1)), 'deductible': None, 'is_waived': False, 'endorsements': []})
                continue
            if re.match(r'#?44\s*Family Protection', line, re.I):
                coverages.append({'coverage_code': 'opcf44', 'limit_amount': None, 'deductible': None, 'is_waived': False, 'endorsements': []})
                continue
            if re.match(r'#?27\b|Liability for Non-Owned', line, re.I):
                coverages.append({'coverage_code': 'opcf27', 'limit_amount': None, 'deductible': None, 'is_waived': False, 'endorsements': []})
                continue
        else:
            if re.search(r'Medical.*Rehabilitation.*1\s*[,.]?\s*000\s*,?\s*000|Medical.*Rehabilitation.*\(1\s*M\b', line, re.I):
                ab['med_rehab_upgrade'] = '1m'
            elif re.search(r'Medical.*Rehabilitation.*130', line, re.I):
                ab['med_rehab_upgrade'] = '130k'
            if re.search(r'Catastrophic Impairment.*Medical.*Rehabilitation.*Increased', line, re.I):
                ab['med_rehab_catastrophic'] = True
            m = re.search(r'Income Replacement\s*\((\d+)', line, re.I)
            if m and m.group(1) in ('400', '600', '800', '1000'):
                ab['income_replacement'] = m.group(1)
            if re.search(r'Non.?Earner\s*\(', line, re.I):
                ab['non_earner'] = '185'
            m = re.search(r'Caregiver\s*\((Impairment|Catastrophic)', line, re.I)
            if m:
                ab['caregiver'] = '250_50'
                ab['caregiver_condition'] = 'impairment' if 'impair' in m.group(1).lower() else 'catastrophic_only'
            m = re.search(r'Funeral\s*\((\d[\d,]*)', line, re.I)
            if m:
                ab['funeral'] = '8000' if int(re.sub(r',', '', m.group(1))) >= 8000 else '6000'
            m = re.search(r'\bDeath\b.*?\((\d[\d,]*)', line, re.I)
            if m:
                amt = _to_float(m.group(1))
                ab['death_benefit'] = '50k_10k' if (amt and amt >= 50000) else '20k_10k'
            if re.search(r'Dependant Care\s*\(', line, re.I):
                ab['dependant_care'] = '150'
            m = re.search(r'Housekeeping.*\((Impairment|Catastrophic)', line, re.I)
            if m:
                ab['housekeeping'] = '100'
                ab['housekeeping_condition'] = 'impairment' if 'impair' in m.group(1).lower() else 'catastrophic_only'
            m = re.search(r'Lost Education.*\((\d+)', line, re.I)
            if m and _to_float(m.group(1)) and _to_float(m.group(1)) > 0:
                ab['lost_education'] = '15k'
            if re.search(r'Expenses of Visitors', line, re.I):
                ab['visitors_expenses'] = True
            if re.search(r'Damage to Personal Items', line, re.I):
                ab['personal_items'] = True
            if re.search(r'Indexation', line, re.I):
                ab['indexation'] = True

    for cov in coverages:
        if cov.pop('_ab', False):
            cov['notes'] = json.dumps(ab)

    return coverages


def parse_applied_quote(filepath: str) -> dict:
    """
    Parse an Applied Rating Services quote PDF.

    Returns dict with: insured_name, effective_date, carrier, vehicles[], drivers[]
    """
    USE_CODE_MAP = {
        'pleasure': 'pleasure', 'commute': 'commute', 'business': 'business',
        'farm': 'farm', 'to/from work': 'commute', 'work': 'commute',
    }
    ROLE_MAP = {
        'prn': 'principal', 'principal': 'principal',
        'occ': 'occasional', 'occasional': 'occasional',
        'exc': 'excluded', 'excluded': 'excluded',
    }
    GENDER_MAP = {'male': 'male', 'm': 'male', 'female': 'female', 'f': 'female'}

    insured_name = None
    effective_date = None
    carrier = None
    vehicle_premium = None
    class_rating = None
    liability_star = None
    collision_star = None
    vehicles = []
    current_vehicle = None
    drivers = []
    current_driver = None
    driver_role_map = {}

    with pdfplumber.open(filepath) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ''
            lines = [l.strip() for l in text.split('\n') if l.strip()]

            # Insured name from Applicant Information block (page 1)
            if insured_name is None:
                for i, line in enumerate(lines):
                    if line == 'Applicant Information':
                        for j in range(i + 1, min(i + 4, len(lines))):
                            candidate = lines[j]
                            if candidate and 'Salutation' not in candidate:
                                insured_name = candidate.strip()
                                break
                        break

            # Vehicle header line: "Vehicle N of M | Type - YEAR MAKE MODEL TRIM (code)"
            for line in lines:
                m = re.match(r'Vehicle\s+\d+\s+of\s+\d+\s+\|\s+[^-]+-\s+(\d{4})\s+([A-Z0-9]+)\s+([A-Z0-9]+)\s*(.*?)\s*(?:\(\d+\))?\s*$', line)
                if m:
                    if current_vehicle:
                        vehicles.append(current_vehicle)
                    trim_raw = re.sub(r'\s*\(\d+\)\s*$', '', m.group(4).strip()).strip()
                    current_vehicle = {
                        'year': int(m.group(1)), 'make': m.group(2), 'model': m.group(3),
                        'trim': trim_raw or None, 'vin': None, 'use_code': 'pleasure',
                        'annual_km': None, 'class_rating': None, 'liability_star': None,
                        'collision_star': None, 'vehicle_premium': None,
                        'coverages': [], 'driver_roles': [],
                    }
                    break

            if current_vehicle:
                # VIN (17-char alphanumeric, not all-numeric)
                if current_vehicle['vin'] is None:
                    for line in lines:
                        vin_m = re.search(r'\b([A-HJ-NPR-Z0-9]{17})\b', line)
                        if vin_m:
                            current_vehicle['vin'] = vin_m.group(1)
                            break

                # Use code + annual km
                for line in lines:
                    use_m = re.match(r'(Pleasure|Commute|Business|Farm|To/From Work)\s+(\d+)', line, re.I)
                    if use_m:
                        current_vehicle['use_code'] = USE_CODE_MAP.get(use_m.group(1).lower(), 'pleasure')
                        current_vehicle['annual_km'] = int(use_m.group(2))
                        break

                # Driver list + coverage block on vehicle page
                in_drivers = False
                in_coverages = False
                cov_lines = []
                for line in lines:
                    if line == 'Drivers':
                        in_drivers = True
                        continue
                    if line == 'Coverages':
                        in_drivers = False
                        in_coverages = True
                        continue
                    if in_drivers:
                        drv_m = re.match(r'(.+?)\s*\((Prn|Occ|Exc|Principal|Occasional|Excluded)\)', line, re.I)
                        if drv_m:
                            dname = drv_m.group(1).strip()
                            drole = ROLE_MAP.get(drv_m.group(2).lower(), 'occasional')
                            current_vehicle['driver_roles'].append({'name': dname, 'role': drole})
                            driver_role_map[dname.lower()] = drole
                    if in_coverages:
                        cov_lines.append(line)
                if cov_lines:
                    current_vehicle['coverages'] = _parse_coverages('\n'.join(cov_lines))

            # Driver detail page: "Driver N of M | Full Name"
            for line in lines:
                dm = re.match(r'Driver\s+\d+\s+of\s+\d+\s+\|\s+(.+)', line)
                if dm:
                    if current_driver:
                        drivers.append(current_driver)
                    full_name = dm.group(1).strip()
                    parts = full_name.rsplit(' ', 1)
                    first = parts[0] if len(parts) > 1 else full_name
                    last = parts[1] if len(parts) > 1 else ''
                    current_driver = {
                        'first_name': first, 'last_name': last,
                        'date_of_birth': None, 'gender': None, 'marital_status': None,
                        'licence_number': None, 'licence_province': 'ON',
                        'licence_class': None, 'g_date': None, 'g2_date': None, 'g1_date': None,
                        'role': driver_role_map.get(full_name.lower(), 'occasional'),
                    }
                    break

            if current_driver:
                for line in lines:
                    dob_m = re.match(r'(\d{2}/\d{2}/\d{4})\s+(Married|Single|Divorced|Widowed|Common-Law)\s+(Male|Female|Other)', line, re.I)
                    if dob_m and current_driver['date_of_birth'] is None:
                        current_driver['date_of_birth'] = _parse_date_mdy(dob_m.group(1))
                        current_driver['marital_status'] = dob_m.group(2).lower()
                        current_driver['gender'] = GENDER_MAP.get(dob_m.group(3).lower())
                        break
                for line in lines:
                    lic_m = re.match(r'([A-Z0-9]{8,20})\s+(AB|BC|MB|NB|NL|NS|NT|NU|ON|PE|QC|SK|YT)', line)
                    if lic_m and current_driver['licence_number'] is None:
                        current_driver['licence_number'] = lic_m.group(1)
                        current_driver['licence_province'] = lic_m.group(2)
                        break
                for line in lines:
                    cls_m = re.match(r'(?:No|Yes)\s+(?:No|Yes)\s+([A-Z]\d?)\s+(\d{2}/\d{2}/\d{4})(?:\s+(\d{2}/\d{2}/\d{4}))?(?:\s+(\d{2}/\d{2}/\d{4}))?', line)
                    if cls_m and current_driver['licence_class'] is None:
                        current_driver['licence_class'] = cls_m.group(1)
                        current_driver['g_date'] = _parse_date_mdy(cls_m.group(2)) if cls_m.group(2) else None
                        current_driver['g2_date'] = _parse_date_mdy(cls_m.group(3)) if cls_m.group(3) else None
                        current_driver['g1_date'] = _parse_date_mdy(cls_m.group(4)) if cls_m.group(4) else None
                        break

            # Carrier name (line before "| New Business |" on carrier detail page)
            if carrier is None:
                for i, line in enumerate(lines):
                    if re.search(r'\|\s*(New Business|Renewal|Re-Write|Rewrite)\s*\|', line, re.I):
                        if i > 0:
                            candidate = lines[i - 1]
                            if not re.search(r'(Insurance Brokers|Phone:|Fax:|Street|Avenue|Drive)', candidate, re.I):
                                carrier = candidate
                        break

            # Effective date from carrier page
            if effective_date is None:
                for line in lines:
                    ed_m = re.search(r'Effective Date:\s*(\d{2}/\d{2}/\d{4})', line, re.I)
                    if ed_m:
                        effective_date = _parse_date_mdy(ed_m.group(1))
                        break

            # Vehicle premium from Vehicles TOTALS table
            for table in page.extract_tables():
                for i, row in enumerate(table):
                    if (row and len(row) >= 2
                            and str(row[0] or '').strip() == 'Vehicles'
                            and str(row[1] or '').strip() == 'TOTALS'):
                        for vrow in table[i + 1:]:
                            if not vrow or not vrow[0]:
                                continue
                            label = str(vrow[0]).strip()
                            if any(label.startswith(s) for s in ('Annual Premium', 'Total Premium', '0% Tax')):
                                break
                            val = _to_float(vrow[1] if len(vrow) > 1 else None)
                            if val is not None and vehicle_premium is None:
                                vehicle_premium = val
                        break

                # Class/star ratings from operator breakdown table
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

    if current_vehicle:
        vehicles.append(current_vehicle)
    if current_driver:
        drivers.append(current_driver)

    # Format guard: if nothing recognizable was extracted at all, this almost
    # certainly isn't an Applied Rating Services quote PDF (or the carrier's
    # export layout has changed) — fail loudly rather than silently returning a
    # near-empty result that looks like a valid quote with no vehicles/drivers.
    if insured_name is None and not vehicles and not drivers:
        raise ValueError(
            "Could not recognize this PDF as an Applied Rating Services quote export "
            "— no insured name, vehicles, or drivers were found. The file may not be "
            "a quote PDF, or the carrier's export format has changed."
        )

    if vehicles:
        if class_rating:
            vehicles[0]['class_rating'] = class_rating
            vehicles[0]['liability_star'] = liability_star
            vehicles[0]['collision_star'] = collision_star
        if vehicle_premium is not None:
            vehicles[0]['vehicle_premium'] = vehicle_premium

    return {
        'insured_name': insured_name,
        'effective_date': effective_date,
        'carrier': carrier,
        'vehicles': vehicles,
        'drivers': drivers,
    }

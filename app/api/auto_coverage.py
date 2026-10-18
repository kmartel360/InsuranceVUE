"""Auto Coverage API - PDF extraction and the legacy-fallback vehicle read for document generation."""

from flask import jsonify, request, current_app
from apifairy import other_responses
from app.extensions import db
from . import api_bp
import models
import tempfile
import os
from pathlib import Path


def _parse_date_safe(s):
    """Parse a 'YYYY-MM-DD' string into a date, returning None on any failure."""
    if not s:
        return None
    from datetime import datetime as dt
    try:
        return dt.strptime(s, '%Y-%m-%d').date()
    except (ValueError, TypeError):
        return None


@api_bp.route('/policies/<int:policy_id>/auto-coverage', methods=['GET'])
@other_responses({404: 'Policy not found'})
def get_policy_auto_coverage(policy_id):
    """
    Get vehicle coverage for a specific policy, from the new auto policy
    module's AutoVehicle records when an AutoPolicy is linked (the only
    source now that the legacy AutoCoverage JSON table has been retired).
    """
    from app.utils.documents.field_resolver import vehicles_for_policy

    models.PolicyTerm.query.get_or_404(policy_id)

    vehicles = vehicles_for_policy(policy_id)

    return jsonify({
        'policy_id': policy_id,
        'vehicles': vehicles,
    })


# ── Member matching helpers (used by PDF extraction only) ──────────────────────

def _find_existing_member(first_name: str | None, last_name: str | None, dob=None):
    """
    Search for an existing Member GLOBALLY (across all accounts) that matches
    on name (+ DOB when available), to avoid creating a duplicate Member
    record for the same real person (e.g. an employee/driver who already
    exists elsewhere in the system). Exact case-insensitive match only —
    intentionally conservative to avoid mis-linking two different people.

    Returns the matching AccountMember, or None.
    """
    first = (first_name or '').strip()
    last = (last_name or '').strip()
    if not first or not last:
        return None

    candidates = (
        models.AccountMember.query
        .filter(
            db.func.lower(models.AccountMember.first_name) == first.lower(),
            db.func.lower(models.AccountMember.last_name) == last.lower(),
        )
        .all()
    )
    if not candidates:
        return None
    if dob:
        dob_matches = [m for m in candidates if m.dob == dob]
        if dob_matches:
            return dob_matches[0]
        # Name matches but DOB conflicts with every candidate — treat as a
        # different person rather than risk merging two distinct records.
        if any(m.dob for m in candidates):
            return None
    return candidates[0]


@api_bp.route('/auto-coverage/extract-pdf', methods=['POST'])
@other_responses({400: 'Invalid file or extraction failed'})
def extract_auto_coverage_from_pdf():
    """
    Extract auto coverage details from an Applied Systems PDF.

    Form fields:
      file          — required PDF file
      customer_code — optional 6-digit client code; when supplied, extracted
                      drivers are matched against existing AccountMember records
                      on that account.  Matched drivers get member_id populated;
                      unmatched drivers are returned with member_id=null so the
                      frontend can confirm creation of new members.

    Returns:
      data.vehicles          — list of OntarioVehicle objects
      data.drivers           — list of OntarioDriver objects (with member_id)
      member_summary         — per-driver outcome: 'linked' | 'new' | 'unresolved'
    """
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400

    file = request.files['file']

    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400

    if not file.filename.lower().endswith('.pdf'):
        return jsonify({'error': 'File must be a PDF'}), 400

    customer_code = request.form.get('customer_code', '').strip() or None

    try:
        with tempfile.NamedTemporaryFile(mode='wb', suffix='.pdf', delete=False) as tmp:
            temp_path = tmp.name
            file.save(temp_path)

        from app.services.applied_systems_auto_extractor import AppliedSystemsExtractor
        extractor = AppliedSystemsExtractor(temp_path)
        extracted_data = extractor.extract_all()

        for i, page_text in enumerate(extracted_data.get('metadata', {}).get('pages_text', []), 1):
            current_app.logger.debug(f"[PDF Extract] Page {i} text:\n{page_text[:2000]}")

        os.remove(temp_path)

        pages_text = extracted_data.get('metadata', {}).pop('pages_text', [])
        drivers = extracted_data.get('drivers', [])

        # ── Member matching ────────────────────────────────────────────────────
        member_summary = []

        if customer_code:
            # Primary matching pool: this account's own active insured Members
            # (via AccountMemberLink, not the deprecated AccountMember.customer_code).
            existing_members = (
                models.AccountMember.query
                .join(models.AccountMemberLink, models.AccountMemberLink.member_id == models.AccountMember.id)
                .filter(
                    models.AccountMemberLink.customer_code == customer_code,
                    models.AccountMemberLink.member_type == 'insured',
                    models.AccountMemberLink.end_date.is_(None),
                )
                .all()
            )

            for driver in drivers:
                driver['member_id'] = None
                outcome = _match_or_stage_member(driver, existing_members)
                if outcome['status'] != 'linked':
                    # Fallback: search globally (any account) for the same
                    # real person before staging as a brand-new Member.
                    global_match = _find_existing_member(
                        driver.get('first_name'), driver.get('last_name'),
                        _parse_date_safe(driver.get('date_of_birth')),
                    )
                    if global_match:
                        full_name = f"{driver.get('first_name', '')} {driver.get('last_name', '')}".strip()
                        outcome = {'driver_id': driver['id'], 'full_name': full_name, 'status': 'linked', 'member_id': global_match.id}
                member_summary.append(outcome)
                if outcome['status'] == 'linked':
                    driver['member_id'] = outcome['member_id']
                # 'new' and 'unresolved' leave member_id=null for frontend to confirm
        else:
            for driver in drivers:
                driver['member_id'] = None

        current_app.logger.info(
            f"[PDF Extract] {len(extracted_data.get('vehicles', []))} vehicle(s), "
            f"{len(drivers)} driver(s), customer_code={customer_code}"
        )

        return jsonify({
            'success': True,
            'data': extracted_data,
            'member_summary': member_summary,
            'message': (
                f"Extracted {len(drivers)} driver(s) and "
                f"{len(extracted_data.get('vehicles', []))} vehicle(s)"
            ),
            'debug': {
                'pages': [
                    {'page': i + 1, 'chars': len(t), 'text': t[:3000]}
                    for i, t in enumerate(pages_text)
                ]
            },
        })

    except Exception as exc:
        if 'temp_path' in locals() and os.path.exists(temp_path):
            os.remove(temp_path)
        current_app.logger.exception(f"[PDF Extract] Failed: {exc}")
        return jsonify({'error': 'Failed to extract data from PDF', 'details': str(exc)}), 500


def _match_or_stage_member(driver: dict, existing_members: list) -> dict:
    """
    Try to match a driver dict against existing AccountMember records.

    Matching strategy (in order):
      1. Exact DOB + last name (case-insensitive) — high confidence
      2. Exact first + last name (case-insensitive) — medium confidence

    Returns a summary dict:
      { driver_id, full_name, status: 'linked'|'new', member_id, first_name, last_name, dob }
    """
    from datetime import date as date_type

    first = (driver.get('first_name') or '').strip().lower()
    last  = (driver.get('last_name')  or '').strip().lower()
    dob_str = driver.get('date_of_birth')  # YYYY-MM-DD or None

    # Parse DOB for comparison
    dob = None
    if dob_str:
        try:
            from datetime import datetime as dt
            dob = dt.strptime(dob_str, '%Y-%m-%d').date()
        except ValueError:
            pass

    matched_member = None

    for m in existing_members:
        m_first = (m.first_name or '').strip().lower()
        m_last  = (m.last_name  or '').strip().lower()
        m_dob   = m.dob  # already a date object or None

        # Strategy 1: DOB + last name
        if dob and m_dob and dob == m_dob and last and m_last == last:
            matched_member = m
            break

        # Strategy 2: full name
        if first and last and m_first == first and m_last == last:
            matched_member = m
            break

    full_name = f"{driver.get('first_name', '')} {driver.get('last_name', '')}".strip()

    if matched_member:
        return {
            'driver_id': driver['id'],
            'full_name': full_name,
            'status': 'linked',
            'member_id': matched_member.id,
        }

    # No match — stage as 'new' so the frontend can confirm creation
    return {
        'driver_id': driver['id'],
        'full_name': full_name,
        'status': 'new',
        'member_id': None,
        'first_name': driver.get('first_name'),
        'last_name': driver.get('last_name'),
        'dob': dob_str,
        'gender': driver.get('gender'),
        'relationship': driver.get('relationship'),
    }




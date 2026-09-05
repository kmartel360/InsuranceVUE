"""Auto Coverage API - Manage auto insurance coverages (drivers, vehicles, coverages, endorsements)."""

from flask import jsonify, request, current_app
from marshmallow import ValidationError
from apifairy import other_responses
from app.extensions import db
from app.utils.pagination import paginate
from . import api_bp
from .schemas import AutoCoverageSchema
import models
import tempfile
import os
from pathlib import Path

## This is auto coverage management API for storing and retrieving auto insurance coverage details.
## Triggger Build
auto_coverage_schema = AutoCoverageSchema()
auto_coverages_schema = AutoCoverageSchema(many=True)


def _parse_date_safe(s):
    """Parse a 'YYYY-MM-DD' string into a date, returning None on any failure."""
    if not s:
        return None
    from datetime import datetime as dt
    try:
        return dt.strptime(s, '%Y-%m-%d').date()
    except (ValueError, TypeError):
        return None


@api_bp.route('/auto-coverages/<int:id>', methods=['GET'])
@other_responses({404: 'Auto coverage not found'})
def get_auto_coverage(id):
    """Get a specific auto coverage by ID."""
    coverage = models.AutoCoverage.query.get_or_404(id)
    return jsonify(auto_coverage_schema.dump(coverage))


@api_bp.route('/policies/<int:policy_id>/auto-coverage', methods=['GET'])
@other_responses({404: 'Policy not found'})
def get_policy_auto_coverage(policy_id):
    """
    Get auto coverage for a specific policy.
    Returns vehicles (JSON) plus drivers built from PolicyDriver + MemberAutoProfile.
    Vehicles come from the new auto policy module when an AutoPolicy is linked;
    otherwise from the legacy AutoCoverage.vehicles JSON.
    """
    from app.utils.documents.field_resolver import vehicles_for_policy

    models.Policy.query.get_or_404(policy_id)

    vehicles = vehicles_for_policy(policy_id)
    drivers = _build_drivers_payload(policy_id)

    return jsonify({
        'policy_id': policy_id,
        'vehicles': vehicles,
        'drivers': drivers,
    })


@api_bp.route('/policies/<int:policy_id>/auto-coverage', methods=['POST', 'PUT'])
@other_responses({404: 'Policy not found', 400: 'Invalid request data'})
def create_or_update_auto_coverage(policy_id):
    """
    Save auto coverage for a policy.

    Request JSON:
      vehicles  — list of OntarioVehicle objects (JSON, policy-scoped)
      drivers   — list of driver objects with member_id, role, principal_vehicle_id
                  plus embedded auto_profile fields (license, G-dates, claims, etc.)

    Drivers are saved to PolicyDriver + MemberAutoProfile rows.
    Vehicles are saved to AutoCoverage.vehicles JSON.
    """
    policy = models.Policy.query.get_or_404(policy_id)
    data = request.get_json() or {}

    vehicles = data.get('vehicles', [])
    drivers_payload = data.get('drivers', [])

    try:
        # ── vehicles ─────────────────────────────────────────────────────────
        coverage = models.AutoCoverage.query.filter_by(policy_id=policy_id).first()
        if not coverage:
            coverage = models.AutoCoverage(policy_id=policy_id)
            db.session.add(coverage)
        coverage.vehicles = vehicles

        # ── drivers → PolicyDriver + MemberAutoProfile ────────────────────
        _save_drivers_payload(policy_id, policy.client_customer_code, drivers_payload)

        db.session.commit()

        return jsonify({
            'policy_id': policy_id,
            'vehicles': coverage.vehicles or [],
            'drivers': _build_drivers_payload(policy_id),
        })

    except Exception as exc:
        db.session.rollback()
        current_app.logger.exception(f"[Auto Coverage] Save failed policy={policy_id}: {exc}")
        return jsonify({'error': 'Failed to save auto coverage', 'details': str(exc)}), 500


@api_bp.route('/policies/<int:policy_id>/auto-coverage', methods=['DELETE'])
@other_responses({404: 'Policy or coverage not found'})
def delete_auto_coverage(policy_id):
    """Delete auto coverage for a policy."""
    models.Policy.query.get_or_404(policy_id)
    coverage = models.AutoCoverage.query.filter_by(policy_id=policy_id).first()
    if not coverage:
        return jsonify({'error': 'Coverage not found', 'policy_id': policy_id}), 404

    try:
        db.session.delete(coverage)
        db.session.commit()
        return jsonify({'message': 'Coverage deleted successfully', 'policy_id': policy_id}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to delete coverage', 'details': str(e)}), 500


@api_bp.route('/auto-coverages', methods=['GET'])
def list_auto_coverages():
    """List all auto coverages with optional filtering and pagination."""
    policy_id = request.args.get('policy_id', type=int)

    query = models.AutoCoverage.query
    if policy_id:
        query = query.filter_by(policy_id=policy_id)

    use_pagination = request.args.get('page') is not None or request.args.get('limit') is not None

    if use_pagination:
        pagination_result = paginate(query)
        result = auto_coverages_schema.dump(pagination_result.items)
        response_data = pagination_result.to_dict()
        response_data['data'] = result
        return jsonify(response_data)

    coverages = query.all()
    return jsonify({'data': auto_coverages_schema.dump(coverages), 'total': len(coverages)})


# ── Driver helpers ─────────────────────────────────────────────────────────────

def _build_drivers_payload(policy_id: int) -> list:
    """
    Build the drivers list that the frontend consumes, merging PolicyDriver
    rows with their linked MemberAutoProfile and AccountMember data.
    """
    from datetime import date as date_type

    pds = (
        models.PolicyDriver.query
        .filter_by(policy_id=policy_id)
        .all()
    )

    policy = models.Policy.query.get(policy_id)
    customer_code = policy.client_customer_code if policy else None

    result = []
    for pd in pds:
        m = pd.member
        profile = m.auto_profile if m else None

        def _date(d):
            return d.isoformat() if d and isinstance(d, date_type) else d

        # relationship is account-scoped now (AccountMemberLink) — only present
        # if this driver also happens to be a linked contact of the policy's account
        link = None
        if m and customer_code:
            link = models.AccountMemberLink.query.filter_by(
                customer_code=customer_code, member_id=m.id
            ).filter(models.AccountMemberLink.end_date.is_(None)).first()

        result.append({
            # Policy-driver identity (these are stable UUIDs for the frontend)
            'id': f"pd-{pd.id}",
            'policy_driver_id': pd.id,
            'member_id': pd.member_id,
            'role': pd.role,
            'principal_vehicle_id': pd.principal_vehicle_id,
            # Person identity (from AccountMember)
            'first_name': m.first_name if m else None,
            'last_name': m.last_name if m else None,
            'date_of_birth': _date(m.dob) if m else None,
            'relationship': link.relationship if link else None,
            # Auto profile (from MemberAutoProfile — None if not yet created)
            'license_number': profile.license_number if profile else None,
            'license_province': profile.license_province if profile else 'ON',
            'license_class': profile.license_class if profile else None,
            'g1_date': _date(profile.g1_date) if profile else None,
            'g2_date': _date(profile.g2_date) if profile else None,
            'g_date': _date(profile.g_date) if profile else None,
            'drivers_training': profile.drivers_training if profile else False,
            'drivers_training_date': _date(profile.drivers_training_date) if profile else None,
            'gender': profile.gender if profile else None,
            'marital_status': profile.marital_status if profile else None,
            'occupation': profile.occupation if profile else None,
            'retired': profile.retired if profile else False,
            'continuously_insured_since': _date(profile.continuously_insured_since) if profile else None,
            'current_carrier': profile.current_carrier if profile else None,
            'current_company_since': _date(profile.current_company_since) if profile else None,
            'claims': (profile.claims or []) if profile else [],
            'convictions': (profile.convictions or []) if profile else [],
        })
    return result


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


def _save_drivers_payload(policy_id: int, customer_code: str, drivers: list):
    """
    Persist driver changes from the frontend payload.

    For each driver dict:
      - If member_id is set: find/update PolicyDriver and MemberAutoProfile.
      - If member_id is None: search for an existing Member globally by
        name+DOB and reuse it; otherwise create a new bare Member (no account
        link — a driver is not automatically a contact of the account) +
        MemberAutoProfile + PolicyDriver.

    Drivers present in DB but absent from payload are removed (PolicyDriver deleted).
    MemberAutoProfile and AccountMember are never deleted here — they outlive the policy.
    """
    from datetime import datetime as dt

    def _parse_date(s):
        if not s:
            return None
        try:
            return dt.strptime(s, '%Y-%m-%d').date()
        except ValueError:
            return None

    incoming_pd_ids = set()

    for d in drivers:
        member_id = d.get('member_id')

        # ── ensure AccountMember exists ───────────────────────────────────
        if not member_id:
            # Search for an existing Member (globally, across all accounts)
            # before creating a new one — avoids duplicate Member records for
            # the same real person (e.g. an employee who's already a Member
            # elsewhere, or a driver re-imported from a later quote PDF).
            existing = _find_existing_member(
                d.get('first_name'), d.get('last_name'), _parse_date(d.get('date_of_birth'))
            )
            if existing:
                member = existing
                member_id = member.id
            else:
                # A driver is not automatically a contact/named-insured of the
                # account — created as a bare global Member with no account
                # link at all (they only show up via this policy's PolicyDriver
                # row, not in the account's Contacts list). Promote them to a
                # contact later via "Add Contact" if that's ever needed.
                member = models.AccountMember(
                    member_type='contact',
                    first_name=(d.get('first_name') or '').strip() or None,
                    last_name=(d.get('last_name') or '').strip() or None,
                    dob=_parse_date(d.get('date_of_birth')),
                )
                db.session.add(member)
                db.session.flush()
                member_id = member.id
        else:
            member = models.AccountMember.query.get(member_id)
            if member:
                # Keep identity fields current
                if d.get('first_name'):
                    member.first_name = d['first_name']
                if d.get('last_name'):
                    member.last_name = d['last_name']
                if d.get('date_of_birth'):
                    member.dob = _parse_date(d['date_of_birth'])

        # ── ensure PolicyDriver row ───────────────────────────────────────
        pd = models.PolicyDriver.query.filter_by(
            policy_id=policy_id, member_id=member_id
        ).first()
        if not pd:
            pd = models.PolicyDriver(policy_id=policy_id, member_id=member_id)
            db.session.add(pd)

        pd.role = d.get('role', 'principal')
        pd.principal_vehicle_id = d.get('principal_vehicle_id')
        db.session.flush()
        incoming_pd_ids.add(pd.id)

        # ── upsert MemberAutoProfile ──────────────────────────────────────
        profile = models.MemberAutoProfile.query.filter_by(member_id=member_id).first()
        if not profile:
            profile = models.MemberAutoProfile(member_id=member_id)
            db.session.add(profile)

        profile.license_number    = d.get('license_number')
        profile.license_province  = d.get('license_province') or 'ON'
        profile.license_class     = d.get('license_class')
        profile.g1_date           = _parse_date(d.get('g1_date'))
        profile.g2_date           = _parse_date(d.get('g2_date'))
        profile.g_date            = _parse_date(d.get('g_date'))
        profile.drivers_training  = bool(d.get('drivers_training', False))
        profile.drivers_training_date = _parse_date(d.get('drivers_training_date'))
        profile.gender            = d.get('gender')
        profile.marital_status    = d.get('marital_status')
        profile.occupation        = d.get('occupation')
        profile.retired           = bool(d.get('retired', False))
        profile.continuously_insured_since = _parse_date(d.get('continuously_insured_since'))
        profile.current_carrier   = d.get('current_carrier')
        profile.current_company_since = _parse_date(d.get('current_company_since'))
        profile.claims            = d.get('claims') or []
        profile.convictions       = d.get('convictions') or []

    # ── remove PolicyDriver rows for drivers dropped from payload ─────────
    existing_pds = models.PolicyDriver.query.filter_by(policy_id=policy_id).all()
    for epd in existing_pds:
        if epd.id not in incoming_pd_ids:
            db.session.delete(epd)


@api_bp.route('/auto-coverage/confirm-members', methods=['POST'])
def confirm_import_members():
    """
    Create AccountMember + MemberAutoProfile records for unmatched drivers,
    then return a member_map of { driver_id → member_id } for all drivers.

    Request JSON:
      customer_code   — 6-digit client account code
      new_members     — drivers to create: [{ driver_id, first_name, last_name,
                         dob, gender, relationship, license_number, license_class,
                         g1_date, g2_date, g_date, occupation, retired,
                         continuously_insured_since, current_carrier,
                         claims, convictions }, ...]
      linked_members  — already-matched: [{ driver_id, member_id }, ...]
      update_members  — members to update with PDF data: [{ member_id,
                         first_name, last_name, dob }, ...]
    """
    from datetime import datetime as dt

    def _parse_date(s):
        if not s:
            return None
        try:
            return dt.strptime(s, '%Y-%m-%d').date()
        except ValueError:
            return None

    body = request.get_json() or {}
    customer_code  = body.get('customer_code', '').strip()
    new_members    = body.get('new_members', [])
    linked_members = body.get('linked_members', [])
    update_members = body.get('update_members', [])

    if not customer_code:
        return jsonify({'error': 'customer_code is required'}), 400

    client = models.Account.query.filter_by(customer_code=customer_code).first()
    if not client:
        return jsonify({'error': 'Client not found'}), 404

    member_map = {}
    created = []

    for item in linked_members:
        if item.get('driver_id') and item.get('member_id'):
            member_map[item['driver_id']] = item['member_id']

    for item in new_members:
        driver_id = item.get('driver_id')
        dob = _parse_date(item.get('dob'))

        # Search globally for an existing Member before creating a duplicate
        # (e.g. this driver may already exist as a Member on another account).
        existing = _find_existing_member(item.get('first_name'), item.get('last_name'), dob)
        if existing:
            member = existing
            current_app.logger.info(
                f"[Import Members] Reused existing member id={member.id} "
                f"{member.first_name} {member.last_name} for {customer_code}"
            )
        else:
            # A driver is not automatically a contact/named-insured of the
            # account — created as a bare global Member with no account link
            # at all. Promote them to a contact later via "Add Contact" if
            # that's ever needed.
            member = models.AccountMember(
                member_type='contact',
                first_name=(item.get('first_name') or '').strip() or None,
                last_name=(item.get('last_name') or '').strip() or None,
                dob=dob,
            )
            db.session.add(member)
            db.session.flush()
            current_app.logger.info(
                f"[Import Members] Created member id={member.id} "
                f"{member.first_name} {member.last_name} for {customer_code}"
            )

        profile = models.MemberAutoProfile.query.filter_by(member_id=member.id).first()
        if not profile:
            profile = models.MemberAutoProfile(member_id=member.id)
            db.session.add(profile)
        profile.license_number = item.get('license_number')
        profile.license_province = item.get('license_province') or 'ON'
        profile.license_class = item.get('license_class')
        profile.g1_date=_parse_date(item.get('g1_date'))
        profile.g2_date=_parse_date(item.get('g2_date'))
        profile.g_date=_parse_date(item.get('g_date'))
        profile.drivers_training=bool(item.get('drivers_training', False))
        profile.drivers_training_date=_parse_date(item.get('drivers_training_date'))
        profile.gender=item.get('gender')
        profile.marital_status=item.get('marital_status')
        profile.occupation=item.get('occupation')
        profile.retired=bool(item.get('retired', False))
        profile.continuously_insured_since=_parse_date(item.get('continuously_insured_since'))
        profile.current_carrier=item.get('current_carrier')
        profile.current_company_since=_parse_date(item.get('current_company_since'))
        profile.claims=item.get('claims') or []
        profile.convictions=item.get('convictions') or []

        if driver_id:
            member_map[driver_id] = member.id

        created.append({
            'member_id': member.id,
            'full_name': f"{member.first_name or ''} {member.last_name or ''}".strip(),
            'dob': item.get('dob'),
            'relationship': _relationship_to_code(item.get('relationship')),
        })

    # ── Update existing members with PDF data (user opted in per-driver) ──────
    updated = []
    for item in update_members:
        member_id = item.get('member_id')
        if not member_id:
            continue
        member = models.AccountMember.query.get(member_id)
        # Security: only allow updating members that are actively linked to
        # this client's account (via AccountMemberLink), OR are driver-only
        # members with no account link at all that are already a driver on
        # one of this client's policies (i.e. genuinely "belong" to this
        # import context even though they aren't a contact of the account).
        has_active_link = member and models.AccountMemberLink.query.filter_by(
            customer_code=customer_code, member_id=member_id
        ).filter(models.AccountMemberLink.end_date.is_(None)).first() is not None
        is_policy_driver_here = member and db.session.query(
            models.PolicyDriver.id
        ).join(models.Policy, models.Policy.id == models.PolicyDriver.policy_id).filter(
            models.PolicyDriver.member_id == member_id,
            models.Policy.client_customer_code == customer_code,
        ).first() is not None
        if not member or not (has_active_link or is_policy_driver_here):
            current_app.logger.warning(
                f"[Import Members] Update rejected: member_id={member_id} "
                f"does not belong to {customer_code}"
            )
            continue
        if item.get('first_name') is not None:
            member.first_name = (item['first_name'] or '').strip() or None
        if item.get('last_name') is not None:
            member.last_name = (item['last_name'] or '').strip() or None
        if item.get('dob') is not None:
            member.dob = _parse_date(item['dob'])
        updated.append(member_id)
        current_app.logger.info(
            f"[Import Members] Updated member id={member_id} from PDF data for {customer_code}"
        )

    if created or updated:
        db.session.commit()

    return jsonify({'success': True, 'member_map': member_map, 'created': created, 'updated': updated})


def _relationship_to_code(relationship: str | None) -> str | None:
    """Map Applied Systems relationship labels to AccountMember relationship codes."""
    if not relationship:
        return None
    mapping = {
        'self':   'insured',
        'spouse': 'spouse',
        'child':  'child',
        'parent': 'parent',
        'other':  'other',
    }
    return mapping.get(relationship.lower(), relationship.lower())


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


# ── MemberAutoProfile CRUD ────────────────────────────────────────────────────

@api_bp.route('/members/<int:member_id>/auto-profile', methods=['GET'])
@other_responses({404: 'Member not found'})
def get_member_auto_profile(member_id):
    """Get the driving profile for an account member."""
    member = models.AccountMember.query.get_or_404(member_id)
    profile = models.MemberAutoProfile.query.filter_by(member_id=member_id).first()

    from datetime import date as date_type

    def _date(d):
        return d.isoformat() if d and isinstance(d, date_type) else d

    if not profile:
        return jsonify({
            'member_id': member_id,
            'first_name': member.first_name,
            'last_name': member.last_name,
            'has_profile': False,
            'profile': None,
        })

    return jsonify({
        'member_id': member_id,
        'first_name': member.first_name,
        'last_name': member.last_name,
        'has_profile': True,
        'profile': {
            'id': profile.id,
            'license_number': profile.license_number,
            'license_province': profile.license_province,
            'license_class': profile.license_class,
            'g1_date': _date(profile.g1_date),
            'g2_date': _date(profile.g2_date),
            'g_date': _date(profile.g_date),
            'drivers_training': profile.drivers_training,
            'drivers_training_date': _date(profile.drivers_training_date),
            'gender': profile.gender,
            'marital_status': profile.marital_status,
            'occupation': profile.occupation,
            'retired': profile.retired,
            'continuously_insured_since': _date(profile.continuously_insured_since),
            'current_carrier': profile.current_carrier,
            'current_company_since': _date(profile.current_company_since),
            'claims': profile.claims or [],
            'convictions': profile.convictions or [],
            'created_at': _date(profile.created_at),
            'updated_at': _date(profile.updated_at),
        },
    })


@api_bp.route('/members/<int:member_id>/auto-profile', methods=['PUT'])
@other_responses({404: 'Member not found', 400: 'Invalid data'})
def upsert_member_auto_profile(member_id):
    """Create or update the driving profile for an account member."""
    models.AccountMember.query.get_or_404(member_id)
    data = request.get_json() or {}

    from datetime import datetime as dt

    def _parse_date(s):
        if not s:
            return None
        try:
            return dt.strptime(s, '%Y-%m-%d').date()
        except ValueError:
            return None

    profile = models.MemberAutoProfile.query.filter_by(member_id=member_id).first()
    if not profile:
        profile = models.MemberAutoProfile(member_id=member_id)
        db.session.add(profile)

    profile.license_number           = data.get('license_number')
    profile.license_province         = data.get('license_province') or 'ON'
    profile.license_class            = data.get('license_class')
    profile.g1_date                  = _parse_date(data.get('g1_date'))
    profile.g2_date                  = _parse_date(data.get('g2_date'))
    profile.g_date                   = _parse_date(data.get('g_date'))
    profile.drivers_training         = bool(data.get('drivers_training', False))
    profile.drivers_training_date    = _parse_date(data.get('drivers_training_date'))
    profile.gender                   = data.get('gender')
    profile.marital_status           = data.get('marital_status')
    profile.occupation               = data.get('occupation')
    profile.retired                  = bool(data.get('retired', False))
    profile.continuously_insured_since = _parse_date(data.get('continuously_insured_since'))
    profile.current_carrier          = data.get('current_carrier')
    profile.current_company_since    = _parse_date(data.get('current_company_since'))
    profile.claims                   = data.get('claims') or []
    profile.convictions              = data.get('convictions') or []

    try:
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        current_app.logger.exception(f"[AutoProfile] Save failed member={member_id}: {exc}")
        return jsonify({'error': 'Failed to save auto profile', 'details': str(exc)}), 500

    return jsonify({'success': True, 'member_id': member_id})

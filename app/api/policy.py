import logging
from flask import jsonify, request
from apifairy import authenticate, body, response, other_responses
from app.extensions import db
from app.utils.pagination import paginate, get_sort_params, apply_sorting
from app.utils.filters import apply_filters
from app.utils.query_optimization import optimize_policy_query
from app.utils.optimistic_locking import check_version, increment_version, VersionMismatchError
from app.utils.document_service import DocumentService
from app.auth import get_current_user
from models import UserCommissionAgreement
from . import api_bp
from .schemas import PolicySchema, PolicyActionSchema
from .utils import apply_policy_visibility, policy_in_scope, account_in_scope, scoped_to
from marshmallow import ValidationError
import models
from datetime import datetime, date
from decimal import Decimal
import os
import tempfile
from app.services.quote_import_service import (
    build_quote_policy_payload,
    map_home_extracted_to_detail,
    map_auto_extracted_to_assets,
)

policy_schema = PolicySchema()
policies_schema = PolicySchema(many=True)
policy_action_schema = PolicyActionSchema()
logger = logging.getLogger(__name__)


def _resolve_policy_user_context():
    current_user = get_current_user()
    if not current_user:
        return None, None

    resolved_branch_id = current_user.branch_id
    if not resolved_branch_id:
        uca = UserCommissionAgreement.query.filter_by(
            user_id=current_user.id, is_active=True
        ).order_by(UserCommissionAgreement.id.desc()).first()
        if uca:
            resolved_branch_id = uca.branch_id

    return resolved_branch_id, current_user.id


def _build_policy_number(customer_code: str, quote_type: str) -> str:
    base = f"QTE-{quote_type[:3].upper()}-{customer_code}"
    timestamp = datetime.utcnow().strftime('%Y%m%d%H%M%S')
    candidate = f"{base}-{timestamp}"
    while models.PolicyTerm.query.filter_by(policy_number=candidate).first():
        candidate = f"{base}-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}-{os.urandom(2).hex()}"
    return candidate


def _resolve_quote_line_of_business(quote_type: str):
    """Resolve the LineOfBusiness (policy_type) row to assign to an imported
    quote based on its quote_type, so the correct coverage form (auto/home)
    is used instead of falling back to the generic commercial default."""
    if quote_type == 'auto':
        return (
            models.LineOfBusiness.query.filter_by(coverage_type='auto', business_segment='personal').first()
            or models.LineOfBusiness.query.filter(models.LineOfBusiness.name.ilike('auto')).first()
        )
    if quote_type == 'home':
        return models.LineOfBusiness.query.filter(models.LineOfBusiness.name.ilike('home')).first()
    return None


def _resolve_quote_insurance_company(carrier_name):
    """Best-effort resolution of an InsuranceCompany row from a parsed carrier
    name. Only assigns on a confident match — never guesses, so a missed
    match simply leaves insurance_company_id unset for manual assignment."""
    if not carrier_name:
        return None
    carrier_name = carrier_name.strip()
    if not carrier_name:
        return None

    company = models.InsuranceCompany.query.filter(
        models.InsuranceCompany.name.ilike(carrier_name)
    ).first()
    if company:
        return company

    # Fallback: match on the first significant word (e.g. "Unica Insurance Inc."
    # -> "Unica") since carrier names on quote PDFs often include suffixes
    # ("Insurance", "Inc.", etc.) not present in the canonical company name.
    first_word = carrier_name.split()[0] if carrier_name.split() else None
    if first_word and len(first_word) >= 3:
        return models.InsuranceCompany.query.filter(
            models.InsuranceCompany.name.ilike(f'{first_word}%')
        ).first()
    return None


def _extract_quote_carrier_name(extracted: dict, quote_type: str):
    """Pull the parsed carrier name out of extracted PDF data, regardless of
    quote_type shape (auto uses quoted_premiums[0].carrier, home uses a
    top-level quoted_carrier field)."""
    if quote_type == 'auto':
        quoted_premiums = extracted.get('quoted_premiums') or []
        if quoted_premiums and isinstance(quoted_premiums[0], dict):
            return quoted_premiums[0].get('carrier')
        return None
    return extracted.get('quoted_carrier')


def _parse_iso_date(value):
    if not value:
        return None
    try:
        return datetime.strptime(value, '%Y-%m-%d').date()
    except (ValueError, TypeError):
        return None


def _ensure_auto_policy_stub(policy, client):
    """Create and link an AutoPolicy stub for an auto-LOB Policy if it doesn't have one.

    Mirrors the AutoPolicy module's own "quote" -> "active" status vocabulary so
    PolicyLifecycleService.issue() can flip it in step with the main Policy.
    Errors are logged and swallowed — coverage-model linkage must never block
    policy/quote creation.
    """
    try:
        lob = policy.line_of_business_rel
        if not (lob and lob.coverage_type == "auto" and not policy.auto_policy_id):
            return
        insured_name = (client.name if client else None) or policy.client_customer_code
        auto_policy = models.AutoPolicy(
            policy_number=policy.policy_number,
            insured_name=insured_name,
            insurance_company_id=policy.insurance_company_id,
            start_date=policy.start_date,
            expiry_date=policy.expiry_date,
            premium=policy.premium,
            client_customer_code=policy.client_customer_code,
            linked_policy_id=policy.id,
            policy_status="active" if policy.issued_at is not None else "quote",
        )
        db.session.add(auto_policy)
        db.session.flush()
        policy.auto_policy_id = auto_policy.id
    except Exception as e:
        logger.warning("Could not auto-create AutoPolicy for policy %s: %s", policy.id, e)


def _ensure_home_policy_stub(policy, client):
    """Create and link a HomePolicy stub for a home-LOB Policy if it doesn't have one.

    Mirrors `_ensure_auto_policy_stub` exactly — same "quote" -> "active" status
    vocabulary so PolicyLifecycleService.issue() can flip it in step with the main
    Policy. Errors are logged and swallowed — coverage-model linkage must never
    block policy/quote creation.
    """
    try:
        lob = policy.line_of_business_rel
        if not (lob and lob.coverage_type == "home" and not policy.home_policy_id):
            return
        insured_name = (client.name if client else None) or policy.client_customer_code
        home_policy = models.HomePolicy(
            policy_number=policy.policy_number,
            insured_name=insured_name,
            insurance_company_id=policy.insurance_company_id,
            start_date=policy.start_date,
            expiry_date=policy.expiry_date,
            premium=policy.premium,
            client_customer_code=policy.client_customer_code,
            linked_policy_id=policy.id,
            policy_status="active" if policy.issued_at is not None else "quote",
        )
        db.session.add(home_policy)
        db.session.flush()
        policy.home_policy_id = home_policy.id
    except Exception as e:
        logger.warning("Could not auto-create HomePolicy for policy %s: %s", policy.id, e)


@api_bp.route('/accounts/<customer_code>/quotes/import-pdf', methods=['POST'])
def import_quote_preview(customer_code):
    """Extract quote data from an uploaded PDF and return a preview payload without saving."""
    client = models.Account.query.filter_by(customer_code=customer_code).first()
    if not client or not account_in_scope(get_current_user(), client):
        return jsonify({'success': False, 'error': 'Client not found'}), 404

    if 'file' not in request.files:
        return jsonify({'success': False, 'error': 'No file provided'}), 400

    quote_type = (request.form.get('quote_type') or 'auto').strip().lower()
    if quote_type not in {'auto', 'home'}:
        return jsonify({'success': False, 'error': 'Unsupported quote type'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'success': False, 'error': 'No file selected'}), 400
    if not file.filename.lower().endswith('.pdf'):
        return jsonify({'success': False, 'error': 'File must be a PDF'}), 400

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(mode='wb', suffix='.pdf', delete=False) as tmp:
            temp_path = tmp.name
            file.save(temp_path)

        if quote_type == 'auto':
            from app.services.applied_systems_auto_extractor import AppliedSystemsExtractor
            extracted = AppliedSystemsExtractor(temp_path).extract_all()
            summary = {
                'vehicles': len(extracted.get('vehicles', []) or []),
                'drivers': len(extracted.get('drivers', []) or []),
                'carrier': (extracted.get('quoted_premiums') or [{}])[0].get('carrier') if extracted.get('quoted_premiums') else None,
            }
        else:
            from app.services.applied_systems_home_extractor import AppliedSystemsHomeExtractor
            extracted = AppliedSystemsHomeExtractor(temp_path).extract_all()
            summary = {
                'insured_name': extracted.get('insured_name'),
                'location': extracted.get('location'),
                'carrier': extracted.get('quoted_carrier'),
            }

        payload = build_quote_policy_payload(
            extracted=extracted,
            quote_type=quote_type,
            customer_code=customer_code,
            policy_number=_build_policy_number(customer_code, quote_type),
        )

        carrier_name = _extract_quote_carrier_name(extracted, quote_type)
        line_of_business = _resolve_quote_line_of_business(quote_type)
        insurance_company = _resolve_quote_insurance_company(carrier_name)
        effective_date = None
        if quote_type == 'auto':
            quoted_premiums = extracted.get('quoted_premiums') or []
            if quoted_premiums and isinstance(quoted_premiums[0], dict):
                effective_date = quoted_premiums[0].get('effective_date')

        response_data = {
            'quote_type': quote_type,
            'summary': summary,
            'premium': payload['premium'],
            'policy_number': payload['policy_number'],
            'extracted': extracted,
            'suggested_insurance_company_id': insurance_company.id if insurance_company else None,
            'suggested_insurance_company_name': insurance_company.name if insurance_company else carrier_name,
            'suggested_line_of_business_id': line_of_business.id if line_of_business else None,
            'suggested_line_of_business_name': line_of_business.name if line_of_business else None,
            'suggested_start_date': effective_date,
        }

        # Pre-mapped, model-shaped data so an "Import from PDF" action on an
        # already-created quote's coverage/detail page can merge results
        # directly into its editable form/list without re-deriving field
        # mappings on the frontend.
        if quote_type == 'auto':
            mapped = map_auto_extracted_to_assets(extracted)
            response_data['mapped_vehicles'] = mapped['vehicles']
            response_data['mapped_drivers'] = mapped['drivers']
        else:
            response_data['mapped_detail'] = map_home_extracted_to_detail(extracted)

        return jsonify({'success': True, 'data': response_data})
    except Exception as exc:
        logger.exception('Failed to extract quote PDF for %s', customer_code)
        return jsonify({'success': False, 'error': 'Failed to extract quote data', 'message': str(exc)}), 500
    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)


@api_bp.route('/accounts/<customer_code>/quotes/import', methods=['POST'])
def import_quote(customer_code):
    """Create an unissued quote policy from extracted quote data."""
    client = models.Account.query.filter_by(customer_code=customer_code).first()
    if not client or not account_in_scope(get_current_user(), client):
        return jsonify({'success': False, 'error': 'Client not found'}), 404

    data = request.get_json() or {}
    quote_type = (data.get('quote_type') or 'auto').strip().lower()
    if quote_type not in {'auto', 'home'}:
        return jsonify({'success': False, 'error': 'Unsupported quote type'}), 400

    extracted = data.get('extracted') or {}
    policy_number = (data.get('policy_number') or _build_policy_number(customer_code, quote_type)).strip()
    payload = build_quote_policy_payload(
        extracted=extracted,
        quote_type=quote_type,
        customer_code=customer_code,
        policy_number=policy_number,
        start_date=data.get('start_date'),
        expiry_date=data.get('expiry_date'),
    )

    branch_id, writing_user_id = _resolve_policy_user_context()

    # Resolve LOB/insurer from an explicit user override (edited in the review
    # dialog) first, falling back to best-effort auto-resolution from the PDF.
    if data.get('insurance_company_id') is not None:
        insurance_company = models.InsuranceCompany.query.get(data['insurance_company_id'])
    else:
        carrier_name = _extract_quote_carrier_name(extracted, quote_type)
        insurance_company = _resolve_quote_insurance_company(carrier_name)

    if data.get('line_of_business_id') is not None:
        line_of_business = models.LineOfBusiness.query.get(data['line_of_business_id'])
    else:
        line_of_business = _resolve_quote_line_of_business(quote_type)

    premium = data.get('premium') if data.get('premium') is not None else payload.get('premium')
    start_date = _parse_iso_date(data.get('start_date')) or date.today()
    expiry_date = _parse_iso_date(data.get('expiry_date')) or date.today().replace(year=date.today().year + 1)

    policy = models.PolicyTerm(
        client_customer_code=customer_code,
        policy_number=policy_number,
        premium=premium,
        latest_premium=premium,
        policy_status='pending',
        issued_at=None,
        branch_id=branch_id,
        writing_user_id=writing_user_id,
        line_of_business_id=line_of_business.id if line_of_business else None,
        insurance_company_id=insurance_company.id if insurance_company else None,
        start_date=start_date,
        expiry_date=expiry_date,
    )

    models.Policy.create_for_new_term(policy)  # adds+flushes policy.id too

    if quote_type == 'auto':
        from app.services.auto_policy.state_service import AutoPolicyStateService
        insured_name = (client.name if client else None) or customer_code
        auto_policy = models.AutoPolicy(
            policy_number=policy.policy_number,
            insured_name=insured_name,
            insurance_company_id=policy.insurance_company_id,
            start_date=policy.start_date,
            expiry_date=policy.expiry_date,
            premium=policy.premium,
            client_customer_code=customer_code,
            linked_policy_id=policy.id,
            policy_status='quote',
        )
        db.session.add(auto_policy)
        db.session.flush()
        policy.auto_policy_id = auto_policy.id

        after_state = map_auto_extracted_to_assets(extracted)
        AutoPolicyStateService.apply_state(auto_policy.id, after_state, effective_date=start_date)
    else:
        insured_name = (client.name if client else None) or customer_code
        home_policy = models.HomePolicy(
            policy_number=policy.policy_number,
            insured_name=insured_name,
            insurance_company_id=policy.insurance_company_id,
            start_date=policy.start_date,
            expiry_date=policy.expiry_date,
            premium=policy.premium,
            client_customer_code=customer_code,
            linked_policy_id=policy.id,
            policy_status='quote',
        )
        db.session.add(home_policy)
        db.session.flush()
        policy.home_policy_id = home_policy.id

        home_detail = models.HomePolicyDetail(home_policy_id=home_policy.id, **map_home_extracted_to_detail(extracted))
        db.session.add(home_detail)

    try:
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        logger.exception('Failed to create imported quote for %s', customer_code)
        return jsonify({'success': False, 'error': 'Failed to create quote', 'message': str(exc)}), 500

    try:
        DocumentService.create_policy_directory(
            client_customer_code=client.customer_code,
            client_name=client.name or customer_code,
            policy_number=policy.policy_number,
        )
    except Exception as exc:
        logger.warning('Could not create policy directory for imported quote %s: %s', policy.id, exc)

    return jsonify({
        'success': True,
        'data': {
            'policy': policy_schema.dump(policy),
            'quote_type': quote_type,
            'premium': payload.get('premium'),
        },
    })


@api_bp.route('/policies', methods=['GET'])
@other_responses({500: 'Internal server error'})
def get_policies():
    """
    Get all policies with optional pagination, filtering, sorting, and includes.
    
    Query Parameters:
    - customer_code: Filter by client customer code (simple format)
    - page: Page number for pagination
    - limit: Items per page (max 500, default 50)
    - sort: Sort field (policy_number, start_date, expiry_date, created_at)
    - order: Sort order (asc, desc)
    - include: Comma-separated includes (client, events)
    - filter[field_operator]=value: Advanced filtering
    
    Examples:
    - /policies?customer_code=123456
    - /policies?filter[client_customer_code_eq]=123456
    - /policies?filter[is_active_eq]=true&sort=expiry_date&order=asc
    - /policies?include=client,events&page=1&limit=20
    """
    use_pagination = request.args.get('page') is not None or request.args.get('limit') is not None
    
    # Parse includes
    include = (request.args.get('include') or '').lower()
    include_client = 'client' in include
    include_events = 'events' in include or 'event' in include
    
    # Get sort parameters
    sort_field, sort_order = get_sort_params(
        allowed_fields=['policy_number', 'start_date', 'expiry_date', 'created_at', 'premium'],
        default_sort='policy_number',
        default_order='asc'
    )
    
    # Build query with optimization
    policies_q = models.PolicyTerm.query
    policies_q = optimize_policy_query(policies_q, include_events=include_events, include_client=include_client)
    policies_q = apply_policy_visibility(policies_q, get_current_user())
    
    # Support simple customer_code parameter for backward compatibility
    customer_code = request.args.get('customer_code')
    if customer_code:
        policies_q = policies_q.filter(models.PolicyTerm.client_customer_code == customer_code)
    
    # Apply filters
    policies_q = apply_filters(
        policies_q,
        models.PolicyTerm,
        allowed_fields=['client_customer_code', 'policy_number', 'line_of_business_id',
                        'start_date', 'expiry_date', 'is_active', 'insurance_company_id',
                        'premium', 'commission_rate', 'statement_month', 'created_at']
    )
    
    # Apply sorting
    policies_q = apply_sorting(policies_q, models.PolicyTerm, sort_field, sort_order)
    
    if use_pagination:
        pagination_result = paginate(policies_q)
        # Serialize using schema
        result = policies_schema.dump(pagination_result.items)
        response_data = pagination_result.to_dict()
        response_data['data'] = result
        return jsonify(response_data)
    else:
        policies = policies_q.all()
        return jsonify(policies_schema.dump(policies))


@api_bp.route('/policies/<int:id>', methods=['GET'])
@response(policy_schema)
@other_responses({404: 'Policy not found'})
@scoped_to(models.PolicyTerm, policy_in_scope, target='policy')
def get_policy(policy):
    """Get a policy by ID"""
    return policy


@api_bp.route('/policies', methods=['POST'])
@body(policy_schema)
@response(policy_schema, 201)
def create_policy(policy):
    """Create a new policy"""
    # Auto-fill branch_id / writing_user_id from the logged-in user when not provided
    current_user = get_current_user()
    if current_user:
        # Resolve branch_id: prefer current_user.branch_id, fall back to UCA table
        resolved_branch_id = current_user.branch_id
        if not resolved_branch_id:
            uca = UserCommissionAgreement.query.filter_by(
                user_id=current_user.id, is_active=True
            ).order_by(UserCommissionAgreement.id.desc()).first()
            if uca:
                resolved_branch_id = uca.branch_id
        if not policy.branch_id and resolved_branch_id:
            policy.branch_id = resolved_branch_id
        if not policy.writing_user_id:
            policy.writing_user_id = current_user.id

    owning_account = models.Account.query.filter_by(customer_code=policy.client_customer_code).first()
    if not owning_account or not account_in_scope(current_user, owning_account):
        return jsonify({'error': 'Client not found'}), 404

    # New policies start as quotes (unissued) — mark status clearly so the
    # nightly expiry job and reporting filters can exclude them.
    policy.policy_status = 'pending'
    models.Policy.create_for_new_term(policy)
    db.session.commit()
    
    # Create directory structure for the new policy
    client = None
    try:
        client = models.Account.query.filter_by(customer_code=policy.client_customer_code).first()
        if client:
            # Use client.name field directly
            client_name = client.name or policy.client_customer_code
            DocumentService.create_policy_directory(
                client_customer_code=client.customer_code,
                client_name=client_name,
                policy_number=policy.policy_number
            )
    except Exception as e:
        # Log error but don't fail policy creation
        logger.warning("Could not create policy directory: %s", e)

    # Auto-create a linked AutoPolicy/HomePolicy record for any auto/home LOB policy
    _ensure_auto_policy_stub(policy, client)
    _ensure_home_policy_stub(policy, client)
    db.session.commit()

    return policy


@api_bp.route('/policies/<int:id>', methods=['PUT'])
@other_responses({404: 'Policy not found', 400: 'Invalid policy data', 500: 'Internal server error'})
@scoped_to(models.PolicyTerm, policy_in_scope, target='existing_policy')
def update_policy(existing_policy):
    """Update a policy - allows partial updates"""
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    # Validate with schema (partial=True allows updating only some fields)
    errors = policy_schema.validate(data, partial=True)
    if errors:
        return jsonify(errors), 400

    # Check version if provided (optimistic locking)
    if 'version' in data:
        try:
            check_version(existing_policy, data['version'])
        except VersionMismatchError as e:
            return jsonify({
                'error': 'Version conflict',
                'message': 'Policy was modified by another user',
                'current_version': e.current_version,
                'provided_version': e.provided_version,
            }), 409

    # Once a policy is issued, lock commission agreement / company / LOB / dates / premium
    # to preserve ledger integrity. Named insureds, addresses, policy number, and billing
    # type remain editable after issue.
    if existing_policy.issued_at is not None:
        locked_fields = {
            'commission_agreement_id', 'insurance_company_id', 'line_of_business_id',
            'start_date', 'expiry_date', 'premium',
        }
        changed_locked = locked_fields.intersection(data.keys())
        if changed_locked:
            return jsonify({
                'error': 'Cannot modify issued policy',
                'message': f'Fields {sorted(changed_locked)} cannot be changed after a policy has been issued.'
            }), 400

    # Capture old policy number before any changes — needed for directory rename
    old_policy_number = existing_policy.policy_number

    # Load validated data into the existing instance using Marshmallow
    policy_schema.load(data, instance=existing_policy, partial=True)

    # Keep the identity's cached display fields in sync if this is the chain's
    # current term (no-op edits to a historical/renewed term are left alone).
    if existing_policy.identity and existing_policy.identity.current_term_id == existing_policy.id:
        existing_policy.identity.refresh_cache_from_term(existing_policy)

    increment_version(existing_policy)

    try:
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        logger.exception('Failed to update policy')
        return jsonify({'error': 'An unexpected error occurred'}), 500

    # Rename the on-disk folder if the policy number changed (best-effort).
    new_policy_number = existing_policy.policy_number
    if (
        old_policy_number
        and new_policy_number
        and old_policy_number != new_policy_number
    ):
        try:
            client = models.Account.query.filter_by(
                customer_code=existing_policy.client_customer_code
            ).first()
            client_name = client.name if client else existing_policy.client_customer_code
            _, files_moved = DocumentService.rename_policy_folder(
                client_customer_code=existing_policy.client_customer_code,
                client_name=client_name,
                old_policy_number=old_policy_number,
                new_policy_number=new_policy_number,
            )
            if files_moved:
                db.session.commit()  # persist Document.file_path updates
        except Exception:
            logger.exception(
                'Failed to rename policy folder from %s to %s (non-fatal)',
                old_policy_number, new_policy_number,
            )

    return jsonify(policy_schema.dump(existing_policy))


@api_bp.route('/policies/<int:id>/issue', methods=['POST'])
@other_responses({404: 'Policy not found', 400: 'Policy already issued or no commission agreement', 500: 'Internal server error'})
@scoped_to(models.PolicyTerm, policy_in_scope, target='policy')
def issue_policy(policy):
    """
    Issue a quoted policy.

    Sets issued_at, syncs the NBS event fields from current policy state,
    runs the commission calculator, and writes ledger entries.
    """
    from app.services.policy.policy_lifecycle_service import PolicyLifecycleService, PolicyLifecycleError

    # Capture pre-issue policy number — needed to rename the on-disk folder if it changes.
    pre_issue_policy_number = policy.policy_number
    body = request.get_json(silent=True) or {}

    try:
        PolicyLifecycleService.issue(policy, body, get_current_user())
    except PolicyLifecycleError as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), e.status_code
    except Exception:
        db.session.rollback()
        logger.exception('Failed to issue policy')
        return jsonify({'error': 'An unexpected error occurred'}), 500

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        logger.exception('Failed to issue policy')
        return jsonify({'error': 'An unexpected error occurred'}), 500

    # Rename the on-disk folder when the policy number changed at issue time.
    # This is a best-effort operation — a failure does NOT roll back the issue.
    if pre_issue_policy_number and policy.policy_number != pre_issue_policy_number:
        try:
            client = models.Account.query.filter_by(
                customer_code=policy.client_customer_code
            ).first()
            client_name = client.name if client else policy.client_customer_code
            _, files_moved = DocumentService.rename_policy_folder(
                client_customer_code=policy.client_customer_code,
                client_name=client_name,
                old_policy_number=pre_issue_policy_number,
                new_policy_number=policy.policy_number,
            )
            if files_moved:
                db.session.commit()  # persist Document.file_path updates
        except Exception:
            logger.exception(
                'Failed to rename policy folder from %s to %s (non-fatal)',
                pre_issue_policy_number, policy.policy_number,
            )

    return jsonify({'success': True, 'policy': policy_schema.dump(policy)})


@api_bp.route('/policies/<int:id>/revert-to-quote', methods=['POST'])
@other_responses({404: 'Policy not found', 400: 'Policy cannot be reverted to a quote', 500: 'Internal server error'})
@scoped_to(models.PolicyTerm, policy_in_scope, target='policy')
def revert_policy_to_quote(policy):
    """
    Undo an accidental issue, restoring the policy to quote status.

    Keeps the Policy row and its NBS event, but removes the commission
    calculation and billing ledger entries written at issue time.
    """
    from app.services.policy.policy_lifecycle_service import PolicyLifecycleService, PolicyLifecycleError

    try:
        PolicyLifecycleService.revert_to_quote(policy)
    except PolicyLifecycleError as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), e.status_code
    except Exception:
        db.session.rollback()
        logger.exception('Failed to revert policy to quote')
        return jsonify({'error': 'An unexpected error occurred'}), 500

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        logger.exception('Failed to revert policy to quote')
        return jsonify({'error': 'An unexpected error occurred'}), 500

    return jsonify({'success': True, 'policy': policy_schema.dump(policy)})


@api_bp.route('/policies/<int:id>', methods=['DELETE'])
@other_responses({404: 'Policy not found'})
@scoped_to(models.PolicyTerm, policy_in_scope, target='policy')
def delete_policy(policy):
    """Delete a policy.

    If the deleted policy was the current renewal term, the prior term
    (policy_status='renewed') is reactivated so it isn't orphaned.
    """
    # Restore the most-recent prior term if this was a renewal. Looked up via
    # policy_id (stable chain anchor) rather than the policy_number
    # string, since renewals occasionally reissue a new policy_number.
    identity = policy.identity
    identity_to_delete = None
    if policy.policy_id:
        prior_term = (
            models.PolicyTerm.query
            .filter(
                models.PolicyTerm.policy_id == policy.policy_id,
                models.PolicyTerm.id != policy.id,
                models.PolicyTerm.policy_status == 'renewed',
            )
            .order_by(models.PolicyTerm.start_date.desc())
            .first()
        )
        if prior_term:
            prior_term.is_active = True
            prior_term.policy_status = 'active'
            if identity:
                identity.current_term_id = prior_term.id
                identity.refresh_cache_from_term(prior_term)
        elif identity and not models.PolicyTerm.query.filter(
            models.PolicyTerm.policy_id == policy.policy_id,
            models.PolicyTerm.id != policy.id,
        ).first():
            # Deleting the only term in this chain — the identity would
            # otherwise be left orphaned with no current term. Deferred until
            # after the term itself is flushed (see below) so the identity's
            # row isn't deleted while policy_term.policy_id still points at it
            # (Policy/PolicyTerm have a mutually-dependent FK pair that the ORM
            # can't reliably order on its own).
            identity_to_delete = identity

    db.session.delete(policy)
    db.session.flush()
    if identity_to_delete:
        db.session.delete(identity_to_delete)
    db.session.commit()
    return '', 204


@api_bp.route('/admin/policies/<int:id>/hard-delete', methods=['POST'])
@other_responses({403: 'Admin access required', 404: 'Policy not found'})
def admin_hard_delete_policy(id):
    """
    Permanently purge a policy and all associated records.
    Admin-only. Deletes all events, commission calculations, ledger entries, and the policy itself.
    """
    from app.services.policy.policy_lifecycle_service import PolicyLifecycleService, PolicyLifecycleError

    current_user = get_current_user()
    if not current_user or not current_user.is_admin:
        return jsonify({'error': 'Admin access required'}), 403

    try:
        result = PolicyLifecycleService.hard_delete(id)
    except PolicyLifecycleError as e:
        return jsonify({'error': str(e)}), e.status_code

    return jsonify({'success': True, **result}), 200


# ── Policy Insureds ───────────────────────────────────────────────────────────

@api_bp.route('/policies/<int:id>/insureds', methods=['GET'])
@other_responses({404: 'Policy not found'})
@scoped_to(models.PolicyTerm, policy_in_scope, target='policy')
def get_policy_insureds(policy):
    """Get the named insured member list for a policy."""
    rows = models.PolicyInsured.query.filter_by(policy_id=policy.id).all()
    return jsonify({
        'success': True,
        'data': [{'id': r.id, 'member_id': r.member_id, 'role': r.role} for r in rows],
    })


@api_bp.route('/policies/<int:id>/insureds', methods=['PUT'])
@other_responses({404: 'Policy not found', 400: 'Invalid request'})
@scoped_to(models.PolicyTerm, policy_in_scope, target='policy')
def update_policy_insureds(policy):
    """Replace the named insured list for a policy (full replace)."""
    data = request.get_json() or {}
    member_ids = data.get('member_ids', [])

    if not isinstance(member_ids, list):
        return jsonify({'error': 'member_ids must be a list'}), 400

    models.PolicyInsured.query.filter_by(policy_id=policy.id).delete()

    added = 0
    failed = []
    for mid in member_ids:
        if not isinstance(mid, int):
            failed.append({'member_id': mid, 'error': 'Not a valid member id'})
            continue
        # Members are global identities now — a person can be a named insured
        # on a policy without being a linked Contact of the owning account
        # (e.g. a driver/insured who isn't otherwise associated with this
        # account). Just verify the member exists.
        member = models.AccountMember.query.get(mid)
        if not member:
            failed.append({'member_id': mid, 'error': 'Member not found'})
            continue
        db.session.add(models.PolicyInsured(
            policy_id=policy.id,
            member_id=member.id,
            role='named_insured',
        ))
        added += 1

    db.session.commit()
    return jsonify({'success': True, 'count': added, 'failed': failed})


@api_bp.route('/policies/<int:id>/actions', methods=['POST'])
@other_responses({404: 'Policy not found', 400: 'Invalid action or missing required fields', 422: 'Validation error'})
@scoped_to(models.PolicyTerm, policy_in_scope, target='policy')
def perform_policy_action(policy):
    """
    Perform an action on a policy (renewal, policy change, cancellation, reinstatement).

    Request body should contain:
    - action: 'renewal' (RWL), 'policy_change' (PCH), 'cancel' (XLC), 'reinstate' (REI),
              'non_renew' (NRW), 'lapse' (LAP)
    - start_date: Date of the action (required for most actions)
    - premium: Premium amount (required for renewal/policy_change)
    - commission_rate: Commission rate (optional)
    - statement_month: Statement month in YYYY-MM format (optional)
    - transaction_date: Transaction date (optional)
    - activity: Optional activity tracking parameters
    """
    from app.services.policy.policy_lifecycle_service import PolicyLifecycleService, PolicyLifecycleError

    try:
        data = policy_action_schema.load(request.get_json())
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    try:
        active_policy, event = PolicyLifecycleService.perform_action(
            policy, data, get_current_user()
        )
        db.session.commit()
    except PolicyLifecycleError as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), e.status_code
    except ValueError as e:
        db.session.rollback()
        return jsonify({'error': f'Validation error: {str(e)}'}), 400
    except Exception:
        db.session.rollback()
        logger.exception('Policy action failed')
        return jsonify({'error': 'Failed to perform action'}), 500

    policy_data = policy_schema.dump(active_policy)
    policy_data['created_event'] = {
        'id': event.id,
        'transaction_type': event.transaction_type,
        'start_date': event.start_date.isoformat() if event.start_date else None,
        'premium': float(event.premium) if event.premium else None,
        'actual_commission': float(event.actual_commission) if event.actual_commission else None,
    }
    return jsonify(policy_data), 200

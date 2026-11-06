import logging
from flask import abort, jsonify, request
from apifairy import authenticate, body, response, other_responses
from apifairy.exceptions import ValidationError as RequestValidationError
from app.extensions import db
from app.utils.pagination import paginate, get_sort_params, apply_sorting
from app.utils.filters import apply_filters
from app.utils.query_optimization import (
    load_commercial_coverage_flags, optimize_policy_query,
)
from app.utils.optimistic_locking import (
    VersionMismatchError, database_version_conflict, required_version,
    version_conflict_response, check_version,
)
from sqlalchemy.orm.exc import StaleDataError
from sqlalchemy.exc import IntegrityError
from app.utils.document_service import DocumentService
from app.auth import get_current_user
from models import UserCommissionAgreement
from . import api_bp
from .schemas import (
    PolicyCreateSchema, PolicyListSchema, PolicySchema, PolicyUpdateSchema, PolicyActionSchema,
    PolicyInsuredReplacementSchema, ProspectAutoQuoteIntakeSchema,
)
from .utils import apply_policy_visibility, policy_in_scope, account_in_scope, member_in_scope, scoped_to
from marshmallow import ValidationError
import models
from datetime import datetime, date
from decimal import Decimal
import os
import re
import tempfile
from app.services.quote_import_service import (
    build_quote_policy_payload,
    map_home_extracted_to_detail,
    map_auto_extracted_to_assets,
    append_imported_member_contacts,
)

policy_schema = PolicySchema()
policy_create_schema = PolicyCreateSchema()
policy_action_schema = PolicyActionSchema()
logger = logging.getLogger(__name__)
prospect_auto_quote_intake_schema = ProspectAutoQuoteIntakeSchema()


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

    companies = models.InsuranceCompany.query.options(
        db.load_only(models.InsuranceCompany.id, models.InsuranceCompany.name),
    ).all()
    exact = [
        company for company in companies
        if company.name.strip().casefold() == carrier_name.casefold()
    ]
    if len(exact) == 1:
        return exact[0]
    if len(exact) > 1:
        logger.warning('Ambiguous exact quote insurer match for %r; manual selection required.', carrier_name)
        return None

    def normalized_name(name):
        words = re.sub(r"[.,]", "", name.casefold()).split()
        suffixes = {'insurance', 'company', 'co', 'inc', 'incorporated', 'ltd', 'limited', 'corp', 'corporation'}
        while words and words[-1] in suffixes:
            words.pop()
        return ' '.join(words)

    normalized = normalized_name(carrier_name)
    if not normalized:
        return None
    matches = [
        company for company in companies
        if normalized_name(company.name) == normalized
    ]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        logger.warning('Ambiguous normalized quote insurer match for %r; manual selection required.', carrier_name)
    return None


def _extract_quote_carrier_name(extracted: dict, quote_type: str):
    """Pull the parsed carrier name out of extracted PDF data, regardless of
    quote_type shape (auto uses quoted_premiums[0].carrier, home uses a
    top-level quoted_carrier field)."""
    if quote_type == 'auto':
        if 'auto_quote_preview' in extracted:
            return extracted['auto_quote_preview']['carrier']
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
            from app.services.auto_policy.quote_preview import extract_auto_quote_with_preview
            extracted = extract_auto_quote_with_preview(temp_path)
            summary = {
                'vehicles': len(extracted.get('vehicles', []) or []),
                'drivers': len(extracted.get('drivers', []) or []),
                'carrier': extracted['auto_quote_preview']['carrier'],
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
            effective_date = extracted['auto_quote_preview']['effective_date']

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
            response_data['auto_preview'] = extracted['auto_quote_preview']
            response_data['premium'] = extracted['auto_quote_preview']['premium']
        else:
            response_data['mapped_detail'] = map_home_extracted_to_detail(extracted)

        return jsonify({'success': True, 'data': response_data})
    except ValueError as exc:
        return jsonify({'success': False, 'error': 'Invalid quote PDF', 'message': str(exc)}), 422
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


@api_bp.route('/prospects/import-auto-quote', methods=['POST'])
def create_prospect_from_auto_quote():
    """Atomically create/link a prospect's members and import an Auto quote."""
    from app.auth import get_current_user
    from app.services.account_service import assign_creation_ownership
    from app.services import member_service
    from app.services.auto_policy.state_service import AutoPolicyStateService
    from app.utils.audit import create_audit_log

    try:
        data = prospect_auto_quote_intake_schema.load(request.get_json(silent=True) or {})
    except ValidationError as err:
        return jsonify({
            'success': False, 'error': 'Validation failed',
            'message': 'Review the account, member, and quote details.',
            'details': err.messages,
        }), 422

    extracted = data['extracted']
    if not isinstance(extracted.get('vehicles'), list) or not isinstance(extracted.get('drivers'), list):
        return jsonify({
            'success': False, 'error': 'Invalid Auto quote data',
            'message': 'The parsed quote must include vehicle and driver lists.',
        }), 422
    if len(extracted['drivers']) != len(data['driver_member_keys']):
        return jsonify({
            'success': False, 'error': 'Member resolution incomplete',
            'message': 'Resolve every imported driver to a member before saving.',
        }), 422

    try:
        if data['existing_customer_code']:
            client = models.Account.query.filter_by(
                customer_code=data['existing_customer_code']
            ).with_for_update().one_or_none()
            if not client or not account_in_scope(get_current_user(), client):
                db.session.rollback()
                return jsonify({
                    'success': False, 'error': 'Account not found',
                    'message': 'The selected account is no longer available.',
                }), 404
        else:
            client = models.Account(
                customer_code=models.Account.generate_customer_code(),
                customer_type='personal',
                name=data['account_name'].strip(),
                phones=[],
                emails=[],
                is_prospect=True,
                lifecycle_status='new',
                prospect_stage='new',
                source='other',
            )
            assign_creation_ownership(client, get_current_user())
            db.session.add(client)
            db.session.flush()
            create_audit_log(
                db, operation='create', entity_type='account',
                entity_id=client.customer_code,
                changes={'ownership': {
                    'branch_id': client.branch_id,
                    'brokerage_id': client.brokerage_id,
                    'writing_user_id': client.writing_user_id,
                }},
                note='Created through Auto quote PDF intake.',
            )

        member_commands = {member['key']: member for member in data['members']}
        existing_ids = [
            command['member_id'] for command in member_commands.values()
            if command.get('member_id') is not None
        ]
        _, locked_members = member_service.lock_context(existing_ids, [client.customer_code])
        existing_members = {member.id: member for member in locked_members}
        for command in member_commands.values():
            if command.get('member_id') is None:
                continue
            member = existing_members.get(command['member_id'])
            if member is None or not member_in_scope(get_current_user(), member):
                raise ValidationError({'member_id': ['The selected Member is no longer available.']})
            if command['merge_contacts']:
                check_version(member, command['member_version'])
        resolved_members = {}
        named_insured_key = data['named_insured_key']
        for key, command in member_commands.items():
            member_type = 'insured' if key == named_insured_key else 'contact'
            link_command = {
                'member_type': member_type,
                'relationship': command.get('relationship'),
                'is_primary': key == named_insured_key,
            }
            if command.get('member_id') is not None:
                link_command['member_id'] = command['member_id']
            else:
                link_command.update({
                    field: command.get(field)
                    for field in ('first_name', 'last_name', 'dob', 'phones', 'emails', 'addresses')
                    if command.get(field) is not None
                })

            member, link = member_service.create_link(
                client.customer_code, link_command, client.version,
            )
            if link is None and key == named_insured_key:
                active_link = models.AccountMemberLink.query.filter_by(
                    customer_code=client.customer_code,
                    member_id=member.id,
                    end_date=None,
                ).one()
                if active_link.member_type != 'insured' or not active_link.is_primary:
                    member_service.update_profile(
                        member.id,
                        {},
                        customer_code=client.customer_code,
                        link_payload={'member_type': 'insured', 'is_primary': True},
                        member_version=member.version,
                        account_version=client.version,
                    )
            if command.get('member_id') is not None and command['merge_contacts']:
                additions = {
                    field: command[field]
                    for field in ('phones', 'emails', 'addresses') if field in command
                }
                member_service.validate_profile({
                    field: getattr(member, field) or [] for field in additions
                })
                changes = append_imported_member_contacts(member, additions)
                if changes:
                    member_service.update_profile(
                        member.id, changes, member_version=command['member_version'],
                    )
            # Address projection may increment the Account version before the next link.
            db.session.flush()
            resolved_members[key] = member

        start_date = (
            data['start_date']
            or _parse_iso_date(extracted.get('effective_date'))
            or date.today()
        )
        try:
            default_expiry_date = start_date.replace(year=start_date.year + 1)
        except ValueError:
            default_expiry_date = start_date.replace(year=start_date.year + 1, day=28)
        expiry_date = (
            data['expiry_date']
            or _parse_iso_date(extracted.get('expiry_date'))
            or default_expiry_date
        )
        if expiry_date <= start_date:
            raise ValidationError({
                'expiry_date': ['Expiry must be after the effective date.']
            })

        quote_extracted = {
            **extracted,
            'effective_date': start_date.isoformat(),
            'expiry_date': expiry_date.isoformat(),
            'carrier': data.get('insurer_name') or extracted.get('carrier'),
            'premium': (
                float(data['premium'])
                if data.get('premium') is not None
                else extracted.get('premium')
            ),
        }
        normalized_extracted = {
            **quote_extracted,
            'auto_quote_preview': quote_extracted,
        }
        policy_number = _build_policy_number(client.customer_code, 'auto')
        quote_payload = build_quote_policy_payload(
            extracted=normalized_extracted,
            quote_type='auto',
            customer_code=client.customer_code,
            policy_number=policy_number,
            start_date=start_date.isoformat(),
            expiry_date=expiry_date.isoformat(),
        )
        company = (
            models.InsuranceCompany.query.filter_by(id=data['insurance_company_id']).one_or_none()
            if data.get('insurance_company_id') is not None
            else _resolve_quote_insurance_company(quote_extracted.get('carrier'))
        )
        if data.get('insurance_company_id') is not None and company is None:
            raise ValidationError({
                'insurance_company_id': ['The selected insurer no longer exists.']
            })

        line_of_business = (
            models.LineOfBusiness.query.filter_by(id=data['line_of_business_id']).one_or_none()
            if data.get('line_of_business_id') is not None
            else _resolve_quote_line_of_business('auto')
        )
        if line_of_business and line_of_business.coverage_type != 'auto':
            raise ValidationError({
                'line_of_business_id': ['Select an Auto line of business.']
            })

        branch_id, writing_user_id = _resolve_policy_user_context()
        policy = models.PolicyTerm(
            client_customer_code=client.customer_code,
            policy_number=policy_number,
            premium=quote_payload.get('premium'),
            latest_premium=quote_payload.get('premium'),
            policy_status='pending',
            issued_at=None,
            branch_id=branch_id,
            writing_user_id=writing_user_id,
            line_of_business_id=line_of_business.id if line_of_business else None,
            insurance_company_id=company.id if company else None,
            start_date=start_date,
            expiry_date=expiry_date,
        )
        models.Policy.create_for_new_term(policy)
        named_insured = resolved_members[named_insured_key]
        db.session.add(models.PolicyInsured(
            policy_id=policy.id,
            member_id=named_insured.id,
            role='named_insured',
        ))

        auto_policy = models.AutoPolicy(
            policy_number=policy.policy_number,
            insured_name=client.name,
            insurer_name=quote_extracted.get('carrier'),
            insurance_company_id=policy.insurance_company_id,
            start_date=policy.start_date,
            expiry_date=policy.expiry_date,
            premium=policy.premium,
            client_customer_code=client.customer_code,
            linked_policy_id=policy.id,
            policy_status='quote',
            branch_id=branch_id,
        )
        db.session.add(auto_policy)
        db.session.flush()
        policy.auto_policy_id = auto_policy.id

        after_state = map_auto_extracted_to_assets(normalized_extracted)
        for driver, member_key in zip(after_state['drivers'], data['driver_member_keys']):
            driver['member_id'] = resolved_members[member_key].id
        AutoPolicyStateService.apply_state(
            auto_policy.id, after_state, effective_date=start_date,
        )
        create_audit_log(
            db, operation='create', entity_type='policy_term',
            entity_id=policy.id,
            changes={
                'quote_type': 'auto',
                'policy_number': policy.policy_number,
                'customer_code': client.customer_code,
                'auto_policy_id': auto_policy.id,
            },
            note='Auto quote created from PDF with Account and Member resolution.',
        )
        db.session.commit()
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)
    except StaleDataError:
        db.session.rollback()
        return database_version_conflict()
    except ValidationError as err:
        db.session.rollback()
        return jsonify({
            'success': False, 'error': 'Validation failed',
            'message': 'The prospect and Auto quote were not saved.',
            'details': err.messages,
        }), 422
    except ValueError as err:
        db.session.rollback()
        return jsonify({
            'success': False, 'error': 'Invalid Auto quote data',
            'message': str(err),
        }), 422
    except IntegrityError:
        db.session.rollback()
        logger.exception('Atomic prospect Auto quote creation failed on a database constraint')
        return jsonify({
            'success': False, 'error': 'Quote creation conflict',
            'message': 'The prospect, member links, and Auto quote were not saved. Retry the import.',
        }), 409

    try:
        DocumentService.create_policy_directory(
            client_customer_code=client.customer_code,
            client_name=client.name or client.customer_code,
            policy_number=policy.policy_number,
        )
    except Exception as exc:
        logger.warning('Could not create policy directory for imported quote %s: %s', policy.id, exc)

    return jsonify({
        'success': True,
        'data': {
            'customer_code': client.customer_code,
            'account_name': client.name,
            'policy': policy_schema.dump(policy),
            'auto_policy_id': auto_policy.id,
            'quote_type': 'auto',
            'premium': float(policy.premium) if policy.premium is not None else None,
        },
    }), 201


@api_bp.route('/policies', methods=['GET'])
@other_responses({500: 'Internal server error'})
def get_policies():
    """
    Get a bounded page of policies with optional filtering, sorting, and includes.
    
    Query Parameters:
    - customer_code: Filter by client customer code (simple format)
    - page: Page number (default 1)
    - limit/per_page: Items per page (bounded by pagination settings)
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
    # Parse includes
    include = {
        item.strip().lower()
        for item in (request.args.get('include') or '').split(',')
        if item.strip()
    }
    include_client = 'client' in include
    include_events = bool({'events', 'event'} & include)
    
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
    policies_q = policies_q.order_by(models.PolicyTerm.id.asc())

    pagination_result = paginate(policies_q)
    load_commercial_coverage_flags(pagination_result.items)
    result = PolicyListSchema(
        many=True,
        include_events=include_events,
        include_client=include_client,
    ).dump(pagination_result.items)
    response_data = pagination_result.to_dict()
    response_data['data'] = result
    return jsonify(response_data)


@api_bp.route('/policies/<int:id>', methods=['GET'])
@response(policy_schema)
@other_responses({404: 'Policy not found'})
@scoped_to(models.PolicyTerm, policy_in_scope, target='policy')
def get_policy(policy):
    """Get a policy by ID"""
    return policy


@api_bp.route('/policies', methods=['POST'])
@body(policy_create_schema)
@response(policy_schema, 201)
def create_policy(data):
    """Create a new policy"""
    named_insured_ids = data.pop('named_insured_ids', None)
    policy = models.PolicyTerm(**data)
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
        db.session.rollback()
        abort(404, description='Client not found')
    from app.services.policy.policy_edit_service import validate_context
    try:
        validate_context(policy, {}, current_user, creation=True)
        policy.policy_status = 'pending'
        models.Policy.create_for_new_term(policy)
        if named_insured_ids is not None:
            from app.services.policy.policy_insured_service import replace_policy_insureds
            replace_policy_insureds(policy, named_insured_ids)
        from app.services.policy.policy_event_handler import PolicyEventHandler
        PolicyEventHandler().rebuild_policy_state(policy)
        db.session.commit()
    except ValidationError as exc:
        db.session.rollback()
        raise RequestValidationError(422, exc.messages) from exc
    except IntegrityError as exc:
        db.session.rollback()
        constraint = getattr(getattr(exc.orig, 'diag', None), 'constraint_name', None)
        if constraint == 'ix_policy_unique_active_policy_number':
            abort(409, description='Policy number already in use. Choose a different policy number.')
        logger.exception('Policy creation failed on a database constraint')
        raise
    except Exception:
        db.session.rollback()
        logger.exception('Failed to create policy quote')
        raise
    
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
    old_policy_number = existing_policy.policy_number
    from app.services.policy import history_service
    from app.services.policy.policy_edit_service import update_policy as edit_policy
    try:
        values = PolicyUpdateSchema().load(data, partial=True)
        values['version'] = required_version(data)
        edit_policy(existing_policy, values, get_current_user())
        db.session.commit()
    except ValidationError as exc:
        db.session.rollback()
        return jsonify({'error': 'Validation failed', 'details': exc.messages}), 422
    except VersionMismatchError as exc:
        db.session.rollback()
        return version_conflict_response(exc)
    except history_service.PolicyHistoryError as exc:
        db.session.rollback()
        return jsonify({'error': str(exc)}), 400
    except StaleDataError:
        return database_version_conflict()
    except Exception:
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
        expected_version = required_version(body)
        from app.services.policy import history_service
        history_service.lock_term(policy)
        check_version(policy, expected_version)
        PolicyLifecycleService.issue(policy, body, get_current_user())
        from app.services.member_service import touch_policy_term
        touch_policy_term(policy)
    except PolicyLifecycleError as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), e.status_code
    except ValidationError as err:
        db.session.rollback()
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)
    except StaleDataError:
        return database_version_conflict()
    except Exception:
        db.session.rollback()
        logger.exception('Failed to issue policy')
        return jsonify({'error': 'An unexpected error occurred'}), 500

    try:
        db.session.commit()
    except StaleDataError:
        return database_version_conflict()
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
        body = request.get_json(silent=True) or {}
        expected_version = required_version(body)
        from app.services.policy import history_service
        history_service.lock_term(policy)
        check_version(policy, expected_version)
        PolicyLifecycleService.revert_to_quote(policy)
        from app.services.member_service import touch_policy_term
        touch_policy_term(policy)
    except PolicyLifecycleError as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), e.status_code
    except ValidationError as err:
        db.session.rollback()
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)
    except StaleDataError:
        return database_version_conflict()
    except Exception:
        db.session.rollback()
        logger.exception('Failed to revert policy to quote')
        return jsonify({'error': 'An unexpected error occurred'}), 500

    try:
        db.session.commit()
    except StaleDataError:
        return database_version_conflict()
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
    from app.services.policy import history_service
    try:
        body = request.get_json(silent=True) or {}
        expected_version = required_version(body)
        history_service.lock_term(policy)
        check_version(policy, expected_version)
        history_service.delete_term(policy)
        db.session.commit()
    except ValidationError as err:
        db.session.rollback()
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)
    except history_service.PolicyHistoryError as exc:
        db.session.rollback()
        return jsonify({'error': str(exc)}), 400
    except StaleDataError:
        return database_version_conflict()
    except Exception:
        db.session.rollback()
        logger.exception("Failed to delete policy")
        return jsonify({'error': 'Failed to delete policy'}), 500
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
        db.session.rollback()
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
@other_responses({404: 'Policy not found', 400: 'Invalid request', 422: 'Invalid insured list'})
@scoped_to(models.PolicyTerm, policy_in_scope, target='policy')
def update_policy_insureds(policy):
    """Replace the named insured list for a policy (full replace)."""
    from app.services.policy.policy_insured_service import replace_policy_insureds

    try:
        body = request.get_json()
        data = PolicyInsuredReplacementSchema().load(body)
        expected_version = required_version(body)
        from app.services.policy import history_service
        history_service.lock_term(policy)
        check_version(policy, expected_version)
        from app.services.member_service import touch_policy_term
        touch_policy_term(policy)
        replace_policy_insureds(policy, data['member_ids'])
        db.session.commit()
    except ValidationError as err:
        db.session.rollback()
        return jsonify({
            'success': False, 'error': 'Validation failed',
            'message': 'The insured list was not changed.', 'details': err.messages,
        }), 422
    except ValueError as exc:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(exc)}), 400
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)
    except Exception:
        db.session.rollback()
        raise
    return jsonify({'success': True, 'count': len(data['member_ids']), 'failed': []})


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
        from app.services.policy import history_service
        history_service.lock_term(policy)
        check_version(policy, data['version'])
        from app.services.member_service import touch_policy_term
        touch_policy_term(policy)
    except ValidationError as err:
        db.session.rollback()
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)
    try:
        active_policy, event = PolicyLifecycleService.perform_action(
            policy, data, get_current_user()
        )
        db.session.commit()
    except ValidationError as err:
        db.session.rollback()
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422
    except PolicyLifecycleError as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), e.status_code
    except ValueError as e:
        db.session.rollback()
        return jsonify({'error': f'Validation error: {str(e)}'}), 400
    except StaleDataError:
        return database_version_conflict()
    except Exception:
        db.session.rollback()
        logger.exception('Policy action failed')
        return jsonify({'error': 'Failed to perform action'}), 500

    policy_data = policy_schema.dump(active_policy)
    policy_data['created_event'] = {
        'id': event.id,
        'transaction_type': event.transaction_type,
        'start_date': event.start_date.isoformat() if event.start_date else None,
        'premium': float(event.premium) if event.premium is not None else None,
        'actual_commission': float(event.actual_commission) if event.actual_commission is not None else None,
    }
    return jsonify(policy_data), 200

from flask import jsonify, request
from marshmallow import ValidationError
from apifairy import authenticate, body, response, other_responses
from app.extensions import db
from . import api_bp
from .schemas import PolicyEventCreateSchema, PolicyEventSchema, PolicySchema
from .utils import apply_policy_event_visibility, policy_event_in_scope, policy_in_scope, account_in_scope, scoped_to
from app.utils.business.event_handler import PolicyEventHandler
from app.utils.document_service import DocumentService
from app.services.policy.policy_event_service import PolicyEventService, PolicyEventError
from app.auth import get_current_user
import models
import logging
from sqlalchemy.orm.exc import StaleDataError
from app.utils.core.optimistic_locking import (
    database_version_conflict, required_version, check_version,
    version_conflict_response, VersionMismatchError,
)

logger = logging.getLogger(__name__)

policy_event_schema = PolicyEventSchema()
policy_events_schema = PolicyEventSchema(many=True)
policy_schema = PolicySchema()


@api_bp.route('/policy-events', methods=['GET'])
@response(policy_events_schema)
@other_responses({500: 'Internal server error'})
def get_policy_events():
    """Get all policy events.

    Optional query parameters for filtering and manual-match search:
    - search: filter by policy_number (case-insensitive substring)
    - statement_month: filter by statement_month (YYYY-MM)
    - policy_id: filter by policy_id
    - per_page: limit results (default 100)
    """
    query = models.PolicyTransaction.query
    query = apply_policy_event_visibility(query, get_current_user())

    search = request.args.get('search')
    if search:
        query = query.filter(models.PolicyTransaction.policy_number.ilike(f'%{search}%'))

    statement_month = request.args.get('statement_month')
    if statement_month:
        query = query.filter(models.PolicyTransaction.statement_month == statement_month)

    policy_id = request.args.get('policy_id', type=int)
    if policy_id:
        query = query.filter(models.PolicyTransaction.policy_id == policy_id)

    per_page = min(request.args.get('per_page', 100, type=int), 500)
    events = query.order_by(models.PolicyTransaction.transaction_date.desc()).limit(per_page).all()
    return events


@api_bp.route('/policy-events/<int:id>', methods=['GET'])
@response(policy_event_schema)
@other_responses({404: 'Policy event not found'})
@scoped_to(models.PolicyTransaction, policy_event_in_scope, target='event')
def get_policy_event(event):
    """Get a policy event by ID"""
    return event


@api_bp.route('/policy-events', methods=['POST'])
@other_responses({400: 'Invalid event data', 404: 'Policy or client not found'})
def create_policy_event():
    """
    Create a new policy event.

    For NBS events a new policy is created alongside the event.  For all other
    transaction types the event is appended to an existing policy.

    Required fields (all types):
    - transaction_type: NBS | RWL | PCH | XLC | REI | NRW | LAP | REW | RII …
    - start_date:       YYYY-MM-DD
    - expiry_date:      YYYY-MM-DD
    - premium:          numeric
    - statement_month:  YYYY-MM

    Additional fields for NBS only:
    - client_customer_code, policy_number, insurance_company_id, line_of_business_id

    Additional fields for all other types:
    - policy_id: ID of the existing policy
    """
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400

    try:
        data = PolicyEventCreateSchema().load(data)
    except ValidationError as exc:
        return jsonify({'error': 'Validation failed', 'details': exc.messages}), 422

    tx_type = data['transaction_type']
    current_user = get_current_user()

    if tx_type == 'NBS':
        client = models.Account.query.filter_by(customer_code=data.get('client_customer_code')).first()
        if not client or not account_in_scope(current_user, client):
            return jsonify({'error': 'Client not found'}), 404
    else:
        existing_policy = models.PolicyTerm.query.get(data.get('policy_id'))
        if not existing_policy or not policy_in_scope(current_user, existing_policy):
            return jsonify({'error': 'Policy not found'}), 404

    try:
        if tx_type == 'NBS':
            policy, event = PolicyEventService.create_new_business(data, current_user)
            db.session.commit()

            # Post-commit side-effect: create the client/policy directory tree.
            # Failures are logged but must not affect the committed transaction.
            client = models.Account.query.get(policy.client_customer_code)
            if client:
                try:
                    directory = DocumentService.create_policy_directory(
                        client_customer_code=client.customer_code,
                        client_name=client.name,
                        policy_number=policy.policy_number,
                    )
                    logger.info("Created directory for policy %s at %s", policy.policy_number, directory)
                except Exception as exc:
                    logger.error(
                        "Failed to create directory for policy %s: %s",
                        policy.policy_number, exc, exc_info=True,
                    )

            return jsonify({
                'message': f'Policy and {tx_type} event created successfully',
                'policy': policy_schema.dump(policy),
                'event': policy_event_schema.dump(event),
            }), 201

        else:
            expected_version = required_version(data)
            from app.services.policy import history_service
            history_service.require_current_term(existing_policy)
            check_version(existing_policy, expected_version)
            from app.services.member_service import touch_policy_term
            touch_policy_term(existing_policy)
            data = {key: value for key, value in data.items() if key != 'version'}
            policy, event = PolicyEventService.create_event(data, current_user)
            db.session.commit()

            return jsonify({
                'message': f'{tx_type} event created successfully',
                'event': policy_event_schema.dump(event),
                'policy': policy_schema.dump(policy),
            }), 201

    except ValidationError as exc:
        db.session.rollback()
        return jsonify({'error': 'Validation failed', 'details': exc.messages}), 422
    except PolicyEventError as exc:
        db.session.rollback()
        return jsonify({'error': str(exc)}), exc.status_code
    except VersionMismatchError as exc:
        db.session.rollback()
        return version_conflict_response(exc)
    except ValidationError as exc:
        db.session.rollback()
        return jsonify({'error': 'Validation failed', 'details': exc.messages}), 422
    except ValueError as exc:
        db.session.rollback()
        return jsonify({'error': f'Invalid data format: {exc}'}), 400
    except StaleDataError:
        return database_version_conflict()
    except Exception as exc:
        db.session.rollback()
        logger.exception("Unexpected error creating policy event")
        return jsonify({'error': f'Failed to create event: {exc}'}), 500


@api_bp.route('/policy-events/<int:id>', methods=['PUT'])
@other_responses({404: 'Policy event not found', 400: 'Invalid event data', 500: 'Internal server error'})
@scoped_to(models.PolicyTransaction, policy_event_in_scope, target='event')
def update_policy_event(event):
    """Update a policy event using PolicyEventHandler to rebuild policy state"""
    data = request.get_json()
    
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    try:
        from app.services.policy import history_service
        expected_version = required_version(data)
        policy = history_service.require_mutable_transaction(event)
        check_version(policy, expected_version)
        from app.services.member_service import touch_policy_term
        touch_policy_term(policy)
        data = {key: value for key, value in data.items() if key != 'version'}
        before = {
            "transaction": history_service.row_snapshot(event),
            "ledger": [history_service.row_snapshot(row) for row in event.ledger_entries],
            "allocations": [history_service.row_snapshot(row) for row in event.allocations],
        }
        immutable = {
            "policy_id", "client_customer_code", "transaction_type", "branch_id", "writing_user_id",
        }
        changed = [key for key in immutable.intersection(data) if data[key] != getattr(event, key)]
        if changed:
            raise history_service.PolicyHistoryError(
                f"Transaction identity and ownership cannot be changed through an edit: {', '.join(sorted(changed))}."
            )
        from .schemas import PolicyEventUpdateSchema
        values = PolicyEventUpdateSchema().load(data, partial=True)
        member_ids = values.pop('member_ids', None)
        from app.services.policy.confirmation_service import validate_edit, confirmation_status, is_financially_ready, clear_finances
        validate_edit(event, values)
        if event.transaction_type == 'XLC' and values.get('premium') is not None and values['premium'] > 0:
            raise ValidationError({'premium': ['Cancellation return premium must be zero or negative.']})
        start = values.get('start_date', event.start_date)
        expiry = values.get('expiry_date', event.expiry_date)
        if start and expiry and expiry <= start:
            raise ValidationError({'expiry_date': ['Expiry must be after the effective date.']})
        if 'commission_agreement_id' in values:
            from app.services.policy.policy_edit_service import validate_context
            validate_context(event.policy, {'commission_agreement_id': values['commission_agreement_id']}, get_current_user())
        # Track if policy_number changed before loading
        policy_number_changed = 'policy_number' in data
        old_policy_number = event.policy_number
        for field, value in values.items():
            setattr(event, field, value)
        event.status = confirmation_status(event.policy, event)
        
        # If policy_number was updated, also update it on the parent Policy record
        if policy_number_changed:
            policy = models.PolicyTerm.query.get(event.policy_id)
            if policy:
                policy.policy_number = event.policy_number
        
        db.session.flush()

        # Financial confirmation uses the same readiness rule as creation and issue.
        policy = models.PolicyTerm.query.get(event.policy_id)
        _policy_is_issued = getattr(policy, 'issued_at', None) is not None
        if is_financially_ready(policy, event):
            from app.services.commissions.commission_calculator import CommissionCalculator, CommissionCalculationError
            _uid = policy.writing_user_id if policy else None
            try:
                CommissionCalculator.calculate_for_transaction(transaction=event, user_id=_uid, commit=False)
            except CommissionCalculationError as _ce:
                db.session.rollback()
                return jsonify({'error': f'Commission recalculation failed: {str(_ce)}'}), 400
        else:
            clear_finances(event)

        # Refresh ledger entries for this event — delete stale rows and rewrite so
        # the ledger reflects any premium or commission change made in this edit.
        if policy and _policy_is_issued:
            from app.services import ledger_service
            if ledger_service.should_write_ledger_entries(policy, event):
                ledger_service.write_transaction_entries(policy, event)

        # Rebuild policy state
        if policy:
            handler = PolicyEventHandler()
            handler.rebuild_policy_state(policy)
        
        history_service.audit_history("update", "policy_transaction", event.id, before)
        if member_ids is not None:
            from app.services.policy.policy_insured_service import replace_policy_insureds
            replace_policy_insureds(policy, member_ids)
        db.session.commit()

        # Rename on-disk policy folder when policy number changed (best-effort).
        if policy_number_changed and old_policy_number and event.policy_number and old_policy_number != event.policy_number:
            try:
                from app.utils.document_service import DocumentService
                client = models.Account.query.get(event.policy.client_customer_code if event.policy else None)
                if client is None and policy:
                    client = models.Account.query.get(policy.client_customer_code)
                if client:
                    _, files_moved = DocumentService.rename_policy_folder(
                        client_customer_code=client.customer_code,
                        client_name=client.name,
                        old_policy_number=old_policy_number,
                        new_policy_number=event.policy_number,
                    )
                    if files_moved:
                        db.session.commit()
            except Exception:
                logger.exception(
                    'Failed to rename policy folder from %s to %s (non-fatal)',
                    old_policy_number, event.policy_number,
                )

        # Return updated event using schema
        return jsonify({
            'message': 'Event updated successfully',
            'event': policy_event_schema.dump(event)
        }), 200
    except ValidationError as err:
        db.session.rollback()
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)
    except ValueError as e:
        db.session.rollback()
        return jsonify({'error': f'Invalid data format: {str(e)}'}), 400
    except StaleDataError:
        return database_version_conflict()
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Failed to update event: {str(e)}'}), 500


@api_bp.route('/policy-events/<int:id>', methods=['DELETE'])
@other_responses({404: 'Policy event not found'})
@scoped_to(models.PolicyTransaction, policy_event_in_scope, target='event')
def delete_policy_event(event):
    """Delete a policy event and rebuild policy state. For NBS events, also deletes the policy."""
    # Get policy info before deleting
    policy_id = event.policy_id
    transaction_type = event.transaction_type.upper() if event.transaction_type else ''
    policy = models.PolicyTerm.query.get(policy_id)
    body = request.get_json(silent=True) or {}
    
    # Check if this is an NBS or RWL event
    if transaction_type in ['NBS', 'RWL']:
        # Count other events for this policy
        other_events_count = models.PolicyTransaction.query.filter(
            models.PolicyTransaction.policy_id == policy_id,
            models.PolicyTransaction.id != event.id
        ).count()
        
        # If there are other events, prevent deletion
        if other_events_count > 0:
            return jsonify({
                'error': f'Cannot delete {transaction_type} event',
                'message': f'This {transaction_type} event has {other_events_count} other policy event(s) associated with it. Please delete those events first before deleting this {transaction_type} event.'
            }), 400
    
    # Use handler to properly delete event (and policy if NBS)
    handler = PolicyEventHandler()
    try:
        expected_version = required_version(body)
        from app.services.policy import history_service
        policy = history_service.require_mutable_transaction(event)
        check_version(policy, expected_version)
        from app.services.member_service import touch_policy_term
        touch_policy_term(policy)
        handler.delete_event(event)
        db.session.commit()
    except ValueError as exc:
        db.session.rollback()
        return jsonify({'error': 'Delete blocked', 'message': str(exc)}), 400
    except ValidationError as exc:
        db.session.rollback()
        return jsonify({'error': 'Validation failed', 'details': exc.messages}), 422
    except VersionMismatchError as exc:
        db.session.rollback()
        return version_conflict_response(exc)
    except StaleDataError:
        return database_version_conflict()
    except Exception as exc:
        db.session.rollback()
        logger.exception('Failed to delete policy event %s', event.id)
        return jsonify({'error': 'Delete failed', 'message': str(exc)}), 500
    
    # Check if policy still exists (it won't if NBS was deleted)
    policy_after = models.PolicyTerm.query.get(policy_id)
    
    if policy_after:
        # Policy still exists - return updated policy data using schema
        return jsonify({
            'message': 'Event deleted successfully',
            'policy_deleted': False,
            'policy': policy_schema.dump(policy_after)
        }), 200
    else:
        # Policy was deleted (NBS event removed)
        return jsonify({
            'message': f'{transaction_type} event and associated policy deleted successfully',
            'policy_deleted': True,
            'deleted_policy_id': policy_id,
            'deleted_policy_number': policy.policy_number if policy else None
        }), 200


@api_bp.route('/accounts/<customer_code>/policies', methods=['POST'])
@other_responses({404: 'Client not found', 400: 'Invalid policy data'})
def create_client_policy(customer_code):
    """Legacy convenience shim delegating to POST /api/policy-events with NBS type.

    Relocated from ``app/api/account.py`` when Account routes migrated to FastAPI
    (Track A Slice A4a); to be retired alongside legacy ``policy_event.py``.
    """
    from flask import abort

    client = models.Account.query.get_or_404(customer_code)
    if not account_in_scope(get_current_user(), client):
        abort(404)

    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400

    data['client_customer_code'] = customer_code
    data['transaction_type'] = 'NBS'
    return create_policy_event()

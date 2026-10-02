"""
Commercial Application API endpoints
"""
from flask import jsonify, request
from app.extensions import db
from app.utils.settings_service import SettingsService
from app.api.utils import require_auth
from app.auth import get_current_user
from . import api_bp
from datetime import date, datetime
from pathlib import Path
import traceback
import models


@api_bp.route('/commercial-applications', methods=['GET'])
def get_commercial_applications():
    """
    Get all commercial applications with optional filters.
    
    Query Parameters:
    - client_code: Filter by client customer code
    - status: Filter by status (draft, completed, submitted)
    - application_type: Filter by type
    - limit: Number of results (default 50)
    - offset: Pagination offset
    """
    err = require_auth()
    if err:
        return err
    client_code = request.args.get('client_code')
    status = request.args.get('status')
    application_type = request.args.get('application_type')
    limit = request.args.get('limit', SettingsService.get('pagination.default_page_size', default=50), type=int)
    limit = min(limit, SettingsService.get('pagination.max_page_size', default=100))
    offset = request.args.get('offset', 0, type=int)
    
    query = models.CommercialApplication.query
    
    if client_code:
        query = query.filter_by(client_customer_code=client_code)
    if status:
        query = query.filter_by(status=status)
    if application_type:
        query = query.filter_by(application_type=application_type)
    
    # Order by most recent first
    query = query.order_by(models.CommercialApplication.updated_at.desc())
    
    total = query.count()
    applications = query.limit(limit).offset(offset).all()
    
    return jsonify({
        'data': [app.to_dict(include_form_data=False) for app in applications],
        'total': total,
        'limit': limit,
        'offset': offset
    })


@api_bp.route('/commercial-applications/<int:id>', methods=['GET'])
def get_commercial_application(id):
    """Get a single commercial application by ID."""
    err = require_auth()
    if err:
        return err
    include_document = request.args.get('include_document', 'false').lower() == 'true'
    application = models.CommercialApplication.query.get_or_404(id)
    return jsonify(application.to_dict(include_form_data=True, include_document=include_document))


@api_bp.route('/policies/<int:policy_id>/commercial-application', methods=['GET'])
def get_commercial_application_by_policy(policy_id):
    """Get the CommercialApplication linked to a main Policy record, or null if none."""
    err = require_auth()
    if err:
        return err
    models.Policy.query.get_or_404(policy_id)
    application = models.CommercialApplication.query.filter_by(policy_id=policy_id).first()
    return jsonify({'success': True, 'data': application.to_dict(include_form_data=True) if application else None})


@api_bp.route('/policies/<int:policy_id>/commercial-application/bind', methods=['POST'])
def bind_commercial_application(policy_id):
    """Convert a commercial quote Policy into an active issued policy.

    Mirrors Auto's /auto-policy/<id>/bind and Home's /home-policy/<id>/bind —
    the detailed wizard form_data already carries over automatically (it IS
    the quote), this just confirms/overrides a few policy-level fields and
    runs the standard issue lifecycle (NBS event, commission calc).
    """
    err = require_auth()
    if err:
        return err
    p = models.Policy.query.get_or_404(policy_id)
    application = models.CommercialApplication.query.filter_by(policy_id=policy_id).first()
    if not application:
        return jsonify({'success': False, 'error': 'No commercial application linked to this policy'}), 404
    if p.issued_at is not None:
        return jsonify({'success': False, 'error': 'Policy is not a quote'}), 400

    data = request.get_json() or {}
    current_user = get_current_user()

    for field in ('insurance_company_id', 'line_of_business_id', 'commission_agreement_id', 'billing_type'):
        if data.get(field) is not None:
            setattr(p, field, data[field])

    for date_field in ('start_date', 'expiry_date'):
        if data.get(date_field):
            setattr(p, date_field, date.fromisoformat(data[date_field]))

    if data.get('premium') is not None:
        p.premium = data['premium']
        p.latest_premium = data['premium']

    for mid in (data.get('named_insured_ids') or []):
        if not models.PolicyInsured.query.filter_by(policy_id=p.id, member_id=mid).first():
            db.session.add(models.PolicyInsured(policy_id=p.id, member_id=mid, role='named_insured'))

    db.session.flush()

    from app.services.policy.policy_lifecycle_service import PolicyLifecycleService, PolicyLifecycleError
    try:
        PolicyLifecycleService.issue(p, data, current_user)
    except PolicyLifecycleError as exc:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(exc)}), 400
    except Exception:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'An unexpected error occurred while issuing the policy'}), 500

    db.session.commit()
    return jsonify({'success': True, 'data': application.to_dict(include_form_data=True)})


@api_bp.route('/commercial-applications', methods=['POST'])
def create_commercial_application():
    """
    Create a new commercial application.
    
    Required fields:
    - client_customer_code: Client code
    - application_type_id: Application type ID from commapp_application_types
    
    Optional fields:
    - form_data: Initial form data (default: {})
    - created_by: User who created it
    - policy_id: Link to an existing quote Policy (1:1) — set when the
      application is created from the commercial quote-creation flow
    """
    err = require_auth()
    if err:
        return err
    data = request.get_json()
    
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    if 'client_customer_code' not in data:
        return jsonify({'error': 'client_customer_code is required'}), 400
    
    if 'application_type_id' not in data:
        return jsonify({'error': 'application_type_id is required'}), 400
    
    # Verify client exists
    client = models.Account.query.filter_by(customer_code=data['client_customer_code']).first()
    if not client:
        return jsonify({'error': f'Client {data["client_customer_code"]} not found'}), 404
    
    # Get application type
    app_type = models.ApplicationType.query.get(data['application_type_id'])
    if not app_type:
        return jsonify({'error': f'Application type {data["application_type_id"]} not found'}), 404

    policy_id = data.get('policy_id')
    if policy_id is not None:
        policy = models.Policy.query.get(policy_id)
        if not policy:
            return jsonify({'error': f'Policy {policy_id} not found'}), 404
        if models.CommercialApplication.query.filter_by(policy_id=policy_id).first():
            return jsonify({'error': f'Policy {policy_id} already has a linked commercial application'}), 409
    
    # Create application
    application = models.CommercialApplication(
        client_customer_code=data['client_customer_code'],
        policy_id=policy_id,
        application_type=app_type.code,
        application_type_id=data['application_type_id'],
        form_data=data.get('form_data', {}),
        created_by=data.get('created_by'),
        status=data.get('status', 'draft')
    )
    
    db.session.add(application)
    db.session.commit()
    
    return jsonify(application.to_dict(include_form_data=True)), 201


@api_bp.route('/commercial-applications/<int:id>', methods=['PUT'])
def update_commercial_application(id):
    """
    Update a commercial application.
    
    Updateable fields:
    - form_data: Form data (deep-merged with existing by default)
    - form_data_mode: 'merge' (default) or 'replace' — 'replace' wholesale
      overwrites form_data instead of merging, so a field can be cleared/removed
    - status: Application status
    - application_type: Application type (legacy - contractor_with_location or contractor_no_location)
    - application_type_id: Application type ID (new modular system)
    """
    err = require_auth()
    if err:
        return err
    application = models.CommercialApplication.query.get_or_404(id)
    data = request.get_json()
    
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    # Update form_data (merge with existing, unless form_data_mode == 'replace')
    if 'form_data' in data:
        from sqlalchemy.orm.attributes import flag_modified

        if data.get('form_data_mode') == 'replace':
            existing_data = data['form_data'] or {}
        else:
            existing_data = application.form_data or {}
            # Deep merge - update nested dictionaries
            for key, value in data['form_data'].items():
                if isinstance(value, dict) and key in existing_data and isinstance(existing_data[key], dict):
                    existing_data[key].update(value)
                else:
                    existing_data[key] = value

        application.form_data = existing_data
        flag_modified(application, 'form_data')

        # Track which sections actually have data filled in — surfaced for
        # coverage review/reporting. No distinct "coverage" concept exists
        # anymore (the hardcoded CoverageStep was retired in favour of plain
        # FormComponent sections), so enabled_coverages mirrors enabled_components.
        filled_sections = sorted(
            key for key, value in existing_data.items()
            if value not in (None, '', [], {}, False)
        )
        application.enabled_components = filled_sections
        application.enabled_coverages = filled_sections
    
    # Update application_type_id if provided (new modular system)
    if 'application_type_id' in data:
        application.application_type_id = data['application_type_id']
        # Update legacy field too
        app_type = models.ApplicationType.query.get(data['application_type_id'])
        if app_type:
            application.application_type = app_type.code
    
    # Update application_type if provided (legacy) — validate against actual ApplicationType codes
    if 'application_type' in data and 'application_type_id' not in data:
        app_type = models.ApplicationType.query.filter_by(code=data['application_type'], is_active=True).first()
        if not app_type:
            return jsonify({'error': f'Invalid application_type: "{data["application_type"]}" does not match any active ApplicationType code'}), 400
        application.application_type = data['application_type']
    
    # Update status
    if 'status' in data:
        valid_statuses = ['draft', 'completed', 'submitted']
        if data['status'] not in valid_statuses:
            return jsonify({'error': f'Invalid status. Must be one of: {", ".join(valid_statuses)}'}), 400
        application.status = data['status']
        
        # Set submitted_at when status changes to submitted
        if data['status'] == 'submitted' and not application.submitted_at:
            application.submitted_at = datetime.utcnow()
    
    application.updated_at = datetime.utcnow()
    db.session.commit()
    
    return jsonify(application.to_dict(include_form_data=True))


@api_bp.route('/commercial-applications/<int:id>', methods=['DELETE'])
def delete_commercial_application(id):
    """Delete a commercial application."""
    err = require_auth()
    if err:
        return err
    application = models.CommercialApplication.query.get_or_404(id)
    
    db.session.delete(application)
    db.session.commit()
    
    return '', 204


@api_bp.route('/commercial-applications/<int:id>/duplicate', methods=['POST'])
def duplicate_commercial_application(id):
    """Create a copy of an existing application."""
    err = require_auth()
    if err:
        return err
    original = models.CommercialApplication.query.get_or_404(id)
    
    # Create new application with copied data
    duplicate = models.CommercialApplication(
        client_customer_code=original.client_customer_code,
        application_type=original.application_type,
        application_type_id=original.application_type_id,
        form_data=original.form_data.copy() if original.form_data else {},
        created_by=request.get_json().get('created_by') if request.get_json() else None,
        status='draft',
    )
    
    db.session.add(duplicate)
    db.session.commit()
    
    return jsonify(duplicate.to_dict(include_form_data=True)), 201


@api_bp.route('/commercial-applications/<int:id>/debug-fields', methods=['GET'])
def debug_commercial_application_fields(id):
    """Return form_data structure and built replacements — for debugging missing fields."""
    err = require_auth()
    if err:
        return err
    from app.services.document_generator import CommercialApplicationGenerator
    application = models.CommercialApplication.query.get_or_404(id)
    generator = CommercialApplicationGenerator()
    replacements = generator._build_replacements_from_database(
        application.application_type_id, application.form_data or {}
    )
    return jsonify({
        'form_data': application.form_data,
        'replacements': replacements,
        'replacement_count': len(replacements),
    })


@api_bp.route('/commercial-applications/<int:id>/generate', methods=['POST'])
def generate_commercial_application_document(id):
    """Generate a filled Word document from the application data."""
    err = require_auth()
    if err:
        return err
    from app.services.document_generator import CommercialApplicationGenerator
    
    application = models.CommercialApplication.query.get_or_404(id)
    
    try:
        # Get username from request if provided
        data = request.get_json() or {}
        uploaded_by = data.get('uploaded_by', 'system')
        
        generator = CommercialApplicationGenerator()
        output_path, document = generator.generate(application, uploaded_by=uploaded_by)
        
        # Update the application updated timestamp
        application.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({
            'success': True,
            'document_path': output_path,
            'document': document.to_dict(include_metadata=True),
            'message': 'Document generated successfully'
        })
    except Exception as e:
        db.session.rollback()
        tb = traceback.format_exc()

        # Write full traceback to a file next to where the generated doc would live
        error_log_path = None
        try:
            base_dir = Path(__file__).parent.parent.parent  # project root
            error_dir = base_dir / 'docs' / 'clientdocuments' / str(application.client_customer_code)
            error_dir.mkdir(parents=True, exist_ok=True)
            ts = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
            error_file = error_dir / f'generate_error_app{application.id}_{ts}.txt'
            error_file.write_text(
                f"Application ID : {application.id}\n"
                f"Client         : {application.client_customer_code}\n"
                f"Timestamp      : {ts}\n"
                f"Error          : {e}\n\n"
                f"Traceback:\n{tb}"
            )
            error_log_path = str(error_file.relative_to(base_dir))
        except Exception:
            pass  # don't let error logging itself cause a failure

        return jsonify({
            'success': False,
            'error': str(e),
            'error_log': error_log_path,
        }), 500


@api_bp.route('/accounts/<customer_code>/commercial-applications', methods=['GET'])
def get_client_commercial_applications(customer_code):
    """Get all commercial applications for a specific client."""
    err = require_auth()
    if err:
        return err
    # Verify client exists
    client = models.Account.query.get_or_404(customer_code)
    
    applications = models.CommercialApplication.query.filter_by(
        client_customer_code=customer_code
    ).order_by(models.CommercialApplication.updated_at.desc()).all()
    
    return jsonify({
        'data': [app.to_dict(include_form_data=False) for app in applications],
        'total': len(applications)
    })


@api_bp.route('/commercial-applications/<int:id>/download', methods=['GET'])
def download_commercial_application_document(id):
    """Download the generated document for a commercial application."""
    err = require_auth()
    if err:
        return err
    from flask import send_file
    from pathlib import Path
    
    application = models.CommercialApplication.query.get_or_404(id)
    
    if not application.generated_document_id:
        return jsonify({'error': 'No document has been generated for this application'}), 404
    
    # Get the document record
    document = models.Document.query.get(application.generated_document_id)
    if not document:
        return jsonify({'error': 'Document record not found'}), 404
    
    # Construct full path to file
    base_dir = Path(__file__).parent.parent.parent
    file_path = base_dir / document.file_path
    
    if not file_path.exists():
        return jsonify({'error': 'Document file not found on disk'}), 404
    
    # Send file
    return send_file(
        str(file_path),
        as_attachment=True,
        download_name=document.filename,
        mimetype=document.mime_type
    )

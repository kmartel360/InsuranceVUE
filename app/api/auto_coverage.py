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


@api_bp.route('/auto-coverages/<int:id>', methods=['GET'])
@other_responses({404: 'Auto coverage not found'})
def get_auto_coverage(id):
    """Get a specific auto coverage by ID."""
    coverage = models.AutoCoverage.query.get_or_404(id)
    return jsonify(auto_coverage_schema.dump(coverage))


@api_bp.route('/policies/<int:policy_id>/auto-coverage', methods=['GET'])
@other_responses({404: 'Policy not found'})
def get_policy_auto_coverage(policy_id):
    """Get auto coverage for a specific policy."""
    models.Policy.query.get_or_404(policy_id)
    coverage = models.AutoCoverage.query.filter_by(policy_id=policy_id).first()
    if coverage:
        return jsonify(auto_coverage_schema.dump(coverage))
    return jsonify({})


@api_bp.route('/policies/<int:policy_id>/auto-coverage', methods=['POST', 'PUT'])
@other_responses({404: 'Policy not found', 400: 'Invalid request data'})
def create_or_update_auto_coverage(policy_id):
    """Create or update auto coverage for a policy."""
    models.Policy.query.get_or_404(policy_id)

    data = request.get_json() or {}
    if not data:
        return jsonify({'error': 'No data provided'}), 400

    current_app.logger.debug(f"[Auto Coverage] Received data keys: {list(data.keys())}")

    coverage = models.AutoCoverage.query.filter_by(policy_id=policy_id).first()
    if not coverage:
        coverage = models.AutoCoverage(policy_id=policy_id)
        db.session.add(coverage)
        current_app.logger.info(f"[Auto Coverage] Creating new coverage for policy {policy_id}")
    else:
        current_app.logger.info(f"[Auto Coverage] Updating existing coverage {coverage.id} for policy {policy_id}")

    try:
        auto_coverage_schema.load(data, instance=coverage, partial=True)
    except ValidationError as err:
        return jsonify({'error': 'Validation error', 'details': err.messages}), 422

    # Handle fields not tracked by schema (legacy/extra JSON columns)
    for field_name in ('coverages', 'endorsements'):
        if field_name in data:
            setattr(coverage, field_name, data.get(field_name))

    try:
        db.session.commit()
        return jsonify(auto_coverage_schema.dump(coverage))
    except Exception as e:
        db.session.rollback()
        current_app.logger.exception(f"[Auto Coverage] Failed to save coverage for policy {policy_id}: {e}")
        return jsonify({'error': 'Failed to save auto coverage', 'details': str(e)}), 500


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


@api_bp.route('/auto-coverage/extract-pdf', methods=['POST'])
@other_responses({400: 'Invalid file or extraction failed'})
def extract_auto_coverage_from_pdf():
    """
    Extract auto coverage details from uploaded PDF document.
    
    Accepts a PDF file (declarations page, coverage schedule, etc.) and extracts:
    - Driver information (name, DOB, license)
    - Vehicle details (VIN, year, make, model)
    - Coverage details (liability, collision, comprehensive, etc.)
    - Endorsements (OPCF forms)
    
    Returns structured JSON data ready to populate auto coverage form.
    """
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
    
    file = request.files['file']
    
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    if not file.filename.lower().endswith('.pdf'):
        return jsonify({'error': 'File must be a PDF'}), 400
    
    try:
        # Save uploaded file to temporary location
        with tempfile.NamedTemporaryFile(mode='wb', suffix='.pdf', delete=False) as temp_file:
            temp_path = temp_file.name
            file.save(temp_path)
        
        # Extract data from PDF using the Applied Systems parser (pdfplumber-based, no OCR needed)
        from app.services.applied_systems_auto_extractor import AppliedSystemsExtractor
        extractor = AppliedSystemsExtractor(temp_path)
        extracted_data = extractor.extract_all()
        current_app.logger.info(
            f"[PDF Extract] Applied Systems parser: "
            f"{len(extracted_data.get('vehicles', []))} vehicle(s), "
            f"{len(extracted_data.get('drivers', []))} driver(s)"
        )
        # Log raw page text to help debug extraction issues
        for i, page_text in enumerate(extracted_data.get('metadata', {}).get('pages_text', []), 1):
            current_app.logger.debug(f"[PDF Extract] Page {i} text:\n{page_text[:2000]}")
        
        # Clean up temp file
        os.remove(temp_path)
        
        # Strip raw page text from metadata (too large for response) but keep for logs
        pages_text = extracted_data.get('metadata', {}).pop('pages_text', [])

        current_app.logger.info(f"[PDF Extract] Successfully extracted data from {file.filename}")
        current_app.logger.debug(f"[PDF Extract] Found {len(extracted_data.get('drivers', []))} drivers, "
                                f"{len(extracted_data.get('vehicles', []))} vehicles")

        return jsonify({
            'success': True,
            'data': extracted_data,
            'message': f'Extracted {len(extracted_data.get("drivers", []))} driver(s) and '
                       f'{len(extracted_data.get("vehicles", []))} vehicle(s)',
            'debug': {
                'pages': [
                    {'page': i + 1, 'chars': len(t), 'text': t[:3000]}
                    for i, t in enumerate(pages_text)
                ]
            },
        })
        
    except Exception as e:
        # Clean up temp file on error
        if 'temp_path' in locals() and os.path.exists(temp_path):
            os.remove(temp_path)
        
        current_app.logger.exception(f"[PDF Extract] Failed to extract from PDF: {e}")
        return jsonify({
            'error': 'Failed to extract data from PDF',
            'details': str(e)
        }), 500


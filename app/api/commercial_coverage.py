"""
Commercial Coverage API - Manage commercial insurance coverages
"""
from flask import jsonify, request, current_app
from apifairy import other_responses
from marshmallow import ValidationError
from sqlalchemy.orm.attributes import flag_modified
from app.extensions import db
from app.utils.pagination import paginate
from app.api.schemas import CommercialCoverageSchema
from . import api_bp
import models

# JSON columns that need explicit flag_modified so SQLAlchemy tracks mutations
_JSON_COLUMNS = (
    'liability_data', 'property_data', 'additional_coverages',
    'custom_coverages', 'automobile_liability_data',
)

_schema = CommercialCoverageSchema()


def _normalize_custom_coverages(incoming):
    """Coerce the 'checked' flag on each custom coverage item to a real bool."""
    if not isinstance(incoming, dict):
        return incoming
    covers = incoming.get("coverages", []) or []
    normalized = []
    for c in covers:
        if not isinstance(c, dict):
            continue
        chk = c.get("checked", False)
        if isinstance(chk, str):
            chk_bool = chk.strip().lower() in ("true", "1", "yes", "on")
        else:
            chk_bool = bool(chk)
        normalized.append({**c, "checked": chk_bool})
    return {"coverages": normalized}


def _resolve_insurance_company(coverage, data, policy):
    """Resolve insurance_company_id from either an FK or a name string."""
    if "insurance_company_id" in data and data["insurance_company_id"]:
        coverage.insurance_company_id = data["insurance_company_id"]
    elif "insurance_company" in data:
        company_name = (data["insurance_company"] or "").strip()
        if company_name:
            existing = models.InsuranceCompany.query.filter_by(name=company_name).first()
            if existing:
                coverage.insurance_company_id = existing.id
        elif policy.insurance_company_id:
            coverage.insurance_company_id = policy.insurance_company_id


@api_bp.route('/commercial-coverages/<int:id>', methods=['GET'])
@other_responses({404: 'Commercial coverage not found'})
def get_commercial_coverage(id):
    """Get a specific commercial coverage by ID"""
    coverage = models.CommercialCoverage.query.get_or_404(id)
    return jsonify(_schema.dump(coverage))


@api_bp.route('/policies/<int:policy_id>/commercial-coverage', methods=['GET'])
@other_responses({404: 'Policy not found'})
def get_policy_commercial_coverage(policy_id):
    """Get commercial coverage for a specific policy"""
    models.Policy.query.get_or_404(policy_id)
    coverage = models.CommercialCoverage.query.filter_by(policy_id=policy_id).first()
    return jsonify(_schema.dump(coverage) if coverage else {})


@api_bp.route('/policies/<int:policy_id>/commercial-coverage', methods=['POST', 'PUT'])
@other_responses({404: 'Policy not found', 400: 'Invalid request data'})
def create_or_update_commercial_coverage(policy_id):
    """Create or update commercial coverage for a policy"""
    policy = models.Policy.query.get_or_404(policy_id)

    data = request.get_json() or {}
    if not data:
        return jsonify({'error': 'No data provided'}), 400

    current_app.logger.debug(f"[Commercial Coverage] Received data keys: {list(data.keys())}")

    # Find or create the coverage instance
    coverage = models.CommercialCoverage.query.filter_by(policy_id=policy_id).first()
    is_new = coverage is None
    if is_new:
        coverage = models.CommercialCoverage(policy_id=policy_id)
        db.session.add(coverage)
        current_app.logger.info(f"[Commercial Coverage] Creating new coverage for policy {policy_id}")
    else:
        current_app.logger.info(f"[Commercial Coverage] Updating existing coverage {coverage.id} for policy {policy_id}")

    # Let Marshmallow handle field assignment (partial=True → only sent fields updated)
    try:
        # Exclude fields handled by custom logic below
        load_data = {k: v for k, v in data.items()
                     if k not in ('id', 'created_at', 'updated_at',
                                  'insurance_company', 'custom_coverages')}
        _schema.load(load_data, instance=coverage, partial=True)
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 400

    # Custom logic: normalize custom_coverages boolean flags
    if "custom_coverages" in data:
        try:
            coverage.custom_coverages = _normalize_custom_coverages(data["custom_coverages"] or {})
        except Exception as e:
            current_app.logger.exception(f"[Commercial Coverage] Failed to normalize custom_coverages: {e}")
            return jsonify({"error": "Invalid custom_coverages format"}), 400

    # Custom logic: resolve insurance company by name or FK
    _resolve_insurance_company(coverage, data, policy)

    # Explicitly flag JSON columns as modified so SQLAlchemy detects in-place changes
    for col in _JSON_COLUMNS:
        if col in data:
            flag_modified(coverage, col)

    try:
        db.session.commit()
        current_app.logger.info(f"[Commercial Coverage] Successfully saved coverage {coverage.id} for policy {policy_id}")
        return jsonify(_schema.dump(coverage))
    except Exception as e:
        db.session.rollback()
        current_app.logger.exception(f"[Commercial Coverage] Failed to save coverage for policy {policy_id}: {e}")
        return jsonify({"error": "Failed to save commercial coverage", "details": str(e)}), 500


@api_bp.route('/policies/<int:policy_id>/commercial-coverage', methods=['DELETE'])
@other_responses({404: 'Policy or coverage not found'})
def delete_commercial_coverage(policy_id):
    """Delete commercial coverage for a policy"""
    models.Policy.query.get_or_404(policy_id)
    coverage = models.CommercialCoverage.query.filter_by(policy_id=policy_id).first()

    if not coverage:
        return jsonify({"error": "Coverage not found", "policy_id": policy_id}), 404

    try:
        db.session.delete(coverage)
        db.session.commit()
        return jsonify({"message": "Coverage deleted successfully", "policy_id": policy_id}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "Failed to delete coverage", "details": str(e)}), 500


@api_bp.route('/commercial-coverages', methods=['GET'])
def list_commercial_coverages():
    """List all commercial coverages with optional filtering and pagination"""
    policy_id = request.args.get('policy_id', type=int)
    query = models.CommercialCoverage.query
    if policy_id:
        query = query.filter_by(policy_id=policy_id)

    use_pagination = request.args.get('page') is not None or request.args.get('limit') is not None
    if use_pagination:
        pagination_result = paginate(query)
        response_data = pagination_result.to_dict()
        response_data['data'] = _schema.dump(pagination_result.items, many=True)
        return jsonify(response_data)
    else:
        coverages = query.all()
        return jsonify({
            'data': _schema.dump(coverages, many=True),
            'total': len(coverages)
        })



@api_bp.route('/commercial-coverages/<int:id>', methods=['GET'])
@other_responses({404: 'Commercial coverage not found'})
def get_commercial_coverage(id):
    """Get a specific commercial coverage by ID"""
    coverage = models.CommercialCoverage.query.get_or_404(id)
    return jsonify(_serialize_coverage(coverage))


@api_bp.route('/policies/<int:policy_id>/commercial-coverage', methods=['GET'])
@other_responses({404: 'Policy not found'})
def get_policy_commercial_coverage(policy_id):
    """Get commercial coverage for a specific policy"""
    policy = models.Policy.query.get_or_404(policy_id)
    coverage = models.CommercialCoverage.query.filter_by(policy_id=policy_id).first()
    
    if coverage:
        return jsonify(_serialize_coverage(coverage))
    return jsonify({})


@api_bp.route('/policies/<int:policy_id>/commercial-coverage', methods=['POST', 'PUT'])
@other_responses({404: 'Policy not found', 400: 'Invalid request data'})
def create_or_update_commercial_coverage(policy_id):
    """Create or update commercial coverage for a policy"""
    policy = models.Policy.query.get_or_404(policy_id)
    
    data = request.get_json() or {}
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    current_app.logger.debug(f"[Commercial Coverage] Received data keys: {list(data.keys())}")
    
    # Find or create coverage
    coverage = models.CommercialCoverage.query.filter_by(policy_id=policy_id).first()
    if not coverage:
        coverage = models.CommercialCoverage(policy_id=policy_id)
        db.session.add(coverage)
        current_app.logger.info(f"[Commercial Coverage] Creating new coverage for policy {policy_id}")
    else:
        current_app.logger.info(f"[Commercial Coverage] Updating existing coverage {coverage.id} for policy {policy_id}")
    
    # Update JSON fields
    if "liability_data" in data:
        coverage.liability_data = data["liability_data"]
    
    if "property_data" in data:
        coverage.property_data = data["property_data"]
    
    if "additional_coverages" in data:
        coverage.additional_coverages = data["additional_coverages"]

    if "automobile_liability_data" in data:
        coverage.automobile_liability_data = data["automobile_liability_data"]
    
    if "custom_coverages" in data:
        # Normalize custom coverages to ensure checked is boolean
        incoming_custom = data["custom_coverages"] or {}
        try:
            if isinstance(incoming_custom, dict):
                covers = incoming_custom.get("coverages", []) or []
                normalized = []
                for c in covers:
                    if not isinstance(c, dict):
                        continue
                    chk = c.get("checked", False)
                    # Normalize truthy string/int values to boolean
                    if isinstance(chk, str):
                        chk_bool = chk.strip().lower() in ("true", "1", "yes", "on")
                    else:
                        chk_bool = bool(chk)
                    newc = dict(c)
                    newc["checked"] = chk_bool
                    normalized.append(newc)
                coverage.custom_coverages = {"coverages": normalized}
            else:
                coverage.custom_coverages = incoming_custom
        except Exception as e:
            current_app.logger.exception(f"[Commercial Coverage] Failed to normalize custom_coverages: {e}")
            return jsonify({"error": "Invalid custom_coverages format"}), 400
    
    # Update description_of_operations
    if "description_of_operations" in data:
        coverage.description_of_operations = data["description_of_operations"]
    
    # Update insurance company (FK or fallback)
    if "insurance_company_id" in data and data["insurance_company_id"]:
        coverage.insurance_company_id = data["insurance_company_id"]
    elif "insurance_company" in data:
        company_name = data["insurance_company"].strip() if data["insurance_company"] else ""
        if company_name:
            existing_company = models.InsuranceCompany.query.filter_by(name=company_name).first()
            if existing_company:
                coverage.insurance_company_id = existing_company.id
        else:
            # Fall back to policy's insurance company
            if policy.insurance_company_id:
                coverage.insurance_company_id = policy.insurance_company_id
    
    try:
        db.session.commit()
        current_app.logger.info(f"[Commercial Coverage] Successfully saved coverage {coverage.id} for policy {policy_id}")
        return jsonify(_serialize_coverage(coverage))
    except Exception as e:
        db.session.rollback()
        current_app.logger.exception(f"[Commercial Coverage] Failed to save coverage for policy {policy_id}: {e}")
        return jsonify({"error": "Failed to save commercial coverage", "details": str(e)}), 500


@api_bp.route('/policies/<int:policy_id>/commercial-coverage', methods=['DELETE'])
@other_responses({404: 'Policy or coverage not found'})
def delete_commercial_coverage(policy_id):
    """Delete commercial coverage for a policy"""
    policy = models.Policy.query.get_or_404(policy_id)
    coverage = models.CommercialCoverage.query.filter_by(policy_id=policy_id).first()
    
    if not coverage:
        return jsonify({"error": "Coverage not found", "policy_id": policy_id}), 404
    
    try:
        db.session.delete(coverage)
        db.session.commit()
        return jsonify({"message": "Coverage deleted successfully", "policy_id": policy_id}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "Failed to delete coverage", "details": str(e)}), 500


@api_bp.route('/commercial-coverages', methods=['GET'])
def list_commercial_coverages():
    """List all commercial coverages with optional filtering and pagination"""
    # Parse policy_id filter
    policy_id = request.args.get('policy_id', type=int)
    
    query = models.CommercialCoverage.query
    
    if policy_id:
        query = query.filter_by(policy_id=policy_id)
    
    # Check if pagination is requested
    use_pagination = request.args.get('page') is not None or request.args.get('limit') is not None
    
    if use_pagination:
        pagination_result = paginate(query)
        result = [_serialize_coverage(c) for c in pagination_result.items]
        response_data = pagination_result.to_dict()
        response_data['data'] = result
        return jsonify(response_data)
    else:
        coverages = query.all()
        return jsonify({
            'data': [_serialize_coverage(c) for c in coverages],
            'total': len(coverages)
        })


def _serialize_coverage(coverage):
    """Serialize a commercial coverage object to dict"""
    return {
        'id': coverage.id,
        'policy_id': coverage.policy_id,
        'liability_data': coverage.liability_data,
        'property_data': coverage.property_data,
        'additional_coverages': coverage.additional_coverages,
        'custom_coverages': coverage.custom_coverages,
        'automobile_liability_data': coverage.automobile_liability_data,
        'description_of_operations': coverage.description_of_operations,
        'insurance_company_id': coverage.insurance_company_id,
        'created_at': coverage.created_at.isoformat() if coverage.created_at else None,
        'updated_at': coverage.updated_at.isoformat() if coverage.updated_at else None,
    }

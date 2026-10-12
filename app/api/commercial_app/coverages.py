from flask import jsonify, request
from marshmallow import ValidationError
import logging
logger = logging.getLogger(__name__)

from app.extensions import db
from app.api.schemas import (
    FormComponentSchema,
    TemplateSectionSchema,
    TemplateSectionComponentsSchema,
    CoverageTypeSchema,
    CoverageTemplateSchema,
    FormComponentListSchema,
    TemplateSectionListSchema,
    CoverageTypeListSchema,
    CoverageTemplateListSchema,
)
import models
from app.api.commercial_app import commercial_app_bp


@commercial_app_bp.route('/coverages', methods=['GET'])
def list_coverages():
    """List all coverage types."""
    category = request.args.get('category')
    is_active = request.args.get('is_active')
    page = request.args.get('page', 1, type=int)
    limit = request.args.get('limit', 50, type=int)
    
    query = models.CoverageType.query
    
    if category:
        query = query.filter_by(category=category)
    
    if is_active is not None:
        query = query.filter_by(is_active=is_active.lower() == 'true')
    
    total = query.count()
    coverages = query.order_by(models.CoverageType.order_priority).offset((page - 1) * limit).limit(limit).all()
    
    schema = CoverageTypeListSchema()
    return jsonify(schema.dump({
        'coverages': coverages,
        'total': total,
        'page': page,
        'limit': limit
    }))


@commercial_app_bp.route('/coverages/<int:id>', methods=['GET'])
def get_coverage(id):
    """Get single coverage type by ID."""
    coverage = models.CoverageType.query.get_or_404(id)
    schema = CoverageTypeSchema()
    return jsonify(schema.dump(coverage))


@commercial_app_bp.route('/coverages', methods=['POST'])
def create_coverage():
    """Create new coverage type."""
    schema = CoverageTypeSchema()
    
    try:
        coverage = schema.load(request.get_json())
        db.session.add(coverage)
        db.session.commit()
        
        return jsonify(schema.dump(coverage)), 201
    
    except ValidationError as err:
        return jsonify({'errors': err.messages}), 400


@commercial_app_bp.route('/coverages/<int:id>', methods=['PUT'])
def update_coverage(id):
    """Update coverage type."""
    coverage = models.CoverageType.query.get_or_404(id)
    schema = CoverageTypeSchema()
    
    try:
        schema.load(request.get_json(), instance=coverage, partial=True)
        db.session.commit()
        
        return jsonify(schema.dump(coverage))
    
    except ValidationError as err:
        return jsonify({'errors': err.messages}), 400


@commercial_app_bp.route('/coverages/<int:id>', methods=['DELETE'])
def delete_coverage(id):
    """Soft delete coverage type."""
    coverage = models.CoverageType.query.get_or_404(id)
    coverage.is_active = False
    db.session.commit()
    
    return jsonify({'message': 'Coverage type deactivated successfully'})


# ============================================================================
# APPLICATION TYPES
# ============================================================================


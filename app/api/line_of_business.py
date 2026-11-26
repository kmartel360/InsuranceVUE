"""DEPRECATED(modernization): Legacy Flask line-of-business routes superseded by ``app/routers/catalog.py``.

Unregistered from ``app/api/__init__.py``. Safe to delete once catalog migration soak completes.
"""
from flask import request, jsonify
from apifairy import body, response, other_responses
from sqlalchemy.exc import IntegrityError
from app.extensions import db
from . import api_bp
from .schemas import LineOfBusinessSchema
import models

lob_schema = LineOfBusinessSchema()
lobs_schema = LineOfBusinessSchema(many=True)

# Backward-compat aliases
policy_type_schema = lob_schema
policy_types_schema = lobs_schema


def _validate_rewrite_form(form_id):
    if form_id is None:
        return None
    form = models.CoverageBuilderRewriteForm.query.filter_by(id=form_id).one_or_none()
    if form is None or form.published_version < 1:
        return jsonify({
            'error': 'Invalid rewrite form',
            'message': 'Choose a form with a published version.',
        }), 422
    return None


# ── GET all ──────────────────────────────────────────────────────────────────

@api_bp.route('/line-of-business', methods=['GET'], endpoint='get_lines_of_business')
@response(lobs_schema)
def get_lines_of_business():
    """Get all lines of business"""
    return models.LineOfBusiness.query.filter_by(is_active=True).all()


@api_bp.route('/policy-types', methods=['GET'], endpoint='get_policy_types')
@response(lobs_schema)
def get_policy_types():
    """Get all lines of business (legacy alias)"""
    return models.LineOfBusiness.query.filter_by(is_active=True).all()


# ── GET single ───────────────────────────────────────────────────────────────

@api_bp.route('/line-of-business/<int:id>', methods=['GET'], endpoint='get_line_of_business')
@response(lob_schema)
@other_responses({404: 'Line of business not found'})
def get_line_of_business(id):
    """Get a line of business by ID"""
    return models.LineOfBusiness.query.get_or_404(id)


@api_bp.route('/policy-types/<int:id>', methods=['GET'], endpoint='get_policy_type')
@response(lob_schema)
@other_responses({404: 'Line of business not found'})
def get_policy_type(id):
    """Get a line of business by ID (legacy alias)"""
    return models.LineOfBusiness.query.get_or_404(id)


# ── POST ─────────────────────────────────────────────────────────────────────

@api_bp.route('/line-of-business', methods=['POST'], endpoint='create_line_of_business')
@body(lob_schema)
@response(lob_schema, 201)
def create_line_of_business(lob):
    """Create a new line of business"""
    existing = models.LineOfBusiness.query.filter(
        db.func.lower(models.LineOfBusiness.name) == db.func.lower(lob.name)
    ).first()
    if existing:
        return jsonify({'error': 'Duplicate name', 'message': f'A line of business named "{lob.name}" already exists.'}), 409
    invalid_form = _validate_rewrite_form(lob.coverage_builder_rewrite_form_id)
    if invalid_form:
        return invalid_form
    db.session.add(lob)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({'error': 'Duplicate name', 'message': f'A line of business named "{lob.name}" already exists.'}), 409
    return lob


@api_bp.route('/policy-types', methods=['POST'], endpoint='create_policy_type')
@body(lob_schema)
@response(lob_schema, 201)
def create_policy_type(lob):
    """Create a new line of business (legacy alias)"""
    existing = models.LineOfBusiness.query.filter(
        db.func.lower(models.LineOfBusiness.name) == db.func.lower(lob.name)
    ).first()
    if existing:
        return jsonify({'error': 'Duplicate name', 'message': f'A line of business named "{lob.name}" already exists.'}), 409
    invalid_form = _validate_rewrite_form(lob.coverage_builder_rewrite_form_id)
    if invalid_form:
        return invalid_form
    db.session.add(lob)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({'error': 'Duplicate name', 'message': f'A line of business named "{lob.name}" already exists.'}), 409
    return lob


# ── PUT ──────────────────────────────────────────────────────────────────────

@api_bp.route('/line-of-business/<int:id>', methods=['PUT'], endpoint='update_line_of_business')
@response(lob_schema)
@other_responses({404: 'Line of business not found'})
def update_line_of_business(id):
    """Update a line of business"""
    existing = models.LineOfBusiness.query.get_or_404(id)
    data = request.get_json() or {}
    if 'coverage_builder_rewrite_form_id' in data:
        invalid_form = _validate_rewrite_form(data['coverage_builder_rewrite_form_id'])
        if invalid_form:
            return invalid_form
    for field in [
        'name', 'commission_rate', 'raw_lobs', 'is_active', 'business_segment',
        'coverage_type', 'coverage_template_id', 'coverage_builder_rewrite_form_id',
    ]:
        if field in data:
            setattr(existing, field, data[field])
    db.session.commit()
    return existing


@api_bp.route('/policy-types/<int:id>', methods=['PUT'], endpoint='update_policy_type')
@response(lob_schema)
@other_responses({404: 'Line of business not found'})
def update_policy_type(id):
    """Update a line of business (legacy alias)"""
    existing = models.LineOfBusiness.query.get_or_404(id)
    data = request.get_json() or {}
    if 'coverage_builder_rewrite_form_id' in data:
        invalid_form = _validate_rewrite_form(data['coverage_builder_rewrite_form_id'])
        if invalid_form:
            return invalid_form
    for field in [
        'name', 'commission_rate', 'raw_lobs', 'is_active', 'business_segment',
        'coverage_type', 'coverage_template_id', 'coverage_builder_rewrite_form_id',
    ]:
        if field in data:
            setattr(existing, field, data[field])
    db.session.commit()
    return existing


# ── DELETE ───────────────────────────────────────────────────────────────────

@api_bp.route('/line-of-business/<int:id>', methods=['DELETE'], endpoint='delete_line_of_business')
@other_responses({404: 'Line of business not found'})
def delete_line_of_business(id):
    """Delete a line of business"""
    lob = models.LineOfBusiness.query.get_or_404(id)
    db.session.delete(lob)
    db.session.commit()
    return '', 204


@api_bp.route('/policy-types/<int:id>', methods=['DELETE'], endpoint='delete_policy_type')
@other_responses({404: 'Line of business not found'})
def delete_policy_type(id):
    """Delete a line of business (legacy alias)"""
    lob = models.LineOfBusiness.query.get_or_404(id)
    db.session.delete(lob)
    db.session.commit()
    return '', 204

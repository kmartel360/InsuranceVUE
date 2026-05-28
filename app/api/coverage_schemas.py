"""
Dynamic Coverage Schema API
===========================
Endpoints for managing coverage schema definitions (admin) and
per-policy coverage records (per-policy data).

Routes:
  GET/POST         /api/coverage-schemas
  GET/PUT/DELETE   /api/coverage-schemas/<id>

  GET              /api/policies/<policy_id>/coverages
  GET/PUT          /api/policies/<policy_id>/coverages/<slug>
  DELETE           /api/policies/<policy_id>/coverages/<slug>
"""

from flask import jsonify, request, current_app
from marshmallow import ValidationError
from sqlalchemy.orm.attributes import flag_modified
from apifairy import other_responses

from app.extensions import db
from app.api import api_bp
from app.api.schemas import CoverageSchemaSchema, PolicyCoverageSchema
import models

_schema_schema = CoverageSchemaSchema()
_coverage_schema = PolicyCoverageSchema()


# ─────────────────────────────────────────────────────────────────────────────
# Coverage Schema CRUD (admin)
# ─────────────────────────────────────────────────────────────────────────────

@api_bp.route('/coverage-schemas', methods=['GET'])
def list_coverage_schemas():
    """List all coverage schema definitions."""
    active_only = request.args.get('active_only', 'false').lower() == 'true'
    query = models.CoverageSchema.query.order_by(
        models.CoverageSchema.sort_order,
        models.CoverageSchema.name,
    )
    if active_only:
        query = query.filter_by(is_active=True)
    schemas = query.all()
    return jsonify({'data': _schema_schema.dump(schemas, many=True), 'total': len(schemas)})


@api_bp.route('/coverage-schemas', methods=['POST'])
def create_coverage_schema():
    """Create a new coverage schema definition."""
    data = request.get_json() or {}
    try:
        schema_obj = _schema_schema.load(data)
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    # Ensure slug is unique
    if models.CoverageSchema.query.filter_by(slug=schema_obj.slug).first():
        return jsonify({'error': 'Slug already exists', 'slug': schema_obj.slug}), 409

    db.session.add(schema_obj)
    try:
        db.session.commit()
        return jsonify(_schema_schema.dump(schema_obj)), 201
    except Exception as e:
        db.session.rollback()
        current_app.logger.exception(f"[CoverageSchema] Failed to create: {e}")
        return jsonify({'error': 'Failed to create coverage schema', 'details': str(e)}), 500


@api_bp.route('/coverage-schemas/<int:schema_id>', methods=['GET'])
@other_responses({404: 'Schema not found'})
def get_coverage_schema(schema_id):
    """Get a single coverage schema definition."""
    schema_obj = models.CoverageSchema.query.get_or_404(schema_id)
    return jsonify(_schema_schema.dump(schema_obj))


@api_bp.route('/coverage-schemas/<int:schema_id>', methods=['PUT'])
@other_responses({404: 'Schema not found'})
def update_coverage_schema(schema_id):
    """Update a coverage schema definition."""
    schema_obj = models.CoverageSchema.query.get_or_404(schema_id)
    data = request.get_json() or {}

    # Prevent slug collision on rename
    new_slug = data.get('slug')
    if new_slug and new_slug != schema_obj.slug:
        if models.CoverageSchema.query.filter_by(slug=new_slug).first():
            return jsonify({'error': 'Slug already exists', 'slug': new_slug}), 409

    try:
        updated = _schema_schema.load(data, instance=schema_obj, partial=True)
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    if 'sections' in data:
        flag_modified(updated, 'sections')

    try:
        db.session.commit()
        return jsonify(_schema_schema.dump(updated))
    except Exception as e:
        db.session.rollback()
        current_app.logger.exception(f"[CoverageSchema] Failed to update {schema_id}: {e}")
        return jsonify({'error': 'Failed to update coverage schema', 'details': str(e)}), 500


@api_bp.route('/coverage-schemas/<int:schema_id>', methods=['DELETE'])
@other_responses({404: 'Schema not found'})
def delete_coverage_schema(schema_id):
    """Delete a coverage schema (only if no policy coverages reference it)."""
    schema_obj = models.CoverageSchema.query.get_or_404(schema_id)
    usage_count = models.PolicyCoverage.query.filter_by(coverage_schema_id=schema_id).count()
    if usage_count > 0:
        return jsonify({
            'error': 'Cannot delete schema with existing coverage records',
            'usage_count': usage_count,
        }), 409

    db.session.delete(schema_obj)
    try:
        db.session.commit()
        return jsonify({'message': 'Coverage schema deleted', 'id': schema_id})
    except Exception as e:
        db.session.rollback()
        current_app.logger.exception(f"[CoverageSchema] Failed to delete {schema_id}: {e}")
        return jsonify({'error': 'Failed to delete coverage schema', 'details': str(e)}), 500


# ─────────────────────────────────────────────────────────────────────────────
# Policy Coverage (per-policy data)
# ─────────────────────────────────────────────────────────────────────────────

@api_bp.route('/policies/<int:policy_id>/coverages', methods=['GET'])
@other_responses({404: 'Policy not found'})
def list_policy_coverages(policy_id):
    """List all coverage records for a policy."""
    models.Policy.query.get_or_404(policy_id)
    coverages = (
        models.PolicyCoverage.query
        .filter_by(policy_id=policy_id)
        .join(models.CoverageSchema)
        .order_by(models.CoverageSchema.sort_order, models.CoverageSchema.name)
        .all()
    )
    return jsonify({'data': _coverage_schema.dump(coverages, many=True), 'total': len(coverages)})


@api_bp.route('/policies/<int:policy_id>/coverages/<slug>', methods=['GET'])
@other_responses({404: 'Policy or schema not found'})
def get_policy_coverage(policy_id, slug):
    """Get a policy's coverage data for a specific schema slug."""
    models.Policy.query.get_or_404(policy_id)
    schema_obj = models.CoverageSchema.query.filter_by(slug=slug).first_or_404()
    coverage = models.PolicyCoverage.query.filter_by(
        policy_id=policy_id,
        coverage_schema_id=schema_obj.id,
    ).first()
    return jsonify(_coverage_schema.dump(coverage) if coverage else {})


@api_bp.route('/policies/<int:policy_id>/coverages/<slug>', methods=['PUT'])
@other_responses({404: 'Policy or schema not found'})
def upsert_policy_coverage(policy_id, slug):
    """Create or update a policy's coverage data for a specific schema slug."""
    models.Policy.query.get_or_404(policy_id)
    schema_obj = models.CoverageSchema.query.filter_by(slug=slug).first_or_404()

    data = request.get_json() or {}

    coverage = models.PolicyCoverage.query.filter_by(
        policy_id=policy_id,
        coverage_schema_id=schema_obj.id,
    ).first()

    is_new = coverage is None
    if is_new:
        coverage = models.PolicyCoverage(
            policy_id=policy_id,
            coverage_schema_id=schema_obj.id,
        )
        db.session.add(coverage)

    # Marshmallow handles field assignment; exclude computed/system fields
    load_data = {k: v for k, v in data.items()
                 if k not in ('id', 'created_at', 'updated_at', 'schema')}
    # Inject IDs so schema can validate them
    load_data['policy_id'] = policy_id
    load_data['coverage_schema_id'] = schema_obj.id

    try:
        _coverage_schema.load(load_data, instance=coverage, partial=True)
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    if 'form_data' in data:
        flag_modified(coverage, 'form_data')

    try:
        db.session.commit()
        current_app.logger.info(
            f"[PolicyCoverage] {'Created' if is_new else 'Updated'} "
            f"coverage '{slug}' for policy {policy_id}"
        )
        return jsonify(_coverage_schema.dump(coverage)), (201 if is_new else 200)
    except Exception as e:
        db.session.rollback()
        current_app.logger.exception(
            f"[PolicyCoverage] Failed to save '{slug}' for policy {policy_id}: {e}"
        )
        return jsonify({'error': 'Failed to save coverage', 'details': str(e)}), 500


@api_bp.route('/policies/<int:policy_id>/coverages/<slug>', methods=['DELETE'])
@other_responses({404: 'Policy or schema not found'})
def delete_policy_coverage(policy_id, slug):
    """Delete a policy's coverage record for a specific schema slug."""
    models.Policy.query.get_or_404(policy_id)
    schema_obj = models.CoverageSchema.query.filter_by(slug=slug).first_or_404()
    coverage = models.PolicyCoverage.query.filter_by(
        policy_id=policy_id,
        coverage_schema_id=schema_obj.id,
    ).first()

    if not coverage:
        return jsonify({'error': 'Coverage not found', 'policy_id': policy_id, 'slug': slug}), 404

    db.session.delete(coverage)
    try:
        db.session.commit()
        return jsonify({'message': 'Coverage deleted', 'policy_id': policy_id, 'slug': slug})
    except Exception as e:
        db.session.rollback()
        current_app.logger.exception(
            f"[PolicyCoverage] Failed to delete '{slug}' for policy {policy_id}: {e}"
        )
        return jsonify({'error': 'Failed to delete coverage', 'details': str(e)}), 500

"""Specialty tab catalog + attach/detach endpoints for Commercial Coverage v2.

A "specialty" TemplateSection (is_specialty=True) is an optional tab that is NOT
part of any CoverageTemplate's standard section_config — it is offered to the
user via an "Insert Specialty Step" picker on the Coverage page and, once
attached, persists its field data in CommercialPolicyCoverage.coverage_data (the
same flat blob every other section writes into).
"""
from flask import jsonify, request
from app.extensions import db
from app.api.commercial_coverage_v2 import commercial_coverage_v2_bp
import models


def _value_has_data(value) -> bool:
    """True if a field/section value counts as "filled in" — None, '', False and
    empty dicts/lists (recursively) don't count, so an untouched component reads as empty."""
    if value is None or value == "" or value is False:
        return False
    if isinstance(value, dict):
        return any(_value_has_data(v) for v in value.values())
    if isinstance(value, list):
        return any(_value_has_data(v) for v in value)
    return True


@commercial_coverage_v2_bp.route("/<int:coverage_id>/specialty-catalog", methods=["GET"])
def get_specialty_catalog(coverage_id):
    """List specialty TemplateSections not yet attached to this coverage."""
    c = models.CommercialPolicyCoverage.query.get_or_404(coverage_id)
    attached_ids = {s.get("step_id") for s in (c.attached_specialty_steps or [])}
    steps = (
        models.TemplateSection.query
        .filter_by(is_specialty=True, is_active=True)
        .order_by(models.TemplateSection.order_priority, models.TemplateSection.name)
        .all()
    )
    return jsonify({
        "success": True,
        "data": [
            {"id": s.id, "code": s.code, "name": s.name, "description": s.description, "icon": s.icon}
            for s in steps if s.id not in attached_ids
        ],
    })


@commercial_coverage_v2_bp.route("/<int:coverage_id>/specialty/<int:step_id>", methods=["POST"])
def attach_specialty_step(coverage_id, step_id):
    c = models.CommercialPolicyCoverage.query.get_or_404(coverage_id)
    step = models.TemplateSection.query.get_or_404(step_id)
    if not step.is_specialty:
        return jsonify({"success": False, "error": "Not a specialty step"}), 400

    attached = list(c.attached_specialty_steps or [])
    if not any(s.get("step_id") == step_id for s in attached):
        attached.append({"step_id": step_id, "name": step.name})
        c.attached_specialty_steps = attached

    db.session.commit()
    return jsonify({
        "success": True,
        "data": {
            "attached_specialty_steps": c.attached_specialty_steps,
        },
    }), 201


@commercial_coverage_v2_bp.route("/<int:coverage_id>/specialty/<int:step_id>", methods=["DELETE"])
def detach_specialty_step(coverage_id, step_id):
    c = models.CommercialPolicyCoverage.query.get_or_404(coverage_id)
    step = models.TemplateSection.query.get_or_404(step_id)

    data = c.coverage_data or {}
    component_codes = [fc.code for fc in step.form_components]
    if any(_value_has_data(data.get(code)) for code in component_codes):
        return jsonify({
            "success": False,
            "error": "Step has data",
            "message": "This specialty step still has information entered. Clear its fields before removing it.",
        }), 400

    c.attached_specialty_steps = [
        s for s in (c.attached_specialty_steps or []) if s.get("step_id") != step_id
    ]
    db.session.commit()
    return jsonify({
        "success": True,
        "data": {
            "attached_specialty_steps": c.attached_specialty_steps,
        },
    })

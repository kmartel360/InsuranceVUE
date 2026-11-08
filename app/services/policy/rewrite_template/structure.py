"""Freeze admin coverage templates for rewrite contracts and check their values.

Templates are edited live in the template builder, so a rewrite contract stores
the id of an immutable ``PolicyRewriteTemplateVersion`` instead of the live
template. Quotes follow the live template on every save; issued terms keep the
version they were saved against until an explicit template update.
"""

import hashlib
import json
from copy import deepcopy

import models
from app.extensions import db
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError

STRUCTURE_VERSION = 1
FORM_TYPES = {"form", "form_group", "textarea", "checkbox_group", "vueform"}
ROW_TYPES = {"repeater", "table"}
DISPLAY_FIELD_TYPES = {"label", "heading", "break", "divider", "vdivider", "calculated"}


def _component_entry(component, link):
    return {
        "id": component.id,
        "code": component.code,
        "name": component.name,
        "display_label": component.display_label,
        "description": component.description,
        "section_type": component.section_type,
        "is_required": bool(link.is_required) if link else False,
        "conditional_logic": deepcopy(link.conditional_logic) if link else None,
        "field_schema": deepcopy(component.field_schema or {}),
    }


def _step_entry(step, component_ids, *, specialty):
    links = {link.form_component_id: link for link in step.step_links}
    ordered = list(component_ids) or [link.form_component_id for link in step.step_links]
    found = {
        row.id: row
        for row in models.FormComponent.query.filter(models.FormComponent.id.in_(ordered)).all()
    } if ordered else {}
    return {
        "step_id": step.id,
        "name": step.name,
        "description": step.description,
        "specialty": specialty,
        "components": [
            _component_entry(found[component_id], links.get(component_id))
            for component_id in ordered
            if component_id in found and found[component_id].is_active is not False
        ],
    }


def specialty_catalogue():
    return [
        {"step_id": step.id, "name": step.name, "description": step.description}
        for step in models.TemplateSection.query.filter_by(is_specialty=True, is_active=True)
        .order_by(models.TemplateSection.name).all()
    ]


def specialty_step(step_id):
    step = models.TemplateSection.query.filter_by(
        id=step_id, is_specialty=True, is_active=True,
    ).one_or_none()
    if not step:
        raise PolicyRewriteQuoteError(f"Specialty step {step_id} is not available.", 422)
    return _step_entry(step, [], specialty=True)


def line_template(line):
    template_id = getattr(line, "coverage_template_id", None)
    template = models.CoverageTemplate.query.filter_by(
        id=template_id, is_active=True,
    ).one_or_none() if template_id else None
    if not template:
        raise PolicyRewriteQuoteError(
            f"The {line.name} line of business has no active coverage template assigned.", 422,
        )
    return template


def _unique(values):
    seen = []
    for value in values or ():
        if value not in seen:
            seen.append(value)
    return seen


def live_structure(line, specialty_step_ids=()):
    """Build the current structure of a line's template plus attached specialty steps."""
    template = line_template(line)
    configured = (template.section_config or {}).get("steps") or []
    step_ids = [row.get("step_id") for row in configured if row.get("step_id")]
    steps = {
        row.id: row
        for row in models.TemplateSection.query.filter(models.TemplateSection.id.in_(step_ids)).all()
    } if step_ids else {}
    standard = [
        _step_entry(steps[row["step_id"]], row.get("components") or [], specialty=False)
        for row in configured
        if row.get("step_id") in steps and steps[row["step_id"]].is_active is not False
    ]
    return {
        "schema_version": STRUCTURE_VERSION,
        "template": {"id": template.id, "code": template.code, "name": template.name},
        "steps": standard + specialty_steps(standard, specialty_step_ids),
    }


def specialty_steps(standard, specialty_step_ids):
    standard_ids = {step["step_id"] for step in standard}
    return [
        specialty_step(step_id)
        for step_id in _unique(specialty_step_ids)
        if step_id not in standard_ids
    ]


def freeze(structure):
    """Return the stored version for this exact structure, creating it once."""
    encoded = json.dumps(structure, sort_keys=True, separators=(",", ":"), default=str)
    digest = hashlib.sha256(encoded.encode()).hexdigest()
    version = models.PolicyRewriteTemplateVersion.query.filter_by(structure_hash=digest).one_or_none()
    if version:
        return version
    version = models.PolicyRewriteTemplateVersion(
        coverage_template_id=structure["template"]["id"],
        structure_hash=digest,
        structure=json.loads(encoded),
    )
    db.session.add(version)
    db.session.flush()
    return version


def version_structure(version_id):
    version = db.session.get(models.PolicyRewriteTemplateVersion, version_id) if version_id else None
    if not version:
        raise PolicyRewriteQuoteError("The saved coverage template version is missing.", 409)
    return version.structure


def components(structure):
    return [component for step in structure["steps"] for component in step["components"]]


def field_key(field):
    return field.get("key") or field.get("name") or ""


def input_fields(component):
    schema = component.get("field_schema") or {}
    if component["section_type"] in ROW_TYPES:
        fields = schema.get("columns") or schema.get("fields") or []
    else:
        fields = schema.get("fields") or []
    return [
        field for field in fields
        if isinstance(field, dict) and field_key(field) and field.get("type") not in DISPLAY_FIELD_TYPES
    ]


def _known_keys(component):
    return {field_key(field).split(".")[0] for field in input_fields(component)}


def prune_values(structure, values):
    """Keep only values for components and fields that exist in the structure."""
    result = {}
    for component in components(structure):
        code = component["code"]
        if code in result or code not in values or values[code] is None:
            continue
        value = values[code]
        keys = _known_keys(component)
        if component["section_type"] in ROW_TYPES:
            if not isinstance(value, list):
                raise PolicyRewriteQuoteError(f"{component['name']} must be a list of rows.", 422)
            rows = []
            for row in value:
                if not isinstance(row, dict):
                    raise PolicyRewriteQuoteError(f"Each {component['name']} row must be an object.", 422)
                rows.append({key: deepcopy(item) for key, item in row.items() if key in keys})
            result[code] = rows
        elif component["section_type"] in FORM_TYPES:
            if not isinstance(value, dict):
                raise PolicyRewriteQuoteError(f"{component['name']} must be an object.", 422)
            # Builder-designed (vueform) sections own their keys, so they are kept whole.
            result[code] = deepcopy(value) if component["section_type"] == "vueform" else {
                key: deepcopy(item) for key, item in value.items() if key in keys
            }
    return result


def _lookup(values, path):
    current = values
    for part in (path or "").split("."):
        if not isinstance(current, dict):
            return None
        current = current.get(part)
    return current


def _text(value):
    # Mirrors JavaScript String() for the values the template editor stores.
    if value is None:
        return "undefined"
    if value is True:
        return "true"
    if value is False:
        return "false"
    return str(value)


def _visible(field, values):
    rule = field.get("conditional")
    if not rule and isinstance(field.get("visible_if"), dict):
        rule = {"field": field["visible_if"].get("field"), "value": field["visible_if"].get("value")}
    if not isinstance(rule, dict):
        return True
    control = _lookup(values, rule.get("field"))
    operator = rule.get("operator") or "equals"
    if operator == "equals":
        return _text(control) == _text(rule.get("value"))
    if operator == "not_equals":
        return _text(control) != _text(rule.get("value"))
    if operator == "truthy":
        return bool(control) and control not in ("No", "no")
    if operator == "falsy":
        return not control or control in ("No", "no")
    return True


def _required(field, values):
    if field.get("required"):
        return True
    rule = field.get("required_if")
    if not isinstance(rule, dict):
        return False
    control = _lookup(values, rule.get("field"))
    operator = rule.get("operator") or "equals"
    if operator == "equals":
        return _text(control) == _text(rule.get("value"))
    if operator == "truthy":
        return bool(control) and control != "No"
    if operator == "falsy":
        return not control or control == "No"
    return False


def _empty(value):
    return value is None or value == [] or value == {} or (isinstance(value, str) and not value.strip())


def missing_required(structure, values):
    """List required template entries left blank, matching the editor's visibility rules."""
    warnings = []
    seen = set()
    for step in structure["steps"]:
        for component in step["components"]:
            if component["code"] in seen:
                continue
            seen.add(component["code"])
            label = f"{step['name']} › {component.get('display_label') or component['name']}"
            value = values.get(component["code"])
            fields = input_fields(component)
            if component["section_type"] in ROW_TYPES:
                rows = [row for row in value if isinstance(row, dict)] if isinstance(value, list) else []
                if component["is_required"] and not rows:
                    warnings.append(f"{label}: add at least one row.")
                    continue
                missing = []
                for field in fields:
                    name = field.get("label") or field_key(field)
                    if name not in missing and any(
                        _required(field, row) and _empty(row.get(field_key(field))) for row in rows
                    ):
                        missing.append(name)
            elif component["section_type"] in FORM_TYPES:
                data = value if isinstance(value, dict) else {}
                if component["is_required"] and all(_empty(item) for item in data.values()):
                    warnings.append(f"{label}: not completed.")
                    continue
                if component["section_type"] == "vueform":
                    continue
                missing = [
                    field.get("label") or field_key(field)
                    for field in fields
                    if _visible(field, data) and _required(field, data)
                    and _empty(_lookup(data, field_key(field)))
                ]
            else:
                continue
            if missing:
                warnings.append(f"{label}: {', '.join(missing)}.")
    return warnings

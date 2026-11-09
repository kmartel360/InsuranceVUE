"""Template adapter: lines whose coverages come from an admin-built coverage template.

The stored contract is::

    {schema_version, template_version_id, coverage_template_id,
     specialty_step_ids: [step_id], values: {component_code: dict | [row]}}

``template_version_id`` points at an immutable frozen structure, so issued terms
keep the questions they were answered against while the live template evolves.
"""

from copy import deepcopy

from marshmallow import EXCLUDE, Schema, ValidationError, fields

from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.services.policy.rewrite_template import structure as templates
from .base import ANNUAL_OR_CUSTOM, TEMPLATE_KEY, LineAdapter, register

CONTRACT_VERSION = 1


class TemplateContractInputSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    specialty_step_ids = fields.List(fields.Integer(strict=True), load_default=None, allow_none=True)
    values = fields.Dict(keys=fields.String(), load_default=dict)
    use_current_template = fields.Boolean(load_default=False)


def _load(contract):
    try:
        return TemplateContractInputSchema().load(contract or {})
    except ValidationError as error:
        raise PolicyRewriteQuoteError(f"Invalid coverage data: {error.messages}", 422) from error


def _stored(structure, values):
    version = templates.freeze(structure)
    return {
        "schema_version": CONTRACT_VERSION,
        "template_version_id": version.id,
        "coverage_template_id": structure["template"]["id"],
        "specialty_step_ids": [step["step_id"] for step in structure["steps"] if step["specialty"]],
        "values": templates.prune_values(structure, values),
    }


def _bind_line(line, contract):
    """Quotes always follow the line's live template; the result is frozen on save."""
    structure = templates.live_structure(line, contract.get("specialty_step_ids") or [])
    return _stored(structure, contract["values"])


def _validate(account, named_insureds, contract, for_review):
    if not isinstance(contract.get("values"), dict):
        raise PolicyRewriteQuoteError("The saved coverage data is invalid.", 409)
    templates.version_structure(contract.get("template_version_id"))
    if for_review and not named_insureds:
        raise PolicyRewriteQuoteError("At least one named insured is required to review this quote.")


def _prepare_change(account, named_insureds, baseline_contract, source_contract, submitted, line=None):
    """Keep the source term's frozen questions; add newly attached specialty steps live."""
    contract = _load(submitted)
    source_structure = templates.version_structure(source_contract.get("template_version_id"))
    requested = contract["specialty_step_ids"]
    if requested is None:
        requested = source_contract.get("specialty_step_ids") or []
    if contract["use_current_template"]:
        structure = templates.live_structure(line, requested)
    else:
        standard = [step for step in source_structure["steps"] if not step["specialty"]]
        frozen = {step["step_id"]: step for step in source_structure["steps"] if step["specialty"]}
        specialty = [frozen[step_id] for step_id in dict.fromkeys(requested) if step_id in frozen]
        specialty += templates.specialty_steps(
            standard, [step_id for step_id in requested if step_id not in frozen],
        )
        structure = {**source_structure, "steps": standard + specialty}
    stored = _stored(structure, contract["values"])
    _validate(account, named_insureds, stored, False)
    return stored


def _prepare_renewal(line, contract):
    """Renewals move to the current template and carry over answers that still apply."""
    available = {row["step_id"] for row in templates.specialty_catalogue()}
    specialty = [step_id for step_id in contract.get("specialty_step_ids") or [] if step_id in available]
    structure = templates.live_structure(line, specialty)
    return _stored(structure, contract.get("values") or {})


def _warnings(contract):
    try:
        structure = templates.version_structure(contract.get("template_version_id"))
    except PolicyRewriteQuoteError as error:
        return [str(error)]
    return templates.missing_required(structure, contract.get("values") or {})


def _document_context(contract):
    structure = templates.version_structure(contract.get("template_version_id"))
    return {
        "coverage_template": deepcopy(structure["template"]),
        "values": deepcopy(contract.get("values") or {}),
    }


_TEMPLATE_DEFINITIONS = (
    {"path": "contract.coverage_template.code", "label": "Coverage Template Code", "type": "string"},
    {"path": "contract.coverage_template.name", "label": "Coverage Template Name", "type": "string"},
)


def _structure_field_definitions(structure):
    definitions = [dict(definition) for definition in _TEMPLATE_DEFINITIONS]
    for component in templates.components(structure):
        prefix = f"contract.values.{component['code']}"
        if component["section_type"] in templates.ROW_TYPES:
            prefix += "[]"
        for field in templates.input_fields(component):
            key = templates.field_key(field)
            path = f"{prefix}.{key}"
            field_type = (field.get("type") or "text").lower()
            value_type = (
                "boolean" if field_type in {"checkbox", "toggle"}
                else "currency" if field_type in {"currency", "money"}
                else "number" if field_type in {"number", "integer"}
                else "date" if field_type == "date"
                else "string"
            )
            definitions.append({
                "path": path,
                "label": field.get("label") or key.replace("_", " ").title(),
                "type": value_type,
            })
    return definitions


def _document_field_definitions(contract):
    return _structure_field_definitions(
        templates.version_structure(contract.get("template_version_id")),
    )


def _line_field_definitions(line):
    """Coverage questions of the line's live template and every specialty step it can attach."""
    if line is None:
        return [dict(definition) for definition in _TEMPLATE_DEFINITIONS]
    specialty = [row["step_id"] for row in templates.specialty_catalogue()]
    return _structure_field_definitions(templates.live_structure(line, specialty))


TEMPLATE = register(LineAdapter(
    key=TEMPLATE_KEY,
    label="Coverage template",
    load_contract=_load,
    term_policy=lambda line, contract: ANNUAL_OR_CUSTOM,
    validate_contract=_validate,
    prepare_change=_prepare_change,
    bind_line=_bind_line,
    prepare_renewal=_prepare_renewal,
    contract_warnings=_warnings,
    owns_contract=lambda contract: "template_version_id" in contract,
    document_context=_document_context,
    document_field_definitions=_document_field_definitions,
    document_line_field_definitions=_line_field_definitions,
))

"""Coverage Builder Rewrite form-backed commercial policy contracts."""

from copy import deepcopy

from marshmallow import RAISE, Schema, ValidationError, fields, validate

from app.api.coverage_builder_rewrite_schemas import PROVINCES
from app.services import coverage_builder_rewrite_forms
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from .base import ANNUAL_OR_CUSTOM, LineAdapter, register
from .form_documents import build_form_documents


_ADDRESS_FIELDS = {
    "address1": 256,
    "address2": 256,
    "city": 128,
    "province": 2,
    "postal_code": 10,
}


class CoverageFormAddressSchema(Schema):
    class Meta:
        unknown = RAISE

    address1 = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=256))
    address2 = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=256))
    city = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=128))
    province = fields.String(
        allow_none=True,
        load_default=None,
        validate=[validate.Length(equal=2), validate.OneOf(PROVINCES)],
    )
    postal_code = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=10))


class CoverageFormLocationSchema(Schema):
    class Meta:
        unknown = RAISE

    location_id = fields.String(required=True, validate=validate.Length(equal=36))
    address = fields.Nested(CoverageFormAddressSchema, load_default=dict)
    answers = fields.Dict(keys=fields.String(), values=fields.Dict(), load_default=dict)
    locked_answers = fields.Dict(keys=fields.String(), values=fields.Dict(), load_default=dict)
    specialty_pages = fields.List(
        fields.String(validate=validate.Length(equal=36)),
        load_default=list,
    )


class CoverageFormContractSchema(Schema):
    class Meta:
        unknown = RAISE

    schema_version = fields.Integer(strict=True, load_default=1, validate=validate.Equal(1))
    form_id = fields.Integer(strict=True, allow_none=True, load_default=None)
    form_version = fields.Integer(strict=True, allow_none=True, load_default=None)
    policy_answers = fields.Dict(keys=fields.String(), values=fields.Dict(), load_default=dict)
    policy_locked_answers = fields.Dict(
        keys=fields.String(), values=fields.Dict(), load_default=dict
    )
    policy_specialty_pages = fields.List(
        fields.String(validate=validate.Length(equal=36)),
        load_default=list,
    )
    locations = fields.List(fields.Nested(CoverageFormLocationSchema), load_default=list)


def _load(contract):
    try:
        return CoverageFormContractSchema().load(contract or {})
    except ValidationError as error:
        raise PolicyRewriteQuoteError(
            f"Invalid Coverage Builder Rewrite contract: {error.messages}", 422
        ) from error


def _pinned_form(form_id, version):
    if not form_id or not version:
        raise PolicyRewriteQuoteError("The Coverage Builder Rewrite form is not pinned.", 409)
    form = coverage_builder_rewrite_forms.get_published_version(form_id, version)
    if form is None:
        raise PolicyRewriteQuoteError("The pinned Coverage Builder Rewrite form was not found.", 409)
    return form


def _placements(form):
    definition = form.definition
    regular = definition.get("pages") or []
    specialty = definition.get("specialty_pages") or []
    return regular, specialty


def _prune_answers(answers, allowed_ids):
    return {
        key: deepcopy(value)
        for key, value in answers.items()
        if key in allowed_ids and isinstance(value, dict)
    }


def _bind_form(form_id, form_version, contract, locked_source=None):
    pinned = _pinned_form(form_id, form_version)
    regular, specialty = _placements(pinned)
    policy_regular = {
        row["id"] for row in regular if row.get("scope", "policy") == "policy"
    }
    location_regular = {
        row["id"] for row in regular if row.get("scope", "policy") == "location"
    }
    policy_specialty = {
        row["id"] for row in specialty if row.get("scope", "policy") == "policy"
    }
    location_specialty = {
        row["id"] for row in specialty if row.get("scope", "policy") == "location"
    }
    result = {
        "schema_version": 1,
        "form_id": pinned.form_id,
        "form_version": pinned.number,
        "policy_answers": _prune_answers(
            contract.get("policy_answers") or {},
            policy_regular | policy_specialty,
        ),
        "policy_locked_answers": _prune_answers(
            (locked_source or {}).get("policy_locked_answers") or {},
            policy_regular | policy_specialty,
        ),
        "policy_specialty_pages": [
            item for item in dict.fromkeys(contract.get("policy_specialty_pages") or [])
            if item in policy_specialty
        ],
        "locations": [],
    }
    source_locations = {
        row.get("location_id"): row
        for row in (locked_source or {}).get("locations", [])
        if isinstance(row, dict)
    }
    for location in contract.get("locations") or []:
        source_location = source_locations.get(location["location_id"], {})
        result["locations"].append({
            "location_id": location["location_id"],
            "address": {
                key: (location.get("address") or {}).get(key)
                for key in _ADDRESS_FIELDS
            },
            "answers": _prune_answers(
                location.get("answers") or {},
                location_regular | location_specialty,
            ),
            "locked_answers": _prune_answers(
                source_location.get("locked_answers") or {},
                location_regular | location_specialty,
            ),
            "specialty_pages": [
                item for item in dict.fromkeys(location.get("specialty_pages") or [])
                if item in location_specialty
            ],
        })
    return result


def _bind_line(line, contract):
    form = getattr(line, "coverage_builder_rewrite_form", None)
    if form is None or form.published_version < 1:
        raise PolicyRewriteQuoteError(
            "Assign a published Coverage Builder Rewrite form to this line of business."
        )
    return _bind_form(form.id, form.published_version, contract)


def _validate(account, named_insureds, contract, for_review):
    pinned = _pinned_form(contract.get("form_id"), contract.get("form_version"))
    regular, specialty = _placements(pinned)
    policy_regular = {
        row["id"] for row in regular if row.get("scope", "policy") == "policy"
    }
    location_regular = {
        row["id"] for row in regular if row.get("scope", "policy") == "location"
    }
    policy_specialty = {
        row["id"] for row in specialty if row.get("scope", "policy") == "policy"
    }
    location_specialty = {
        row["id"] for row in specialty if row.get("scope", "policy") == "location"
    }
    if for_review and not named_insureds:
        raise PolicyRewriteQuoteError(
            "At least one named insured is required to review this commercial quote."
        )
    if not isinstance(contract.get("policy_answers"), dict):
        raise PolicyRewriteQuoteError("Policy-wide form answers are invalid.", 409)
    if not set(contract["policy_answers"]).issubset(policy_regular | policy_specialty):
        raise PolicyRewriteQuoteError("A policy answer does not belong to this pinned form.", 409)
    if not set(contract.get("policy_specialty_pages") or []).issubset(policy_specialty):
        raise PolicyRewriteQuoteError("A policy specialty page does not belong to this form.", 409)

    seen = set()
    for location in contract.get("locations") or []:
        location_id = location["location_id"]
        if location_id in seen:
            raise PolicyRewriteQuoteError("Location identifiers must be unique.", 422)
        seen.add(location_id)
        location_answers = location.get("answers") or {}
        if not isinstance(location_answers, dict):
            raise PolicyRewriteQuoteError("Location form answers are invalid.", 409)
        if not set(location_answers).issubset(location_regular | location_specialty):
            raise PolicyRewriteQuoteError(
                "A location answer does not belong to this pinned form.", 409
            )
        if not set(location.get("specialty_pages") or []).issubset(location_specialty):
            raise PolicyRewriteQuoteError(
                "A location specialty page does not belong to this form.", 409
            )


def _prepare_change(
    account, named_insureds, baseline_contract, source_contract, submitted, line=None,
):
    contract = _load(submitted)
    stored = _bind_form(
        source_contract.get("form_id"),
        source_contract.get("form_version"),
        contract,
        locked_source=source_contract,
    )
    _validate(account, named_insureds, stored, False)
    return stored


def _prepare_renewal(line, contract):
    return _bind_line(line, _load(contract))


def _document_context(contract):
    return build_form_documents(contract)[0]


def _freeze_locked_values(account, contract):
    from app.services.coverage_builder_rewrite_source import build_source_context

    pinned = _pinned_form(contract.get("form_id"), contract.get("form_version"))
    form = coverage_builder_rewrite_forms.serialize_policy_version(pinned)
    context = build_source_context(account.customer_code)
    if context is None:
        raise PolicyRewriteQuoteError("Account and member values could not be loaded.", 409)

    def freeze_scope(scope, answers_by_page):
        frozen_by_page = {}
        for page in [*form["pages"], *form["specialty_pages"]]:
            if page.get("scope", "policy") != scope:
                continue
            page_answers = answers_by_page.get(page["id"]) or {}
            frozen_by_block = {}
            for block in page.get("blocks") or []:
                block_answers = page_answers.get(block["id"]) or {}
                if not isinstance(block_answers, dict):
                    continue
                definition = block.get("definition") or {}
                fields_by_id = {}
                for section in definition.get("sections") or []:
                    for group in section.get("groups") or []:
                        group_fields = [
                            field for field in group.get("fields") or []
                            if isinstance(field, dict) and field.get("id")
                        ]
                        if group.get("kind", "fields") != "repeat":
                            fields_by_id.update({
                                field["id"]: field for field in group_fields
                            })
                            continue
                        group_id = group.get("id")
                        item_ids = block_answers.get(f"{group_id}:items", [])
                        if not isinstance(item_ids, list):
                            continue
                        local_ids = {field["id"] for field in group_fields}
                        for item_id in item_ids:
                            if not isinstance(item_id, str) or not item_id:
                                continue
                            for field in group_fields:
                                runtime_id = f"{item_id}:{field['id']}"
                                runtime_field = {**field, "id": runtime_id}
                                source = runtime_field.get("source")
                                if (
                                    isinstance(source, dict)
                                    and source.get("picker_field_id") in local_ids
                                ):
                                    runtime_field["source"] = {
                                        **source,
                                        "picker_field_id": (
                                            f"{item_id}:{source['picker_field_id']}"
                                        ),
                                    }
                                fields_by_id[runtime_id] = runtime_field
                frozen = {}
                for field in fields_by_id.values():
                    source = field.get("source")
                    if not isinstance(source, dict):
                        continue
                    value = None
                    if source.get("entity") == "account":
                        value = (
                            context["account"].get("address")
                            if source.get("attribute") == "address"
                            else context["account"].get(source.get("attribute"))
                        )
                    elif source.get("entity") == "member":
                        picker_id = source.get("picker_field_id")
                        member_id = block_answers.get(picker_id) if picker_id else None
                        picker = fields_by_id.get(picker_id)
                        if (
                            member_id is None
                            and picker
                            and picker.get("member_default") == "primary_insured"
                        ):
                            member_id = context.get("primary_insured_id")
                        if isinstance(member_id, bool) or not isinstance(member_id, int):
                            member_id = None
                        member = next(
                            (
                                row for row in context["members"]
                                if row["id"] == member_id
                            ),
                            None,
                        )
                        if member is not None:
                            value = (
                                member.get("addresses", {}).get(
                                    source.get("address_type") or "primary"
                                )
                                if source.get("attribute") == "address"
                                else member.get(source.get("attribute"))
                            )
                    field_id = field["id"]
                    if field.get("type") == "address":
                        frozen[field_id] = None
                        for part in _ADDRESS_FIELDS:
                            frozen[f"{field_id}:{part}"] = (
                                value.get(part) if isinstance(value, dict) else None
                            )
                    else:
                        frozen[field_id] = value if isinstance(value, str) else None
                if frozen:
                    frozen_by_block[block["id"]] = frozen
            if frozen_by_block:
                frozen_by_page[page["id"]] = frozen_by_block
        return frozen_by_page

    result = deepcopy(contract)
    result["policy_locked_answers"] = freeze_scope(
        "policy", result.get("policy_answers") or {}
    )
    for location in result.get("locations") or []:
        location["locked_answers"] = freeze_scope(
            "location", location.get("answers") or {}
        )
    return result


FORM = register(LineAdapter(
    key="form",
    label="Coverage Builder Rewrite form",
    load_contract=_load,
    term_policy=lambda line, contract: ANNUAL_OR_CUSTOM,
    validate_contract=_validate,
    prepare_change=_prepare_change,
    list_identities={"locations": "location_id"},
    bind_line=_bind_line,
    prepare_renewal=_prepare_renewal,
    freeze_locked_values=_freeze_locked_values,
    owns_contract=lambda contract: "form_version" in contract,
    document_context=_document_context,
    document_field_definitions=lambda contract: build_form_documents(contract)[1],
))

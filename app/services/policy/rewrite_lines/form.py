"""Coverage Builder Rewrite form-backed commercial policy contracts."""

from copy import deepcopy
from typing import Any

from pydantic import Field, StrictInt, StrictStr, field_validator

from app.schemas.coverage_builder_rewrite_definitions import (
    MAX_REPEAT_ITEMS,
    ProvinceCode,
    StrictSchemaVersionOne,
    UuidStr,
)
from app.services import coverage_builder_rewrite_forms
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.validation import DomainValidationError, StrictModel, validate_payload
from .base import ANNUAL_OR_CUSTOM, LineAdapter, register
from .form_documents import build_form_documents


_ADDRESS_FIELDS = {
    "address1": 256,
    "address2": 256,
    "city": 128,
    "province": 2,
    "postal_code": 10,
}


class CoverageFormAddressModel(StrictModel):
    address1: StrictStr | None = Field(default=None, max_length=256)
    address2: StrictStr | None = Field(default=None, max_length=256)
    city: StrictStr | None = Field(default=None, max_length=128)
    province: ProvinceCode | None = None
    postal_code: StrictStr | None = Field(default=None, max_length=10)


_MAX_FORM_PAGES = 200
_MAX_BLOCKS_PER_PAGE = 100
_MAX_KEYS_PER_BLOCK = 500
_MAX_ANSWER_DEPTH = 4
_MAX_ANSWER_STR_LEN = 20_000
_MAX_ANSWER_LIST_LEN = 200


def _validate_answer_value(value: Any, depth: int = 0) -> None:
    if depth > _MAX_ANSWER_DEPTH:
        raise ValueError("Form answer nesting exceeds maximum supported depth.")
    if value is None or isinstance(value, (bool, int, float)):
        return
    if isinstance(value, str):
        if len(value) > _MAX_ANSWER_STR_LEN:
            raise ValueError("Form answer string exceeds maximum length.")
        return
    if isinstance(value, list):
        if len(value) > _MAX_ANSWER_LIST_LEN:
            raise ValueError("Form answer list exceeds maximum length.")
        for item in value:
            _validate_answer_value(item, depth + 1)
        return
    if isinstance(value, dict):
        if len(value) > _MAX_KEYS_PER_BLOCK:
            raise ValueError("Form answer object exceeds maximum key count.")
        for k, v in value.items():
            if not isinstance(k, str) or len(k) > 256:
                raise ValueError("Form answer key must be a valid string.")
            _validate_answer_value(v, depth + 1)
        return
    raise ValueError("Unsupported form answer value type.")


def _validate_answers_map(answers: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    if len(answers) > _MAX_FORM_PAGES:
        raise ValueError("Form answers exceed maximum page count.")
    for page_id, page_blocks in answers.items():
        if len(page_id) > 128 or not isinstance(page_blocks, dict):
            raise ValueError("Each page answer entry must be an object.")
        if len(page_blocks) > _MAX_BLOCKS_PER_PAGE:
            raise ValueError("Page answers exceed maximum block count.")
        for block_id, block_answers in page_blocks.items():
            if not isinstance(block_id, str) or len(block_id) > 128 or not isinstance(block_answers, dict):
                raise ValueError("Each block answer entry must be an object.")
            if len(block_answers) > _MAX_KEYS_PER_BLOCK:
                raise ValueError("Block answers exceed maximum field count.")
            for field_key, field_val in block_answers.items():
                if not isinstance(field_key, str) or len(field_key) > 256:
                    raise ValueError("Field answer key must be a valid string.")
                if field_key.endswith(":items"):
                    if not isinstance(field_val, list) or len(field_val) > MAX_REPEAT_ITEMS:
                        raise ValueError(
                            f"Repeat group items must be a list of at most {MAX_REPEAT_ITEMS} IDs."
                        )
                    if any(not isinstance(item, str) or not item or len(item) > 128 for item in field_val):
                        raise ValueError("Repeat group item IDs must be non-empty strings.")
                else:
                    _validate_answer_value(field_val, 0)
    return answers


class CoverageFormLocationModel(StrictModel):
    location_id: UuidStr
    address: CoverageFormAddressModel = Field(default_factory=CoverageFormAddressModel)
    answers: dict[StrictStr, dict[str, Any]] = Field(default_factory=dict)
    locked_answers: dict[StrictStr, dict[str, Any]] = Field(default_factory=dict)
    specialty_pages: list[UuidStr] = Field(default_factory=list, max_length=50)

    @field_validator("answers", "locked_answers")
    @classmethod
    def _validate_location_answers(
        cls, value: dict[str, dict[str, Any]]
    ) -> dict[str, dict[str, Any]]:
        return _validate_answers_map(value)

    @field_validator("specialty_pages")
    @classmethod
    def _dedupe_specialty_pages(cls, value: list[str]) -> list[str]:
        return list(dict.fromkeys(value))


class CoverageFormContractModel(StrictModel):
    schema_version: StrictSchemaVersionOne = 1
    form_id: StrictInt | None = None
    form_version: StrictInt | None = None
    policy_answers: dict[StrictStr, dict[str, Any]] = Field(default_factory=dict)
    policy_locked_answers: dict[StrictStr, dict[str, Any]] = Field(default_factory=dict)
    policy_specialty_pages: list[UuidStr] = Field(default_factory=list, max_length=50)
    locations: list[CoverageFormLocationModel] = Field(default_factory=list, max_length=100)

    @field_validator("policy_answers", "policy_locked_answers")
    @classmethod
    def _validate_policy_answers(
        cls, value: dict[str, dict[str, Any]]
    ) -> dict[str, dict[str, Any]]:
        return _validate_answers_map(value)

    @field_validator("policy_specialty_pages")
    @classmethod
    def _dedupe_policy_specialty_pages(cls, value: list[str]) -> list[str]:
        return list(dict.fromkeys(value))


def _load(contract):
    try:
        return validate_payload(CoverageFormContractModel, contract or {}).model_dump()
    except DomainValidationError as error:
        raise PolicyRewriteQuoteError(
            f"Invalid Coverage Builder Rewrite contract: {error.details}", 422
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
    # Keep existing pinned drafts on their created (form_id, form_version) so publishing
    # a newer version or detaching the form from the line never silently discards answers.
    if contract.get("form_id") and contract.get("form_version"):
        return _bind_form(contract["form_id"], contract["form_version"], contract)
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
    loaded = _load(contract)
    form = getattr(line, "coverage_builder_rewrite_form", None)
    if form is not None and (form.published_version or 0) >= 1:
        return _bind_form(form.id, form.published_version, loaded)
    if loaded.get("form_id") and loaded.get("form_version"):
        return _bind_form(loaded["form_id"], loaded["form_version"], loaded)
    raise PolicyRewriteQuoteError(
        "Assign a published Coverage Builder Rewrite form to this line of business."
    )


def _contract_warnings(contract):
    """Non-blocking advisories for blank required fields on active form pages."""
    warnings = []
    if not isinstance(contract, dict) or not contract.get("form_id") or not contract.get("form_version"):
        return warnings
    pinned = coverage_builder_rewrite_forms.get_published_version(
        contract.get("form_id"), contract.get("form_version")
    )
    if pinned is None:
        return warnings
    try:
        form = coverage_builder_rewrite_forms.serialize_policy_version(pinned)
    except Exception:
        return warnings

    def check_scope(scope, answers_by_page, locked_by_page, selected_specialty, prefix):
        for page in [*form["pages"], *form["specialty_pages"]]:
            if page.get("scope", "policy") != scope:
                continue
            if page["kind"] == "specialty" and page["id"] not in selected_specialty:
                continue
            page_answers = answers_by_page.get(page["id"]) or {}
            page_locked = locked_by_page.get(page["id"]) or {}
            for block in page.get("blocks") or []:
                block_answers = page_answers.get(block["id"]) or {}
                block_locked = page_locked.get(block["id"]) or {}
                if not isinstance(block_answers, dict):
                    continue
                for section in (block.get("definition") or {}).get("sections") or []:
                    for group in section.get("groups") or []:
                        if group.get("kind", "fields") != "fields":
                            continue
                        for field in group.get("fields") or []:
                            if not field.get("required") or field.get("source"):
                                continue
                            val = block_answers.get(field["id"])
                            if val is None or val == "" or val == []:
                                label = field.get("label") or field.get("key") or field["id"]
                                warnings.append(f"{prefix}{page['name']}: '{label}' is required.")

    check_scope(
        "policy",
        contract.get("policy_answers") or {},
        contract.get("policy_locked_answers") or {},
        set(contract.get("policy_specialty_pages") or []),
        "",
    )
    for idx, loc in enumerate(contract.get("locations") or [], start=1):
        check_scope(
            "location",
            loc.get("answers") or {},
            loc.get("locked_answers") or {},
            set(loc.get("specialty_pages") or []),
            f"Location {idx} · ",
        )
    return warnings


def _document_context(contract):
    return build_form_documents(contract)[0]


def _freeze_locked_values(account, contract):
    from app.services.coverage_builder_rewrite_source import build_source_context

    pinned = _pinned_form(contract.get("form_id"), contract.get("form_version"))
    form = coverage_builder_rewrite_forms.serialize_policy_version(pinned)
    context = build_source_context(account.customer_code)
    if context is None:
        raise PolicyRewriteQuoteError("Account and member values could not be loaded.", 409)

    def freeze_scope(scope, answers_by_page, selected_specialty):
        frozen_by_page = {}
        for page in [*form["pages"], *form["specialty_pages"]]:
            if page.get("scope", "policy") != scope:
                continue
            if page["kind"] == "specialty" and page["id"] not in selected_specialty:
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
        "policy",
        result.get("policy_answers") or {},
        set(result.get("policy_specialty_pages") or []),
    )
    for location in result.get("locations") or []:
        location["locked_answers"] = freeze_scope(
            "location",
            location.get("answers") or {},
            set(location.get("specialty_pages") or []),
        )
    return result


FORM = register(LineAdapter(
    key="form",
    label="Coverage Builder Rewrite form",
    load_contract=_load,
    term_policy=lambda line, contract: ANNUAL_OR_CUSTOM,
    validate_contract=_validate,
    contract_warnings=_contract_warnings,
    prepare_change=_prepare_change,
    list_identities={"locations": "location_id"},
    bind_line=_bind_line,
    prepare_renewal=_prepare_renewal,
    freeze_locked_values=_freeze_locked_values,
    owns_contract=lambda contract: "form_version" in contract,
    document_context=_document_context,
    document_field_definitions=lambda contract: build_form_documents(contract)[1],
))

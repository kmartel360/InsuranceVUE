"""Pydantic v2 request and semantic validation contracts for Coverage Builder pages and forms.

Replaces ``app/api/coverage_builder_rewrite_page_schemas.py`` and
``app/api/coverage_builder_rewrite_form_schemas.py``.
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Mapping
from typing import Any, Literal

from pydantic import Field, StrictStr, model_validator

from app.schemas.coverage_builder_rewrite_definitions import (
    NonNullRawValue,
    OperatorType,
    StrictSchemaVersionOne,
    UuidStr,
)
from app.validation import DomainValidationError, PositiveStrictInt, StrictModel, validate_payload

PAGE_KINDS: tuple[str, ...] = ("standard", "specialty")
MAX_PLACEMENTS = 50
MAX_PAGES = 50
MAX_SPECIALTY_PAGES = 50
_FORM_LIMITS: dict[str, tuple[int, str]] = {
    "pages": (MAX_PAGES, "A form may contain at most {limit} pages."),
    "specialty_pages": (
        MAX_SPECIALTY_PAGES,
        "A form may offer at most {limit} specialty pages.",
    ),
}
_KEY = re.compile(r"^[a-z][a-z0-9_]*$")
_UNSET: Any = object()


def _is_lowercase_uuid(value: Any) -> bool:
    try:
        return isinstance(value, str) and str(uuid.UUID(value)) == value
    except (ValueError, AttributeError, TypeError):
        return False


def check_placement_identity(
    placement: Mapping[str, Any],
    path: str,
    ids: set[str],
    keys: dict[str, str],
    errors: dict[str, list[str]],
    *,
    scope: str,
) -> None:
    """Check a placement's id and key against those already seen in the same page or form."""
    placement_id = placement["id"]
    if not _is_lowercase_uuid(placement_id):
        errors[f"{path}.id"] = ["Must be a lowercase UUID."]
    elif placement_id in ids:
        errors[f"{path}.id"] = [f"ID must be unique within the {scope}."]
    else:
        ids.add(placement_id)
    key = placement["key"]
    if not key:
        errors[f"{path}.key"] = ["A key is required."]
    elif not _KEY.fullmatch(key):
        errors[f"{path}.key"] = [
            "Use lowercase letters, digits and underscores; start with a letter."
        ]
    elif key in keys:
        errors[f"{path}.key"] = [f"Key is already used at {keys[key]}."]
    else:
        keys[key] = f"{path}.key"


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------


class RewritePlacementModel(StrictModel):
    id: UuidStr
    key: StrictStr = Field(max_length=100)
    component_id: PositiveStrictInt
    version: PositiveStrictInt


class RewritePageDefinitionModel(StrictModel):
    schema_version: StrictSchemaVersionOne
    components: list[RewritePlacementModel]

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "components": [item.model_dump() for item in self.components],
        }


class RewritePageDraftModel(StrictModel):
    name: StrictStr = Field(min_length=1, max_length=200)
    description: StrictStr = Field(max_length=2000)
    kind: Literal["standard", "specialty"]
    definition: RewritePageDefinitionModel

    @model_validator(mode="after")
    def _validate_name(self) -> RewritePageDraftModel:
        if not self.name.strip():
            raise DomainValidationError(
                {"name": ["Name must contain a non-whitespace character."]}
            )
        return self

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "kind": self.kind,
            "definition": self.definition.to_dict(),
        }


class RewritePageSaveModel(RewritePageDraftModel):
    version: PositiveStrictInt

    def to_dict(self) -> dict[str, Any]:
        out = super().to_dict()
        out["version"] = self.version
        return out


def _check_page_resource_limits(definition: Any) -> None:
    placements = definition.get("components") if isinstance(definition, Mapping) else None
    if isinstance(placements, list) and len(placements) > MAX_PLACEMENTS:
        raise DomainValidationError(
            {
                "definition": {
                    "components": [f"A page may contain at most {MAX_PLACEMENTS} components."]
                }
            }
        )


def validate_page_definition(
    definition: Mapping[str, Any], *, publishing: bool
) -> dict[str, list[str]]:
    """Return semantic validation errors, keyed by path, for an already shaped definition."""
    errors: dict[str, list[str]] = {}
    ids: set[str] = set()
    keys: dict[str, str] = {}
    components: dict[int, str] = {}
    placements = definition["components"]
    for index, placement in enumerate(placements):
        path = f"components.{index}"
        check_placement_identity(placement, path, ids, keys, errors, scope="page")
        component_id = placement["component_id"]
        if component_id in components:
            errors[f"{path}.component_id"] = [
                f"This component is already on the page at {components[component_id]}."
            ]
        else:
            components[component_id] = f"{path}.component_id"
    if publishing and not placements:
        errors["components"] = ["Add at least one component before publishing."]
    return errors


def validate_published_page_definition(definition: Mapping[str, Any]) -> None:
    errors = validate_page_definition(definition, publishing=True)
    if errors:
        raise DomainValidationError({"definition": errors})


def validate_page_draft(payload: Any) -> dict[str, Any]:
    if isinstance(payload, Mapping):
        _check_page_resource_limits(payload.get("definition"))
    model = validate_payload(RewritePageDraftModel, payload)
    result = model.to_dict()
    issues = validate_page_definition(result["definition"], publishing=False)
    if issues:
        raise DomainValidationError({"definition": issues})
    return result


def validate_page_save(payload: Any) -> dict[str, Any]:
    if isinstance(payload, Mapping):
        _check_page_resource_limits(payload.get("definition"))
    model = validate_payload(RewritePageSaveModel, payload)
    result = model.to_dict()
    issues = validate_page_definition(result["definition"], publishing=False)
    if issues:
        raise DomainValidationError({"definition": issues})
    return result


# ---------------------------------------------------------------------------
# Forms
# ---------------------------------------------------------------------------


class RewriteFormVisibilityRuleModel(StrictModel):
    page_placement_id: UuidStr
    component_placement_id: UuidStr
    field_id: UuidStr
    operator: OperatorType
    value: NonNullRawValue = _UNSET

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "page_placement_id": self.page_placement_id,
            "component_placement_id": self.component_placement_id,
            "field_id": self.field_id,
            "operator": self.operator,
        }
        if "value" in self.model_fields_set:
            out["value"] = self.value
        return out


class RewriteFormPlacementModel(StrictModel):
    id: UuidStr
    key: StrictStr = Field(max_length=100)
    page_id: PositiveStrictInt
    version: PositiveStrictInt
    scope: Literal["policy", "location"] = "policy"
    show_when: RewriteFormVisibilityRuleModel = _UNSET

    @model_validator(mode="before")
    @classmethod
    def _reject_null_show_when(cls, data: Any) -> Any:
        if isinstance(data, Mapping) and "show_when" in data and data["show_when"] is None:
            raise ValueError("show_when may not be null.")
        return data

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "id": self.id,
            "key": self.key,
            "page_id": self.page_id,
            "version": self.version,
            "scope": self.scope,
        }
        if "show_when" in self.model_fields_set and self.show_when is not _UNSET:
            out["show_when"] = self.show_when.to_dict()
        return out


class RewriteFormDefinitionModel(StrictModel):
    schema_version: StrictSchemaVersionOne
    pages: list[RewriteFormPlacementModel]
    specialty_pages: list[RewriteFormPlacementModel]

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "pages": [item.to_dict() for item in self.pages],
            "specialty_pages": [item.to_dict() for item in self.specialty_pages],
        }


class RewriteFormDraftModel(StrictModel):
    name: StrictStr = Field(min_length=1, max_length=200)
    description: StrictStr = Field(max_length=2000)
    definition: RewriteFormDefinitionModel

    @model_validator(mode="after")
    def _validate_name(self) -> RewriteFormDraftModel:
        if not self.name.strip():
            raise DomainValidationError(
                {"name": ["Name must contain a non-whitespace character."]}
            )
        return self

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "definition": self.definition.to_dict(),
        }


class RewriteFormSaveModel(RewriteFormDraftModel):
    version: PositiveStrictInt

    def to_dict(self) -> dict[str, Any]:
        out = super().to_dict()
        out["version"] = self.version
        return out


def _check_form_resource_limits(definition: Any) -> None:
    if not isinstance(definition, Mapping):
        return
    for name, (limit, message) in _FORM_LIMITS.items():
        placements = definition.get(name)
        if isinstance(placements, list) and len(placements) > limit:
            raise DomainValidationError({"definition": {name: [message.format(limit=limit)]}})


def validate_form_definition(
    definition: Mapping[str, Any], *, publishing: bool
) -> dict[str, list[str]]:
    """Return semantic validation errors, keyed by path, for an already shaped definition.

    Regular and specialty placements share one id/key namespace, because a policy
    stores its answers per placement key. A page can appear only once in a form.
    """
    errors: dict[str, list[str]] = {}
    ids: set[str] = set()
    keys: dict[str, str] = {}
    pages: dict[int, str] = {}
    for list_name in ("pages", "specialty_pages"):
        for index, placement in enumerate(definition[list_name]):
            path = f"{list_name}.{index}"
            check_placement_identity(placement, path, ids, keys, errors, scope="form")
            page_id = placement["page_id"]
            if page_id in pages:
                errors[f"{path}.page_id"] = [
                    f"This page is already in the form at {pages[page_id]}."
                ]
            else:
                pages[page_id] = f"{path}.page_id"
    if publishing and not definition["pages"]:
        errors["pages"] = ["Add at least one page before publishing."]
    return errors


def validate_published_form_definition(definition: Mapping[str, Any]) -> None:
    errors = validate_form_definition(definition, publishing=True)
    if errors:
        raise DomainValidationError({"definition": errors})


def validate_form_draft(payload: Any) -> dict[str, Any]:
    if isinstance(payload, Mapping):
        _check_form_resource_limits(payload.get("definition"))
    model = validate_payload(RewriteFormDraftModel, payload)
    result = model.to_dict()
    issues = validate_form_definition(result["definition"], publishing=False)
    if issues:
        raise DomainValidationError({"definition": issues})
    return result


def validate_form_save(payload: Any) -> dict[str, Any]:
    if isinstance(payload, Mapping):
        _check_form_resource_limits(payload.get("definition"))
    model = validate_payload(RewriteFormSaveModel, payload)
    result = model.to_dict()
    issues = validate_form_definition(result["definition"], publishing=False)
    if issues:
        raise DomainValidationError({"definition": issues})
    return result

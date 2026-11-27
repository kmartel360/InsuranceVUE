"""Pydantic v2 request and response schemas for the Shared Component Library."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field, field_validator

from app.validation import LenientModel, StrictModel

SectionTypeLiteral = Literal[
    "form",
    "form_group",
    "table",
    "repeater",
    "conditional",
    "checkbox_group",
    "vueform",
    "property_locations",
]

# Field types whose key is never used for storage — kept in sync with field_resolver._LAYOUT_ONLY_FIELD_TYPES.
_LAYOUT_ONLY_FIELD_TYPES = frozenset({"label", "heading", "divider", "vdivider", "break"})


def _check_unique_field_keys(field_schema: Any) -> Any:
    if field_schema is None:
        return field_schema
    raw_fields = (
        field_schema.get("fields", [])
        if isinstance(field_schema, dict)
        else (field_schema if isinstance(field_schema, list) else [])
    )
    seen: set[str] = set()
    dupes: set[str] = set()
    for field in raw_fields:
        if not isinstance(field, dict) or field.get("type") in _LAYOUT_ONLY_FIELD_TYPES:
            continue
        key = field.get("name") or field.get("key")
        if not key or not isinstance(key, str):
            continue
        if key in seen:
            dupes.add(key)
        seen.add(key)
    if dupes:
        raise ValueError(
            f"Duplicate field key(s) used by more than one field: {', '.join(sorted(dupes))}"
        )
    return field_schema


class FormComponentCreateRequest(LenientModel):
    code: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=200)
    display_label: str | None = None
    category: str | None = None
    description: str | None = None
    section_type: SectionTypeLiteral = "form"
    vue_component_name: str | None = None
    field_schema: Any
    icon: str | None = None
    default_props: Any = None
    is_active: bool = True

    @field_validator("field_schema")
    @classmethod
    def _validate_field_schema(cls, value: Any) -> Any:
        return _check_unique_field_keys(value)


class FormComponentUpdateRequest(LenientModel):
    code: str | None = Field(default=None, min_length=1, max_length=100)
    name: str | None = Field(default=None, min_length=1, max_length=200)
    display_label: str | None = None
    category: str | None = None
    description: str | None = None
    section_type: SectionTypeLiteral | None = None
    vue_component_name: str | None = None
    field_schema: Any = None
    icon: str | None = None
    default_props: Any = None
    is_active: bool | None = None

    @field_validator("field_schema")
    @classmethod
    def _validate_field_schema(cls, value: Any) -> Any:
        return _check_unique_field_keys(value)


class FormComponentReusabilityInfo(StrictModel):
    usage_count: int = 0
    is_reusable: bool = False
    used_in_components: list[Any] = Field(default_factory=list)


class FormComponentResponse(StrictModel):
    id: int
    code: str
    name: str
    display_label: str | None = None
    category: str | None = None
    description: str | None = None
    section_type: str | None = None
    vue_component_name: str | None = None
    field_schema: Any = None
    usage_count: int = 0
    used_in_components: Any = None
    icon: str | None = None
    default_props: Any = None
    is_active: bool = True
    created_at: str | None = None
    updated_at: str | None = None
    reusability_info: FormComponentReusabilityInfo
    rename_cascade: dict[str, Any] | None = Field(default=None, alias="_rename_cascade")


class FormComponentListResponse(StrictModel):
    components: list[FormComponentResponse]
    total: int
    page: int
    limit: int
    categories: list[str]


class FormComponentUsageEntryResponse(StrictModel):
    section_id: int
    section_code: str | None = None
    section_name: str | None = None
    is_required: bool = False
    order_position: int | None = None


class FormComponentUsageResponse(StrictModel):
    component_id: int
    component_code: str
    component_name: str
    usage_count: int
    used_in_components: list[FormComponentUsageEntryResponse]


class ComponentLibraryMessageResponse(StrictModel):
    message: str

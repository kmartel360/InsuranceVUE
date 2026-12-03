"""Validated, declarative transformations for rewrite PDF fields."""

import re
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Literal

from pydantic import Field, StrictStr, model_validator

from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.validation import DomainValidationError, StrictModel, validate_payload


class MappingRuleModel(StrictModel):
    source: StrictStr = Field(min_length=1, max_length=512)
    format: Literal[
        "raw", "yes_no", "day", "month", "year", "date", "currency", "number", "join"
    ] = "raw"
    contains: StrictStr = Field(default="", min_length=1, max_length=256)
    when: StrictStr = Field(default="", min_length=1, max_length=512)
    when_value: StrictStr = Field(default="", min_length=1, max_length=512)
    blank_if_missing: bool = False
    option_map: dict[StrictStr, StrictStr] = Field(default_factory=dict, max_length=100)

    @model_validator(mode="after")
    def _condition_value_requires_source(self) -> "MappingRuleModel":
        if "when_value" in self.model_fields_set and "when" not in self.model_fields_set:
            raise DomainValidationError({"when_value": ["Choose the condition's source field."]})
        return self


def validate_mapping_rule(mapping):
    model = validate_payload(MappingRuleModel, mapping)
    return model.model_dump(exclude_unset=True)


def mapping_source(mapping):
    return mapping if isinstance(mapping, str) else mapping["source"]


def mapping_paths(mapping):
    return [mapping_source(mapping), *([mapping["when"]] if isinstance(mapping, dict) and "when" in mapping else [])]


def value_key(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def transform_value(value, rule, target):
    def fail(message):
        raise PolicyRewriteQuoteError(f"PDF field {target}: {message}", 422)

    if "contains" in rule:
        if value is not None and not isinstance(value, list):
            fail("membership requires a list source.")
        value = rule["contains"] in (value or [])
    if value is None:
        return None
    if "option_map" in rule:
        if isinstance(value, list):
            if not value:
                return None
            if len(value) != 1:
                fail("several saved answers cannot fill one PDF choice.")
            value = value[0]
        key = value_key(value)
        if key not in rule["option_map"]:
            fail("the saved answer has no configured output option.")
        value = rule["option_map"][key]
    kind = rule.get("format", "raw")
    if kind == "raw":
        return value
    if kind == "join":
        if not isinstance(value, list) or any(isinstance(item, (list, dict)) for item in value):
            fail("joined output requires a list of individual values.")
        return ", ".join(value_key(item) for item in value if item is not None)
    if kind == "yes_no":
        if not isinstance(value, bool):
            fail("Yes/No text formatting requires a boolean source.")
        return "Yes" if value else "No"
    if kind in {"day", "month", "year", "date"}:
        try:
            text = str(value).strip()
            if re.fullmatch(r"\d{4}-\d{2}", text):
                parsed = date.fromisoformat(text + "-01")
            elif re.match(r"^\d{4}-\d{2}-\d{2}[T ]", text):
                parsed = date.fromisoformat(text[:10])
            else:
                parsed = date.fromisoformat(text)
        except ValueError:
            fail(f"{kind} formatting requires a valid date or year-month.")
        return {"day": f"{parsed.day:02}", "month": f"{parsed.month:02}",
                "year": str(parsed.year), "date": parsed.isoformat()}[kind]
    try:
        if isinstance(value, bool):
            fail("numeric formatting requires a number, not a boolean.")
        amount = Decimal(str(value))
        if not amount.is_finite() or abs(amount.adjusted()) > 24:
            fail("numeric formatting requires a finite number within bounds.")
    except (InvalidOperation, ValueError):
        fail("numeric formatting requires a number.")
    return f"{amount:,.2f}" if kind == "currency" else f"{amount:,f}"


def pdf_values(values, metadata):
    """Keep unknown answers explicit instead of silently turning them into Off."""
    result = {}
    for name, value in values.items():
        field = metadata[name]
        if isinstance(value, list):
            if len(value) > 1:
                raise PolicyRewriteQuoteError(f"PDF field {name}: choose one answer or configure a membership/join rule.", 422)
            value = value[0] if value else None
        if field["type"] not in {"Button", "Choice"}:
            result[name] = ("Yes" if value else "No") if isinstance(value, bool) else value
            continue
        options = [option for option in field["options"] if option != "Off"]
        if value is None:
            result[name] = "Off" if field["type"] == "Button" else ""
            continue
        if isinstance(value, bool):
            yes_no = {option.lower(): option for option in options}
            if set(yes_no) == {"yes", "no"}:
                value = yes_no["yes" if value else "no"]
            elif field["type"] == "Button" and len(options) == 1:
                value = options[0] if value else "Off"
            else:
                raise PolicyRewriteQuoteError(f"PDF field {name}: configure the output option for this boolean answer.", 422)
        if field["type"] == "Button" and value == "Off":
            result[name] = "Off"
            continue
        match = next((option for option in field["options"] if option.casefold() == str(value).casefold()), None)
        if match is None:
            raise PolicyRewriteQuoteError(f"PDF field {name}: the saved answer is not one of its stored PDF options.", 422)
        result[name] = match
    return result

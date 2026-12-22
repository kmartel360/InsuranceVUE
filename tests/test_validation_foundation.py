"""Unit tests for the framework-agnostic app.validation foundation."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from pydantic import Field, StrictBool, model_validator

from app.validation import (
    DomainValidationError,
    FiniteDecimal,
    LenientModel,
    MoneyDecimal,
    PositiveStrictInt,
    StrictModel,
    dump_json,
    validate_payload,
)


class _RowItem(StrictModel):
    id: PositiveStrictInt
    amount: MoneyDecimal | None = None


class _SampleCommand(StrictModel):
    version: PositiveStrictInt
    enabled: StrictBool = False
    effective_date: date | None = None
    rows: list[_RowItem] = Field(default_factory=list)
    note: str | None = None

    @model_validator(mode="after")
    def _check_cross_field(self) -> _SampleCommand:
        if self.enabled and self.note is None:
            raise ValueError("Note is required when enabled.")
        return self


class _LenientSample(LenientModel):
    name: str
    rate: FiniteDecimal | None = None


def test_domain_validation_error_normalizes_details_and_messages():
    err = DomainValidationError({"branch_id": ["Select a valid branch."]})
    assert isinstance(err, Exception)
    assert err.status_code == 422
    assert err.details == {"branch_id": ["Select a valid branch."]}
    assert err.messages == {"branch_id": ["Select a valid branch."]}

    root_err = DomainValidationError("Provide exactly one option.")
    assert root_err.details == {"_schema": ["Provide exactly one option."]}

    field_err = DomainValidationError("Invalid phone.", field_name="phones")
    assert field_err.details == {"phones": ["Invalid phone."]}


def test_validate_payload_strict_and_error_dict_shape():
    parsed = validate_payload(
        _SampleCommand,
        {
            "version": 3,
            "enabled": True,
            "effective_date": "2026-11-26",
            "rows": [{"id": 1, "amount": "123.456"}],
            "note": "ok",
        },
    )
    assert parsed.version == 3
    assert parsed.effective_date == date(2026, 11, 26)
    assert parsed.rows[0].amount == Decimal("123.46")

    serialized = dump_json(parsed)
    assert serialized["effective_date"] == "2026-11-26"
    assert serialized["rows"][0]["amount"] == 123.46
    assert isinstance(serialized["rows"][0]["amount"], float)


def test_validate_payload_rejects_unknown_fields_and_booleans_as_ints():
    with pytest.raises(DomainValidationError) as exc_info:
        validate_payload(
            _SampleCommand,
            {"version": True, "enabled": "yes", "unexpected": 1},
        )
    msgs = exc_info.value.details
    assert "version" in msgs
    assert "enabled" in msgs
    assert "unexpected" in msgs


def test_validate_payload_formats_nested_list_and_root_errors():
    with pytest.raises(DomainValidationError) as exc_info:
        validate_payload(
            _SampleCommand,
            {"version": 1, "rows": [{"id": 0, "amount": "NaN"}]},
        )
    msgs = exc_info.value.details
    assert 0 in msgs["rows"]
    assert "id" in msgs["rows"][0]
    assert "amount" in msgs["rows"][0]

    with pytest.raises(DomainValidationError) as root_exc:
        validate_payload(_SampleCommand, {"version": 1, "enabled": True})
    assert root_exc.value.details == {
        "_schema": ["Note is required when enabled."],
    }


def test_validate_payload_rejects_non_mapping_root():
    with pytest.raises(DomainValidationError) as exc_info:
        validate_payload(_SampleCommand, ["not", "a", "dict"])
    assert exc_info.value.details == {"_schema": ["Invalid input type."]}


def test_lenient_model_ignores_extra_and_rejects_non_finite_decimal():
    parsed = validate_payload(_LenientSample, {"name": "Auto", "rate": "0.125", "extra_col": 99})
    assert parsed.name == "Auto"
    assert parsed.rate == Decimal("0.125")

    with pytest.raises(DomainValidationError) as exc_info:
        validate_payload(_LenientSample, {"name": "Auto", "rate": float("inf")})
    assert "rate" in exc_info.value.details


def test_cancellation_request_schemas_accept_null_and_blank_reason():
    from app.schemas.policy_rewrite_lifecycle import (
        PolicyRewriteCancellationCreateRequest,
        PolicyRewriteRenewalCancellationRequest,
    )

    renewal_base = {"version": 1, "affected_change_ids": [], "financials": None}
    ordinary_base = {
        "version": 1,
        "effective_at": "2026-06-01T00:01",
        "affected_change_ids": [],
        "premium": None,
        "financials": None,
    }

    for schema_cls, base in (
        (PolicyRewriteRenewalCancellationRequest, renewal_base),
        (PolicyRewriteCancellationCreateRequest, ordinary_base),
    ):
        assert validate_payload(schema_cls, {**base}).reason is None
        assert validate_payload(schema_cls, {**base, "reason": None}).reason is None
        assert validate_payload(schema_cls, {**base, "reason": ""}).reason is None
        assert validate_payload(schema_cls, {**base, "reason": "   "}).reason is None
        assert validate_payload(schema_cls, {**base, "reason": "  client request  "}).reason == "client request"
        assert validate_payload(schema_cls, {**base, "reason": " " + ("x" * 4000) + " "}).reason == "x" * 4000

        with pytest.raises(DomainValidationError) as exc_info:
            validate_payload(schema_cls, {**base, "reason": "x" * 4001})
        assert "reason" in exc_info.value.details

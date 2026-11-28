"""Fast unit tests for short-rate calculation math (expiry term days and optional amount_paid)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.schemas.catalog import ShortRateCalculateRequest, ShortRateCalculateResultResponse
from app.services.catalog.errors import CatalogError
from app.services.catalog.short_rate_service import calculate_short_rate


class _FakeSession:
    def __init__(self, table):
        self._table = table

    def get(self, _model, table_id):
        return self._table if self._table and self._table.id == table_id else None


def _formula_table():
    return SimpleNamespace(
        id=1,
        name="Standard Formula",
        table_type="formula",
        is_active=True,
        tiers=[
            {"day_from": 1, "day_to": 180, "formula": "pro_rata_plus_penalty", "penalty_pct": 10},
            {"day_from": 181, "day_to": 365, "formula": "pro_rata"},
        ],
    )


def _lookup_table():
    return SimpleNamespace(
        id=2,
        name="Aviva Auto Lookup",
        table_type="lookup",
        is_active=True,
        tiers=[
            {"day_from": 1, "day_to": 90, "retained_pct": 35},
            {"day_from": 91, "day_to": 180, "retained_pct": 60},
            {"day_from": 181, "day_to": 365, "retained_pct": 100},
        ],
    )


def test_short_rate_amount_paid_balance_due_and_net_refund():
    session = _FakeSession(_formula_table())

    # Paid less than short rate owed -> balance still owed by insured
    res_owes = calculate_short_rate(
        session,
        table_id=1,
        annual_premium=Decimal("1000.00"),
        start_date=date(2026, 1, 1),
        expiry_date=date(2027, 1, 1),
        cancellation_date=date(2026, 4, 11),  # 100 days -> 273.97 + 100.00 = 373.97
        amount_paid=Decimal("200.00"),
    )
    parsed_owes = ShortRateCalculateResultResponse.model_validate(res_owes)
    assert parsed_owes.days_in_force == 100
    assert parsed_owes.term_days == 365
    assert parsed_owes.retained_amount == "373.97"
    assert parsed_owes.refund_amount == "626.03"
    assert parsed_owes.amount_paid == "200.00"
    assert parsed_owes.balance_due == "173.97"
    assert parsed_owes.net_refund_amount == "0.00"

    # Paid more than short rate owed -> net refund due to insured
    res_refund = calculate_short_rate(
        session,
        table_id=1,
        annual_premium=Decimal("1000.00"),
        start_date=date(2026, 1, 1),
        expiry_date=date(2027, 1, 1),
        cancellation_date=date(2026, 4, 11),
        amount_paid=Decimal("500.00"),
    )
    assert res_refund["amount_paid"] == "500.00"
    assert res_refund["balance_due"] == "0.00"
    assert res_refund["net_refund_amount"] == "126.03"

    # Paid exactly $0.00 -> full short rate owed is balance due
    res_zero = calculate_short_rate(
        session,
        table_id=1,
        annual_premium=Decimal("1000.00"),
        start_date=date(2026, 1, 1),
        expiry_date=date(2027, 1, 1),
        cancellation_date=date(2026, 4, 11),
        amount_paid=Decimal("0.00"),
    )
    assert res_zero["amount_paid"] == "0.00"
    assert res_zero["balance_due"] == "373.97"
    assert res_zero["net_refund_amount"] == "0.00"

    # Paid omitted -> settlement fields are None
    res_none = calculate_short_rate(
        session,
        table_id=1,
        annual_premium=Decimal("1000.00"),
        start_date=date(2026, 1, 1),
        cancellation_date=date(2026, 4, 11),
    )
    assert res_none["amount_paid"] is None
    assert res_none["balance_due"] is None
    assert res_none["net_refund_amount"] is None


def test_short_rate_expiry_date_term_days_and_validation():
    session = _FakeSession(_formula_table())

    # 200-day policy term cancelled at day 100 -> 50% pro rata + 10% penalty = 60%
    res = calculate_short_rate(
        session,
        table_id=1,
        annual_premium=Decimal("1000.00"),
        start_date=date(2026, 1, 1),
        expiry_date=date(2026, 7, 20),
        cancellation_date=date(2026, 4, 11),
    )
    assert res["term_days"] == 200
    assert res["pro_rata_earned"] == "500.00"
    assert res["retained_amount"] == "600.00"
    assert res["refund_amount"] == "400.00"

    # Lookup table with amount_paid
    lookup_session = _FakeSession(_lookup_table())
    lookup_res = calculate_short_rate(
        lookup_session,
        table_id=2,
        annual_premium=Decimal("2400.00"),
        start_date=date(2026, 1, 1),
        expiry_date=date(2027, 1, 1),
        cancellation_date=date(2026, 3, 2),  # 60 days -> 35% = 840.00
        amount_paid=Decimal("840.00"),
    )
    assert lookup_res["retained_amount"] == "840.00"
    assert lookup_res["balance_due"] == "0.00"
    assert lookup_res["net_refund_amount"] == "0.00"

    # Cancellation after expiry date rejected
    with pytest.raises(CatalogError, match="cancellation_date cannot be after expiry_date"):
        calculate_short_rate(
            session,
            table_id=1,
            annual_premium=Decimal("1000.00"),
            start_date=date(2026, 1, 1),
            expiry_date=date(2026, 7, 1),
            cancellation_date=date(2026, 7, 2),
        )

    # Expiry on or before start date rejected
    with pytest.raises(CatalogError, match="expiry_date must be after start_date"):
        calculate_short_rate(
            session,
            table_id=1,
            annual_premium=Decimal("1000.00"),
            start_date=date(2026, 1, 1),
            expiry_date=date(2026, 1, 1),
            cancellation_date=date(2026, 2, 1),
        )

    # Negative amount_paid rejected
    with pytest.raises(CatalogError, match="amount_paid cannot be negative"):
        calculate_short_rate(
            session,
            table_id=1,
            annual_premium=Decimal("1000.00"),
            start_date=date(2026, 1, 1),
            cancellation_date=date(2026, 2, 1),
            amount_paid=Decimal("-5.00"),
        )

    # Request schema accepts optional expiry_date and amount_paid
    req = ShortRateCalculateRequest(
        table_id=1,
        annual_premium=Decimal("1200.00"),
        start_date=date(2026, 1, 1),
        expiry_date=date(2027, 1, 1),
        cancellation_date=date(2026, 4, 1),
        amount_paid=Decimal("400.00"),
    )
    assert req.expiry_date == date(2027, 1, 1)
    assert req.amount_paid == Decimal("400.00")

"""Regression tests for the account-scoped general document-template FieldResolver."""

import pytest

import models
from app.utils.documents.field_resolver import FieldResolver
from tests.factories import make_account, make_member


def test_resolve_client_fields(app, db):
    account = make_account(
        db,
        name="Northwind Logistics Inc.",
        address1="100 King St W",
        city="Toronto",
        province="ON",
    )

    assert FieldResolver.resolve("client", "name", client_code=account.customer_code) == "Northwind Logistics Inc."
    assert FieldResolver.resolve("client", "address", client_code=account.customer_code) == "100 King St W"
    assert FieldResolver.resolve("client", "city", client_code=account.customer_code) == "Toronto"


def test_resolve_account_member_full_name_and_address_fallback(app, db):
    account = make_account(db, address1="200 Bay St", city="Ottawa", province="ON")
    member = make_member(db, account, first_name="Jane", last_name="Doe")

    assert (
        FieldResolver.resolve(
            "account_member",
            "full_name",
            client_code=account.customer_code,
            named_insured_id=member.id,
        )
        == "Jane Doe"
    )
    assert (
        FieldResolver.resolve(
            "account_member",
            "mailing_address",
            client_code=account.customer_code,
            named_insured_id=member.id,
        )
        == "200 Bay St"
    )


def test_resolve_certificate_holder_contact(app, db):
    holder = models.AdditionalInterest(
        name="TD Auto Finance",
        address1="10 York Mills Rd",
        city="Toronto",
        province="ON",
        postal_code="M2P 0A2",
    )
    db.session.add(holder)
    db.session.commit()

    assert FieldResolver.resolve("contact", "name", certificate_holder_id=holder.id) == "TD Auto Finance"


def test_legacy_policy_tables_are_rejected(app, db):
    with pytest.raises(ValueError, match="Unknown table: policy"):
        FieldResolver.resolve("policy", "start_date", policy_id=1)

"""Retired billing metadata must not affect policies or historical finances."""

from datetime import date
from decimal import Decimal

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations
from marshmallow import ValidationError

import models
from app.api.schemas import PolicySchema, PolicyUpdateSchema
from app.api.policy_rewrite_schemas import PolicyRewriteQuoteInputSchema
from migrations.versions import remove_policy_billing_type_001 as migration
from tests.factories import make_policy
from tests.test_policy_rewrite_auto_quotes import _quote_payload, _rewrite_auto_setup


@pytest.mark.parametrize("schema", [PolicySchema, PolicyUpdateSchema, PolicyRewriteQuoteInputSchema])
def test_policy_contracts_do_not_expose_or_accept_billing_type(schema):
    assert "billing_type" not in schema().fields
    with pytest.raises(ValidationError) as error:
        schema().load({"billing_type": "agency_bill"})
    assert error.value.messages["billing_type"] == ["Unknown field."]


def test_billing_removal_preserves_ledger_and_review_snapshots(
    compat_asgi_client, db, make_user, admin_headers,
):
    account, member, company, lob, agreement = _rewrite_auto_setup(db, make_user)
    response = compat_asgi_client.post(
        f"/api/accounts/{account.customer_code}/policy-rewrite/quotes",
        json=_quote_payload(member, company, lob, agreement),
        headers=admin_headers,
    )
    assert response.status_code == 201, response.get_json()
    quote = response.json["data"]
    assert "billing_type" not in quote
    term = make_policy(db, account)
    # Preserve even historical entries/snapshots containing the retired metadata.
    snapshot = {"billing_type": "agency_bill", "premium": "1000.00"}
    revision = models.PolicyRewriteRevision(
        quote_id=quote["id"], quote_version=quote["version"],
        revision_type="review", contract_snapshot=snapshot,
    )
    ledger = models.BillingLedger(
        policy_id=term.id, entry_type="PREMIUM_RECEIVABLE", amount=Decimal("1000.00"),
        entry_date=date(2026, 1, 1), reconciled=True, notes="Historical entry",
    )
    db.session.add_all([revision, ledger])
    db.session.flush()
    connection = db.session.connection()
    ledger_before = connection.execute(sa.select(models.BillingLedger.__table__)).mappings().all()
    revisions_before = connection.execute(
        sa.select(models.PolicyRewriteRevision.__table__),
    ).mappings().all()
    with Operations.context(MigrationContext.configure(connection)):
        migration.downgrade()
        connection.execute(sa.text("UPDATE policy_term SET billing_type = 'agency_bill'"))
        connection.execute(sa.text("UPDATE policy_rewrite_quotes SET billing_type = 'agency_bill'"))
        migration.upgrade()
    for table in ("policy_term", "policy_rewrite_quotes"):
        assert "billing_type" not in {
            column["name"] for column in sa.inspect(connection).get_columns(table)
        }
    assert "ck_policy_rewrite_quotes_billing_type" not in {
        constraint["name"]
        for constraint in sa.inspect(connection).get_check_constraints("policy_rewrite_quotes")
    }
    assert connection.execute(sa.select(models.BillingLedger.__table__)).mappings().all() == ledger_before
    assert connection.execute(
        sa.select(models.PolicyRewriteRevision.__table__),
    ).mappings().all() == revisions_before
    assert "billing_type" not in PolicySchema().dump(term)

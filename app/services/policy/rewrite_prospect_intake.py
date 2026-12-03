"""Atomically resolve shared prospect identities and save a rewrite quote."""

from copy import deepcopy

import sqlalchemy as sa

import models
from app.extensions import db
from app.services import member_service
from app.services.account_service import assign_creation_ownership
from app.services.policy.rewrite_auto_quote_service import (
    PolicyRewriteQuoteError,
    prepare_quote_data,
    require_new_quote_rollout,
)
from app.services.policy.rewrite_rollout import is_policy_rewrite_globally_enabled
from app.services.quote_import_service import append_imported_member_contacts
from app.utils.core.audit import create_audit_log
from app.utils.core.optimistic_locking import check_version
from app.validation import DomainValidationError as ValidationError


def import_prospect_quote(data, user, *, account_in_scope, member_in_scope):
    existing_ids = [command["member_id"] for command in data["members"] if command["member_id"]]
    codes = [data["existing_customer_code"]] if data["existing_customer_code"] else []
    _, locked_members = member_service.lock_context(existing_ids, codes)
    if codes:
        account = db.session.get(models.Account, codes[0])
        if account is None or not account_in_scope(user, account):
            raise PolicyRewriteQuoteError("The selected account is no longer available.", 404)
        if not account.active:
            raise PolicyRewriteQuoteError("Cannot import a quote onto an inactive account.", 409)
        if account.customer_type and account.customer_type != "personal":
            raise PolicyRewriteQuoteError(
                "Auto/Home PDF quote intake only supports personal accounts.", 400
            )
    else:
        if not is_policy_rewrite_globally_enabled(lock=True):
            raise PolicyRewriteQuoteError("Policy rewrite is globally disabled for new quotes.", 409)
        account = models.Account(
            customer_code=models.Account.generate_customer_code(),
            customer_type="personal", name=data["account_name"].strip(),
            phones=[], emails=[], is_prospect=True, lifecycle_status="quoted",
            source="other",
        )
        assign_creation_ownership(account, user)
        db.session.add(account)
        db.session.flush()
        create_audit_log(
            db, operation="create", entity_type="account", entity_id=account.customer_code,
            changes={"ownership": {
                "branch_id": account.branch_id, "brokerage_id": account.brokerage_id,
                "writing_user_id": account.writing_user_id,
            }}, note="Created through rewrite quote PDF intake.",
        )
    require_new_quote_rollout(account)
    line = db.session.get(models.LineOfBusiness, data["quote"]["line_of_business_id"])
    if line is None or line.coverage_type != data["coverage_type"]:
        raise PolicyRewriteQuoteError("Select a line of business matching this PDF type.")
    contract = data["quote"]["contract_data"]
    driver_keys = data["driver_member_keys"]
    if data["coverage_type"] == "auto":
        if not isinstance(contract.get("drivers"), list) or len(contract["drivers"]) != len(driver_keys):
            raise ValidationError({"driver_member_keys": ["Resolve every imported driver before saving."]})
    elif driver_keys:
        raise ValidationError({"driver_member_keys": ["Home imports do not have Auto drivers."]})

    existing_members = {member.id: member for member in locked_members}
    for command in data["members"]:
        if not command["member_id"]:
            continue
        member = existing_members.get(command["member_id"])
        if member is None or not member_in_scope(user, member):
            raise PolicyRewriteQuoteError("The selected Member is no longer available.", 404)
        if command["merge_contacts"]:
            check_version(member, command["member_version"])

    # Protect active live client accounts from having their primary insured overwritten by PDF import.
    protect_existing_primary = False
    if codes and not account.is_prospect:
        existing_primary = db.session.execute(
            sa.select(models.AccountMemberLink.id).where(
                models.AccountMemberLink.customer_code == account.customer_code,
                models.AccountMemberLink.end_date.is_(None),
                models.AccountMemberLink.member_type == "insured",
                models.AccountMemberLink.is_primary.is_(True),
            )
        ).first()
        protect_existing_primary = existing_primary is not None

    resolved = {}
    for command in data["members"]:
        named = command["key"] == data["named_insured_key"]
        should_be_primary = named and not protect_existing_primary
        link_command = {
            "member_type": "insured" if named else "contact",
            "relationship": command["relationship"], "is_primary": should_be_primary,
        }
        if command["member_id"]:
            link_command["member_id"] = command["member_id"]
        else:
            link_command.update({
                key: command[key] for key in ("first_name", "last_name", "dob", "phones", "emails", "addresses")
                if command.get(key) is not None
            })
        member, link = member_service.create_link(account.customer_code, link_command, account.version)
        if link is None and named and not protect_existing_primary:
            active = db.session.execute(
                sa.select(models.AccountMemberLink).where(
                    models.AccountMemberLink.customer_code == account.customer_code,
                    models.AccountMemberLink.member_id == member.id,
                    models.AccountMemberLink.end_date.is_(None),
                )
            ).scalar_one()
            if active.member_type != "insured" or not active.is_primary:
                member_service.update_profile(
                    member.id, {}, customer_code=account.customer_code,
                    link_payload={"member_type": "insured", "is_primary": True},
                    member_version=member.version, account_version=account.version,
                )
        if command["member_id"] and command["merge_contacts"]:
            additions = {key: command[key] for key in ("phones", "emails", "addresses") if key in command}
            member_service.validate_profile({key: getattr(member, key) or [] for key in additions})
            changes = append_imported_member_contacts(member, additions)
            if changes:
                member_service.update_profile(
                    member.id, changes, member_version=command["member_version"],
                )
        db.session.flush()
        resolved[command["key"]] = member

    if codes and account.is_prospect and account.lifecycle_status in (None, "new", "contacted", "lost"):
        account.lifecycle_status = "quoted"

    quote_data = deepcopy(data["quote"])
    quote_data["named_insured_ids"] = [resolved[data["named_insured_key"]].id]
    if data["coverage_type"] == "auto":
        for driver, key in zip(quote_data["contract_data"]["drivers"], driver_keys, strict=True):
            if not isinstance(driver, dict):
                raise ValidationError({"quote": ["Invalid imported driver details."]})
            driver["member_id"] = resolved[key].id
    quote = models.PolicyRewriteQuote(
        client_customer_code=account.customer_code, status="quote",
        **prepare_quote_data(account, quote_data, user.id),
    )
    db.session.add(quote)
    db.session.flush()
    create_audit_log(
        db, operation="create", entity_type="policy_rewrite_quote", entity_id=quote.id,
        changes={"status": "quote", "source": "prospect_pdf_intake"},
        note="Quote created through rewrite prospect PDF intake.",
    )
    return account, quote

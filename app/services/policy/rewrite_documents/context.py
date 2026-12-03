"""Build document data from immutable policy-rewrite revision snapshots."""

import re
from copy import deepcopy
from datetime import date

import models
from app.extensions import db
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError, assigned_office_details
from app.services.policy.rewrite_change_service import local_time
from app.utils.core.settings_service import app_now

_PRIVATE_OR_INTERNAL_KEYS = {
    "account_number",
    "bank_account",
    "bank_name",
    "bank_number",
    "branch_transit",
    "commission_basis",
    "coverage_template_id",
    "id",
    "location_id",
    "member_id",
    "principal_vehicle_key",
    "quote_id",
    "source_pages",
    "source_change_id",
    "template_version_id",
    "vehicle_key",
    "commercial_schema_version",
    "schema_version",
}
_SENSITIVE_KEY = re.compile(
    r"bank|branch.?transit|transit.?(number|code)|institution|account.?number|account.?holder|routing"
    r"|social.?insurance|\bsin\b|credit.?card|\bcvv\b|void.?cheque|\biban\b|\bswift\b|password|secret",
    re.I,
)
_DATE_VALUE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _label(key):
    return key.replace("_", " ").replace("-", " ").strip().title()


def _field_type(key, value):
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, str) and _DATE_VALUE.fullmatch(value):
        try:
            date.fromisoformat(value)
            return "date"
        except ValueError:
            pass
    if re.search(r"premium|limit|deductible|amount|price|value", key, re.I):
        return "currency"
    return "string"


def _safe_field_key(key):
    return (
        key not in _PRIVATE_OR_INTERNAL_KEYS
        and not key.endswith("_id")
        and not _SENSITIVE_KEY.search(key)
    )


def _safe_document_data(value):
    if isinstance(value, dict):
        return {
            key: _safe_document_data(item)
            for key, item in value.items()
            if _safe_field_key(key)
        }
    if isinstance(value, list):
        return [_safe_document_data(item) for item in value]
    return deepcopy(value)


def _document_fields(data, definitions):
    fields_by_path = {}

    def visit(path, key, value):
        if not _safe_field_key(key):
            return
        if isinstance(value, dict):
            for child_key, child_value in value.items():
                visit(f"{path}.{child_key}" if path else child_key, child_key, child_value)
            return
        if isinstance(value, list):
            fields_by_path[path] = {
                "path": path,
                "label": _label(key),
                "type": "array",
            }
            for item in value:
                if isinstance(item, dict):
                    for child_key, child_value in item.items():
                        visit(f"{path}[].{child_key}", child_key, child_value)
            return
        fields_by_path[path] = {
            "path": path,
            "label": _label(key),
            "type": _field_type(key, value),
        }

    for key, value in data.items():
        visit(key, key, value)
    for definition in definitions:
        path = definition.get("path")
        if not isinstance(path, str):
            continue
        segments = [part.removesuffix("[]") for part in path.split(".")]
        key = segments[-1]
        if not all(_safe_field_key(part) for part in segments):
            continue
        existing = fields_by_path.get(path, {})
        fields_by_path[path] = {
            "path": path,
            "label": definition.get("label") or existing.get("label") or _label(key),
            "type": definition.get("type") or existing.get("type") or "string",
        }
    return sorted(fields_by_path.values(), key=lambda field: field["path"])


def _field_definitions(rows):
    return [{"path": path, "label": label, "type": kind} for path, label, kind in rows]


_ADDRESS_PARTS = (
    ("address1", "Address 1"),
    ("address2", "Address 2"),
    ("city", "City"),
    ("province", "Province"),
    ("postal_code", "Postal Code"),
)
_SHARED_DEFINITIONS = (
    ("policy.policy_number", "Policy Number", "string"),
    ("policy.named_insureds_display", "Named Insureds - Combined Names (helper)", "string"),
    ("policy.effective_date", "Effective Date", "date"),
    ("policy.expiry_date", "Expiry Date", "date"),
    ("policy.premium", "Premium", "currency"),
    ("policy.statement_month", "Statement Month", "string"),
    ("policy.account_customer_code", "Account Customer Code (helper)", "string"),
    ("policy.account_primary_phone", "Account Primary Phone (helper)", "string"),
    ("policy.brokerage_name", "Assigned Brokerage Name", "string"),
    ("policy.broker_branch_name", "Assigned Broker Branch (helper)", "string"),
    ("policy.broker_name", "Assigned Writing Broker Name (helper)", "string"),
    ("policy.broker_phone", "Assigned Writing Broker Phone (helper)", "string"),
    ("policy.broker_email", "Assigned Writing Broker Email (helper)", "string"),
    ("policy.generation_date", "Document Generation Date (helper)", "date"),
    ("policy.named_insured_company_name", "Named Insured Company Only (helper)", "string"),
    ("insureds", "Named Insureds", "array"),
    ("insureds[].company_name", "Insured Company Name", "string"),
    ("insureds[].first_name", "Insured First Name", "string"),
    ("insureds[].last_name", "Insured Last Name", "string"),
    ("insureds[].date_of_birth", "Insured Date Of Birth", "date"),
    ("company.name", "Insurance Company", "string"),
    ("line.name", "Line Of Business", "string"),
    ("line.contract_type", "Contract Type", "string"),
)
_CHANGE_DEFINITIONS = (
    ("change.effective_at", "Change Effective At", "string"),
    ("change.premium", "Change Premium", "currency"),
    ("change.notes", "Change Notes", "string"),
)
_CANCELLATION_DEFINITIONS = (
    ("cancellation.effective_at", "Cancellation Effective At", "string"),
    ("cancellation.bound_at", "Cancellation Bound At", "string"),
    ("cancellation.cancellation_type", "Cancellation Type", "string"),
    ("cancellation.reason", "Cancellation Reason", "string"),
)


def base_field_definitions(contract_type, *, change=False, cancellation=False):
    """Paths every issued snapshot exposes, independent of the line's contract.

    Commission data is deliberately not offered: it is internal and must not reach
    client documents by accident. The insurer and line names are available above.
    """
    rows = list(_SHARED_DEFINITIONS)
    rows += [(f"addresses.mailing.{key}", f"Mailing {label}", "string") for key, label in _ADDRESS_PARTS]
    rows += [(f"addresses.branch.{key}", f"Assigned Branch {label}", "string") for key, label in _ADDRESS_PARTS]
    rows += [
        ("addresses.branch.street_display", "Assigned Branch Street Address (combined)", "string"),
        ("addresses.branch.city_province", "Assigned Branch City and Province (combined)", "string"),
    ]
    if contract_type == "auto":
        rows += [(f"addresses.risk.{key}", f"Risk {label}", "string") for key, label in _ADDRESS_PARTS]
    if change:
        rows += _CHANGE_DEFINITIONS
    if cancellation:
        rows += _CANCELLATION_DEFINITIONS
    return _field_definitions(rows)


def _scope(path):
    root = path.split(".", 1)[0]
    return root if root in {"change", "cancellation"} else "policy"


def document_adapter(line, contract_type):
    from app.services.policy import rewrite_lines

    if not contract_type:
        return rewrite_lines.adapter_for(line, require_active=False) if line else None
    adapter = rewrite_lines.adapter_by_key(contract_type)
    if line is not None:
        matches = (
            (contract_type in {"auto", "home", "garage_auto"} and line.coverage_type == contract_type)
            or (contract_type == "commercial" and line.business_segment == "commercial"
                and line.coverage_type not in {"auto", "home", "garage_auto"})
            or contract_type == "form"
        )
        if not matches:
            raise PolicyRewriteQuoteError("The template contract type does not match the selected line.", 422)
    return adapter


def build_field_catalogue(*, line_of_business_id=None, contract_type=None, form_id=None, form_version=None,
                          selection_type="policy"):
    """List the context paths a template for this scope can map, before any policy exists.

    The result is built from the same definitions that validate mappings at generation
    time, so every path offered here is accepted for a policy on the same line.
    """
    line = None
    if line_of_business_id is not None:
        line = db.session.get(models.LineOfBusiness, line_of_business_id)
        if line is None:
            raise PolicyRewriteQuoteError("The selected line of business was not found.", 404)
    adapter = document_adapter(line, contract_type)
    if adapter and adapter.key == "form":
        if not form_id or not form_version:
            raise PolicyRewriteQuoteError("Choose a specific builder form and published version.", 422)
        if coverage_form_version(form_id, form_version) is None:
            raise PolicyRewriteQuoteError("The published form version was not found.", 404)
    elif form_id is not None or form_version is not None:
        raise PolicyRewriteQuoteError("Only Forms templates can select a published form version.", 422)

    definitions = base_field_definitions(
        adapter.key if adapter else None, change=True, cancellation=True,
    )
    if adapter is not None:
        definitions += (
            adapter.document_field_definitions({"form_id": form_id, "form_version": form_version})
            if adapter.key == "form" else adapter.document_field_definitions({})
        )
    validate_selection_type(selection_type, adapter.key if adapter else None)
    definitions += selected_field_definitions(definitions, selection_type)
    if selection_type != "policy":
        collection = "vehicles" if selection_type == "vehicle" else "locations"
        definitions = [field for field in definitions if not field["path"].startswith(f"contract.{collection}")]
    return {
        "contract_type": adapter.key if adapter else None,
        "line_of_business_id": line.id if line else None,
        "form_id": form_id,
        "form_version": form_version,
        "fields": [
            {**field, "scope": _scope(field["path"])}
            for field in _document_fields({}, definitions)
        ],
    }


def validate_selection_type(selection_type, contract_type):
    allowed = {
        "policy": {None, "auto", "home", "commercial", "garage_auto", "form"},
        "vehicle": {"auto"},
        "location": {"home", "commercial", "garage_auto", "form"},
    }
    if contract_type not in allowed.get(selection_type, set()):
        raise PolicyRewriteQuoteError("The selected print context is not available for this document source.", 422)


def selected_field_definitions(definitions, selection_type):
    if selection_type == "policy":
        return []
    prefix = "contract.vehicles[]." if selection_type == "vehicle" else "contract.locations[]."
    root = "selected_vehicle." if selection_type == "vehicle" else "selected_location."
    return [{**field, "path": root + field["path"][len(prefix):]}
            for field in definitions if field["path"].startswith(prefix)]


def coverage_form_version(form_id, number):
    from app.services import coverage_builder_rewrite_forms

    return coverage_builder_rewrite_forms.get_published_version(form_id, number)


def _named_insureds_display(insureds):
    names = []
    for insured in insureds:
        company = (insured.get("company_name") or "").strip()
        person = " ".join(
            part.strip() for part in (insured.get("first_name"), insured.get("last_name"))
            if part and part.strip()
        )
        if company or person:
            names.append(company or person)
    return " & ".join(names)


def build_document_context(quote, revision=None, *, cancellation=None, saved_quote=False,
                           selection_type="policy", selection_key=None, allow_recorded_revision=False):
    """Render a saved quote, or preserve an immutable issue/change/cancellation source."""
    from app.services.policy import rewrite_lines

    if sum((revision is not None, cancellation is not None, saved_quote)) != 1:
        raise PolicyRewriteQuoteError("Select exactly one saved quote, revision or cancellation.", 422)
    if saved_quote:
        if quote.status == "issued":
            from app.services.policy.rewrite_change_service import active_tip, issued_snapshot

            snapshot = issued_snapshot(quote, active_tip(quote))
        else:
            from app.services.policy.rewrite_auto_quote_service import contract_snapshot

            snapshot = deepcopy(contract_snapshot(quote))
    elif revision is not None:
        if revision.quote_id != quote.id:
            raise PolicyRewriteQuoteError("The revision does not belong to this policy.", 404)
        allowed = {"issue", "change_issue"}
        if allow_recorded_revision:
            allowed.update(("review", "change_review", "asset_baseline", "asset_edit"))
        if revision.revision_type not in allowed:
            raise PolicyRewriteQuoteError("Documents can only be built from an issued revision.", 409)
        snapshot = revision.contract_snapshot
    else:
        if cancellation.quote_id != quote.id:
            raise PolicyRewriteQuoteError("The cancellation does not belong to this policy.", 404)
        snapshot = cancellation.contract_snapshot
    if not isinstance(snapshot, dict) or not isinstance(snapshot.get("contract_data"), dict):
        raise PolicyRewriteQuoteError("The saved policy snapshot is invalid.", 409)
    if not isinstance(snapshot.get("commission_basis"), dict):
        raise PolicyRewriteQuoteError("The saved revision commission snapshot is invalid.", 409)

    line = db.session.get(models.LineOfBusiness, quote.line_of_business_id)
    if line is None:
        raise PolicyRewriteQuoteError("The policy line of business is missing.", 409)
    contract = snapshot["contract_data"]
    adapter = rewrite_lines.adapter_for(line, require_active=False, contract=contract)
    if saved_quote and quote.status != "issued" and adapter.key == "form":
        contract = rewrite_lines.freeze_locked_values(quote.account, line, contract)
    if adapter.key == "form":
        from app.services.policy.rewrite_lines.form_documents import build_form_documents

        contract_context, adapter_definitions = build_form_documents(contract)
    else:
        contract_context = adapter.document_context(contract)
        adapter_definitions = adapter.document_field_definitions(contract)
    line_name = snapshot["commission_basis"].get("line_of_business", {}).get("name") or line.name
    company = snapshot["commission_basis"].get("company") or {}
    resolved_addresses = snapshot.get("resolved_addresses") or {}
    document_details = snapshot.get("document_details") or {}
    broker = document_details.get("broker_information") or {}
    broker_email = broker.get("broker_email")
    if "broker_email" not in broker:
        agent_id = (snapshot["commission_basis"].get("agent") or {}).get("id")
        agent = db.session.get(models.User, agent_id) if agent_id else None
        broker_email = agent.email if agent else None
    office = document_details.get("assigned_office")
    if office is None:
        office = assigned_office_details(snapshot["commission_basis"])
    branch = office["branch_address"]
    branch_address = {
        **branch,
        "street_display": ", ".join(filter(None, (branch.get("address1"), branch.get("address2")))) or None,
        "city_province": ", ".join(filter(None, (branch.get("city"), branch.get("province")))) or None,
    }
    insureds = snapshot.get("named_insureds") or []
    data = {
        "policy": {
            "policy_number": quote.policy_number,
            "named_insureds_display": _named_insureds_display(snapshot.get("named_insureds") or []),
            "effective_date": snapshot.get("start_date"),
            "expiry_date": snapshot.get("expiry_date"),
            "premium": snapshot.get("premium"),
            "statement_month": snapshot.get("statement_month"),
            "account_customer_code": quote.client_customer_code,
            "account_primary_phone": document_details.get("account_primary_phone"),
            "brokerage_name": office.get("brokerage_name"),
            "broker_branch_name": broker.get("branch_name"),
            "broker_name": broker.get("broker_name"),
            "broker_phone": broker.get("broker_phone"),
            "broker_email": broker_email,
            "generation_date": app_now().date().isoformat(),
            "named_insured_company_name": next(
                (
                    (row.get("company_name") or "").strip()
                    for row in insureds
                    if isinstance(row, dict) and (row.get("company_name") or "").strip()
                ),
                None,
            ),
        },
        "insureds": deepcopy(snapshot.get("named_insureds") or []),
        "addresses": {
            "mailing": deepcopy(resolved_addresses.get("mailing") or {}),
            "branch": branch_address,
        },
        "company": {
            "name": company.get("name"),
        },
        "line": {
            "name": line_name,
            "contract_type": adapter.key,
        },
        "contract": contract_context,
    }
    if adapter.key == "auto":
        data["addresses"]["risk"] = deepcopy(resolved_addresses.get("risk") or {})
    if revision is not None and revision.revision_type == "change_issue":
        data["change"] = deepcopy(snapshot.get("_change") or {})
    if cancellation is not None:
        data["cancellation"] = {
            "effective_at": local_time(cancellation.effective_at),
            "bound_at": local_time(cancellation.bound_at) if cancellation.bound_at else None,
            "cancellation_type": cancellation.cancellation_type,
            "reason": cancellation.reason,
        }

    data = _safe_document_data(data)
    definitions = [
        *base_field_definitions(
            adapter.key,
            change=revision is not None and revision.revision_type == "change_issue",
            cancellation=cancellation is not None,
        ),
        *adapter_definitions,
    ]
    assets = {"vehicles": [], "locations": []}
    for collection, identity in (
        ("vehicles", "vehicle_key"),
        ("locations", "location_id"),
    ):
        collection_rows = contract.get(collection)
        if collection == "locations" and not isinstance(collection_rows, list):
            collection_rows = contract_context.get("locations")
        for index, row in enumerate(collection_rows or []):
            if collection == "vehicles":
                description = " ".join(str(row.get(key) or "").strip() for key in ("year", "make", "model"))
                label = f"Vehicle {index + 1} - {description}"
                if row.get("vin"):
                    label += f" - {row['vin']}"
            else:
                address = row.get("address") or row.get("property") or row
                description = ", ".join(str(address.get(key) or "").strip()
                                        for key in ("address1", "city") if address.get(key))
                if not description:
                    description = ", ".join(str(address.get(key) or "").strip()
                                            for key in ("risk_address", "risk_city") if address.get(key))
                label = f"Location {index + 1}" + (f" - {description}" if description else "")
            assets[collection].append({"key": row.get(identity), "label": label})
    validate_selection_type(selection_type, adapter.key)
    if selection_type != "policy":
        collection = "vehicles" if selection_type == "vehicle" else "locations"
        matches = [index for index, asset in enumerate(assets[collection]) if asset["key"] == selection_key]
        if selection_key is None or len(matches) != 1:
            raise PolicyRewriteQuoteError(f"Choose a {selection_type} from the selected saved document source.", 422)
        data[f"selected_{selection_type}"] = deepcopy(data["contract"][collection][matches[0]])
        definitions += selected_field_definitions(definitions, selection_type)
    elif selection_key is not None:
        raise PolicyRewriteQuoteError("A whole-policy document does not accept a vehicle or location selection.", 422)
    return {
        "revision_id": revision.id if revision is not None else None,
        "cancellation_id": cancellation.id if cancellation is not None else None,
        "revision_type": revision.revision_type if revision is not None else "quote" if saved_quote else "cancellation",
        "contract_type": adapter.key,
        "form_id": contract.get("form_id") if adapter.key == "form" else None,
        "form_version": contract.get("form_version") if adapter.key == "form" else None,
        "data": data,
        "fields": _document_fields(data, definitions),
        "assets": assets,
    }

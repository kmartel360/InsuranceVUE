"""Build document data from immutable policy-rewrite revision snapshots."""

import re
from copy import deepcopy
from datetime import date

import models
from app.extensions import db
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError


_PRIVATE_OR_INTERNAL_KEYS = {
    "account_number",
    "bank_account",
    "bank_name",
    "bank_number",
    "branch_transit",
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
}
_SENSITIVE_KEY = re.compile(
    r"bank|transit|institution|account.?number|account.?holder|routing", re.I,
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
    ("policy.effective_date", "Effective Date", "date"),
    ("policy.expiry_date", "Expiry Date", "date"),
    ("policy.premium", "Premium", "currency"),
    ("policy.statement_month", "Statement Month", "string"),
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


def build_field_catalogue(*, line_of_business_id=None, contract_type=None):
    """List the context paths a template for this scope can map, before any policy exists.

    The result is built from the same definitions that validate mappings at generation
    time, so every path offered here is accepted for a policy on the same line.
    """
    from app.services.policy import rewrite_lines

    line = None
    adapter = None
    if line_of_business_id is not None:
        line = db.session.get(models.LineOfBusiness, line_of_business_id)
        if line is None:
            raise PolicyRewriteQuoteError("The selected line of business was not found.", 404)
        adapter = rewrite_lines.adapter_for(line, require_active=False)
        if contract_type and adapter.key != contract_type:
            raise PolicyRewriteQuoteError("The template contract type does not match the selected line.", 422)
    elif contract_type:
        adapter = rewrite_lines.adapter_by_key(contract_type)

    definitions = base_field_definitions(
        adapter.key if adapter else None, change=True, cancellation=True,
    )
    if adapter is not None:
        definitions += adapter.line_field_definitions(line)
    return {
        "contract_type": adapter.key if adapter else None,
        "line_of_business_id": line.id if line else None,
        "fields": [
            {**field, "scope": _scope(field["path"])}
            for field in _document_fields({}, definitions)
        ],
    }


def build_document_context(quote, revision=None, *, cancellation=None):
    """Return rendering data from an immutable issued or cancellation snapshot.

    No values are read from the mutable quote or account except the line adapter
    lookup. Policy data comes from the immutable issue, change or cancellation snapshot.
    """
    from app.services.policy import rewrite_lines

    if (revision is None) == (cancellation is None):
        raise PolicyRewriteQuoteError("Select exactly one issued revision or cancellation.", 422)
    if revision is not None:
        if revision.quote_id != quote.id:
            raise PolicyRewriteQuoteError("The revision does not belong to this policy.", 404)
        if revision.revision_type not in {"issue", "change_issue"}:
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
    line_name = snapshot["commission_basis"].get("line_of_business", {}).get("name") or line.name
    company = snapshot["commission_basis"].get("company") or {}
    resolved_addresses = snapshot.get("resolved_addresses") or {}
    data = {
        "policy": {
            "policy_number": snapshot.get("policy_number"),
            "effective_date": snapshot.get("start_date"),
            "expiry_date": snapshot.get("expiry_date"),
            "premium": snapshot.get("premium"),
            "statement_month": snapshot.get("statement_month"),
        },
        "insureds": deepcopy(snapshot.get("named_insureds") or []),
        "addresses": {
            "mailing": deepcopy(resolved_addresses.get("mailing") or {}),
        },
        "company": {
            "name": company.get("name"),
        },
        "line": {
            "name": line_name,
            "contract_type": adapter.key,
        },
        "commission_basis": deepcopy(snapshot["commission_basis"]),
        "contract": adapter.document_context(contract),
    }
    if adapter.key == "auto":
        data["addresses"]["risk"] = deepcopy(resolved_addresses.get("risk") or {})
    if revision is not None and revision.revision_type == "change_issue":
        data["change"] = deepcopy(snapshot.get("_change") or {})
    if cancellation is not None:
        data["cancellation"] = {
            "effective_at": cancellation.effective_at.isoformat(),
            "bound_at": cancellation.bound_at.isoformat() if cancellation.bound_at else None,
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
        *adapter.document_field_definitions(contract),
    ]
    return {
        "revision_id": revision.id if revision is not None else None,
        "cancellation_id": cancellation.id if cancellation is not None else None,
        "revision_type": revision.revision_type if revision is not None else "cancellation",
        "contract_type": adapter.key,
        "data": data,
        "fields": _document_fields(data, definitions),
    }

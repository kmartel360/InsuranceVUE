"""Per-line adapters plugged into the shared policy-rewrite lifecycle."""

from calendar import monthrange
from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any

from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError


@dataclass(frozen=True)
class TermPolicy:
    label: str
    months: tuple[int, ...]
    allow_custom_dates: bool


ANNUAL_OR_CUSTOM = TermPolicy(label="Annual", months=(12,), allow_custom_dates=True)


@dataclass(frozen=True)
class LineAdapter:
    key: str
    label: str
    load_contract: Callable[[dict], dict]
    term_policy: Callable[[Any, dict], TermPolicy]
    # (account, named_insureds, contract, for_review) -> None; raises PolicyRewriteQuoteError.
    validate_contract: Callable[..., None] = lambda account, insureds, contract, for_review: None
    # Lenient contract loader/validator for admin asset corrections; defaults to load_contract/validate_contract.
    load_asset_correction: Callable[[dict], dict] | None = None
    validate_asset_correction: Callable[..., None] | None = None
    snapshot_contract: Callable[[Any, dict], dict] = lambda account, contract: contract
    # (account, contract) -> contract with source-backed values frozen for an issued snapshot.
    freeze_locked_values: Callable[[Any, dict], dict] = lambda account, contract: contract
    prepare_change: Callable[..., dict] | None = None
    # List name -> field that identifies an item across snapshots.
    list_identities: dict[str, str] = field(default_factory=dict)
    # "list.field" values that belong to the old term and are cleared on renewal copy.
    renewal_resets: dict[str, Any] = field(default_factory=dict)
    # (line, loaded_contract) -> stored contract bound to the line's current definition.
    bind_line: Callable[[Any, dict], dict] | None = None
    # (line, copied_contract) -> contract adjusted for the renewal term.
    prepare_renewal: Callable[[Any, dict], dict] | None = None
    # (stored_contract) -> non-blocking messages shown with the quote.
    contract_warnings: Callable[[dict], list[str]] | None = None
    # (contract) -> True when the stored contract belongs to this adapter.
    owns_contract: Callable[[Any], bool] | None = None
    # (stored_contract) -> contract-specific context and stable field definitions.
    document_context: Callable[[dict], dict] = lambda contract: deepcopy(contract)
    document_field_definitions: Callable[[dict], list[dict]] = lambda contract: []


_ADAPTERS: dict[str, LineAdapter] = {}


def register(adapter: LineAdapter) -> LineAdapter:
    _ADAPTERS[adapter.key] = adapter
    return adapter


def registered_keys() -> tuple[str, ...]:
    return tuple(_ADAPTERS)


FORM_KEY = "form"


def _line_key(line):
    if getattr(line, "coverage_builder_rewrite_form_id", None) and FORM_KEY in _ADAPTERS:
        return FORM_KEY
    if (
        getattr(line, "business_segment", None) == "commercial"
        and line.coverage_type not in ("auto", "home", "garage_auto")
        and "commercial" in _ADAPTERS
    ):
        return "commercial"
    if line.coverage_type == "commercial":
        return None
    return line.coverage_type


def _contract_adapter(contract):
    if isinstance(contract, dict):
        for adapter in _ADAPTERS.values():
            if adapter.owns_contract is not None and adapter.owns_contract(contract):
                return adapter
    return None


def adapter_by_key(key) -> LineAdapter:
    adapter = _ADAPTERS.get(key)
    if adapter is None:
        raise PolicyRewriteQuoteError(f"Unknown contract type: {key}.", 422)
    return adapter


def is_supported(line) -> bool:
    return bool(line is not None and _line_key(line) in _ADAPTERS)


def adapter_for(line, *, require_active=True, contract=None) -> LineAdapter:
    """Resolve the adapter from a stored contract first, then from the line."""
    if line is None or (require_active and not line.is_active):
        raise PolicyRewriteQuoteError("Select an active line of business.")
    adapter = _contract_adapter(contract) or _ADAPTERS.get(_line_key(line))
    if adapter is None:
        raise PolicyRewriteQuoteError(
            f"The {line.name} line of business is not supported by the policy rewrite yet.", 422,
        )
    return adapter


def prepare_contract(account, line, named_insureds, contract_data, *, for_review=False, validated=False,
                     adapter_key=None, source_contract=None):
    """Validate and snapshot one line's contract; the lifecycle fields stay shared."""
    adapter = (
        adapter_by_key(adapter_key) if adapter_key
        else adapter_for(line, contract=contract_data if validated else None)
    )
    if line is None or not line.is_active:
        raise PolicyRewriteQuoteError("Select an active line of business.")
    contract = contract_data if validated else adapter.load_contract(contract_data)
    if not validated and adapter.bind_line is not None:
        contract = adapter.bind_line(line, contract)
    if source_contract is not None and adapter.key == "auto":
        from app.services.policy.rewrite_auto_quote_service import validate_auto_contract

        allowed_existing = {
            row["member_id"]
            for row in (source_contract.get("drivers") or [])
            if isinstance(row, dict) and row.get("member_id") is not None
        }
        validate_auto_contract(
            account,
            named_insureds,
            contract,
            for_review=for_review,
            allowed_existing_driver_ids=allowed_existing,
        )
    else:
        adapter.validate_contract(account, named_insureds, contract, for_review)
    return adapter.snapshot_contract(account, contract)


def validate_contract(
    account,
    line,
    named_insureds,
    contract_data,
    *,
    for_review=False,
    validated=False,
    source_contract=None,
):
    adapter = adapter_for(line, require_active=False, contract=contract_data if validated else None)
    contract = contract_data if validated else adapter.load_contract(contract_data)
    if source_contract is not None and adapter.key == "auto":
        from app.services.policy.rewrite_auto_quote_service import validate_auto_contract

        allowed_existing = {
            row["member_id"]
            for row in (source_contract.get("drivers") or [])
            if isinstance(row, dict) and row.get("member_id") is not None
        }
        validate_auto_contract(
            account,
            named_insureds,
            contract,
            for_review=for_review,
            allowed_existing_driver_ids=allowed_existing,
        )
    else:
        adapter.validate_contract(account, named_insureds, contract, for_review)
    return contract


def freeze_locked_values(account, line, contract):
    adapter = adapter_for(line, require_active=False, contract=contract)
    return adapter.freeze_locked_values(account, contract)


def prepare_change_contract(
    account, line, named_insureds, baseline_contract, source_contract, contract_data,
):
    adapter = adapter_for(line, require_active=False, contract=source_contract)
    if adapter.prepare_change is not None:
        return adapter.prepare_change(
            account, named_insureds, baseline_contract, source_contract, contract_data, line=line,
        )
    contract = adapter.load_contract(contract_data)
    adapter.validate_contract(account, named_insureds, contract, False)
    return adapter.snapshot_contract(account, contract)


def copy_contract_for_renewal(line, contract):
    """Copy a contract and clear values that are specific to its expiring term."""
    copied = deepcopy(contract)
    adapter = adapter_for(line, require_active=False, contract=contract)
    for path, reset_value in adapter.renewal_resets.items():
        _reset_path(copied, path.split("."), reset_value)
    if adapter.prepare_renewal is not None:
        copied = adapter.prepare_renewal(line, copied)
    return copied


def _reset_path(value, path, reset_value):
    if isinstance(value, list):
        for item in value:
            _reset_path(item, path, reset_value)
        return
    if not isinstance(value, dict) or not path:
        return
    key, *remaining = path
    if remaining:
        if key in value:
            _reset_path(value[key], remaining, reset_value)
    else:
        value[key] = deepcopy(reset_value)


def contracts_equal(line, before, after):
    adapter = adapter_for(line, require_active=False, contract=before)

    def canonical(value, path=""):
        if isinstance(value, dict):
            return {
                key: canonical(item, f"{path}.{key}" if path else key)
                for key, item in value.items()
            }
        if isinstance(value, list):
            rows = [canonical(item, path) for item in value]
            identity = adapter.list_identities.get(path)
            if identity and all(
                isinstance(row, dict) and identity in row for row in rows
            ):
                keys = [row[identity] for row in rows]
                if len(keys) == len(set(keys)):
                    return sorted(rows, key=lambda row: str(row[identity]))
            return rows
        return value

    return canonical(before) == canonical(after)


def contract_for_snapshot(quote, snapshot):
    """Resolve the owning line and canonical contract without inspecting its shape."""
    import models
    from app.extensions import db

    line = db.session.get(models.LineOfBusiness, quote.line_of_business_id)
    contract = contract_of(snapshot)
    if not isinstance(contract, dict):
        raise PolicyRewriteQuoteError("The saved line contract snapshot is invalid.", 409)
    return adapter_for(line, require_active=False, contract=contract), contract


def add_months(start, months):
    index = start.month - 1 + months
    year = start.year + index // 12
    if year > 9999:
        return None
    month = index % 12 + 1
    return start.replace(year=year, month=month, day=min(start.day, monthrange(year, month)[1]))


def _describe(months):
    return " or ".join("1 year" if value == 12 else f"{value} months" for value in months)


def _valid_month_expiries(start_date, months):
    expiries = set()
    is_month_end = start_date.day == monthrange(start_date.year, start_date.month)[1]
    for count in months:
        target = add_months(start_date, count)
        if target is None:
            continue
        expiries.add(target)
        if is_month_end:
            # Allow month-end & leap-year realignment (e.g., Feb 28 -> Aug 31 or Feb 29).
            expiries.add(target.replace(day=monthrange(target.year, target.month)[1]))
    return expiries


def validate_term(line, contract, start_date, expiry_date, *, is_renewal=False):
    if expiry_date <= start_date:
        raise PolicyRewriteQuoteError("Expiry must be after the effective date.")
    # Issued terms keep their rules even if the line is deactivated later.
    policy = adapter_for(line, require_active=False, contract=contract).term_policy(line, contract or {})
    if policy.allow_custom_dates or is_renewal:
        return policy
    if expiry_date not in _valid_month_expiries(start_date, policy.months):
        raise PolicyRewriteQuoteError(f"{policy.label} terms must be exactly {_describe(policy.months)}.")
    return policy


def renewal_term_warnings(line, contract, start_date, expiry_date):
    """Return non-blocking advisories for non-standard insurer-issued renewal term lengths."""
    if expiry_date <= start_date:
        return []
    policy = adapter_for(line, require_active=False, contract=contract).term_policy(line, contract or {})
    if policy.allow_custom_dates:
        return []
    if expiry_date not in _valid_month_expiries(start_date, policy.months):
        return [
            f"{policy.label} renewal term ({start_date.isoformat()} to {expiry_date.isoformat()}) "
            f"differs from standard {_describe(policy.months)} (e.g., common-expiry alignment)."
        ]
    return []


def contract_of(snapshot):
    """Read the canonical line contract from a rewrite snapshot."""
    return snapshot["contract_data"]


def contract_type(line, contract=None):
    """Name the contract shape a quote uses, e.g. ``auto``, ``home``, ``garage_auto``, or ``form``."""
    adapter = _contract_adapter(contract)
    if adapter is None and line is not None:
        adapter = _ADAPTERS.get(_line_key(line))
    return adapter.key if adapter else None


def contract_warnings(line, contract):
    try:
        adapter = adapter_for(line, require_active=False, contract=contract)
    except PolicyRewriteQuoteError:
        return []
    if adapter.contract_warnings is None or not isinstance(contract, dict):
        return []
    return adapter.contract_warnings(contract)

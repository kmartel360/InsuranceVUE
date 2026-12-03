"""Registry of line-of-business adapters for the policy rewrite."""

from . import auto, commercial, form, garage_auto, home  # noqa: F401  (registers the adapters)
from .base import (
    ANNUAL_OR_CUSTOM,
    LineAdapter,
    TermPolicy,
    adapter_by_key,
    adapter_for,
    add_months,
    contract_for_snapshot,
    contract_of,
    contract_type,
    contract_warnings,
    contracts_equal,
    copy_contract_for_renewal,
    freeze_locked_values,
    is_supported,
    prepare_change_contract,
    prepare_contract,
    register,
    registered_keys,
    renewal_term_warnings,
    validate_contract,
    validate_term,
)

__all__ = [
    "ANNUAL_OR_CUSTOM", "LineAdapter", "TermPolicy", "adapter_by_key", "adapter_for", "add_months", "contract_of",
    "contract_for_snapshot", "contract_type", "contract_warnings", "contracts_equal", "copy_contract_for_renewal", "is_supported",
    "freeze_locked_values", "prepare_change_contract", "prepare_contract", "register", "registered_keys", "renewal_term_warnings",
    "validate_contract", "validate_term",
]

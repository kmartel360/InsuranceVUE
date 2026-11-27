"""Registry of line-of-business adapters for the policy rewrite."""

from .base import (
    ANNUAL_OR_CUSTOM, LineAdapter, TermPolicy, adapter_by_key, adapter_for, add_months, contract_of,
    contract_for_snapshot, contract_type, contract_warnings, contracts_equal, copy_contract_for_renewal, is_supported,
    freeze_locked_values, prepare_change_contract, prepare_contract, register, registered_keys, validate_contract,
    validate_term,
)
from . import auto, commercial, form, garage_auto, home, template  # noqa: F401  (registers the adapters)

__all__ = [
    "ANNUAL_OR_CUSTOM", "LineAdapter", "TermPolicy", "adapter_by_key", "adapter_for", "add_months", "contract_of",
    "contract_for_snapshot", "contract_type", "contract_warnings", "contracts_equal", "copy_contract_for_renewal", "is_supported",
    "freeze_locked_values", "prepare_change_contract", "prepare_contract", "register", "registered_keys",
    "validate_contract", "validate_term",
]

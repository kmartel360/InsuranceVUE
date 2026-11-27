"""Contact-merging helper for reviewed prospect quote imports."""

from __future__ import annotations

import re
from copy import deepcopy
from typing import Any


def append_imported_member_contacts(member: Any, additions: dict[str, Any]) -> dict[str, Any]:
    """Keep existing contacts/primaries and append only distinct reviewed values."""

    def key(field: str, entry: dict[str, Any]) -> Any:
        if field == "phones":
            digits = re.sub(r"\D", "", entry["number"])
            return digits[1:] if len(digits) == 11 and digits.startswith("1") else digits
        if field == "emails":
            return entry["email"].strip().casefold()
        return tuple(
            re.sub(r"\s+", "", entry.get(name) or "").casefold()
            if name == "postal_code"
            else " ".join((entry.get(name) or "").split()).casefold()
            for name in ("address1", "address2", "city", "province", "postal_code")
        )

    merged: dict[str, Any] = {}
    for field in ("phones", "emails", "addresses"):
        if field not in additions:
            continue
        entries = deepcopy(getattr(member, field) or [])
        seen = {key(field, entry) for entry in entries}
        for value in additions[field]:
            identity = key(field, value)
            if identity in seen:
                continue
            entry = deepcopy(value)
            if entries:
                entry["is_primary"] = False
                if field != "addresses" and entry.get("type") == "primary":
                    entry["type"] = "other"
            entries.append(entry)
            seen.add(identity)
        if entries != (getattr(member, field) or []):
            merged[field] = entries
    return merged

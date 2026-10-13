"""Cascades a FormComponent code/field-key rename across downstream data.

Renaming a component's `code` or one of its field_schema fields' `name`/`key`
used to silently orphan every existing CommercialPolicyCoverage.coverage_data
value and DocumentTemplate field mapping that referenced the old key — nothing
pointed at the new one and the old data just became invisible. This service
walks both tables and rewrites the affected keys in place.

Storage shape reminder (see /memories/repo/coverage-architecture.md):
    coverage_data[component.code] = {field_key: value, ...}          # form-type sections
    coverage_data[component.code] = [{field_key: value, ...}, ...]   # repeater/table sections
"""
from __future__ import annotations

from typing import Iterable
from sqlalchemy.orm.attributes import flag_modified

import models


def cascade_component_rename(
    old_code: str,
    new_code: str,
    key_renames: Iterable[tuple[str, str]],
) -> dict:
    """Rewrite coverage_data + document template field mappings for a component rename.

    Args:
        old_code: the component's code before this save.
        new_code: the component's code after this save (same as old_code if unchanged).
        key_renames: list of (old_key, new_key) pairs for fields whose name/key changed.

    Returns:
        {"coverage_records_updated": int, "template_mappings_updated": int}
    """
    key_renames = [(o, n) for o, n in key_renames if o and n and o != n]
    code_changed = bool(old_code) and bool(new_code) and old_code != new_code

    if not code_changed and not key_renames:
        return {"coverage_records_updated": 0, "template_mappings_updated": 0}

    rename_map = dict(key_renames)
    coverage_count = _rename_in_coverage_data(old_code, new_code, rename_map, code_changed)
    template_count = _rename_in_template_mappings(old_code, new_code, rename_map, code_changed)

    return {
        "coverage_records_updated": coverage_count,
        "template_mappings_updated": template_count,
    }


def _rename_fields_in_dict(d: dict, rename_map: dict) -> bool:
    changed = False
    for old_key, new_key in rename_map.items():
        if old_key in d:
            d[new_key] = d.pop(old_key)
            changed = True
    return changed


def _rename_in_coverage_data(old_code: str, new_code: str, rename_map: dict, code_changed: bool) -> int:
    rows = models.CommercialPolicyCoverage.query.filter(
        models.CommercialPolicyCoverage.coverage_data.isnot(None)
    ).all()

    updated = 0
    for row in rows:
        data = row.coverage_data or {}
        if old_code not in data:
            continue

        component_value = data[old_code]
        row_changed = False

        if isinstance(component_value, dict):
            if rename_map and _rename_fields_in_dict(component_value, rename_map):
                row_changed = True
        elif isinstance(component_value, list):
            for item in component_value:
                if isinstance(item, dict) and rename_map and _rename_fields_in_dict(item, rename_map):
                    row_changed = True

        if code_changed:
            data[new_code] = component_value
            del data[old_code]
            row_changed = True

        if row_changed:
            row.coverage_data = data
            flag_modified(row, "coverage_data")
            updated += 1

    return updated


def _rename_in_template_mappings(old_code: str, new_code: str, rename_map: dict, code_changed: bool) -> int:
    templates = models.DocumentTemplate.query.filter(
        models.DocumentTemplate.field_mappings.isnot(None)
    ).all()

    component_table = f"commercial_coverage_component_{old_code}"
    row_table_prefix = f"commercial_coverage_component_{old_code}_row_"

    updated = 0
    for template in templates:
        mappings = template.field_mappings or {}
        database_fields = mappings.get("database_fields") or []
        template_changed = False

        for entry in database_fields:
            source_table = entry.get("source_table") or ""
            source_field = entry.get("source_field") or ""

            if source_table.startswith(row_table_prefix):
                # Per-row pseudo-table (PDF forms) — field is a bare row key, not
                # '<component_code>.<field_key>', since each row resolves as its
                # own flat dict rather than a path into the whole coverage_data blob.
                new_field_key = rename_map.get(source_field, source_field)
                if new_field_key != source_field:
                    entry["source_field"] = new_field_key
                    template_changed = True
                if code_changed:
                    row_suffix = source_table[len(row_table_prefix):]
                    entry["source_table"] = f"commercial_coverage_component_{new_code}_row_{row_suffix}"
                    template_changed = True
                continue

            # Matches both the legacy combined 'commercial_policy_coverage' table and
            # the per-component 'commercial_coverage_component_<code>' virtual table
            # the Source Table picker now saves new mappings against — both store
            # fields the same way, keyed by '<component_code>.<field_key>'.
            if source_table != "commercial_policy_coverage" and source_table != component_table:
                continue
            if "." not in source_field:
                continue
            comp_code, _, field_key = source_field.partition(".")
            if comp_code != old_code:
                continue

            new_field_key = rename_map.get(field_key, field_key)
            new_source_code = new_code if code_changed else old_code
            new_source_field = f"{new_source_code}.{new_field_key}"
            if new_source_field != source_field:
                entry["source_field"] = new_source_field
                template_changed = True
            # The per-component table name embeds the component code directly
            # (unlike the old per-step scheme), so a code rename must also
            # rewrite source_table itself, not just source_field.
            if code_changed and source_table == component_table:
                entry["source_table"] = f"commercial_coverage_component_{new_code}"
                template_changed = True

        if template_changed:
            template.field_mappings = mappings
            flag_modified(template, "field_mappings")
            updated += 1

    return updated

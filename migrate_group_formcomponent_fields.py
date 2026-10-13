"""
One-time data migration: give every FormComponent that has NO field grouping yet
a single colored-panel group wrapping all of its fields (for visual styling in
the component builder / dynamic form renderer).

Components are skipped entirely if ANY of their fields already has a truthy
`group` value — these are considered already handled (fully or partially) and
are left untouched for manual review.

New group uses the same style/shape as every existing group in the DB:
    {"key": "group_<random>", "label": <display_label or name>,
     "background": "#f0f9ff", "borderColor": "#bae6fd"}

Usage:
    python migrate_group_formcomponent_fields.py            # dry run, prints a report, no DB writes
    python migrate_group_formcomponent_fields.py --apply    # commits the changes

Point at a specific DB with the usual DATABASE_URL env var, e.g.:
    DATABASE_URL="postgresql://insurance_user:adminadmin@192.168.0.19:6332/insurance_db" \
        python migrate_group_formcomponent_fields.py
"""
import sys
import uuid

from sqlalchemy.orm.attributes import flag_modified

from app import create_app
import models

GROUP_BACKGROUND = "#f0f9ff"
GROUP_BORDER_COLOR = "#bae6fd"


def new_group_key() -> str:
    return f"group_{uuid.uuid4().hex[:20]}"


def component_already_grouped(fields: list) -> bool:
    return any(isinstance(f, dict) and f.get("group") for f in fields)


def build_updated_schema(component) -> dict:
    schema = dict(component.field_schema or {})
    fields = [dict(f) for f in (schema.get("fields") or [])]
    groups = list(schema.get("groups") or [])

    group_key = new_group_key()
    label = component.display_label or component.name
    groups.append({
        "key": group_key,
        "label": label,
        "background": GROUP_BACKGROUND,
        "borderColor": GROUP_BORDER_COLOR,
    })
    for f in fields:
        f["group"] = group_key

    schema["fields"] = fields
    schema["groups"] = groups
    return schema


def main():
    apply = "--apply" in sys.argv

    app = create_app()
    with app.app_context():
        components = models.FormComponent.query.order_by(models.FormComponent.id).all()

        skipped = []
        to_update = []
        for c in components:
            fields = (c.field_schema or {}).get("fields") or []
            if not fields:
                continue
            if component_already_grouped(fields):
                skipped.append(c)
            else:
                to_update.append(c)

        print(f"Total components: {len(components)}")
        print(f"Already grouped (skipped): {len(skipped)} -> {[c.id for c in skipped]}")
        print(f"To update: {len(to_update)} -> {[c.id for c in to_update]}")
        print()

        for c in to_update:
            updated_schema = build_updated_schema(c)
            n_fields = len(updated_schema["fields"])
            group = updated_schema["groups"][-1]
            print(f"id={c.id} code={c.code!r} -> new group {group['key']!r} label={group['label']!r} ({n_fields} fields)")
            if apply:
                c.field_schema = updated_schema
                flag_modified(c, "field_schema")

        print()
        if apply:
            models.db.session.commit()
            print(f"APPLIED: committed changes for {len(to_update)} components.")
        else:
            print("DRY RUN: no changes written. Re-run with --apply to commit.")


if __name__ == "__main__":
    main()

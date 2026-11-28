"""Seed a basic Coverage Builder Rewrite stub form for Boat / Watercraft and link it to the Boat LOB."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

revision = "seed_boat_basic_stub_form_001"
down_revision = "drop_legacy_document_templates_001"
branch_labels = None
depends_on = None

_COMPONENT_NAME = "Boat / Watercraft Details (Basic)"
_PAGE_NAME = "Boat / Watercraft"
_FORM_NAME = "Boat / Watercraft (Basic)"
_SYSTEM_USER = "system"

# Deterministic lowercase UUIDs so re-runs and tests stay reproducible.
_SECTION_ID = "7d68d601-1000-4000-8000-000000000001"
_VESSEL_GROUP_ID = "7d68d601-2000-4000-8000-000000000001"
_COVERAGE_GROUP_ID = "7d68d601-2000-4000-8000-000000000002"
_PAGE_PLACEMENT_ID = "7d68d601-3000-4000-8000-000000000001"
_FORM_PLACEMENT_ID = "7d68d601-4000-4000-8000-000000000001"


def _field(
    uid: str,
    key: str,
    label: str,
    field_type: str,
    *,
    column: int = 1,
    cell_span: int = 1,
    unit: str = "",
    use_grouping: bool = False,
) -> dict:
    return {
        "id": uid,
        "key": key,
        "label": label,
        "type": field_type,
        "required": False,
        "checkbox_label_position": "right",
        "radio_layout": "horizontal",
        "address_line2": True,
        "default_province": None,
        "member_default": "primary_insured",
        "source": None,
        "label_display": "visible",
        "column": column,
        "cell_span": cell_span,
        "new_line": False,
        "unit": unit,
        "use_grouping": use_grouping,
        "options": [],
    }


def _component_definition() -> dict:
    return {
        "schema_version": 1,
        "layout": "standard",
        "sections": [
            {
                "id": _SECTION_ID,
                "title": "Boat / Watercraft",
                "columns": 2,
                "groups": [
                    {
                        "id": _VESSEL_GROUP_ID,
                        "title": "Vessel Details",
                        "column": 1,
                        "tone": "blue",
                        "kind": "fields",
                        "span": False,
                        "field_columns": 2,
                        "field_layout": "columns",
                        "fields": [
                            _field("7d68d601-5000-4000-8000-000000000001", "vessel_year", "Year", "number", column=1),
                            _field("7d68d601-5000-4000-8000-000000000002", "vessel_make_model", "Make & Model", "text", column=2),
                            _field("7d68d601-5000-4000-8000-000000000003", "hull_length_ft", "Length", "number", column=1, unit="ft"),
                            _field("7d68d601-5000-4000-8000-000000000004", "hull_id_number", "Hull ID / Serial #", "text", column=2),
                            _field("7d68d601-5000-4000-8000-000000000005", "engine_details", "Engine & Horsepower", "text", column=1),
                            _field("7d68d601-5000-4000-8000-000000000006", "mooring_location", "Mooring / Storage Location", "text", column=2),
                        ],
                    },
                    {
                        "id": _COVERAGE_GROUP_ID,
                        "title": "Coverage Summary",
                        "column": 2,
                        "tone": "neutral",
                        "kind": "fields",
                        "span": False,
                        "field_columns": 2,
                        "field_layout": "columns",
                        "fields": [
                            _field("7d68d601-5000-4000-8000-000000000007", "vessel_value", "Agreed / Insured Value", "currency", column=1),
                            _field("7d68d601-5000-4000-8000-000000000008", "liability_limit", "Liability Limit", "currency", column=2),
                            _field("7d68d601-5000-4000-8000-000000000009", "deductible", "Deductible", "currency", column=1),
                            _field("7d68d601-5000-4000-8000-000000000010", "notes", "Vessel & Coverage Notes", "textarea", column=1, cell_span=2),
                        ],
                    },
                ],
            }
        ],
    }


def upgrade() -> None:
    bind = op.get_bind()
    now = datetime.now(UTC).replace(tzinfo=None)

    existing_form_id = bind.execute(
        sa.text("SELECT id FROM coverage_builder_rewrite_forms WHERE name = :name LIMIT 1"),
        {"name": _FORM_NAME},
    ).scalar()

    if existing_form_id is None:
        comp_def = _component_definition()
        comp_json = json.dumps(comp_def)
        comp_id = bind.execute(
            sa.text(
                """
                INSERT INTO coverage_builder_rewrite_components
                    (name, description, definition, published_version, _version, created_by, updated_by, created_at, updated_at)
                VALUES
                    (:name, :description, CAST(:definition AS json), 1, 1, :user, :user, :now, :now)
                RETURNING id
                """
            ),
            {
                "name": _COMPONENT_NAME,
                "description": "Basic vessel identification and coverage summary fields for Boat / Watercraft policies.",
                "definition": comp_json,
                "user": _SYSTEM_USER,
                "now": now,
            },
        ).scalar()

        bind.execute(
            sa.text(
                """
                INSERT INTO coverage_builder_rewrite_versions
                    (component_id, number, name, description, definition, published_by, published_at)
                VALUES
                    (:component_id, 1, :name, :description, CAST(:definition AS json), :user, :now)
                """
            ),
            {
                "component_id": comp_id,
                "name": _COMPONENT_NAME,
                "description": "Basic vessel identification and coverage summary fields for Boat / Watercraft policies.",
                "definition": comp_json,
                "user": _SYSTEM_USER,
                "now": now,
            },
        )

        page_def = {
            "schema_version": 1,
            "components": [
                {
                    "id": _PAGE_PLACEMENT_ID,
                    "key": "vessel_details",
                    "component_id": comp_id,
                    "version": 1,
                }
            ],
        }
        page_json = json.dumps(page_def)
        page_id = bind.execute(
            sa.text(
                """
                INSERT INTO coverage_builder_rewrite_pages
                    (name, description, kind, definition, published_version, _version, created_by, updated_by, created_at, updated_at)
                VALUES
                    (:name, :description, 'standard', CAST(:definition AS json), 1, 1, :user, :user, :now, :now)
                RETURNING id
                """
            ),
            {
                "name": _PAGE_NAME,
                "description": "Basic boat and watercraft policy stub page.",
                "definition": page_json,
                "user": _SYSTEM_USER,
                "now": now,
            },
        ).scalar()

        bind.execute(
            sa.text(
                """
                INSERT INTO coverage_builder_rewrite_page_versions
                    (page_id, number, name, description, kind, definition, published_by, published_at)
                VALUES
                    (:page_id, 1, :name, :description, 'standard', CAST(:definition AS json), :user, :now)
                """
            ),
            {
                "page_id": page_id,
                "name": _PAGE_NAME,
                "description": "Basic boat and watercraft policy stub page.",
                "definition": page_json,
                "user": _SYSTEM_USER,
                "now": now,
            },
        )

        form_def = {
            "schema_version": 1,
            "pages": [
                {
                    "id": _FORM_PLACEMENT_ID,
                    "key": "boat_watercraft",
                    "page_id": page_id,
                    "version": 1,
                    "scope": "policy",
                }
            ],
            "specialty_pages": [],
        }
        form_json = json.dumps(form_def)
        existing_form_id = bind.execute(
            sa.text(
                """
                INSERT INTO coverage_builder_rewrite_forms
                    (name, description, definition, published_version, _version, created_by, updated_by, created_at, updated_at)
                VALUES
                    (:name, :description, CAST(:definition AS json), 1, 1, :user, :user, :now, :now)
                RETURNING id
                """
            ),
            {
                "name": _FORM_NAME,
                "description": "Basic stub form for Boat / Watercraft quotes and policies. Extend anytime in Coverage Builder Rewrite.",
                "definition": form_json,
                "user": _SYSTEM_USER,
                "now": now,
            },
        ).scalar()

        bind.execute(
            sa.text(
                """
                INSERT INTO coverage_builder_rewrite_form_versions
                    (form_id, number, name, description, definition, published_by, published_at)
                VALUES
                    (:form_id, 1, :name, :description, CAST(:definition AS json), :user, :now)
                """
            ),
            {
                "form_id": existing_form_id,
                "name": _FORM_NAME,
                "description": "Basic stub form for Boat / Watercraft quotes and policies. Extend anytime in Coverage Builder Rewrite.",
                "definition": form_json,
                "user": _SYSTEM_USER,
                "now": now,
            },
        )

    # Link any unconfigured Boat LOB to the basic stub form.
    bind.execute(
        sa.text(
            """
            UPDATE policy_type
            SET coverage_builder_rewrite_form_id = :form_id
            WHERE lower(name) = 'boat'
              AND coverage_builder_rewrite_form_id IS NULL
              AND coverage_type IS NULL
            """
        ),
        {"form_id": existing_form_id},
    )


def downgrade() -> None:
    bind = op.get_bind()
    form_id = bind.execute(
        sa.text("SELECT id FROM coverage_builder_rewrite_forms WHERE name = :name LIMIT 1"),
        {"name": _FORM_NAME},
    ).scalar()
    if form_id is not None:
        bind.execute(
            sa.text(
                "UPDATE policy_type SET coverage_builder_rewrite_form_id = NULL WHERE coverage_builder_rewrite_form_id = :form_id"
            ),
            {"form_id": form_id},
        )
        bind.execute(
            sa.text("DELETE FROM coverage_builder_rewrite_forms WHERE id = :form_id"),
            {"form_id": form_id},
        )
    bind.execute(
        sa.text("DELETE FROM coverage_builder_rewrite_pages WHERE name = :name"),
        {"name": _PAGE_NAME},
    )
    bind.execute(
        sa.text("DELETE FROM coverage_builder_rewrite_components WHERE name = :name"),
        {"name": _COMPONENT_NAME},
    )

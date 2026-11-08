"""Remove typed-in dialog values (e.g. banking details) from generation logs.

Keeps only template-mapped database fields in ``field_values_snapshot``.
Failed attempts only ever stored typed-in values, so they are cleared.
Irreversible by design.
"""

import json
import re

import sqlalchemy as sa
from alembic import op


revision = "scrub_generation_log_inputs_001"
down_revision = "rewrite_template_versions_001"
branch_labels = None
depends_on = None

# Backstop in case a banking field was ever mapped under a database-field name.
SENSITIVE_KEY = re.compile(r"bank|transit|institution|account.?(no|num)|routing", re.I)


def _mapping(raw):
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            return {}
    return raw if isinstance(raw, dict) else {}


def _scrub(snapshot, mappings):
    try:
        data = json.loads(snapshot)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    database_names = {m.get("variable_name") for m in mappings.get("database_fields") or [] if isinstance(m, dict)}
    typed_names = {f.get("name") for f in mappings.get("custom_fields") or [] if isinstance(f, dict)}
    kept = {
        key: value
        for key, value in data.items()
        if key in database_names and key not in typed_names and not SENSITIVE_KEY.search(key)
    }
    return json.dumps(kept, default=str)


def upgrade():
    bind = op.get_bind()
    bind.execute(sa.text(
        "UPDATE document_generation_log SET field_values_snapshot = NULL "
        "WHERE success IS NOT TRUE AND field_values_snapshot IS NOT NULL"
    ))
    rows = bind.execute(sa.text(
        "SELECT l.id, l.field_values_snapshot, t.field_mappings "
        "FROM document_generation_log AS l "
        "LEFT JOIN document_templates AS t ON t.id = l.template_id "
        "WHERE l.field_values_snapshot IS NOT NULL"
    )).fetchall()
    update = sa.text("UPDATE document_generation_log SET field_values_snapshot = :snap WHERE id = :id")
    for row_id, snapshot, mappings in rows:
        bind.execute(update, {"id": row_id, "snap": _scrub(snapshot, _mapping(mappings))})


def downgrade():
    pass

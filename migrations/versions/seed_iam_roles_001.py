"""Seed canonical IAM roles (broker, csr, branch_manager, commission_admin, etc.) and assign default broker role."""

import sqlalchemy as sa
from alembic import op

from app.services.auth.permissions import LEGACY_PERMISSION_EXPANSIONS, PRESEEDED_ROLES

revision = "seed_iam_roles_001"
down_revision = "earnings_adjustment_attribution_001"
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()

    roles_tbl = sa.table(
        "roles",
        sa.column("id", sa.Integer),
        sa.column("name", sa.String),
        sa.column("description", sa.String),
        sa.column("permissions", sa.JSON),
    )
    users_tbl = sa.table(
        "users",
        sa.column("id", sa.Integer),
        sa.column("active", sa.Boolean),
        sa.column("is_admin", sa.Boolean),
    )
    roles_users_tbl = sa.table(
        "roles_users",
        sa.column("user_id", sa.Integer),
        sa.column("role_id", sa.Integer),
    )

    existing_roles = {
        str(row.name).lower(): row
        for row in conn.execute(
            sa.select(
                roles_tbl.c.id,
                roles_tbl.c.name,
                roles_tbl.c.description,
                roles_tbl.c.permissions,
            )
        ).fetchall()
    }

    # 1. Expand any retired permission keys (e.g. policies.correct) in already-saved roles
    for row in existing_roles.values():
        if isinstance(row.permissions, list):
            updated = set()
            changed = False
            for key in row.permissions:
                if key in LEGACY_PERMISSION_EXPANSIONS:
                    updated.update(LEGACY_PERMISSION_EXPANSIONS[key])
                    changed = True
                else:
                    updated.add(key)
            if changed:
                conn.execute(
                    roles_tbl.update()
                    .where(roles_tbl.c.id == row.id)
                    .values(permissions=sorted(updated))
                )

    # 2. Insert missing pre-seeded roles or backfill NULL permissions on legacy roles
    for role_def in PRESEEDED_ROLES:
        existing = existing_roles.get(role_def.name.lower())
        perms_list = sorted(role_def.permissions)
        if existing is None:
            conn.execute(
                roles_tbl.insert().values(
                    name=role_def.name,
                    description=role_def.description,
                    permissions=perms_list,
                )
            )
        elif existing.permissions is None:
            conn.execute(
                roles_tbl.update()
                .where(roles_tbl.c.id == existing.id)
                .values(
                    description=existing.description or role_def.description,
                    permissions=perms_list,
                )
            )

    # 3. Assign the `broker` role to any existing active non-admin user with zero roles assigned
    broker_row = conn.execute(
        sa.select(roles_tbl.c.id).where(sa.func.lower(roles_tbl.c.name) == "broker")
    ).fetchone()
    if broker_row is not None:
        broker_role_id = int(broker_row.id)
        assigned_user_ids = {
            int(row.user_id)
            for row in conn.execute(sa.select(roles_users_tbl.c.user_id).distinct()).fetchall()
        }
        active_non_admins = conn.execute(
            sa.select(users_tbl.c.id).where(
                users_tbl.c.active.is_(True),
                users_tbl.c.is_admin.is_(False),
            )
        ).fetchall()
        for (uid,) in active_non_admins:
            if int(uid) not in assigned_user_ids:
                conn.execute(
                    roles_users_tbl.insert().values(
                        user_id=int(uid),
                        role_id=broker_role_id,
                    )
                )


def downgrade():
    # Intentionally preserve roles and user role assignments on downgrade to avoid locking out users.
    pass

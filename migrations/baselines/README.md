# Verified schema-only baseline

## What this captures

[20261102_drop_client_quotes_001.sql](./20261102_drop_client_quotes_001.sql)
is a native PostgreSQL 18.6 **schema-only** dump of `public` from the explicitly
authorized `Remote_dev_18 / insurance_db` source, captured on 2026-11-02.
The source reported Alembic revision `drop_client_quotes_001`.

[The manifest](./20261102_drop_client_quotes_001.json) records the source,
revision, file SHA-256, PostgreSQL major, and catalog fingerprint. It is an
immutable point-in-time reference for the deployed schema, **not a claim that
the ORM and deployed schema already agree**.

The local database at port 6332 belongs to another application. The local Flask
database at port 5432 also differs from the remote schema. Neither was used as
the dump source.

### Capture method

The PostgreSQL tools first confirmed the remote schema and Alembic revision.
Terminal access to the authorized `192.168.0.19:5532` endpoint was then checked
against the same catalog fingerprint. PostgreSQL 18.6 `pg_dump`, executed in the
disposable container, used:

```text
--host=192.168.0.19 --port=5532
--username=insurance_user --dbname=insurance_db
--schema=public --schema-only --no-owner --no-privileges
--lock-wait-timeout=5s
```

The source session additionally used `default_transaction_read_only=on`.
Credentials were supplied privately, not saved in this dump or command arguments.
No source DDL/DML, migration, seed, or data repair was executed.

## Contents and exclusions

- 75 tables, including the empty `alembic_version` table.
- Sequences and ownership dependencies, columns/defaults, constraints, and indexes,
  including migration-only partial unique indexes.
- **No customer rows, users, passwords, OAuth tokens, seed data, sequence counter
  values, owners, or grants.**
- The revision value is in the manifest, not included as source table data.
- This is a `public` application schema snapshot, not a full-cluster backup of
  roles, extensions, privileges, or non-public schemas.

The SHA-256 validates the captured file. The catalog fingerprint compares live
column order/types/defaults/nullability, constraints, indexes, functions, and
triggers. It normalizes ordinal gaps left by dropped columns, because native
dump/restore compacts those gaps without changing live-column order. It does not
compare owners/grants, counter values, or application data.

## Validation and use

Load the disposable connection variables as described in
[testing-postgres.md](../../docs/testing-postgres.md), then run:

```bash
.venv/bin/python -m pytest tests/test_schema_baseline.py -q
.venv/bin/python -m tests.check_migrations --drift-report design_review/baseline_drift.json
```

The loader:

1. Validates the exact disposable server/database/user target.
2. Creates a fresh, random test database on that server.
3. Checks file checksum and rejects unexpected psql meta-commands.
4. Restores the actual captured SQL, not `models.py.create_all()`.
5. Verifies that its schema fingerprint matches the remote source.
6. Inserts only the proven captured revision into `alembic_version`.
7. Applies any migrations after that revision, and compares with ORM metadata.
8. Closes connections and drops only its run-owned database, including on failure.

The only removed lines during DBAPI execution are pg_dump's paired `\restrict`
and `\unrestrict` client meta-commands. The captured SQL file itself is unchanged.

**This is an explicit snapshot bootstrap**, not a fabricated successful replay
of the historical migrations. Existing databases retain their normal Alembic
upgrade path. The historical files and revision graph were not modified.

The loader is deliberately restricted to disposable test databases. Production
new-install automation requires a separately reviewed deployment workflow,
reference-data provisioning, and deployment-specific ownership/privileges. Do not
run this SQL over an existing database or use it to stamp an unverified database.

## Reconciled drift

Restore/catalog parity succeeds. Upgrade from the captured revision now reaches
`schema_index_names_001` with **zero Alembic ORM comparison operations**, recorded
in [baseline_drift.json](../../design_review/baseline_drift.json). The original
52 operations were reconciled as follows:

| Category | Operations | Interpretation |
|---|---:|---|
| Index differences | 21 removals + 19 additions | A new forward migration renames 18 legacy indexes in place. Both partial active-term indexes are now declared in ORM metadata; neither is dropped. |
| FK delete-rule differences | 5 removals + 5 additions | By explicit user decision, ORM metadata now preserves the source's blocking NO ACTION behavior rather than introducing SET NULL. |
| Coverage uniqueness representation | 1 constraint removal | ORM metadata now declares the existing named unique constraint and separate nonunique index; the index operations are counted above. |
| Session table | 1 table removal | The shared migration comparison policy excludes a reflected, unmapped Flask-Session table by its configured name. Other unmapped tables are still reported. |

The FK differences affect `auto_change_log`, `billing_ledger`,
`commercial_coverage_change_log`, `home_policy_change_log`, and `statement_items`.

The checker still exits nonzero on any new difference; it never applies its
autogenerated suggestions. In particular, **do not remove**
`ix_policy_unique_active_identity` or `ix_policy_unique_active_policy_number`
simply to make an ORM comparison quiet.

The uniqueness of active policy numbers remains global, exactly as captured;
this step does not redesign its business scope. Blocking foreign keys require
explicit cleanup before deleting a referenced transaction. They do not by
themselves prevent application code from deliberately clearing a link. The
financial/history correction findings remain open.

The session table is externally managed, not schema-certified by this comparison.
If it is present in ORM metadata (SQLAlchemy session storage is enabled), it is
compared normally. The checker and normal Flask-Migrate autogeneration use the
same exclusion policy, honoring `SESSION_SQLALCHEMY_TABLE`.

### Forward migration and deployment

[schema_index_names_001](../versions/schema_index_names_001.py) is a reversible,
rename-only successor to `drop_client_quotes_001`. Tests verify that all physical
index OIDs/definitions and synthetic rows survive upgrade, downgrade, and
re-upgrade; downgrade restores the original catalog fingerprint. A five-second
lock timeout fails explicitly rather than waiting indefinitely. No indexes are
rebuilt, rows repaired, FK delete rules changed, or session tables dropped.

The new migration has been run **only on disposable test databases**. Deploy it
through the existing, reviewed migration workflow against a database at the
expected prior revision, with normal backup/change-control precautions. A missing
or conflicting index name fails rather than being silently skipped. Do not edit
the captured baseline or old migrations to erase source evidence.

Server defaults/checks, triggers, and data are outside Alembic's full ORM drift
comparison coverage. The separate source fingerprint verifies restoration of
captured definitions, not the correctness of every business rule.

## Historical chain

`python -m tests.check_migrations --historical` still attempts empty historical
`base -> head` and fails at `add_category_type_field` because
`document_categories` is absent. The snapshot provides a verified starting point
for future upgrades; it does not reconstruct the missing original schema.

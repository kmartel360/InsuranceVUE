# Disposable PostgreSQL for backend tests

This standalone Compose project runs PostgreSQL 18, matching the application's
current database major version. It does not start the backend/frontend, mount
application files, or connect to the existing database.

- Host: `127.0.0.1`
- Port: `6432`
- Database/user: `insurance_test`
- Password: randomly generated in ignored `.env.test-db`
- Storage: 512 MiB tmpfs; no persistent database volume
- Container memory limit: 768 MiB

**Stopping/restarting/recreating the container loses all database contents.**
Use synthetic test data only. Do not restore production data into it.
Backend fixtures use a random schema for each test application, rather than a
shared `pytest_schema`. Separate runners can use different schemas; tests within
one application still share that application's schema.

## Create and start

From the repository root, generate a local password once:

```bash
if [ ! -e .env.test-db ]; then
  (umask 077; printf 'TEST_DB_PASSWORD=%s\n' "$(openssl rand -hex 32)" > .env.test-db)
fi

docker compose --env-file .env.test-db -f compose.test-db.yml up -d --wait
```

Always specify this Compose file explicitly. Do not combine it with the
application Compose file or use the application's production environment file.
Do not commit the generated password or print it in logs.

Check readiness or open psql:

```bash
docker compose --env-file .env.test-db -f compose.test-db.yml ps
docker compose --env-file .env.test-db -f compose.test-db.yml exec test-db \
  psql -U insurance_test -d insurance_test
```

## Connect tests

The backend uses SQLAlchemy's psycopg 3 driver. In a dedicated test shell:

```bash
set -a
. ./.env.test-db
set +a
export TEST_DATABASE_URL="postgresql+psycopg://insurance_test:${TEST_DB_PASSWORD}@127.0.0.1:6432/insurance_test"
```

Use `TEST_DATABASE_URL` only in the test shell; do not overwrite the application's
`DATABASE_URL` or development configuration.

**The database is initially empty.** Starting it does not apply migrations or seed
application data. The [shared fixture](../tests/conftest.py) now requires the exact
disposable target above, creates ORM tables in a run-owned random schema, and
cleans only that schema without terminating other sessions.

Run fixture safety and database smoke tests:

```bash
.venv/bin/python -m pytest tests/test_database_safety.py tests/test_database_fixtures.py -q
```

Check the captured remote schema baseline and subsequent migrations separately:

```bash
.venv/bin/python -m tests.check_migrations
```

The [schema-only baseline](../migrations/baselines/README.md) restores into a
fresh random database on this service, matches its authorized remote source
catalog, and records the proven captured revision. The checker applies subsequent
migrations and cleans up its database afterward.

**Current result:** restore from `drop_client_quotes_001`, upgrade to the current
Alembic head (`seed_iam_roles_001`), and ORM comparison pass with zero drift
operations. The checker remains strict and never auto-applies comparison
suggestions. The Flask-Session-owned table is explicitly outside application-
owned comparison when not mapped. See the baseline notes for the scope and
limitations of this result.

Run focused restore, constraint, and reversible migration tests:

```bash
.venv/bin/python -m pytest tests/test_schema_baseline.py tests/test_schema_reconciliation.py -q
```

Historical empty-schema replay remains available with `--historical` and still
fails at `add_category_type_field` because the original initial schema is missing.
See [migration status and test guarantees](../tests/README.md).

These commands explicitly read `TEST_DATABASE_URL`. Do not assume the production
application factory or a generic `FLASK_APP=app:create_app flask db upgrade` uses
that variable.

## Reset or remove

Reset to an empty database by recreating only this project's service:

```bash
docker compose --env-file .env.test-db -f compose.test-db.yml up -d --force-recreate --wait
```

Remove this project's container and network:

```bash
docker compose --env-file .env.test-db -f compose.test-db.yml down
```

The existing application database and its volumes are not part of this project.
The password file remains available for the next run. Local processes able to
read that file can access the test database; localhost binding is not per-user
isolation on a shared workstation.

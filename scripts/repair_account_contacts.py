"""Preview-first repair of Account JSON-null contacts; never starts the app."""

import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import sys
from uuid import uuid4

from marshmallow import Schema, ValidationError, fields, validate, validates_schema
import sqlalchemy as sa

import models


CONTACT_FIELDS = ("phones", "emails")
ACCOUNT = models.Account.__table__
AUDIT = models.AuditLog.__table__
KIND = "account_contact_repair"


class RepairConflict(RuntimeError):
    pass


class TargetSchema(Schema):
    database = fields.String(required=True)
    address = fields.String(required=True, allow_none=True)
    port = fields.Integer(required=True, allow_none=True)
    schema = fields.String(required=True)


class RowSchema(Schema):
    customer_code = fields.String(required=True, validate=validate.Regexp(r"^[0-9]{6}$"))
    version = fields.Integer(required=True, strict=True, validate=validate.Range(min=1))
    fields = fields.List(
        fields.String(validate=validate.OneOf(CONTACT_FIELDS)),
        required=True, validate=validate.Length(min=1, max=2),
    )

    @validates_schema
    def unique_fields(self, data, **kwargs):
        if len(set(data["fields"])) != len(data["fields"]):
            raise ValidationError("Duplicate contact fields.")


class PreviewSchema(Schema):
    format = fields.String(required=True, validate=validate.Equal("account-json-null-v1"))
    operation_id = fields.UUID(required=True)
    target = fields.Nested(TargetSchema, required=True)
    rows = fields.List(fields.Nested(RowSchema), required=True)

    @validates_schema
    def unique_accounts(self, data, **kwargs):
        codes = [row["customer_code"] for row in data["rows"]]
        if len(codes) != len(set(codes)):
            raise ValidationError("Duplicate Accounts.")


def target(connection):
    return dict(connection.execute(sa.text(
        "SELECT current_database() AS database, inet_server_addr()::text AS address, "
        "inet_server_port() AS port, current_schema() AS schema"
    )).mappings().one())


def preview(connection):
    columns = [
        ACCOUNT.c.customer_code, ACCOUNT.c._version,
        *(sa.func.json_typeof(ACCOUNT.c[name]).label(name) for name in CONTACT_FIELDS),
    ]
    candidates = connection.execute(sa.select(*columns).where(sa.or_(
        *(sa.func.json_typeof(ACCOUNT.c[name]) == "null" for name in CONTACT_FIELDS)
    )).order_by(ACCOUNT.c.customer_code)).mappings()
    return {
        "format": "account-json-null-v1",
        "operation_id": str(uuid4()),
        "target": target(connection),
        "rows": [{
            "customer_code": row["customer_code"],
            "version": row["_version"],
            "fields": [name for name in CONTACT_FIELDS if row[name] == "null"],
        } for row in candidates],
    }


def apply(connection, manifest, operator):
    """Caller owns the transaction; any exception must roll the entire batch back."""
    data = PreviewSchema().load(manifest)
    operator = fields.String(
        required=True, validate=validate.Length(min=1, max=128),
    ).deserialize(operator)
    if not operator.strip():
        raise ValidationError("An accountable operator is required.")
    if data["target"] != target(connection):
        raise RepairConflict("Preview target differs from the connected database/schema.")
    digest = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    note = f"{data['operation_id']}:{digest}"
    rows = sorted(data["rows"], key=lambda row: row["customer_code"])
    locked = connection.execute(sa.select(
        ACCOUNT.c.customer_code, ACCOUNT.c._version,
    ).where(ACCOUNT.c.customer_code.in_([row["customer_code"] for row in rows]))
        .order_by(ACCOUNT.c.customer_code).with_for_update()).mappings().all()
    audited = set(connection.execute(sa.select(AUDIT.c.entity_id).where(
        AUDIT.c.entity_type == KIND, AUDIT.c.note == note,
    )).scalars())
    if audited:
        if audited == {row["customer_code"] for row in rows}:
            return {"status": "already_applied", "accounts": 0, "fields": 0}
        raise RepairConflict("Partial repair audit found; investigate before retrying.")
    versions = {row["customer_code"]: row["_version"] for row in locked}
    for row in rows:
        if versions.get(row["customer_code"]) != row["version"]:
            raise RepairConflict("Account missing or version changed; review a new preview.")
        conditions = [
            ACCOUNT.c.customer_code == row["customer_code"],
            ACCOUNT.c._version == row["version"],
            *(sa.func.json_typeof(ACCOUNT.c[name]) == "null" for name in row["fields"]),
        ]
        result = connection.execute(sa.update(ACCOUNT).where(*conditions).values({
            **{name: [] for name in row["fields"]},
            "_version": ACCOUNT.c._version + 1,
        }))
        if result.rowcount != 1:
            raise RepairConflict("Contact before-state changed; entire repair must roll back.")
        # Core writes bypass ORM versioning, so the guarded update advances it explicitly.
        connection.execute(sa.insert(AUDIT).values(
            operator=operator, operation="update", entity_type=KIND,
            entity_id=row["customer_code"], note=note, timestamp=datetime.utcnow(),
            changes=json.dumps({
                "version_before": row["version"],
                "fields": {
                    name: {"old": {"storage": "json_null"}, "new": []}
                    for name in row["fields"]
                },
            }),
        ))
    return {
        "status": "applied", "accounts": len(rows),
        "fields": sum(len(row["fields"]) for row in rows),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("preview")
    build.add_argument("--out", type=Path, required=True)
    execute = commands.add_parser("apply")
    execute.add_argument("--preview", type=Path, required=True)
    execute.add_argument("--operator", required=True)
    execute.add_argument("--approve-operation", required=True)
    args = parser.parse_args(argv)
    url = os.environ.get("REPAIR_DATABASE_URL")
    if not url:
        parser.error("REPAIR_DATABASE_URL must explicitly identify the intended target.")
    engine = sa.create_engine(url, hide_parameters=True, connect_args={"connect_timeout": 5})
    try:
        if engine.dialect.name != "postgresql":
            parser.error("Only PostgreSQL is supported.")
        with engine.connect() as connection:
            with connection.begin():
                connection.exec_driver_sql("SET LOCAL statement_timeout = '15s'")
                connection.exec_driver_sql("SET LOCAL lock_timeout = '2s'")
                if args.command == "preview":
                    connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                    document = preview(connection)
                    # The manifest contains Account identifiers: create privately, never overwrite.
                    with os.fdopen(
                        os.open(args.out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w"
                    ) as output:
                        json.dump(document, output, indent=2)
                    print(json.dumps({"status": "preview", "accounts": len(document["rows"])}))
                else:
                    document = json.loads(args.preview.read_text())
                    if args.approve_operation != document.get("operation_id"):
                        parser.error("Approval must match the reviewed preview's operation_id.")
                    result = apply(connection, document, args.operator)
            if args.command == "apply":
                print(json.dumps(result))
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(main())

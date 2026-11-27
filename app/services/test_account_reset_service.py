"""Explicit, fail-closed removal of fake Accounts, independent of lifecycle services."""

import hashlib
import json
import uuid
from pathlib import Path

import sqlalchemy as sa

import models
from app.db import utc_now
from app.extensions import db
from app.utils.core.audit import create_audit_log
from app.utils.core.settings_service import SettingsService
from app.utils.documents.file_storage import FileStorageService

SETTING = "testing.account_reset_enabled"

# Only these ownership edges may expand deletion scope. Other references block it.
OWNERS = {
    "policy_term": ("policy_id", "policy"),
    "policy_transactions": ("policy_id", "policy_term"),
    "policy_insureds": ("policy_id", "policy_term"),
    "commission_calculations": ("policy_id", "policy_term"),
    "commission_allocations": ("transaction_id", "policy_transactions"),
    "billing_ledger": ("policy_id", "policy_term"),
    "auto_vehicle": ("auto_policy_id", "auto_policy"),
    "auto_driver": ("auto_policy_id", "auto_policy"),
    "auto_vehicle_coverage": ("auto_vehicle_id", "auto_vehicle"),
    "auto_change_log": ("auto_policy_id", "auto_policy"),
    "home_policy_details": ("home_policy_id", "home_policy"),
    "home_policy_change_log": ("home_policy_id", "home_policy"),
    "commercial_policy_coverage_location": ("coverage_id", "commercial_policy_coverage"),
    "commercial_coverage_change_log": ("coverage_id", "commercial_policy_coverage"),
    "policy_rewrite_revisions": ("quote_id", "policy_rewrite_quotes"),
    "policy_rewrite_transactions": ("quote_id", "policy_rewrite_quotes"),
    "policy_rewrite_changes": ("quote_id", "policy_rewrite_quotes"),
    "policy_rewrite_cancellations": ("quote_id", "policy_rewrite_quotes"),
    "policy_rewrite_lifecycle_transactions": ("quote_id", "policy_rewrite_quotes"),
}
ACCOUNT_TABLES = (
    "policy", "policy_term", "policy_transactions", "auto_policy", "home_policy",
    "policy_rewrite_quotes", "documents", "client_document", "client_activities",
    "commercial_policy_coverage", "document_generation_log",
)
# These links participate in checks/partial uniqueness and must survive until deletion.
CONSTRAINED_DELETE_EDGES = {
    ("policy_rewrite_quotes", "renewal_of_id"),
    ("policy_rewrite_transactions", "change_id"),
    ("policy_rewrite_transactions", "reversal_of_id"),
    ("policy_rewrite_revisions", "change_id"),
    ("policy_rewrite_lifecycle_transactions", "original_change_transaction_id"),
    ("policy_rewrite_lifecycle_transactions", "renewal_transaction_id"),
    ("policy_rewrite_lifecycle_transactions", "inverse_of_id"),
    ("policy_rewrite_lifecycle_transactions", "adjustment_of_id"),
}


class TestResetError(Exception):
    def __init__(self, message, status=409):
        super().__init__(message)
        self.status = status


def enabled(lock=False):
    if lock:
        db.session.execute(sa.text("SET LOCAL lock_timeout = '3s'"))
    stmt = sa.select(models.SystemSettings).where(
        models.SystemSettings.key == SETTING,
        models.SystemSettings.category == "system",
    )
    if lock:
        stmt = stmt.with_for_update()
    setting = db.session.execute(stmt).scalar_one_or_none()
    return bool(setting and setting.value_type == "bool" and setting.get_typed_value() is True)


def require_enabled(lock=False):
    if not enabled(lock):
        raise TestResetError("Test-account reset is disabled in System Settings.", 403)


def _tables():
    return db.metadata.tables


def lock_reset_tables():
    # Non-FK account codes and JSON Member references require a write barrier too.
    names = set(ACCOUNT_TABLES) | set(OWNERS) | {
        "account", "account_member_links", "account_members", "google_contact",
        "google_contact_clients", "referral", "statement_items", "test_account_resets",
        models.DocumentTemplate.__tablename__, models.CommAppDocumentTemplate.__tablename__,
    }
    for table in _tables().values():
        if any(fk.column.table.name in names for fk in table.foreign_keys):
            names.add(table.name)
    quote = db.engine.dialect.identifier_preparer.quote
    db.session.execute(sa.text("SET LOCAL lock_timeout = '3s'"))
    db.session.execute(sa.text(
        "LOCK TABLE " + ", ".join(quote(name) for name in sorted(names)) + " IN EXCLUSIVE MODE"
    ))


def _rows(name, condition):
    table = _tables()[name]
    return list(db.session.execute(sa.select(table).where(condition).order_by(*table.primary_key)).mappings())


def _member_ids(value):
    if isinstance(value, dict):
        result = {value["member_id"]} if isinstance(value.get("member_id"), int) else set()
        return result | set().union(*(_member_ids(item) for item in value.values()))
    if isinstance(value, list):
        return set().union(*(_member_ids(item) for item in value))
    return set()


def _files(customer_code, documents, legacy_documents):
    # Destructive operations must not use a worker's stale cache or storage-error fallback.
    setting = SettingsService.get_setting_object("documents.client_storage_path")
    storage = FileStorageService.BASE_UPLOAD_DIR
    if setting:
        if setting.value_type != "string" or not setting.value or not setting.value.strip():
            raise TestResetError("The configured document storage path is invalid; reset refused.")
        storage = Path(setting.value)
        if not storage.is_absolute():
            storage = FileStorageService.PROJECT_ROOT / storage
    if storage.is_symlink():
        raise TestResetError("The document storage root must not be a symlink.")
    root = storage.resolve()
    if root == Path(root.anchor) or root in (Path.home().resolve(), FileStorageService.PROJECT_ROOT.resolve()):
        raise TestResetError("Unsafe document storage root; reset refused.")
    if root.exists() and not root.is_dir():
        raise TestResetError("The document storage root is not a directory; reset refused.")
    directories = []
    files = []
    if root.exists():
        for directory in sorted(root.iterdir()):
            if directory.name != customer_code and not directory.name.endswith(f"_{customer_code}"):
                continue
            if directory.is_symlink() or not directory.is_dir():
                raise TestResetError("An account document directory is unsafe; reset refused.")
            directories.append(directory)
    owned = set()
    for directory in directories:
        for path in [directory, *sorted(directory.rglob("*"))]:
            if path.is_symlink():
                raise TestResetError("Account storage contains symlinks; reset refused.")
            if path.is_dir():
                continue
            if not path.is_file():
                raise TestResetError("Account storage contains a non-file entry; reset refused.")
            stat = path.stat()
            owned.add(path.resolve())
            files.append({
                "path": str(path.resolve()), "inode": stat.st_ino, "device": stat.st_dev,
                "size": stat.st_size, "mtime_ns": stat.st_mtime_ns,
            })
    for document in documents:
        if document["user_id"] is not None or document["document_type"] != "client":
            raise TestResetError("A document is also a business/tax document; reset refused.")
        for field in ("file_path", "pdf_version_path"):
            raw = document[field]
            if not raw:
                continue
            path = Path(raw)
            path = path if path.is_absolute() else FileStorageService.PROJECT_ROOT / path
            if path.is_symlink() or not any(path.resolve().is_relative_to(directory) for directory in directories):
                raise TestResetError("A document points outside this Account's storage; reset refused.")
    for document in legacy_documents:
        filename = document["filename"]
        if Path(filename).is_absolute():
            path = Path(filename)
            if path.is_symlink() or not any(path.resolve().is_relative_to(directory) for directory in directories):
                raise TestResetError("A legacy document points outside owned storage; reset refused.")
        elif not any(path.name == filename or str(path).endswith("/" + filename) for path in owned):
            raise TestResetError("A legacy document file cannot be located safely; reset refused.")
    for document in _rows("client_document", models.ClientDocument.__table__.c.client_customer_code != customer_code):
        path = Path(document["filename"])
        possible_paths = [path] if path.is_absolute() else [
            FileStorageService.PROJECT_ROOT / path, root / path,
        ]
        if any(candidate.resolve().is_relative_to(directory) for candidate in possible_paths for directory in directories):
            raise TestResetError("Another legacy document shares this Account's storage; reset refused.")
    # Another account or template must never share a file in the removed directory.
    for model, fields in (
        (models.Document, ("file_path", "pdf_version_path")),
        (models.DocumentTemplate, ("template_path",)),
        (models.CommAppDocumentTemplate, ("file_path",)),
    ):
        for record in db.session.execute(sa.select(model.__table__)).mappings():
            if model is models.Document and record["client_customer_code"] == customer_code:
                continue
            for field in fields:
                raw = record.get(field)
                if raw:
                    path = Path(raw)
                    path = path if path.is_absolute() else FileStorageService.PROJECT_ROOT / path
                    if any(path.resolve().is_relative_to(directory) for directory in directories):
                        raise TestResetError("Another record shares this Account's document storage; reset refused.")
    return {"root": str(root), "directories": [str(path) for path in directories], "files": files}


def preview(account):
    if not account.is_test_data:
        raise TestResetError("Explicitly mark this Account as fake test data before resetting it.")
    pending = db.session.execute(
        sa.select(models.TestAccountReset).where(
            models.TestAccountReset.customer_code == account.customer_code,
            models.TestAccountReset.completed_at.is_(None),
        )
    ).scalars().first()
    if pending:
        raise TestResetError(f"Finish pending file cleanup {pending.id} before resetting this account code again.")
    tables = _tables()
    code = account.customer_code
    plan = {"account": _rows("account", tables["account"].c.customer_code == code)}
    for name in ACCOUNT_TABLES:
        plan[name] = _rows(name, tables[name].c.client_customer_code == code)
    for name in ("account_member_links", "google_contact_clients"):
        plan[name] = _rows(name, tables[name].c.customer_code == code)
    for name in OWNERS:
        plan.setdefault(name, [])
    for _ in range(len(OWNERS)):
        changed = False
        for child, (column, parent) in OWNERS.items():
            ids = {row["id"] for row in plan[parent]}
            found = _rows(child, tables[child].c[column].in_(ids))
            merged = {row["id"]: row for row in [*plan[child], *found]}
            if len(merged) != len(plan[child]):
                plan[child] = list(merged.values())
                changed = True
        if not changed:
            break
    # Ownership may not spread across Accounts through contradictory links.
    for name in ACCOUNT_TABLES:
        if any(row["client_customer_code"] != code for row in plan[name]):
            raise TestResetError(f"Cross-account ownership in {name}; reset refused.")
    for name in ("auto_policy", "home_policy"):
        for row in plan[name]:
            if row["linked_policy_id"] and row["linked_policy_id"] not in {term["id"] for term in plan["policy_term"]}:
                raise TestResetError(f"{name} links to another Account's policy; reset refused.")
        linked_ids = {row[name + "_id"] for row in plan["policy_term"] if row[name + "_id"]}
        if not linked_ids.issubset({row["id"] for row in plan[name]}):
            raise TestResetError(f"A policy uses an unowned {name} record; reset refused.")
    candidates = {row["member_id"] for row in plan["account_member_links"]} | {
        row["member_id"] for row in plan["policy_insureds"] + plan["auto_driver"]
    }
    candidates |= set().union(*(
        _member_ids(row["named_insureds"]) | _member_ids(row["contract_data"])
        for row in plan["policy_rewrite_quotes"]
    ))
    for row in plan["policy_rewrite_revisions"]:
        candidates |= _member_ids(row["contract_snapshot"])
    for row in plan["policy_rewrite_changes"]:
        candidates |= _member_ids(row["contract_snapshot"])
    external_members = set()
    for quote in _rows("policy_rewrite_quotes", tables["policy_rewrite_quotes"].c.client_customer_code != code):
        external_members |= _member_ids(quote["named_insureds"]) | _member_ids(quote["contract_data"])
    external_revisions = db.session.execute(
        sa.select(models.PolicyRewriteRevision.contract_snapshot).join(
            models.PolicyRewriteQuote, models.PolicyRewriteRevision.quote_id == models.PolicyRewriteQuote.id,
        ).where(models.PolicyRewriteQuote.client_customer_code != code)
    ).scalars()
    for snapshot in external_revisions:
        external_members |= _member_ids(snapshot)
    external_changes = db.session.execute(
        sa.select(models.PolicyRewriteChange.contract_snapshot).join(
            models.PolicyRewriteQuote, models.PolicyRewriteChange.quote_id == models.PolicyRewriteQuote.id,
        ).where(models.PolicyRewriteQuote.client_customer_code != code)
    ).scalars()
    for snapshot in external_changes:
        external_members |= _member_ids(snapshot)
    preserved = []
    plan["account_members"] = []
    for row in _rows("account_members", tables["account_members"].c.id.in_(candidates)):
        shared = row["id"] in external_members or row["google_contact_id"] is not None
        for name, column in (
            ("account_member_links", "member_id"), ("policy_insureds", "member_id"),
            ("auto_driver", "member_id"), ("google_contact", "matched_member_id"),
        ):
            planned_ids = {item["id"] for item in plan.get(name, [])}
            refs = _rows(name, tables[name].c[column] == row["id"])
            shared |= any(ref["id"] not in planned_ids for ref in refs)
        (preserved if shared else plan["account_members"]).append(row)
    # Fail on ANY unexpected inbound reference, including future CASCADE/SET NULL additions.
    blockers = []
    for table in tables.values():
        for fk in table.foreign_keys:
            parent = fk.column.table.name
            if not plan.get(parent):
                continue
            values = {row[fk.column.name] for row in plan[parent]}
            refs = _rows(table.name, fk.parent.in_(values))
            keys = {tuple(row[col.name] for col in table.primary_key) for row in plan.get(table.name, [])}
            if any(tuple(row[col.name] for col in table.primary_key) not in keys for row in refs):
                blockers.append(f"{table.name}.{fk.parent.name}")
    if db.session.execute(
        sa.select(models.GoogleContact.id).where(
            sa.or_(
                models.GoogleContact.matched_client_id == code,
                models.GoogleContact.best_candidate_id == code,
            )
        )
    ).first():
        blockers.append("Google contact account matching (unlink first)")
    if blockers:
        raise TestResetError("References outside reset scope: " + ", ".join(sorted(set(blockers))))
    manifest = _files(code, plan["documents"], plan["client_document"])
    payload = {
        "rows": {name: sorted([dict(row) for row in rows], key=lambda row: json.dumps(row, sort_keys=True, default=str))
                 for name, rows in sorted(plan.items())},
        "preserved": [dict(row) for row in preserved], "manifest": manifest,
    }
    token = hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()
    public = {
        "customer_code": code, "account_name": account.name, "version": account.version,
        "preview_token": token,
        "counts": {name: len(rows) for name, rows in plan.items() if rows},
        "preserved_member_ids": [row["id"] for row in preserved],
        "file_count": len(manifest["files"]),
        "file_bytes": sum(item["size"] for item in manifest["files"]),
    }
    return public, plan, manifest


def delete_rows(account, expected_token):
    public, plan, manifest = preview(account)
    if public["preview_token"] != expected_token:
        raise TestResetError("The reset preview changed. Reload and review it before confirming again.")
    # Break only nullable edges INSIDE the approved deletion set, never external references.
    for name, rows in plan.items():
        table = _tables()[name]
        for fk in table.foreign_keys:
            if (
                fk.parent.nullable and (name, fk.parent.name) not in CONSTRAINED_DELETE_EDGES
                and plan.get(fk.column.table.name) and rows
            ):
                pk = list(table.primary_key)[0]
                db.session.execute(table.update().where(
                    pk.in_([row[pk.name] for row in rows]),
                ).values({fk.parent.name: None}))
    remaining = {name for name, rows in plan.items() if rows}
    while remaining:
        ready = [
            name for name in remaining
            if not any(
                fk.column.table.name == name and (
                    not fk.parent.nullable or (child, fk.parent.name) in CONSTRAINED_DELETE_EDGES
                )
                for child in remaining - {name} for fk in _tables()[child].foreign_keys
            )
        ]
        if not ready:
            raise TestResetError("Unexpected deletion dependency cycle; reset refused.")
        for name in sorted(ready):
            table = _tables()[name]
            pk = list(table.primary_key)[0]
            db.session.execute(table.delete().where(pk.in_([row[pk.name] for row in plan[name]])))
            remaining.remove(name)
    receipt = models.TestAccountReset(
        id=str(uuid.uuid4()), customer_code=account.customer_code, file_manifest=manifest,
    )
    db.session.add(receipt)
    create_audit_log(
        db, "test_reset", "account", account.customer_code,
        changes=public, note="Permanently removed explicitly marked fake test data; audit and shared configuration retained.",
    )
    db.session.commit()
    return receipt


def cleanup_files(receipt):
    if receipt.completed_at:
        return
    manifest = receipt.file_manifest
    root = Path(manifest["root"])
    if root.is_symlink() or root.resolve() != root:
        raise TestResetError("Storage root changed; cleanup refused.")
    directories = [Path(path) for path in manifest["directories"]]
    for directory in directories:
        if directory.parent != root or (
            directory.name != receipt.customer_code and not directory.name.endswith("_" + receipt.customer_code)
        ):
            raise TestResetError("Unsafe cleanup directory; cleanup refused.")
        if directory.is_symlink():
            raise TestResetError("Storage directory changed to a symlink; cleanup refused.")
    for entry in manifest["files"]:
        path = Path(entry["path"])
        if path.is_symlink() or not any(path.is_relative_to(directory) for directory in directories):
            raise TestResetError("Unsafe cleanup file; cleanup refused.")
        if path.resolve() != path:
            raise TestResetError("Storage contains a changed symlink; cleanup refused.")
        try:
            stat = path.stat()
        except FileNotFoundError:
            continue
        if any(getattr(stat, "st_" + key) != entry[key] for key in ("size", "mtime_ns")) or (
            stat.st_ino != entry["inode"] or stat.st_dev != entry["device"]
        ):
            raise TestResetError("A file changed after reset. It was not deleted; manual review is required.")
        path.unlink()
    for directory in directories:
        if directory.exists():
            # Never recursively remove unknown files created after preview.
            children = sorted((p for p in directory.rglob("*") if p.is_dir()), key=lambda p: len(p.parts), reverse=True)
            for child in [*children, directory]:
                if child.is_symlink() or child.resolve() != child:
                    raise TestResetError("A storage directory changed; cleanup refused.")
                child.rmdir()
    receipt.completed_at = utc_now()
    db.session.commit()

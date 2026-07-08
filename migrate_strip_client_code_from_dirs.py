#!/usr/bin/env python3
"""
migrate_strip_client_code_from_dirs.py
=======================================
One-shot migration: rename client document directories from
    {code}_{name}/   →   {name}/
and update all Document.file_path records in the database accordingly.

Usage
-----
    # Dry run (prints what would happen, makes no changes)
    python migrate_strip_client_code_from_dirs.py --dry-run

    # Live run
    python migrate_strip_client_code_from_dirs.py

The script is idempotent: directories whose names don't start with a
six-digit code prefix are left untouched.
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

# ── Bootstrap Flask app context ───────────────────────────────────────────────
sys.path.insert(0, str(Path(__file__).parent))
from run import app  # noqa: E402

_CODE_PREFIX = re.compile(r'^(\d{6})_(.+)$')   # matches "158317_Martel_Kevin"
_CODE_ONLY   = re.compile(r'^(\d{6})$')         # matches "073582"


def _strip_prefix(dir_name: str) -> tuple[str, str] | None:
    """Return (customer_code, new_name) with the code prefix removed.

    Returns ``None`` if the name does not match the old format.
    """
    m = _CODE_PREFIX.match(dir_name)
    if m:
        return m.group(1), m.group(2)   # (code, name-without-prefix)
    return None


def run(dry_run: bool = False) -> None:
    with app.app_context():
        from app.extensions import db
        from models import Document

        # Resolve the real upload directory.  _get_upload_dir() may return a
        # path built from the wrong PROJECT_ROOT constant; resolve via
        # SettingsService first, then fall back to the known project layout.
        try:
            from app.utils.settings_service import SettingsService
            from pathlib import Path as _P
            val = SettingsService.get('documents.client_storage_path', default='')
            if val:
                upload_dir = _P(val) if _P(val).is_absolute() else Path(__file__).parent / val
            else:
                upload_dir = Path(__file__).parent / 'docs' / 'clientdocuments'
        except Exception:
            upload_dir = Path(__file__).parent / 'docs' / 'clientdocuments'
        if not upload_dir.exists():
            print(f"[ERROR] Upload directory does not exist: {upload_dir}")
            sys.exit(1)

        print(f"Upload directory : {upload_dir}")
        print(f"Dry run          : {dry_run}\n")

        dirs = sorted(upload_dir.iterdir())
        renamed = 0
        skipped = 0
        conflicts = 0
        db_rows = 0

        # First pass: collect all planned renames and detect conflicts
        # { new_name: [old_name, ...] }
        planned: dict[str, list[tuple[str, str]]] = {}  # new_name → [(old_name, code)]
        for entry in dirs:
            if not entry.is_dir():
                continue
            result = _strip_prefix(entry.name)
            if result is None:
                continue
            code, base_name = result
            planned.setdefault(base_name, []).append((entry.name, code))

        # Where multiple old dirs map to the same new name, append _{code} suffix
        # to all of them so every directory stays unique.
        rename_map: dict[str, str] = {}   # old_name → new_name
        for base_name, entries in planned.items():
            if len(entries) == 1:
                old_name, _code = entries[0]
                rename_map[old_name] = base_name
            else:
                # Conflict: append _{code} suffix to each
                for old_name, code in entries:
                    rename_map[old_name] = f"{base_name}_{code}"
                    print(f"  NOTE  '{old_name}' conflicts → using suffix: '{base_name}_{code}'")

        # Second pass: execute renames
        for entry in sorted(upload_dir.iterdir()):
            if not entry.is_dir():
                continue
            old_name = entry.name
            if old_name not in rename_map:
                print(f"  SKIP  {old_name!r}  (already new format or code-only)")
                skipped += 1
                continue

            new_name = rename_map[old_name]
            new_path = upload_dir / new_name

            if new_path.exists() and new_path != entry:
                print(f"  [WARN] target '{new_name}' already exists — skipping '{old_name}'")
                skipped += 1
                continue

            print(f"  RENAME {old_name!r} → {new_name!r}")
            if not dry_run:
                entry.rename(new_path)
            renamed += 1

            # Update Document.file_path
            old_prefix = f"/{old_name}/"
            new_prefix = f"/{new_name}/"
            affected = (
                Document.query
                .filter(Document.file_path.like(f'%{old_prefix}%'))
                .all()
            )
            for doc in affected:
                doc.file_path = doc.file_path.replace(old_prefix, new_prefix, 1)
                db_rows += 1
                print(f"    DB  {doc.id}: …{old_prefix}… → …{new_prefix}…")

        if not dry_run and db_rows > 0:
            db.session.commit()
            print(f"\nCommitted {db_rows} Document.file_path update(s).")

        print(
            f"\nDone.  renamed={renamed}  skipped={skipped}  db_rows={db_rows}"
        )
        if dry_run:
            print("\n[DRY RUN] No changes were made.")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--dry-run', action='store_true',
        help='Print what would happen without making any changes',
    )
    args = parser.parse_args()
    run(dry_run=args.dry_run)

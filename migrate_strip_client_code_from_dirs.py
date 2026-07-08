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


def _to_new_name(dir_name: str) -> tuple[str, str] | None:
    """Return (old_name, new_name) converting from {code}_{name} to {name}_{code}.

    Returns ``None`` if the directory is already in the new format or is code-only.
    """
    m = _CODE_PREFIX.match(dir_name)
    if m:
        code, name = m.group(1), m.group(2)
        # Skip if already in new format: name ends with _{code}
        if name.endswith(f'_{code}'):
            return None
        return dir_name, f'{name}_{code}'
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
        db_rows = 0

        for entry in dirs:
            if not entry.is_dir():
                continue

            result = _to_new_name(entry.name)
            if result is None:
                print(f"  SKIP  {entry.name!r}  (already new format or code-only)")
                skipped += 1
                continue

            old_name, new_name = result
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

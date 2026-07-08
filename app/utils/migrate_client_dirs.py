"""
Client directory name migration: {code}_{name} → {name}_{code}

This module is safe to run multiple times (idempotent).  It is called
automatically on application startup and can also be triggered manually
via the admin API endpoint.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

logger = logging.getLogger(__name__)

_CODE_PREFIX = re.compile(r'^(\d{6})_(.+)$')  # "158317_Martel_Kevin"
_ALREADY_DONE_KEY = 'migrations.client_dirs_renamed_v1'


def _resolve_upload_dir() -> Path | None:
    """Return the clientdocuments upload directory, or None if not found."""
    try:
        from app.utils.settings_service import SettingsService
        val = SettingsService.get('documents.client_storage_path', default='')
        if val:
            p = Path(val)
            return p if p.is_absolute() else Path(__file__).parent.parent.parent / p
    except Exception:
        pass
    # Fallback: project-root / docs / clientdocuments
    return Path(__file__).parent.parent.parent / 'docs' / 'clientdocuments'


def _is_done() -> bool:
    """Return True if the migration has already been completed."""
    try:
        from models import SystemSettings
        row = SystemSettings.query.filter_by(key=_ALREADY_DONE_KEY).first()
        return bool(row and row.value == 'true')
    except Exception:
        return False


def _mark_done() -> None:
    """Persist a flag so the migration is not repeated on the next startup."""
    try:
        from app.extensions import db
        from models import SystemSettings
        from datetime import datetime
        row = SystemSettings.query.filter_by(key=_ALREADY_DONE_KEY).first()
        if row is None:
            row = SystemSettings(
                key=_ALREADY_DONE_KEY,
                value='true',
                value_type='bool',
                category='migrations',
                description='Client document directories renamed from {code}_{name} to {name}_{code}',
                is_editable=False,
            )
            db.session.add(row)
        else:
            row.value = 'true'
            row.updated_at = datetime.utcnow()
        db.session.commit()
    except Exception as exc:
        logger.warning('Could not mark client-dir migration done: %s', exc)


def run(force: bool = False) -> dict:
    """Rename client directories from ``{code}_{name}`` to ``{name}_{code}``.

    Args:
        force: If True, re-runs even if the migration flag is already set.

    Returns:
        A summary dict with ``renamed``, ``skipped``, ``db_rows``, ``errors``.
    """
    if not force and _is_done():
        logger.debug('Client-dir migration already completed — skipping.')
        return {'renamed': 0, 'skipped': 0, 'db_rows': 0, 'errors': [], 'already_done': True}

    from app.extensions import db
    from models import Document

    upload_dir = _resolve_upload_dir()
    if upload_dir is None or not upload_dir.exists():
        msg = f'Upload directory not found: {upload_dir}'
        logger.warning(msg)
        return {'renamed': 0, 'skipped': 0, 'db_rows': 0, 'errors': [msg], 'already_done': False}

    renamed = 0
    skipped = 0
    db_rows = 0
    errors: list[str] = []

    for entry in sorted(upload_dir.iterdir()):
        if not entry.is_dir():
            continue

        m = _CODE_PREFIX.match(entry.name)
        if not m:
            skipped += 1
            continue

        code, name = m.group(1), m.group(2)
        # Already in new format when name ends with _{code}
        if name.endswith(f'_{code}'):
            skipped += 1
            continue

        new_name = f'{name}_{code}'
        new_path = upload_dir / new_name
        old_name = entry.name

        if new_path.exists():
            logger.warning('Target already exists, skipping: %s', new_name)
            skipped += 1
            continue

        try:
            entry.rename(new_path)
            renamed += 1
            logger.info('Renamed: %s → %s', old_name, new_name)
        except OSError as exc:
            errors.append(f'rename {old_name}: {exc}')
            logger.error('Failed to rename %s: %s', old_name, exc)
            continue

        # Update Document.file_path records
        old_prefix = f'/{old_name}/'
        new_prefix = f'/{new_name}/'
        try:
            affected = Document.query.filter(
                Document.file_path.like(f'%{old_prefix}%')
            ).all()
            for doc in affected:
                doc.file_path = doc.file_path.replace(old_prefix, new_prefix, 1)
                db_rows += 1
            if affected:
                db.session.commit()
        except Exception as exc:
            errors.append(f'db update for {old_name}: {exc}')
            logger.error('DB update failed for %s: %s', old_name, exc)

    _mark_done()
    logger.info(
        'Client-dir migration complete: renamed=%d skipped=%d db_rows=%d errors=%d',
        renamed, skipped, db_rows, len(errors),
    )
    return {
        'renamed': renamed,
        'skipped': skipped,
        'db_rows': db_rows,
        'errors': errors,
        'already_done': False,
    }

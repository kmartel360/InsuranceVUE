"""
File Storage Service
====================
Handles all filesystem concerns for client and template documents:
  - Path construction and sanitization
  - Directory creation with Docker/Unraid-compatible permissions
  - File permission helpers
  - Client directory and policy folder rename operations

This module has **no database dependencies** — it is pure filesystem logic.
All higher-level services (DocumentService, TemplateService) import from here
rather than duplicating these utilities.
"""

from __future__ import annotations

import logging
import os
import re
import shutil
from pathlib import Path

logger = logging.getLogger(__name__)


class FileStorageService:
    """Filesystem utilities for the document storage hierarchy."""

    # Fallback defaults — overridden at runtime via SettingsService
    PROJECT_ROOT: Path = Path(__file__).parent.parent.parent
    BASE_UPLOAD_DIR: Path = PROJECT_ROOT / 'docs' / 'clientdocuments'

    # ------------------------------------------------------------------
    # Runtime path resolution
    # ------------------------------------------------------------------

    @classmethod
    def _get_upload_dir(cls) -> Path:
        """Return the base client-document upload directory from SystemSettings.

        The stored value may be an absolute path (e.g. ``/app/docs/clientdocuments``
        when set via the admin UI on the server) or a relative path (e.g.
        ``docs/clientdocuments``).  Absolute paths are used as-is; relative paths
        are resolved against PROJECT_ROOT.
        """
        try:
            from app.utils.settings_service import SettingsService
            val = SettingsService.get('documents.client_storage_path',
                                      default='docs/clientdocuments')
            p = Path(val)
            return p if p.is_absolute() else cls.PROJECT_ROOT / p
        except Exception:
            return cls.BASE_UPLOAD_DIR

    # ------------------------------------------------------------------
    # Path construction
    # ------------------------------------------------------------------

    @staticmethod
    def sanitize_client_name(client_name: str) -> str:
        """Sanitize a client name for safe use as a filesystem path component.

        Replaces characters that are illegal on Windows *and* Linux, collapses
        consecutive underscores, strips leading/trailing underscores, and
        truncates to 50 characters.
        """
        sanitized = (
            client_name
            .replace('/', '_')
            .replace('\\', '_')
            .replace(':', '_')
            .replace('*', '_')
            .replace('?', '_')
            .replace('"', '_')
            .replace('<', '_')
            .replace('>', '_')
            .replace('|', '_')
            .replace(',', '_')
            .replace('.', '')
            .replace(' ', '_')
        )
        sanitized = re.sub(r'_+', '_', sanitized)
        return sanitized.strip('_')[:50].rstrip('._')

    @classmethod
    def build_client_directory_path(
        cls,
        client_customer_code: str,
        client_name: str | None = None,
        policy_number: str | None = None,
    ) -> Path:
        """Return the standardized directory path for a client's documents.

        Path format::

            <upload_dir>/<customer_code>[_<client_name>]/<policy_number|general>/

        Args:
            client_customer_code: Client customer code.
            client_name: Optional — included in the directory name when supplied.
            policy_number: Optional — creates a policy-specific sub-folder;
                ``general`` is used when omitted.
        """
        if client_name:
            sanitized = cls.sanitize_client_name(client_name)
            dir_name = f"{client_customer_code}_{sanitized}"
        else:
            dir_name = client_customer_code

        if policy_number:
            policy_folder = (
                policy_number
                .replace('/', '_')
                .replace('\\', '_')
                .replace(' ', '_')
            )
            return cls._get_upload_dir() / dir_name / policy_folder
        return cls._get_upload_dir() / dir_name / 'general'

    # ------------------------------------------------------------------
    # Directory / permission helpers
    # ------------------------------------------------------------------

    @classmethod
    def ensure_directory(cls, directory_path: Path) -> Path:
        """Create *directory_path* (and any parents) with Docker/Unraid permissions.

        Args:
            directory_path: Absolute path to create.

        Returns:
            The same path, now guaranteed to exist.
        """
        directory_path.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(directory_path, 0o777)
            puid = os.environ.get('PUID')
            pgid = os.environ.get('PGID')
            if puid and pgid:
                os.chown(directory_path, int(puid), int(pgid))  # type: ignore[attr-defined]
        except Exception:
            pass
        return directory_path

    @classmethod
    def set_file_permissions(cls, path: Path) -> None:
        """Apply ``0o666`` permissions and PUID/PGID ownership to *path*.

        Call this after writing any file into managed storage so it is
        accessible by the app user and not locked to root in Docker.
        Silently ignored on Windows dev machines where ``os.chown`` is absent.
        """
        try:
            os.chmod(path, 0o666)
            puid = os.environ.get('PUID')
            pgid = os.environ.get('PGID')
            if puid and pgid:
                os.chown(path, int(puid), int(pgid))  # type: ignore[attr-defined]
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Rename / move operations
    # ------------------------------------------------------------------

    @classmethod
    def rename_policy_folder(
        cls,
        client_customer_code: str,
        client_name: str,
        old_policy_number: str,
        new_policy_number: str,
    ) -> tuple[Path | None, int]:
        """Rename a policy folder when a quote is issued with a new policy number.

        Moves all files from the old folder to the new folder, updates the
        ``file_path`` column on every affected :class:`~models.Document` row,
        and removes the now-empty old folder.

        Args:
            client_customer_code: Client customer code.
            client_name: Client name (for directory name construction).
            old_policy_number: The folder name currently on disk (e.g. ``QTE-001``).
            new_policy_number: The new policy number to rename to (e.g. ``HM-2025-001``).

        Returns:
            ``(new_directory_path, files_moved_count)``.
            Returns ``(None, 0)`` when the old folder does not exist or the
            numbers are identical.
        """
        if (
            not old_policy_number
            or not new_policy_number
            or old_policy_number == new_policy_number
        ):
            return None, 0

        old_dir = cls.build_client_directory_path(
            client_customer_code=client_customer_code,
            client_name=client_name,
            policy_number=old_policy_number,
        )
        new_dir = cls.build_client_directory_path(
            client_customer_code=client_customer_code,
            client_name=client_name,
            policy_number=new_policy_number,
        )

        if not old_dir.exists():
            logger.info("rename_policy_folder: old directory not found: %s", old_dir)
            return None, 0

        cls.ensure_directory(new_dir)
        files_moved = 0

        for item in list(old_dir.iterdir()):
            if item.is_file():
                dest = new_dir / item.name
                shutil.move(str(item), str(dest))
                cls.set_file_permissions(dest)
                files_moved += 1

        # Update Document.file_path for affected DB rows (caller must commit)
        old_prefix = str(old_dir.relative_to(cls.PROJECT_ROOT)).replace('\\', '/')
        new_prefix = str(new_dir.relative_to(cls.PROJECT_ROOT)).replace('\\', '/')

        from models import Document as _Doc
        affected = _Doc.query.filter(_Doc.file_path.like(f"{old_prefix}/%")).all()
        for doc in affected:
            doc.file_path = doc.file_path.replace(old_prefix, new_prefix, 1)

        try:
            old_dir.rmdir()
        except OSError:
            pass

        logger.info(
            "rename_policy_folder: %s → %s (%d file(s), %d DB row(s))",
            old_dir, new_dir, files_moved, len(affected),
        )
        return new_dir, files_moved

    @classmethod
    def rename_client_directory(
        cls,
        old_customer_code: str,
        new_customer_code: str,
    ) -> int:
        """Rename client document directories after a customer-code change.

        Handles directories named ``{old_code}`` or ``{old_code}_{anything}``.

        Returns:
            Number of directories renamed.
        """
        upload_dir = cls._get_upload_dir()
        if not upload_dir.exists():
            return 0

        dirs_renamed = 0
        for entry in list(upload_dir.iterdir()):
            if not entry.is_dir():
                continue
            name = entry.name
            if name == old_customer_code or name.startswith(old_customer_code + '_'):
                suffix = name[len(old_customer_code):]
                new_path = upload_dir / (new_customer_code + suffix)
                if not new_path.exists():
                    entry.rename(new_path)
                    dirs_renamed += 1
                    logger.info("rename_client_directory: %s → %s", entry, new_path)
        return dirs_renamed

    @classmethod
    def create_policy_directory(
        cls,
        client_customer_code: str,
        client_name: str,
        policy_number: str,
    ) -> Path:
        """Create and return the directory for a new policy's documents."""
        policy_dir = cls.build_client_directory_path(
            client_customer_code=client_customer_code,
            client_name=client_name,
            policy_number=policy_number,
        )
        cls.ensure_directory(policy_dir)
        logger.info("Created policy directory: %s", policy_dir)
        return policy_dir

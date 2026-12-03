"""
File Storage Service
====================
Single source of truth for filesystem storage concerns across client documents,
policy folders, and managed directory lifecycle:
  - Storage root & safe path resolution (relative and absolute)
  - Path construction and client/policy folder naming
  - Eager directory creation with Docker/Unraid-compatible permissions
  - File permission helpers
  - Client directory and policy folder rename/merge operations with DB path sync
"""

from __future__ import annotations

import contextlib
import logging
import os
import re
import shutil
import uuid
from pathlib import Path
from typing import Any

import sqlalchemy as sa
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


_DEFAULT_PROJECT_ROOT: Path = Path(__file__).parent.parent.parent.parent
_DEFAULT_BASE_UPLOAD_DIR: Path = _DEFAULT_PROJECT_ROOT / "docs" / "clientdocuments"


class FileStorageService:
    """Filesystem utilities for the document storage hierarchy."""

    # Fallback defaults — overridden at runtime via SettingsService
    PROJECT_ROOT: Path = _DEFAULT_PROJECT_ROOT
    BASE_UPLOAD_DIR: Path = _DEFAULT_BASE_UPLOAD_DIR
    # Optional test-session isolation root (set by tests/conftest.py)
    _TEST_UPLOAD_DIR: Path | None = None

    # ------------------------------------------------------------------
    # Runtime path resolution
    # ------------------------------------------------------------------

    @classmethod
    def _get_upload_dir(cls) -> Path:
        """Return the base client-document upload directory from SystemSettings.

        The stored value may be an absolute path (e.g. ``/app/docs/clientdocuments``
        when set via the admin UI on the server) or a relative path (e.g.
        ``docs/clientdocuments``). Absolute paths are used as-is; relative paths
        are resolved against ``PROJECT_ROOT``.
        """
        try:
            from app.utils.core.settings_service import SettingsService

            val = SettingsService.get("documents.client_storage_path", default=None)
            if val and str(val).strip():
                p = Path(str(val).strip())
                return p if p.is_absolute() else cls.PROJECT_ROOT / p
        except Exception:
            pass
        if cls.BASE_UPLOAD_DIR != _DEFAULT_BASE_UPLOAD_DIR:
            return cls.BASE_UPLOAD_DIR
        if cls.PROJECT_ROOT != _DEFAULT_PROJECT_ROOT:
            return cls.PROJECT_ROOT / "docs" / "clientdocuments"
        if cls._TEST_UPLOAD_DIR is not None:
            return cls._TEST_UPLOAD_DIR
        return cls.BASE_UPLOAD_DIR

    @classmethod
    def path_is_under(cls, child: Path, parent: Path) -> bool:
        """Return True iff *child* resolves inside *parent*."""
        try:
            child.resolve().relative_to(parent.resolve())
            return True
        except ValueError:
            return False

    @classmethod
    def resolve_stored_path(
        cls,
        stored_path: str | Path,
        *,
        project_root: Path | None = None,
    ) -> Path:
        """Resolve a stored relative or absolute document path to a normalized Path."""
        raw = Path(stored_path)
        root = project_root if project_root is not None else cls.PROJECT_ROOT
        return raw.resolve() if raw.is_absolute() else (root / raw).resolve()

    @classmethod
    def to_stored_path(
        cls,
        full_path: Path,
        *,
        project_root: Path | None = None,
    ) -> str:
        """Convert an on-disk path to a canonical POSIX stored path.

        Uses a path relative to ``PROJECT_ROOT`` when inside the repository/app
        root, and falls back to the resolved absolute POSIX path otherwise.
        """
        resolved = full_path.resolve()
        root = (project_root if project_root is not None else cls.PROJECT_ROOT).resolve()
        try:
            return str(resolved.relative_to(root)).replace("\\", "/")
        except ValueError:
            return str(resolved).replace("\\", "/")

    @classmethod
    def display_directory(cls, directory: Path) -> str:
        """Return a human-friendly directory path relative to the client upload root."""
        upload_base = cls._get_upload_dir().resolve()
        try:
            return str(directory.resolve().relative_to(upload_base)).replace("\\", "/")
        except ValueError:
            return cls.to_stored_path(directory)

    @classmethod
    def client_storage_base_dirs(cls, *, project_root: Path | None = None) -> list[Path]:
        """Return deduplicated candidate base directories for client documents."""
        root = project_root if project_root is not None else cls.PROJECT_ROOT
        bases: list[Path] = []
        for candidate in (
            cls._get_upload_dir().resolve(),
            (root / "docs" / "clientdocuments").resolve(),
        ):
            if candidate not in bases:
                bases.append(candidate)
        return bases

    @classmethod
    def allowed_storage_bases(
        cls,
        *,
        include_instance: bool = False,
        project_root: Path | None = None,
    ) -> list[Path]:
        """Return allowed storage roots for reading/downloading/merging managed documents."""
        root = project_root if project_root is not None else cls.PROJECT_ROOT
        bases: list[Path] = []
        candidates: list[Path] = [
            cls._get_upload_dir().resolve(),
            (root / "docs").resolve(),
        ]
        if include_instance:
            candidates.append((root / "instance").resolve())
        for candidate in candidates:
            if candidate not in bases:
                bases.append(candidate)
        return bases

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
            client_name.replace("/", "_")
            .replace("\\", "_")
            .replace(":", "_")
            .replace("*", "_")
            .replace("?", "_")
            .replace('"', "_")
            .replace("<", "_")
            .replace(">", "_")
            .replace("|", "_")
            .replace(",", "_")
            .replace(".", "")
            .replace(" ", "_")
        )
        sanitized = re.sub(r"_+", "_", sanitized)
        return sanitized.strip("_")[:50].rstrip("._")

    @staticmethod
    def policy_folder_name(
        policy_number: str | None = None,
        quote_id: int | None = None,
    ) -> str:
        """Return the canonical subfolder name for a policy/quote or ``general``."""
        from app.utils.uploads import secure_filename

        cleaned = (policy_number or "").strip()
        if cleaned:
            safe = secure_filename(cleaned)
            if safe:
                return safe
        if quote_id is not None:
            return f"rewrite-{quote_id}"
        return "general"

    @classmethod
    def build_client_root_path(
        cls,
        client_customer_code: str,
        client_name: str | None = None,
    ) -> Path:
        """Return ``<upload_dir>/<SanitizedName>_<customer_code>`` (or ``<customer_code>``)."""
        from app.utils.uploads import secure_filename

        safe_code = secure_filename(client_customer_code) or "unknown"
        if client_name:
            sanitized = cls.sanitize_client_name(client_name)
            dir_name = f"{sanitized}_{safe_code}" if sanitized else safe_code
        else:
            dir_name = safe_code

        base_dir = cls._get_upload_dir()
        candidate = base_dir / dir_name
        if not candidate.resolve().is_relative_to(base_dir.resolve()):
            raise ValueError("Invalid client document directory path")
        return candidate

    @classmethod
    def build_client_directory_path(
        cls,
        client_customer_code: str,
        client_name: str | None = None,
        policy_number: str | None = None,
        *,
        quote_id: int | None = None,
    ) -> Path:
        """Return the standardized directory path for a client's documents.

        Path format::

            <upload_dir>/<SanitizedName>_<customer_code>/<policy_number|rewrite-id|general>/
        """
        base_dir = cls._get_upload_dir()
        client_root = cls.build_client_root_path(
            client_customer_code=client_customer_code,
            client_name=client_name,
        )
        folder = cls.policy_folder_name(policy_number, quote_id=quote_id)
        candidate = client_root / folder
        if not candidate.resolve().is_relative_to(base_dir.resolve()):
            raise ValueError("Invalid client document directory path")
        return candidate

    @classmethod
    def candidate_client_dirs(
        cls,
        customer_code: str,
        client_name: str | None = None,
    ) -> list[Path]:
        """Return canonical and legacy client root directories for *customer_code*."""
        from app.utils.uploads import secure_filename

        safe_code = secure_filename(customer_code) or customer_code
        name_part = cls.sanitize_client_name(client_name or customer_code)
        dir_names: list[str] = []
        for name in (f"{name_part}_{safe_code}", f"{safe_code}_{name_part}", safe_code):
            if name and name not in dir_names:
                dir_names.append(name)

        dirs: list[Path] = []
        for base in cls.client_storage_base_dirs():
            for dir_name in dir_names:
                candidate = (base / dir_name).resolve()
                if cls.path_is_under(candidate, base) and candidate not in dirs:
                    dirs.append(candidate)
        return dirs

    @classmethod
    def policy_document_directories(
        cls,
        customer_code: str,
        client_name: str | None,
        *,
        quote_id: int,
        policy_number: str | None = None,
    ) -> tuple[Path, list[Path]]:
        """Return ``(canonical_policy_dir, all_candidate_policy_dirs)`` for one policy."""
        from app.utils.uploads import secure_filename

        effective_name = client_name or customer_code
        canonical_dir = cls.build_client_directory_path(
            client_customer_code=customer_code,
            client_name=effective_name,
            policy_number=policy_number,
            quote_id=quote_id,
        ).resolve()

        policy_folders: list[str] = []
        for raw_folder in (policy_number, f"rewrite-{quote_id}", str(quote_id)):
            if not raw_folder:
                continue
            safe_folder = secure_filename(str(raw_folder))
            if safe_folder and safe_folder not in policy_folders:
                policy_folders.append(safe_folder)

        candidates: list[Path] = []
        for client_dir in cls.candidate_client_dirs(customer_code, effective_name):
            for policy_folder in policy_folders:
                candidate = (client_dir / policy_folder).resolve()
                if cls.path_is_under(candidate, client_dir) and candidate not in candidates:
                    candidates.append(candidate)

        if canonical_dir not in candidates:
            candidates.insert(0, canonical_dir)
        return canonical_dir, candidates

    # ------------------------------------------------------------------
    # Directory / permission helpers
    # ------------------------------------------------------------------

    @classmethod
    def _apply_dir_permissions(cls, directory_path: Path) -> None:
        try:
            os.chmod(directory_path, 0o770)
            puid = os.environ.get("PUID")
            pgid = os.environ.get("PGID")
            if puid and pgid:
                os.chown(directory_path, int(puid), int(pgid))  # type: ignore[attr-defined]
        except Exception:
            pass

    @classmethod
    def ensure_directory(cls, directory_path: Path) -> Path:
        """Create *directory_path* (and any parents) with Docker/Unraid permissions."""
        upload_base = cls._get_upload_dir().resolve()
        directory_path.mkdir(parents=True, exist_ok=True)
        cls._apply_dir_permissions(directory_path)
        # Ensure newly created intermediate client folder also gets proper group/owner
        parent = directory_path.parent
        if parent != directory_path and cls.path_is_under(parent, upload_base) and parent.resolve() != upload_base:
            cls._apply_dir_permissions(parent)
        return directory_path

    @classmethod
    def set_file_permissions(cls, path: Path) -> None:
        """Apply ``0o660`` permissions and PUID/PGID ownership to *path*."""
        try:
            os.chmod(path, 0o660)
            puid = os.environ.get("PUID")
            pgid = os.environ.get("PGID")
            if puid and pgid:
                os.chown(path, int(puid), int(pgid))  # type: ignore[attr-defined]
        except Exception:
            pass

    @classmethod
    def ensure_account_directories(
        cls,
        client_customer_code: str,
        client_name: str | None = None,
    ) -> Path | None:
        """Eagerly create ``<ClientName>_<Code>/general/`` for a new account.

        Non-fatal: logs a warning instead of failing an already-committed DB write
        if storage is temporarily unavailable.
        """
        try:
            general_dir = cls.build_client_directory_path(
                client_customer_code=client_customer_code,
                client_name=client_name or client_customer_code,
                policy_number=None,
            )
            return cls.ensure_directory(general_dir)
        except Exception:
            logger.warning(
                "ensure_account_directories failed for customer_code=%s",
                client_customer_code,
                exc_info=True,
            )
            return None

    @classmethod
    def ensure_policy_directory(
        cls,
        client_customer_code: str,
        client_name: str | None = None,
        *,
        policy_number: str | None = None,
        quote_id: int | None = None,
    ) -> Path | None:
        """Eagerly create ``<ClientName>_<Code>/<policy_number|rewrite-id>/`` for a policy/quote."""
        try:
            policy_dir = cls.build_client_directory_path(
                client_customer_code=client_customer_code,
                client_name=client_name or client_customer_code,
                policy_number=policy_number,
                quote_id=quote_id,
            )
            return cls.ensure_directory(policy_dir)
        except Exception:
            logger.warning(
                "ensure_policy_directory failed for customer_code=%s quote_id=%s policy_number=%s",
                client_customer_code,
                quote_id,
                policy_number,
                exc_info=True,
            )
            return None

    @classmethod
    def create_policy_directory(
        cls,
        client_customer_code: str,
        client_name: str,
        policy_number: str,
        *,
        quote_id: int | None = None,
    ) -> Path:
        """Create and return the directory for a policy's documents."""
        policy_dir = cls.build_client_directory_path(
            client_customer_code=client_customer_code,
            client_name=client_name,
            policy_number=policy_number,
            quote_id=quote_id,
        )
        cls.ensure_directory(policy_dir)
        logger.info("Created policy directory: %s", policy_dir)
        return policy_dir

    # ------------------------------------------------------------------
    # Rename / merge operations (with full DB path sync)
    # ------------------------------------------------------------------

    @classmethod
    def _merge_directory_tree(
        cls,
        src_dir: Path,
        dst_dir: Path,
        *,
        renamed_map: dict[Path, Path] | None = None,
    ) -> int:
        """Move *src_dir* into *dst_dir*, merging safely if *dst_dir* already exists.

        Populates *renamed_map* (resolved old path -> resolved new path) whenever
        a file had to be given a unique suffix due to an existing file with the
        same name in *dst_dir*. Returns the number of files moved.
        """
        if not src_dir.exists() or src_dir.resolve() == dst_dir.resolve():
            return 0

        if not dst_dir.exists():
            file_count = sum(1 for p in src_dir.rglob("*") if p.is_file())
            cls.ensure_directory(dst_dir.parent)
            try:
                src_dir.rename(dst_dir)
                cls._apply_dir_permissions(dst_dir)
                return file_count
            except OSError:
                # Cross-device rename fallback: merge file-by-file below.
                pass

        cls.ensure_directory(dst_dir)
        moved = 0
        for item in sorted(src_dir.iterdir()):
            target = dst_dir / item.name
            if item.is_dir():
                moved += cls._merge_directory_tree(item, target, renamed_map=renamed_map)
            elif item.is_file():
                src_resolved = item.resolve()
                if target.exists():
                    # Avoid overwriting an existing unrelated file on rare collision.
                    stem = target.stem
                    suffix = target.suffix
                    target = dst_dir / f"{stem}_{uuid.uuid4().hex[:8]}{suffix}"
                    if renamed_map is not None:
                        renamed_map[src_resolved] = target.resolve()
                shutil.move(str(item), str(target))
                cls.set_file_permissions(target)
                moved += 1

        with contextlib.suppress(OSError):
            src_dir.rmdir()
        return moved

    @classmethod
    def _rewrite_document_paths(
        cls,
        documents: list[Any],
        old_dir: Path,
        new_dir: Path,
        *,
        renamed_map: dict[Path, Path] | None = None,
    ) -> int:
        """Rewrite ``file_path`` and ``pdf_version_path`` for docs located under *old_dir*."""
        old_resolved = old_dir.resolve()
        new_resolved = new_dir.resolve()
        updated = 0
        for doc in documents:
            doc_changed = False
            for attr in ("file_path", "pdf_version_path"):
                raw = getattr(doc, attr, None)
                if not raw:
                    continue
                resolved = cls.resolve_stored_path(str(raw))
                if renamed_map and resolved in renamed_map:
                    setattr(doc, attr, cls.to_stored_path(renamed_map[resolved]))
                    doc_changed = True
                elif resolved.is_relative_to(old_resolved):
                    rel_inside = resolved.relative_to(old_resolved)
                    setattr(doc, attr, cls.to_stored_path(new_resolved / rel_inside))
                    doc_changed = True
            if doc_changed:
                updated += 1
        return updated

    @classmethod
    def _resolve_session(cls, session: Session | None) -> Session:
        if session is not None:
            return session
        from app.extensions import db

        return db.session

    @classmethod
    def rename_policy_folder(
        cls,
        client_customer_code: str,
        client_name: str,
        old_policy_number: str | None,
        new_policy_number: str | None,
        *,
        quote_id: int | None = None,
        session: Session | None = None,
    ) -> tuple[Path | None, int]:
        """Rename/merge a policy folder when a policy number is assigned or changed.

        Moves all files from the old folder (e.g. ``rewrite-<id>`` or old policy
        number) to the new folder, updates both ``file_path`` and
        ``pdf_version_path`` on every affected :class:`~models.Document` row
        (caller commits), and removes the now-empty old folder.
        """
        old_folder = cls.policy_folder_name(old_policy_number, quote_id=quote_id)
        new_folder = cls.policy_folder_name(new_policy_number, quote_id=quote_id)
        if not old_folder or not new_folder or old_folder == new_folder:
            return None, 0

        client_root = cls.build_client_root_path(
            client_customer_code=client_customer_code,
            client_name=client_name or client_customer_code,
        )
        old_dir = client_root / old_folder
        new_dir = client_root / new_folder

        if not old_dir.exists():
            # Still eagerly create the new policy folder so it is ready on disk.
            if (new_policy_number or "").strip():
                cls.ensure_directory(new_dir)
                return new_dir, 0
            return None, 0

        renamed_map: dict[Path, Path] = {}
        files_moved = cls._merge_directory_tree(old_dir, new_dir, renamed_map=renamed_map)

        active_session = cls._resolve_session(session)
        from models import Document as _Doc

        docs = list(
            active_session.execute(
                sa.select(_Doc).where(_Doc.client_customer_code == client_customer_code)
            )
            .scalars()
            .all()
        )
        rows_updated = cls._rewrite_document_paths(docs, old_dir, new_dir, renamed_map=renamed_map)

        logger.info(
            "rename_policy_folder: %s -> %s (%d file(s), %d DB row(s))",
            old_dir,
            new_dir,
            files_moved,
            rows_updated,
        )
        return new_dir, files_moved

    @classmethod
    def rename_client_directory(
        cls,
        old_customer_code: str,
        new_customer_code: str,
        client_name: str | None = None,
        *,
        old_client_name: str | None = None,
        new_client_name: str | None = None,
        session: Session | None = None,
    ) -> int:
        """Rename/merge a client's document directory after a name or code change.

        Updates both ``file_path`` and ``pdf_version_path`` on every affected
        :class:`~models.Document` row (caller commits).

        Returns:
            Number of :class:`~models.Document` rows whose paths were updated.
        """
        effective_old_name = old_client_name if old_client_name is not None else client_name
        effective_new_name = new_client_name if new_client_name is not None else client_name

        if not effective_old_name and not effective_new_name:
            if old_customer_code == new_customer_code:
                return 0

        old_dir = cls.build_client_root_path(
            client_customer_code=old_customer_code,
            client_name=effective_old_name,
        )
        new_dir = cls.build_client_root_path(
            client_customer_code=new_customer_code,
            client_name=effective_new_name,
        )

        if old_dir.resolve() == new_dir.resolve():
            return 0

        if not old_dir.exists():
            logger.info(
                "rename_client_directory: old directory not found: %s -> %s",
                old_dir,
                new_dir,
            )
            return 0

        renamed_map: dict[Path, Path] = {}
        cls._merge_directory_tree(old_dir, new_dir, renamed_map=renamed_map)

        active_session = cls._resolve_session(session)
        from models import Document as _Doc
        from models import EmailLog as _EmailLog

        docs = list(
            active_session.execute(
                sa.select(_Doc).where(
                    _Doc.client_customer_code.in_({old_customer_code, new_customer_code})
                )
            )
            .scalars()
            .all()
        )
        updated = cls._rewrite_document_paths(docs, old_dir, new_dir, renamed_map=renamed_map)

        email_logs = list(
            active_session.execute(
                sa.select(_EmailLog).where(
                    _EmailLog.customer_code.in_({old_customer_code, new_customer_code}),
                    _EmailLog.raw_file_path.is_not(None),
                )
            )
            .scalars()
            .all()
        )
        old_resolved = old_dir.resolve()
        new_resolved = new_dir.resolve()
        for log in email_logs:
            raw = log.raw_file_path
            if not raw:
                continue
            resolved = cls.resolve_stored_path(str(raw))
            if renamed_map and resolved in renamed_map:
                log.raw_file_path = cls.to_stored_path(renamed_map[resolved])
            elif resolved.is_relative_to(old_resolved):
                rel_inside = resolved.relative_to(old_resolved)
                log.raw_file_path = cls.to_stored_path(new_resolved / rel_inside)

        logger.info(
            "rename_client_directory: %s -> %s (%d Document row(s) updated)",
            old_dir,
            new_dir,
            updated,
        )
        return updated

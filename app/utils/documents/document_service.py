"""
Document Service
================
Handles upload validation, client document storage, business receipt storage,
document retrieval, metadata updates, and on-the-fly PDF generation.

Storage concerns (path building, directory creation, permissions, renames) are
inherited from :class:`~app.utils.documents.file_storage.FileStorageService`.
PDF conversion is delegated to :mod:`~app.utils.documents.pdf_conversion`.

Callers that previously used ``DocumentService.ensure_directory()``,
``DocumentService.sanitize_client_name()``, etc. continue to work unchanged
because those methods are inherited.
"""

from __future__ import annotations

import logging
import os
import shutil
import uuid
from datetime import date
from pathlib import Path

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.db import utc_now
from app.utils.documents.file_storage import FileStorageService
from app.utils.documents.pdf_conversion import convert_docx_to_pdf, convert_image_to_pdf
from app.utils.uploads import UploadedFile, secure_filename
from models import ClientActivity, Document, DocumentCategory, EmailLog

logger = logging.getLogger(__name__)

# python-magic is available in Linux/Docker (needs libmagic1 system package).
# On Windows dev machines without libmagic it degrades gracefully.
try:
    import magic as _magic
    _MAGIC_AVAILABLE = True
except (ImportError, OSError):
    _MAGIC_AVAILABLE = False


class DocumentService(FileStorageService):
    """Upload, retrieve, and manage client/business documents.

    Inherits all filesystem helpers from :class:`~app.utils.documents.file_storage.FileStorageService`.
    """

    # ------------------------------------------------------------------
    # File validation constants
    # ------------------------------------------------------------------

    ALLOWED_EXTENSIONS = {
        'pdf', 'jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp',
        'doc', 'docx', 'xls', 'xlsx', 'txt', 'csv', 'odt', 'ods',
    }
    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB fallback default

    # Permitted MIME types per extension (handles OS/library variation).
    EXTENSION_MIME_MAP: dict[str, set[str]] = {
        'pdf':  {'application/pdf'},
        'jpg':  {'image/jpeg'},
        'jpeg': {'image/jpeg'},
        'png':  {'image/png'},
        'gif':  {'image/gif'},
        'bmp':  {'image/bmp', 'image/x-bmp', 'image/x-ms-bmp'},
        'webp': {'image/webp'},
        'doc':  {'application/msword'},
        'docx': {
            'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            'application/zip',
        },
        'xls':  {'application/vnd.ms-excel', 'application/x-cfb'},
        'xlsx': {
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            'application/zip',
        },
        'txt':  {'text/plain'},
        'csv':  {'text/plain', 'text/csv', 'application/csv'},
        'odt':  {'application/vnd.oasis.opendocument.text', 'application/zip'},
        'ods':  {'application/vnd.oasis.opendocument.spreadsheet', 'application/zip'},
    }

    # Canonical safe MIME types by allowlisted extension (never trust client Content-Type).
    CANONICAL_MIME_BY_EXTENSION: dict[str, str] = {
        'pdf':  'application/pdf',
        'jpg':  'image/jpeg',
        'jpeg': 'image/jpeg',
        'png':  'image/png',
        'gif':  'image/gif',
        'bmp':  'image/bmp',
        'webp': 'image/webp',
        'tif':  'image/tiff',
        'tiff': 'image/tiff',
        'doc':  'application/msword',
        'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        'xls':  'application/vnd.ms-excel',
        'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        'txt':  'text/plain',
        'csv':  'text/csv',
        'odt':  'application/vnd.oasis.opendocument.text',
        'ods':  'application/vnd.oasis.opendocument.spreadsheet',
    }

    # Only these MIME types are safe to render inline in a browser tab.
    SAFE_INLINE_MIME_TYPES: frozenset[str] = frozenset({
        'application/pdf',
        'image/jpeg',
        'image/png',
        'image/gif',
        'image/webp',
    })

    @classmethod
    def resolve_safe_mime_type(
        cls,
        extension: str,
        file_path: Path | None = None,
    ) -> str:
        """Derive a trusted MIME type from extension + libmagic (never client headers)."""
        ext = extension.lstrip('.').lower()
        canonical = cls.CANONICAL_MIME_BY_EXTENSION.get(ext, 'application/octet-stream')
        if _MAGIC_AVAILABLE and file_path is not None and file_path.is_file():
            try:
                with open(file_path, 'rb') as fh:
                    header = fh.read(2048)
                detected = _magic.from_buffer(header, mime=True)
                allowed = cls.EXTENSION_MIME_MAP.get(ext, set())
                if detected in allowed and detected != 'application/zip':
                    return detected
            except OSError:
                pass
        return canonical

    # ------------------------------------------------------------------
    # Runtime settings
    # ------------------------------------------------------------------

    @classmethod
    def _get_max_file_size(cls) -> int:
        """Return max upload size in bytes (from SystemSettings when available)."""
        try:
            from app.utils.core.settings_service import SettingsService
            mb = SettingsService.get('documents.max_upload_size_mb', default=10)
            return int(mb) * 1024 * 1024
        except Exception:
            return cls.MAX_FILE_SIZE

    # ------------------------------------------------------------------
    # File validation
    # ------------------------------------------------------------------

    @classmethod
    def validate_file(cls, file: UploadedFile) -> tuple[str, str]:
        """Validate an uploaded file for extension, size, and MIME type.

        Args:
            file: Flask ``FileStorage`` object.

        Returns:
            ``(original_filename, extension)`` on success.

        Raises:
            ValueError: With a human-readable message when validation fails.
        """
        if not file or not file.filename:
            raise ValueError("No file provided")

        original_filename = secure_filename(file.filename)
        if not original_filename:
            raise ValueError("Invalid filename")

        extension = (
            original_filename.rsplit('.', 1)[-1].lower()
            if '.' in original_filename else ''
        )
        if not extension or extension not in cls.ALLOWED_EXTENSIONS:
            allowed = ', '.join(sorted(cls.ALLOWED_EXTENSIONS))
            raise ValueError(f"File type not allowed. Allowed types: {allowed}")

        # Size check
        file.seek(0, os.SEEK_END)
        file_size = file.tell()
        file.seek(0)
        max_size = cls._get_max_file_size()
        if file_size > max_size:
            raise ValueError(
                f"File too large. Maximum size: {max_size / (1024 * 1024):.0f} MB"
            )

        # MIME sniffing (Linux/Docker only - skipped on Windows without libmagic)
        if _MAGIC_AVAILABLE:
            header = file.read(2048)
            file.seek(0)
            detected_mime = _magic.from_buffer(header, mime=True)
            allowed_mimes = cls.EXTENSION_MIME_MAP.get(extension, set())
            if allowed_mimes and detected_mime not in allowed_mimes:
                raise ValueError(
                    f"File content does not match the declared extension '.{extension}'. "
                    f"Detected type: {detected_mime}"
                )

        return original_filename, extension

    @staticmethod
    def is_generated_policy_document(document: Document) -> bool:
        """Return True iff *document* is linked to a generated policy revision/template/cancellation."""
        return bool(
            document.policy_rewrite_revision_id
            or document.policy_rewrite_cancellation_id
            or document.policy_rewrite_document_template_id
        )

    # ------------------------------------------------------------------
    # Client document upload
    # ------------------------------------------------------------------

    @classmethod
    def save_client_document(
        cls,
        file: UploadedFile,
        client_customer_code: str,
        document_category_id: int,
        policy_id: int | None = None,
        notes: str | None = None,
        uploaded_by: str | None = None,
        *,
        session: Session | None = None,
    ) -> Document:
        """Validate and persist a client insurance document."""
        from models import Client, PolicyRewriteQuote

        active_session = cls._resolve_session(session)
        original_filename, extension = cls.validate_file(file)

        name_without_ext = original_filename.rsplit('.', 1)[0]
        unique_suffix = str(uuid.uuid4())[:8]
        stored_filename = f"{name_without_ext}_{unique_suffix}.{extension}"

        client_name_part: str | None = None
        policy_number: str | None = None

        client = active_session.execute(
            sa.select(Client).where(Client.customer_code == client_customer_code)
        ).scalar_one_or_none()
        if client:
            client_name_part = client.name or client.customer_code

        if policy_id:
            quote = active_session.get(PolicyRewriteQuote, policy_id)
            policy_number = quote.policy_number if quote else None

        file_dir = cls.build_client_directory_path(
            client_customer_code=client_customer_code,
            client_name=client_name_part,
            policy_number=policy_number,
            quote_id=policy_id,
        )
        cls.ensure_directory(file_dir)

        full_path = file_dir / stored_filename
        stored_path = cls.to_stored_path(full_path)

        file.save(str(full_path))
        cls.set_file_permissions(full_path)

        file_size = os.path.getsize(str(full_path))

        document = Document(
            document_type='client',
            client_customer_code=client_customer_code,
            policy_rewrite_quote_id=policy_id,
            document_category_id=document_category_id,
            filename=original_filename,
            stored_filename=stored_filename,
            file_path=stored_path,
            file_size=file_size,
            mime_type=cls.resolve_safe_mime_type(extension, full_path),
            uploaded_by=uploaded_by or 'system',
            uploaded_at=date.today(),
            notes=notes,
        )

        active_session.add(document)
        active_session.flush()
        cls._generate_pdf_version(document, full_path)
        active_session.commit()
        return document

    # ------------------------------------------------------------------
    # Business / tax receipt upload
    # ------------------------------------------------------------------

    @classmethod
    def save_business_receipt(
        cls,
        file: UploadedFile,
        user_id: int,
        document_category_id: int,
        tax_category_id: int,
        expense_date: str,
        expense_amount: float,
        notes: str = '',
        uploaded_by: str = 'System',
        *,
        session: Session | None = None,
    ) -> Document:
        """Validate and persist a business/tax receipt."""
        from datetime import datetime

        from models import TaxCategory

        active_session = cls._resolve_session(session)
        original_filename, extension = cls.validate_file(file)

        category = active_session.get(DocumentCategory, document_category_id)
        if not category:
            raise ValueError(f"Document category {document_category_id} not found")
        if not category.is_active:
            raise ValueError(f"Category '{category.name}' is inactive")

        tax_cat = active_session.get(TaxCategory, tax_category_id)
        if not tax_cat:
            raise ValueError(f"Tax category {tax_category_id} not found")

        try:
            expense_date_obj = datetime.strptime(expense_date, '%Y-%m-%d').date()
        except ValueError as exc:
            raise ValueError("expense_date must be in YYYY-MM-DD format") from exc

        file_ext = Path(original_filename).suffix
        name_without_ext = Path(original_filename).stem
        unique_suffix = str(uuid.uuid4())[:8]
        stored_filename = f"{name_without_ext}_{unique_suffix}{file_ext}"

        tax_year = expense_date_obj.year
        file_dir = cls.PROJECT_ROOT / 'docs' / 'users' / str(user_id) / 'tax' / str(tax_year)
        cls.ensure_directory(file_dir)

        try:
            puid = os.environ.get('PUID')
            pgid = os.environ.get('PGID')
            if puid and pgid:
                uid, gid = int(puid), int(pgid)
                for parent in [file_dir.parent, file_dir.parent.parent]:
                    if parent.exists():
                        os.chown(parent, uid, gid)
        except Exception:
            pass

        file_path = file_dir / stored_filename
        file.save(str(file_path))
        cls.set_file_permissions(file_path)

        document = Document(
            user_id=user_id,
            tax_category_id=tax_category_id,
            expense_date=expense_date_obj,
            expense_amount=expense_amount,
            document_category_id=document_category_id,
            document_type='business',
            filename=original_filename,
            stored_filename=stored_filename,
            file_path=cls.to_stored_path(file_path),
            file_size=file_path.stat().st_size,
            mime_type=cls.resolve_safe_mime_type(extension, file_path),
            uploaded_by=uploaded_by,
            notes=notes,
        )

        active_session.add(document)
        active_session.commit()
        return document

    # ------------------------------------------------------------------
    # Retrieval
    # ------------------------------------------------------------------

    @classmethod
    def get_document(cls, document_id: int, *, session: Session | None = None) -> Document:
        """Fetch a document by primary key.

        Raises:
            ValueError: If not found.
        """
        active_session = cls._resolve_session(session)
        document = active_session.get(Document, document_id)
        if not document:
            raise ValueError(f"Document {document_id} not found")
        return document

    @classmethod
    def get_client_documents(
        cls,
        client_customer_code: str,
        category_id: int | None = None,
        policy_id: int | None = None,
        *,
        session: Session | None = None,
    ) -> list[Document]:
        """Return all documents for a client, optionally filtered."""
        active_session = cls._resolve_session(session)
        stmt = sa.select(Document).where(
            Document.document_type == 'client',
            Document.client_customer_code == client_customer_code,
        )
        if category_id:
            stmt = stmt.where(Document.document_category_id == category_id)
        if policy_id:
            stmt = stmt.where(Document.policy_rewrite_quote_id == policy_id)
        return list(
            active_session.execute(stmt.order_by(Document.uploaded_at.desc())).scalars().all()
        )

    @classmethod
    def get_all_categories(
        cls,
        active_only: bool = True,
        category_type: str | None = None,
        *,
        session: Session | None = None,
    ) -> list[DocumentCategory]:
        """Return document categories, optionally filtered by type."""
        active_session = cls._resolve_session(session)
        stmt = sa.select(DocumentCategory)
        if active_only:
            stmt = stmt.where(DocumentCategory.is_active.is_(True))
        if category_type:
            stmt = stmt.where(DocumentCategory.category_type == category_type)
        return list(
            active_session.execute(stmt.order_by(DocumentCategory.sort_order)).scalars().all()
        )

    # ------------------------------------------------------------------
    # Mutation
    # ------------------------------------------------------------------

    @classmethod
    def delete_document(cls, document_id: int, *, session: Session | None = None) -> None:
        """Delete a document record and its file(s) (including preview PDF) from disk.

        Also deletes any closed, note-less system ``document_uploaded`` or
        ``document_generated`` activity tied solely to this document (leaving
        ``email_*``, ``certificate_issued``, manual activities, open tasks,
        follow-ups, noted activities, and email-logged activities untouched).

        Preserves persistent client and policy folders.

        Raises:
            ValueError: If not found.
        """
        active_session = cls._resolve_session(session)
        document = cls.get_document(document_id, session=active_session)
        file_path_raw = document.file_path
        pdf_version_raw = document.pdf_version_path

        # Remove strictly document-only system activities before deleting the
        # document triggers ON DELETE SET NULL on related_document_id.
        has_email_log = sa.exists(
            sa.select(EmailLog.id).where(EmailLog.activity_id == ClientActivity.id)
        )
        active_session.execute(
            sa.delete(ClientActivity).where(
                ClientActivity.related_document_id == document.id,
                ClientActivity.activity_type.in_(("document_uploaded", "document_generated")),
                ClientActivity.source == "system",
                ClientActivity.status == "closed",
                ClientActivity.follow_up_date.is_(None),
                sa.func.coalesce(sa.func.trim(ClientActivity.notes), "") == "",
                ~has_email_log,
            )
        )

        active_session.delete(document)
        active_session.flush()

        should_unlink_pdf = False
        if pdf_version_raw:
            still_used = active_session.execute(
                sa.select(sa.func.count(Document.id)).where(
                    Document.pdf_version_path == pdf_version_raw
                )
            ).scalar()
            should_unlink_pdf = not still_used

        active_session.commit()

        if file_path_raw:
            resolved = cls.resolve_stored_path(file_path_raw)
            if resolved.is_file():
                try:
                    resolved.unlink()
                except OSError:
                    pass

        if pdf_version_raw and should_unlink_pdf:
            resolved_pdf = cls.resolve_stored_path(pdf_version_raw)
            if resolved_pdf.is_file():
                try:
                    resolved_pdf.unlink()
                except OSError:
                    pass

    @classmethod
    def _move_document_files(cls, document: Document, target_dir: Path) -> None:
        """Move *document*'s primary file and optional preview PDF into *target_dir*."""
        cls.ensure_directory(target_dir)
        resolved_target = target_dir.resolve()

        old_path = cls.resolve_stored_path(document.file_path)
        safe_name = Path(document.stored_filename or old_path.name).name
        new_path = (resolved_target / safe_name).resolve()
        if not cls.path_is_under(new_path, resolved_target):
            raise ValueError("Invalid stored filename for document move.")
        if old_path.is_file() and old_path != new_path:
            shutil.move(str(old_path), str(new_path))
            cls.set_file_permissions(new_path)
        document.file_path = cls.to_stored_path(new_path)
        document.stored_filename = safe_name

        if document.pdf_version_path:
            old_pdf = cls.resolve_stored_path(document.pdf_version_path)
            pdf_name = Path(document.pdf_version_filename or old_pdf.name).name
            new_pdf = (resolved_target / pdf_name).resolve()
            if not cls.path_is_under(new_pdf, resolved_target):
                raise ValueError("Invalid preview PDF filename for document move.")
            if old_pdf.is_file() and old_pdf != new_pdf:
                shutil.move(str(old_pdf), str(new_pdf))
                cls.set_file_permissions(new_pdf)
            document.pdf_version_path = cls.to_stored_path(new_pdf)
            document.pdf_version_filename = pdf_name

    @classmethod
    def update_document_metadata(
        cls,
        document_id: int,
        document_category_id: int | None = None,
        notes: str | None = None,
        policy_id: int | None = None,
        *,
        move_to_general: bool = False,
        commit: bool = True,
        session: Session | None = None,
    ) -> Document:
        """Update document metadata, optionally moving between policy folders and ``general/``.

        Moves both the primary file and any auto-generated preview PDF, updating
        both ``file_path`` and ``pdf_version_path``.
        """
        from models import Client, PolicyRewriteQuote

        active_session = cls._resolve_session(session)
        document = cls.get_document(document_id, session=active_session)

        if document_category_id is not None:
            document.document_category_id = document_category_id
        if notes is not None:
            document.notes = notes

        should_move = document.document_type == 'client' and (
            policy_id is not None or move_to_general
        )
        if should_move and document.client_customer_code:
            client = active_session.execute(
                sa.select(Client).where(Client.customer_code == document.client_customer_code)
            ).scalar_one_or_none()
            client_name_part = (
                (client.name or document.client_customer_code)
                if client else document.client_customer_code
            )

            if move_to_general:
                new_dir = cls.build_client_directory_path(
                    client_customer_code=document.client_customer_code,
                    client_name=client_name_part,
                    policy_number=None,
                )
                cls._move_document_files(document, new_dir)
                document.policy_rewrite_quote_id = None
            else:
                quote = active_session.get(PolicyRewriteQuote, policy_id)
                policy_number = quote.policy_number if quote else None
                new_dir = cls.build_client_directory_path(
                    client_customer_code=document.client_customer_code,
                    client_name=client_name_part,
                    policy_number=policy_number,
                    quote_id=policy_id,
                )
                cls._move_document_files(document, new_dir)
                document.policy_rewrite_quote_id = policy_id

        if commit:
            active_session.commit()
        return document

    # ------------------------------------------------------------------
    # PDF auto-generation (internal)
    # ------------------------------------------------------------------

    @classmethod
    def _generate_pdf_version(cls, document: Document, original_file_path: Path) -> bool:
        """Auto-generate a PDF preview for non-PDF uploads (images and DOCX).

        Updates ``document.pdf_version_path`` in-place; the caller must commit.

        Returns:
            ``True`` if a PDF was generated successfully.
        """
        mime_type = (document.mime_type or '').lower()
        filename = document.filename.lower()

        if 'pdf' in mime_type or filename.endswith('.pdf'):
            return False

        is_image = (
            'image' in mime_type
            or filename.endswith(('.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp'))
        )
        is_word = (
            'wordprocessingml' in mime_type
            or 'msword' in mime_type
            or filename.endswith(('.docx', '.doc'))
        )

        if not (is_image or is_word):
            return False

        name_without_ext = document.stored_filename.rsplit('.', 1)[0]
        pdf_filename = f"{name_without_ext}.pdf"
        pdf_path = original_file_path.parent / pdf_filename

        success = False
        if is_image:
            success = convert_image_to_pdf(original_file_path, pdf_path)
        elif is_word:
            success = convert_docx_to_pdf(original_file_path, pdf_path)

        if success and pdf_path.exists():
            cls.set_file_permissions(pdf_path)
            document.pdf_version_path = cls.to_stored_path(pdf_path)
            document.pdf_version_filename = pdf_filename
            document.pdf_generated_at = utc_now()
            return True

        logger.warning("PDF auto-generation failed for document id=%s", document.id)
        return False

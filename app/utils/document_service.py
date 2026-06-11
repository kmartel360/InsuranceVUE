"""Document management service for file operations."""
import os
import uuid
from pathlib import Path
from datetime import date
from werkzeug.utils import secure_filename
from werkzeug.datastructures import FileStorage
from app.extensions import db
from models import Document, DocumentCategory

# python-magic is available in Linux/Docker (needs libmagic1 system package).
# On Windows dev machines without libmagic it degrades gracefully: MIME sniffing
# is skipped and only extension-based validation is used.
try:
    import magic as _magic
    _MAGIC_AVAILABLE = True
except (ImportError, OSError):
    _MAGIC_AVAILABLE = False

class DocumentService:
    """Service for handling document upload, storage, and retrieval."""
    
    # File validation constants
    ALLOWED_EXTENSIONS = {
        'pdf', 'jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp',  # Images
        'doc', 'docx', 'xls', 'xlsx', 'txt', 'csv', 'odt', 'ods'  # Documents
    }
    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB

    # Permitted MIME types for each extension.
    # Multiple MIME types per extension handle OS/library variation.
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
            'application/zip',  # some magic libs report OOXML as zip
        },
        'xls':  {'application/vnd.ms-excel', 'application/x-cfb'},
        'xlsx': {
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            'application/zip',
        },
        'txt':  {'text/plain'},
        'csv':  {'text/plain', 'text/csv', 'application/csv'},
        'odt':  {
            'application/vnd.oasis.opendocument.text',
            'application/zip',
        },
        'ods':  {
            'application/vnd.oasis.opendocument.spreadsheet',
            'application/zip',
        },
    }
    
    # Get project root (parent of app directory)
    PROJECT_ROOT = Path(__file__).parent.parent.parent
    # Kept as a fallback default; runtime path is resolved via _get_upload_dir()
    BASE_UPLOAD_DIR = PROJECT_ROOT / 'docs' / 'clientdocuments'

    @classmethod
    def _get_upload_dir(cls) -> Path:
        """Return the base upload directory, reading from SystemSettings when available."""
        try:
            from app.utils.settings_service import SettingsService
            rel = SettingsService.get('documents.client_storage_path', default='docs/clientdocuments')
            return cls.PROJECT_ROOT / rel
        except Exception:
            return cls.BASE_UPLOAD_DIR

    @classmethod
    def _get_max_file_size(cls) -> int:
        """Return the max upload size in bytes, reading from SystemSettings when available."""
        try:
            from app.utils.settings_service import SettingsService
            mb = SettingsService.get('documents.max_upload_size_mb', default=10)
            return int(mb) * 1024 * 1024
        except Exception:
            return cls.MAX_FILE_SIZE
    
    @staticmethod
    def sanitize_client_name(client_name: str) -> str:
        """
        Sanitize client name for filesystem use (Windows-safe).
        
        Args:
            client_name: Raw client name
            
        Returns:
            str: Sanitized client name
        """
        import re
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
            .replace(',', '_')  # Remove commas
            .replace('.', '')  # Remove periods entirely
            .replace(' ', '_')  # Replace spaces last
        )
        # Collapse multiple underscores into single underscore
        sanitized = re.sub(r'_+', '_', sanitized)
        return (
            sanitized
            .strip('_')  # Remove leading/trailing underscores
            [:50]  # Limit length
            .rstrip('._')  # Ensure doesn't end with space or period
        )
    
    @classmethod
    def build_client_directory_path(
        cls,
        client_customer_code: str,
        client_name: str = None,
        policy_number: str = None
    ) -> Path:
        """
        Build standardized path for client documents with consistent sanitization.
        
        Args:
            client_customer_code: Client customer code
            client_name: Optional client name (will be sanitized)
            policy_number: Optional policy number for policy-specific folder
            
        Returns:
            Path: Directory path for documents
        """
        # Build directory name: {customer_code}_{client_name}
        if client_name:
            sanitized_name = cls.sanitize_client_name(client_name)
            dir_name = f"{client_customer_code}_{sanitized_name}"
        else:
            dir_name = client_customer_code
        
        # Build path: docs/clientdocuments/{dir_name}/{policy_number or 'general'}/
        if policy_number:
            # Sanitize policy number
            policy_folder = policy_number.replace('/', '_').replace('\\', '_').replace(' ', '_')
            return cls._get_upload_dir() / dir_name / policy_folder
        else:
            return cls._get_upload_dir() / dir_name / 'general'
    
    @classmethod
    def ensure_directory(cls, directory_path: Path) -> Path:
        """
        Create directory with proper permissions and ownership for Docker/Unraid.
        
        Args:
            directory_path: Path to create
            
        Returns:
            Path: Created directory path
        """
        # Create directory
        directory_path.mkdir(parents=True, exist_ok=True)
        
        # Set permissions and ownership for Docker/Unraid compatibility
        try:
            os.chmod(directory_path, 0o777)
            puid = os.environ.get('PUID')
            pgid = os.environ.get('PGID')
            if puid and pgid:
                os.chown(directory_path, int(puid), int(pgid))
        except Exception:
            pass  # Continue even if chmod/chown fails
        
        return directory_path

    @classmethod
    def set_file_permissions(cls, path: Path) -> None:
        """Set permissions and ownership on a file for Docker/Unraid compatibility.

        Use this after writing any file to ``clientdocuments/`` (or any path
        managed by this service) so the file is accessible by the app user and
        not locked to root.  Silently ignored when chmod/chown are unavailable
        (e.g. Windows dev machines).

        Args:
            path: Absolute path to the file.
        """
        try:
            os.chmod(path, 0o666)
            puid = os.environ.get('PUID')
            pgid = os.environ.get('PGID')
            if puid and pgid:
                os.chown(path, int(puid), int(pgid))
        except Exception:
            pass

    @classmethod
    def validate_file(cls, file: FileStorage) -> tuple[str, str]:
        """
        Validate uploaded file.
        
        Args:
            file: FileStorage object from Flask request
            
        Returns:
            tuple: (original_filename, extension)
            
        Raises:
            ValueError: If file is invalid
        """
        if not file or not file.filename:
            raise ValueError("No file provided")
        
        # Get original filename and extension
        original_filename = secure_filename(file.filename)
        if not original_filename:
            raise ValueError("Invalid filename")
        
        # Check extension
        extension = original_filename.rsplit('.', 1)[-1].lower() if '.' in original_filename else ''
        if not extension or extension not in cls.ALLOWED_EXTENSIONS:
            allowed = ', '.join(sorted(cls.ALLOWED_EXTENSIONS))
            raise ValueError(f"File type not allowed. Allowed types: {allowed}")

        # Check file size
        file.seek(0, os.SEEK_END)
        file_size = file.tell()
        file.seek(0)  # Reset to beginning

        if file_size > cls._get_max_file_size():
            max_mb = cls._get_max_file_size() / (1024 * 1024)
            raise ValueError(f"File too large. Maximum size: {max_mb:.0f}MB")

        # MIME type sniffing — verify actual file content matches declared extension.
        # Requires libmagic (available in Docker; gracefully skipped on Windows dev).
        if _MAGIC_AVAILABLE:
            header = file.read(2048)  # Read first 2 KB for magic detection
            file.seek(0)
            detected_mime = _magic.from_buffer(header, mime=True)
            allowed_mimes = cls.EXTENSION_MIME_MAP.get(extension, set())
            if allowed_mimes and detected_mime not in allowed_mimes:
                raise ValueError(
                    f"File content does not match the declared extension '.{extension}'. "
                    f"Detected type: {detected_mime}"
                )

        return original_filename, extension
    
    @classmethod
    def save_client_document(
        cls,
        file: FileStorage,
        client_customer_code: str,
        document_category_id: int,
        policy_id: int = None,
        notes: str = None,
        uploaded_by: str = None
    ) -> Document:
        """
        Save a client document (insurance-related).
        
        Args:
            file: FileStorage object
            client_customer_code: Client customer code
            document_category_id: Category ID
            policy_id: Optional policy ID
            notes: Optional notes
            uploaded_by: Username of uploader
            
        Returns:
            Document: Created document record
        """
        # Validate file
        original_filename, extension = cls.validate_file(file)
        
        # Add short UUID suffix to prevent collisions while keeping name recognizable
        # Example: document.pdf -> document_a3f2d9e1.pdf
        name_without_ext = original_filename.rsplit('.', 1)[0] if '.' in original_filename else original_filename
        unique_suffix = str(uuid.uuid4())[:8]
        stored_filename = f"{name_without_ext}_{unique_suffix}.{extension}"
        
        # Get client name and policy number for directory path
        from models import Client, Policy
        client_name_part = None
        policy_number = None
        
        client = Client.query.filter_by(customer_code=client_customer_code).first()
        if client:
            # Use client.name field directly
            client_name_part = client.name or client.customer_code
        
        if policy_id:
            policy = Policy.query.get(policy_id)
            if policy:
                policy_number = policy.policy_number
            else:
                policy_number = str(policy_id)  # Fallback
        
        # Use centralized path building and directory creation
        file_dir = cls.build_client_directory_path(
            client_customer_code=client_customer_code,
            client_name=client_name_part,
            policy_number=policy_number
        )
        cls.ensure_directory(file_dir)
        
        # Full absolute path for saving
        full_path = file_dir / stored_filename
        
        # Relative path for database (from project root)
        relative_path = full_path.relative_to(cls.PROJECT_ROOT)
        
        # Save file to disk
        file.save(str(full_path))
        
        # Set file permissions and ownership for Docker/Unraid compatibility (umask=000)
        try:
            os.chmod(full_path, 0o666)
            # Set ownership if running in Docker
            puid = os.environ.get('PUID')
            pgid = os.environ.get('PGID')
            if puid and pgid:
                os.chown(full_path, int(puid), int(pgid))
        except Exception:
            pass  # Continue even if chmod/chown fails
        
        # Get file size
        file_size = os.path.getsize(str(full_path))
        
        # Create database record
        document = Document(
            document_type='client',
            client_customer_code=client_customer_code,
            policy_id=policy_id,
            document_category_id=document_category_id,
            filename=original_filename,
            stored_filename=stored_filename,
            file_path=str(relative_path),
            file_size=file_size,
            mime_type=file.content_type or f'application/{extension}',
            uploaded_by=uploaded_by or 'system',
            uploaded_at=date.today(),
            notes=notes
        )
        
        db.session.add(document)
        db.session.flush()  # Flush to get document ID
        
        # Auto-generate PDF version for non-PDF files
        cls._generate_pdf_version(document, full_path)
        
        db.session.commit()
        
        return document
    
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
        ``file_path`` column on every affected Document row, and removes the
        empty old folder.

        Args:
            client_customer_code: Client customer code.
            client_name: Client name (for directory name construction).
            old_policy_number: The folder name currently on disk (e.g. ``QTE-001``).
            new_policy_number: The new policy number to rename to (e.g. ``HM-2025-001``).

        Returns:
            Tuple of (new_directory_path, files_moved_count). Returns (None, 0)
            when the old folder does not exist or the numbers are identical.
        """
        import shutil
        import logging
        _logger = logging.getLogger(__name__)

        if not old_policy_number or not new_policy_number or old_policy_number == new_policy_number:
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
            _logger.info(
                "rename_policy_folder: old directory not found, nothing to rename: %s", old_dir
            )
            return None, 0

        cls.ensure_directory(new_dir)
        files_moved = 0

        # Move every file from old_dir → new_dir
        for item in list(old_dir.iterdir()):
            if item.is_file():
                dest = new_dir / item.name
                shutil.move(str(item), str(dest))
                try:
                    os.chmod(dest, 0o666)
                    puid = os.environ.get('PUID')
                    pgid = os.environ.get('PGID')
                    if puid and pgid:
                        os.chown(dest, int(puid), int(pgid))
                except Exception:
                    pass
                files_moved += 1

        # Update Document.file_path for all affected rows
        old_relative = old_dir.relative_to(cls.PROJECT_ROOT)
        new_relative = new_dir.relative_to(cls.PROJECT_ROOT)
        old_prefix = str(old_relative).replace('\\', '/')
        new_prefix = str(new_relative).replace('\\', '/')

        from models import Document as _Doc
        affected_docs = _Doc.query.filter(
            _Doc.file_path.like(f"{old_prefix}/%")
        ).all()
        for doc in affected_docs:
            doc.file_path = doc.file_path.replace(old_prefix, new_prefix, 1)
        # Caller is responsible for committing the session.

        # Remove the now-empty old directory (best-effort)
        try:
            old_dir.rmdir()
        except OSError:
            pass

        _logger.info(
            "rename_policy_folder: %s → %s (%d file(s) moved, %d DB record(s) updated)",
            old_dir, new_dir, files_moved, len(affected_docs),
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

        Args:
            old_customer_code: The customer code being changed from.
            new_customer_code: The new customer code.

        Returns:
            Number of directories renamed.
        """
        import logging
        _logger = logging.getLogger(__name__)

        if not cls._get_upload_dir().exists():
            return 0

        dirs_renamed = 0
        for entry in list(cls._get_upload_dir().iterdir()):
            if not entry.is_dir():
                continue
            name = entry.name
            if name == old_customer_code or name.startswith(old_customer_code + '_'):
                new_dir_name = new_customer_code + name[len(old_customer_code):]
                new_dir_path = cls._get_upload_dir() / new_dir_name
                if not new_dir_path.exists():
                    entry.rename(new_dir_path)
                    dirs_renamed += 1
                    _logger.info(
                        "rename_client_directory: %s → %s", entry, new_dir_path
                    )
        return dirs_renamed

    @classmethod
    def create_policy_directory(
        cls,
        client_customer_code: str,
        client_name: str,
        policy_number: str
    ) -> Path:
        """
        Create directory structure for a new policy.
        
        Args:
            client_customer_code: Client customer code
            client_name: Client name
            policy_number: Policy number
            
        Returns:
            Path: Path to the created policy directory
        """
        # Use centralized path building and directory creation
        policy_dir = cls.build_client_directory_path(
            client_customer_code=client_customer_code,
            client_name=client_name,
            policy_number=policy_number
        )
        cls.ensure_directory(policy_dir)
        
        # Log the creation
        import logging
        logger = logging.getLogger(__name__)
        logger.info(f"Created policy directory: {policy_dir}")
        
        return policy_dir
    
    @classmethod
    def get_document(cls, document_id: int) -> Document:
        """
        Get document by ID.
        
        Args:
            document_id: Document ID
            
        Returns:
            Document: Document record
            
        Raises:
            ValueError: If document not found
        """
        document = Document.query.get(document_id)
        if not document:
            raise ValueError(f"Document {document_id} not found")
        return document
    
    @classmethod
    def get_client_documents(
        cls,
        client_customer_code: str,
        category_id: int = None,
        policy_id: int = None
    ) -> list[Document]:
        """
        Get all documents for a client.
        
        Args:
            client_customer_code: Client customer code
            category_id: Optional category filter
            policy_id: Optional policy filter
            
        Returns:
            list[Document]: List of documents
        """
        query = Document.query.filter_by(
            document_type='client',
            client_customer_code=client_customer_code
        )
        
        if category_id:
            query = query.filter_by(document_category_id=category_id)
        
        if policy_id:
            query = query.filter_by(policy_id=policy_id)
        
        return query.order_by(Document.uploaded_at.desc()).all()
    
    @classmethod
    def delete_document(cls, document_id: int) -> None:
        """
        Delete document from database and filesystem.
        
        Args:
            document_id: Document ID
            
        Raises:
            ValueError: If document not found
        """
        document = cls.get_document(document_id)
        
        # Delete file from filesystem
        file_path = cls.PROJECT_ROOT / document.file_path
        if file_path.exists():
            file_path.unlink()
            
            # Try to remove empty parent directories
            try:
                file_path.parent.rmdir()  # Remove policy/general folder if empty
                file_path.parent.parent.rmdir()  # Remove customer folder if empty
            except OSError:
                pass  # Directory not empty, that's fine
        
        # Delete from database
        db.session.delete(document)
        db.session.commit()
    
    @classmethod
    def update_document_metadata(
        cls,
        document_id: int,
        document_category_id: int = None,
        notes: str = None,
        policy_id: int = None
    ) -> Document:
        """
        Update document metadata (not the file itself).
        
        Args:
            document_id: Document ID
            document_category_id: New category ID
            notes: New notes
            policy_id: New policy ID (for reassignment)
            
        Returns:
            Document: Updated document
        """
        document = cls.get_document(document_id)
        
        if document_category_id is not None:
            document.document_category_id = document_category_id
        
        if notes is not None:
            document.notes = notes
        
        if policy_id is not None and document.document_type == 'client':
            # Reassign document to different policy (move file)
            old_path = cls.PROJECT_ROOT / document.file_path
            
            # Get client name and policy number for new directory structure
            from models import Client, Policy
            client = Client.query.filter_by(customer_code=document.client_customer_code).first()
            client_name_part = None
            policy_number = None
            
            if client:
                # Use client.name field directly
                client_name_part = client.name or document.client_customer_code
            
            if policy_id:
                policy = Policy.query.get(policy_id)
                if policy:
                    policy_number = policy.policy_number
                else:
                    policy_number = str(policy_id)  # Fallback
            
            # Use centralized path building and directory creation
            new_dir = cls.build_client_directory_path(
                client_customer_code=document.client_customer_code,
                client_name=client_name_part,
                policy_number=policy_number
            )
            cls.ensure_directory(new_dir)
            
            # Set permissions on parent client directory
            try:
                client_dir = cls._get_upload_dir() / dir_name
                if client_dir.exists():
                    os.chmod(client_dir, 0o777)
                
                # Set ownership if running in Docker
                puid = os.environ.get('PUID')
                pgid = os.environ.get('PGID')
                if puid and pgid:
                    uid = int(puid)
                    gid = int(pgid)
                    os.chown(new_dir, uid, gid)
                    if client_dir.exists():
                        os.chown(client_dir, uid, gid)
            except Exception:
                pass  # Continue even if chmod/chown fails
            
            new_path = new_dir / document.stored_filename
            
            # Relative path for database
            new_relative_path = new_path.relative_to(cls.PROJECT_ROOT)
            
            # Move file
            if old_path.exists() and old_path != new_path:
                import shutil
                shutil.move(str(old_path), str(new_path))
                
                # Set ownership on moved file
                try:
                    puid = os.environ.get('PUID')
                    pgid = os.environ.get('PGID')
                    if puid and pgid:
                        os.chown(new_path, int(puid), int(pgid))
                except Exception:
                    pass
                
                # Clean up old directory if empty
                try:
                    old_path.parent.rmdir()
                except OSError:
                    pass
            
            document.policy_id = policy_id
            document.file_path = str(new_relative_path)
        
        db.session.commit()
        return document
    
    @classmethod
    def get_all_categories(cls, active_only: bool = True, category_type: str = None) -> list[DocumentCategory]:
        """
        Get all document categories.
        
        Args:
            active_only: If True, only return active categories
            category_type: Filter by category type (client_document, tax_document, general)
            
        Returns:
            list[DocumentCategory]: List of categories
        """
        query = DocumentCategory.query
        if active_only:
            query = query.filter_by(is_active=True)
        if category_type:
            query = query.filter_by(category_type=category_type)
        return query.order_by(DocumentCategory.sort_order).all()
    
    @classmethod
    def save_business_receipt(
        cls,
        file: FileStorage,
        user_id: int,
        document_category_id: int,
        tax_category_id: int,
        expense_date: str,
        expense_amount: float,
        notes: str = '',
        uploaded_by: str = 'System'
    ) -> Document:
        """
        Save a business/tax receipt.
        
        Args:
            file: Uploaded file
            user_id: ID of the user who owns the receipt
            document_category_id: Document category ID
            tax_category_id: Tax category ID
            expense_date: Date of expense (YYYY-MM-DD string)
            expense_amount: Amount of expense
            notes: Optional notes
            uploaded_by: Username of uploader
            
        Returns:
            Document: Created document record
            
        Raises:
            ValueError: If validation fails
        """
        from datetime import datetime
        from models import TaxCategory
        
        # Validate file
        original_filename, error_msg = cls.validate_file(file)
        if error_msg:
            raise ValueError(error_msg)
        
        # Validate category
        category = DocumentCategory.query.get(document_category_id)
        if not category:
            raise ValueError(f"Document category {document_category_id} not found")
        if not category.is_active:
            raise ValueError(f"Category '{category.name}' is inactive")
        
        # Validate tax category
        tax_cat = TaxCategory.query.get(tax_category_id)
        if not tax_cat:
            raise ValueError(f"Tax category {tax_category_id} not found")
        
        # Parse expense date
        try:
            expense_date_obj = datetime.strptime(expense_date, '%Y-%m-%d').date()
        except ValueError:
            raise ValueError("expense_date must be in YYYY-MM-DD format")
        
        # Add short UUID suffix to prevent collisions while keeping name recognizable
        file_ext = Path(original_filename).suffix
        name_without_ext = Path(original_filename).stem
        unique_suffix = str(uuid.uuid4())[:8]
        stored_filename = f"{name_without_ext}_{unique_suffix}{file_ext}"
        
        # Build file path: docs/users/{user_id}/tax/{tax_year}/{filename}
        tax_year = expense_date_obj.year
        file_dir = cls.PROJECT_ROOT / 'docs' / 'users' / str(user_id) / 'tax' / str(tax_year)
        cls.ensure_directory(file_dir)
        
        # Continue setting ownership on parent directories for tax docs
        try:
            puid = os.environ.get('PUID')
            pgid = os.environ.get('PGID')
            if puid and pgid:
                uid = int(puid)
                gid = int(pgid)
                for parent in [file_dir.parent, file_dir.parent.parent]:
                    if parent.exists():
                        os.chown(parent, uid, gid)
        except Exception:
            pass  # Continue even if chmod/chown fails
        
        file_path = file_dir / stored_filename
        
        # Save file
        file.save(str(file_path))
        
        # Set file permissions and ownership for Docker/Unraid compatibility (umask=000)
        try:
            os.chmod(file_path, 0o666)
            # Set ownership if running in Docker
            puid = os.environ.get('PUID')
            pgid = os.environ.get('PGID')
            if puid and pgid:
                os.chown(file_path, int(puid), int(pgid))
        except Exception:
            pass  # Continue even if chmod/chown fails
        
        # Get file info
        file_size = file_path.stat().st_size
        mime_type = file.content_type or 'application/octet-stream'
        
        # Create database record
        document = Document(
            user_id=user_id,
            tax_category_id=tax_category_id,
            expense_date=expense_date_obj,
            expense_amount=expense_amount,
            document_category_id=document_category_id,
            document_type='business',
            filename=original_filename,
            stored_filename=stored_filename,
            file_path=str(file_path.relative_to(cls.PROJECT_ROOT)),
            file_size=file_size,
            mime_type=mime_type,
            uploaded_by=uploaded_by,
            notes=notes
        )
        
        db.session.add(document)
        db.session.commit()
        
        return document
    
    @classmethod
    def _generate_pdf_version(cls, document: Document, original_file_path: Path) -> bool:
        """
        Generate PDF version of uploaded document if not already PDF.
        
        Args:
            document: Document record
            original_file_path: Path to the original uploaded file
            
        Returns:
            bool: True if PDF generated successfully, False otherwise
        """
        from datetime import datetime
        
        # Skip if already a PDF
        mime_type = (document.mime_type or '').lower()
        filename = document.filename.lower()
        
        if 'pdf' in mime_type or filename.endswith('.pdf'):
            return False  # Already PDF, no conversion needed
        
        try:
            # Determine file type and conversion method
            is_image = any([
                'image' in mime_type,
                filename.endswith(('.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp'))
            ])
            
            is_word = any([
                'wordprocessingml' in mime_type,
                'msword' in mime_type,
                filename.endswith(('.docx', '.doc'))
            ])
            
            if not (is_image or is_word):
                # Unsupported type for PDF conversion
                return False
            
            # Generate PDF filename and path
            name_without_ext = document.stored_filename.rsplit('.', 1)[0]
            pdf_filename = f"{name_without_ext}.pdf"
            pdf_path = original_file_path.parent / pdf_filename
            pdf_relative_path = pdf_path.relative_to(cls.PROJECT_ROOT)
            
            # Perform conversion
            success = False
            
            if is_image:
                # Convert image to PDF
                success = cls._convert_image_to_pdf(original_file_path, pdf_path)
            elif is_word:
                # Convert DOCX to PDF
                success = cls._convert_docx_to_pdf(original_file_path, pdf_path)
            
            if success and pdf_path.exists():
                # Update document record with PDF version info
                document.pdf_version_path = str(pdf_relative_path)
                document.pdf_version_filename = pdf_filename
                document.pdf_generated_at = datetime.utcnow()
                # Note: commit happens in calling function
                return True
            
            return False
            
        except Exception as e:
            print(f"Failed to generate PDF version for {document.filename}: {e}")
            return False
    
    @staticmethod
    def _convert_image_to_pdf(image_path: Path, pdf_path: Path) -> bool:
        """
        Convert image to PDF.
        
        Args:
            image_path: Path to source image
            pdf_path: Path to output PDF
            
        Returns:
            bool: True if successful
        """
        try:
            import img2pdf
            from PIL import Image
            
            # Open image to check format
            img = Image.open(image_path)
            
            # Convert RGBA to RGB if necessary
            if img.mode in ('RGBA', 'LA', 'P'):
                rgb_img = Image.new('RGB', img.size, (255, 255, 255))
                rgb_img.paste(img, mask=img.split()[-1] if img.mode in ('RGBA', 'LA') else None)
                temp_path = str(image_path) + '_temp.jpg'
                rgb_img.save(temp_path, 'JPEG', quality=95)
                img.close()
                source_path = temp_path
            else:
                img.close()
                source_path = str(image_path)
            
            # Convert to PDF
            with open(pdf_path, 'wb') as f:
                f.write(img2pdf.convert(source_path))
            
            # Set file permissions and ownership for Docker/Unraid compatibility (umask=000)
            try:
                os.chmod(pdf_path, 0o666)
                # Set ownership if running in Docker
                puid = os.environ.get('PUID')
                pgid = os.environ.get('PGID')
                if puid and pgid:
                    os.chown(pdf_path, int(puid), int(pgid))
            except Exception:
                pass  # Continue even if chmod/chown fails
            
            # Clean up temp file if created
            if '_temp.jpg' in source_path:
                os.remove(source_path)
            
            return True
            
        except Exception as e:
            print(f"Image to PDF conversion failed: {e}")
            return False
    
    @staticmethod
    def _convert_docx_to_pdf(docx_path: Path, pdf_path: Path) -> bool:
        """
        Convert DOCX to PDF using platform-appropriate method.
        
        Args:
            docx_path: Path to source DOCX
            pdf_path: Path to output PDF
            
        Returns:
            bool: True if successful
        """
        try:
            import platform
            import subprocess
            
            is_windows = platform.system() == 'Windows'
            
            if is_windows:
                # Windows: Use docx2pdf (requires Microsoft Word)
                try:
                    from docx2pdf import convert
                    convert(str(docx_path), str(pdf_path))
                    # Set file permissions and ownership for Docker/Unraid compatibility
                    try:
                        os.chmod(pdf_path, 0o666)
                        # Set ownership if running in Docker
                        puid = os.environ.get('PUID')
                        pgid = os.environ.get('PGID')
                        if puid and pgid:
                            os.chown(pdf_path, int(puid), int(pgid))
                    except Exception:
                        pass
                    return True
                except Exception as e:
                    print(f"docx2pdf conversion failed: {e}")
                    return False
            else:
                # Linux/Docker: Use LibreOffice
                try:
                    output_dir = pdf_path.parent
                    user_profile = os.environ.get('HOME', '/tmp') + '/.config/libreoffice/4/user'
                    result = subprocess.run(
                        [
                            'soffice',
                            '--headless',
                            '--norestore',
                            '--nofirststartwizard',
                            f'-env:UserInstallation=file://{user_profile}',
                            '--convert-to', 'pdf',
                            '--outdir', str(output_dir),
                            str(docx_path)
                        ],
                        capture_output=True,
                        text=True,
                        timeout=60
                    )
                    
                    if result.returncode == 0:
                        # LibreOffice outputs with same basename
                        base_name = docx_path.stem + '.pdf'
                        temp_pdf = output_dir / base_name
                        if temp_pdf.exists() and temp_pdf != pdf_path:
                            temp_pdf.rename(pdf_path)
                        # Set file permissions and ownership for Docker/Unraid compatibility
                        if pdf_path.exists():
                            try:
                                os.chmod(pdf_path, 0o666)
                                # Set ownership if running in Docker
                                puid = os.environ.get('PUID')
                                pgid = os.environ.get('PGID')
                                if puid and pgid:
                                    os.chown(pdf_path, int(puid), int(pgid))
                            except Exception:
                                pass
                        return pdf_path.exists()
                    else:
                        print(f"LibreOffice conversion failed: {result.stderr}")
                        return False
                        
                except FileNotFoundError:
                    print("LibreOffice not found")
                    return False
                except subprocess.TimeoutExpired:
                    print("PDF conversion timed out")
                    return False
                except Exception as e:
                    print(f"LibreOffice conversion error: {e}")
                    return False
                    
        except Exception as e:
            print(f"DOCX to PDF conversion error: {e}")
            return False

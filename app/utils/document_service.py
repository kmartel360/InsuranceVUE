"""Document management service for file operations."""
import os
import uuid
from pathlib import Path
from datetime import date
from werkzeug.utils import secure_filename
from werkzeug.datastructures import FileStorage
from app.extensions import db
from models import Document, DocumentCategory

class DocumentService:
    """Service for handling document upload, storage, and retrieval."""
    
    # File validation constants
    ALLOWED_EXTENSIONS = {
        'pdf', 'jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp',  # Images
        'doc', 'docx', 'xls', 'xlsx', 'txt', 'csv', 'odt', 'ods'  # Documents
    }
    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
    
    # Get project root (parent of app directory)
    PROJECT_ROOT = Path(__file__).parent.parent.parent
    BASE_UPLOAD_DIR = PROJECT_ROOT / 'docs' / 'clientdocuments'
    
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
        
        # Check file size (if possible)
        file.seek(0, os.SEEK_END)
        file_size = file.tell()
        file.seek(0)  # Reset to beginning
        
        if file_size > cls.MAX_FILE_SIZE:
            max_mb = cls.MAX_FILE_SIZE / (1024 * 1024)
            raise ValueError(f"File too large. Maximum size: {max_mb}MB")
        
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
        
        # Get client name for directory
        from models import Client
        client_name_part = None
        client = Client.query.filter_by(customer_code=client_customer_code).first()
        if client:
            if client.company_name:
                # Sanitize for Windows filesystem: remove/replace problematic characters
                client_name_part = client.company_name
            else:
                client_name_part = f"{client.first_name} {client.last_name}"
            
            # Sanitize the name for filesystem use
            # Replace problematic characters for Windows
            client_name_part = (
                client_name_part
                .replace('/', '_')
                .replace('\\', '_')
                .replace(':', '_')
                .replace('*', '_')
                .replace('?', '_')
                .replace('"', '_')
                .replace('<', '_')
                .replace('>', '_')
                .replace('|', '_')
                .replace('.', '')  # Remove periods entirely
                .replace(' ', '_')  # Replace spaces last
                .strip('_')  # Remove leading/trailing underscores
            )
            # Limit length and ensure it doesn't end with a space or period
            client_name_part = client_name_part[:50].rstrip('._')
        
        # Build directory name: docs/clientdocuments/{customer_code}_{client_name}/{policy_id or 'general'}/
        if client_name_part:
            dir_name = f"{client_customer_code}_{client_name_part}"
        else:
            dir_name = client_customer_code
        
        if policy_id:
            file_dir = cls.BASE_UPLOAD_DIR / dir_name / str(policy_id)
        else:
            file_dir = cls.BASE_UPLOAD_DIR / dir_name / 'general'
        
        # Create directory if it doesn't exist
        file_dir.mkdir(parents=True, exist_ok=True)
        
        # Full absolute path for saving
        full_path = file_dir / stored_filename
        
        # Relative path for database (from project root)
        relative_path = full_path.relative_to(cls.PROJECT_ROOT)
        
        # Save file to disk
        file.save(str(full_path))
        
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
        db.session.commit()
        
        return document
    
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
            
            # Get client name for new directory structure
            from models import Client
            client = Client.query.filter_by(customer_code=document.client_customer_code).first()
            client_name_part = None
            
            if client:
                if client.company_name:
                    client_name_part = client.company_name
                else:
                    client_name_part = f"{client.first_name} {client.last_name}"
                
                # Sanitize the name for filesystem use
                client_name_part = (
                    client_name_part
                    .replace('/', '_')
                    .replace('\\', '_')
                    .replace(':', '_')
                    .replace('*', '_')
                    .replace('?', '_')
                    .replace('"', '_')
                    .replace('<', '_')
                    .replace('>', '_')
                    .replace('|', '_')
                    .replace('.', '')
                    .replace(' ', '_')
                    .strip('_')
                )
                client_name_part = client_name_part[:50].rstrip('._')
            
            # Build directory name with client name
            if client_name_part:
                dir_name = f"{document.client_customer_code}_{client_name_part}"
            else:
                dir_name = document.client_customer_code
            
            # New path with proper directory structure
            if policy_id:
                new_dir = cls.BASE_UPLOAD_DIR / dir_name / str(policy_id)
            else:
                new_dir = cls.BASE_UPLOAD_DIR / dir_name / 'general'
            
            new_dir.mkdir(parents=True, exist_ok=True)
            new_path = new_dir / document.stored_filename
            
            # Relative path for database
            new_relative_path = new_path.relative_to(cls.PROJECT_ROOT)
            
            # Move file
            if old_path.exists() and old_path != new_path:
                import shutil
                shutil.move(str(old_path), str(new_path))
                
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
        file_dir.mkdir(parents=True, exist_ok=True)
        
        file_path = file_dir / stored_filename
        
        # Save file
        file.save(str(file_path))
        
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

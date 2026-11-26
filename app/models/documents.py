"""Client documents, templates, categories, sign-offs, and generation logs."""

from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import CheckConstraint
from sqlalchemy.orm import backref as sa_backref, declared_attr, validates

from app.extensions import db


class ClientDocument(db.Model):
    __tablename__ = "client_document"

    id = db.Column(db.Integer, primary_key=True)
    client_customer_code = db.Column(
        db.String(6), db.ForeignKey("account.customer_code"), nullable=False, index=True
    )
    policy_id = db.Column(db.Integer, db.ForeignKey("policy_term.id"), nullable=True, index=True)
    filename = db.Column(db.String(512), nullable=False)  # Stored filename on disk
    original_filename = db.Column(db.String(512), nullable=True)  # Original filename when uploaded
    certificate_holder_name = db.Column(db.String(256), nullable=True)
    certificate_holder_id = db.Column(db.String(64), nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.utcnow())
    updated_at = db.Column(db.DateTime, default=lambda: datetime.utcnow(), onupdate=lambda: datetime.utcnow())

    # Relationships
    client = db.relationship("Account", foreign_keys=[client_customer_code],
                            primaryjoin="ClientDocument.client_customer_code == Account.customer_code")
    policy = db.relationship("PolicyTerm", foreign_keys=[policy_id])

    # Legacy alias
    @property
    def term_id(self):
        return self.policy_id

    @term_id.setter
    def term_id(self, value):
        self.policy_id = value

    @property
    def term(self):
        return self.policy

    def __repr__(self):
        return f"<ClientDocument {self.id} {self.filename}>"


class DocumentCategory(db.Model):
    """Categories for organizing documents (tags, not folders)."""
    __tablename__ = "document_categories"
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    description = db.Column(db.Text)
    category_type = db.Column(db.String(50), default='client_document', nullable=False, index=True)  # client_document, tax_document, general
    requires_policy = db.Column(db.Boolean, default=False)  # If true, policy_id must be provided
    sort_order = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True, index=True)
    created_at = db.Column(db.Date, default=date.today)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today)
    
    # Relationships
    documents = db.relationship('Document', back_populates='category', lazy='dynamic')
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'category_type': self.category_type,
            'requires_policy': self.requires_policy,
            'sort_order': self.sort_order,
            'is_active': self.is_active,
            'document_count': self.documents.count(),
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
    
    def __repr__(self):
        return f"<DocumentCategory {self.name}>"


# this is for general templates not for commercial applicaitons
class DocumentTemplate(db.Model):
    """Template for generating documents with custom field mappings."""
    __tablename__ = "document_templates"
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False, unique=True)
    description = db.Column(db.Text)
    category = db.Column(db.String(100), index=True)
    
    # Storage
    template_filename = db.Column(db.String(255), nullable=False)
    template_path = db.Column(db.Text, nullable=False)
    file_size = db.Column(db.Integer)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    uploaded_by = db.Column(db.String(128))
    
    # Template type: 'docx' (Word/Jinja2) or 'pdf_form' (AcroForm PDF filled via pdftk)
    template_type = db.Column(db.String(20), nullable=False, default='docx', server_default='docx')

    # Configuration — single source of truth for database_fields, custom_fields,
    # and extracted_variables. Native JSON (not a hand-encoded Text column).
    field_mappings = db.Column(db.JSON, nullable=False, default=dict)

    # Explicit hook for code that needs to find "the" template for a specific
    # system purpose (e.g. the shared change-letter template) instead of
    # string-matching against the free-text `category` field.
    # NULL = plain client document template, no special behavior.
    template_purpose = db.Column(db.String(50), nullable=True, index=True)
    
    # Settings
    is_active = db.Column(db.Boolean, default=True, nullable=False, index=True)
    requires_policy = db.Column(db.Boolean, default=False, nullable=False)
    default_filename_pattern = db.Column(db.String(255))
    
    # Certificate-specific settings (controls what's shown during generation)
    show_coverages = db.Column(db.Boolean, default=False, nullable=False)  # Show commercial coverage display
    show_certificate_holder = db.Column(db.Boolean, default=False, nullable=False)  # Show certificate holder search
    show_named_insured = db.Column(db.Boolean, default=False, nullable=False)  # Show named insured search

    # Optional policy type filter — limits the policy dropdown during generation
    # e.g. 'auto', 'home', 'commercial' (case-insensitive substring match against line_of_business)
    # NULL = no filter, show all policies
    policy_type = db.Column(db.String(50), nullable=True)

    # Explicit assignment to a single CoverageTemplate — when set, the field-mapping
    # picker scopes the v2 commercial coverage field list to only this template's
    # assigned components (instead of every FormComponent in the builder), and hides
    # the legacy commercial_coverage/commercial_application sources entirely.
    # NULL = unscoped (plain client document, sees everything, back-compat default).
    coverage_template_id = db.Column(db.Integer, db.ForeignKey("coverage_templates.id", ondelete="SET NULL"), nullable=True)
    coverage_template = db.relationship("CoverageTemplate", foreign_keys=[coverage_template_id])
    
    # Metadata
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    version = db.Column(db.Integer, default=1, nullable=False)
    
    # Relationships
    documents = db.relationship('Document', back_populates='template')
    generation_logs = db.relationship('DocumentGenerationLog', back_populates='template', cascade='all, delete-orphan')
    
    def __repr__(self):
        return f"<DocumentTemplate {self.name}>"


class CommAppSignOff(db.Model):
    """Library of fillable .docx sign-off documents attached to commercial applications."""
    __tablename__ = "commapp_signoff_library"

    id                = db.Column(db.Integer, primary_key=True)
    name              = db.Column(db.String(200), nullable=False)
    description       = db.Column(db.Text)
    category          = db.Column(db.String(100), nullable=False, index=True)
    stored_path       = db.Column(db.Text, nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    placeholders      = db.Column(db.JSON, default=list)
    is_active         = db.Column(db.Boolean, default=True, nullable=False)
    order_priority    = db.Column(db.Integer, default=0, nullable=False)
    created_at        = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at        = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<CommAppSignOff {self.name}>"


class DocumentGenerationLog(db.Model):
    """Log of all document generation attempts."""
    __tablename__ = "document_generation_log"
    
    id = db.Column(db.Integer, primary_key=True)
    template_id = db.Column(db.Integer, db.ForeignKey('document_templates.id'), nullable=False, index=True)
    document_id = db.Column(db.Integer, db.ForeignKey('documents.id', ondelete='SET NULL'), nullable=True)
    client_customer_code = db.Column(db.String(6))
    policy_id = db.Column(db.Integer)
    generated_by = db.Column(db.String(128))
    generated_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)
    field_values_snapshot = db.Column(db.Text)  # JSON
    success = db.Column(db.Boolean, nullable=False)
    error_message = db.Column(db.Text)
    
    # Relationships
    template = db.relationship('DocumentTemplate', back_populates='generation_logs')
    document = db.relationship('Document', foreign_keys=[document_id])
    
    def __repr__(self):
        return f"<DocumentGenerationLog {self.id} Template:{self.template_id} Success:{self.success}>"


class Document(db.Model):
    """Unified document storage for client documents and business/tax receipts."""
    __tablename__ = "documents"
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Client documents (insurance-related)
    client_customer_code = db.Column(
        db.String(6), 
        db.ForeignKey("account.customer_code", ondelete="CASCADE"),
        nullable=True,
        index=True
    )
    policy_id = db.Column(
        db.Integer,
        db.ForeignKey("policy_term.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )
    policy_rewrite_quote_id = db.Column(
        db.Integer,
        db.ForeignKey("policy_rewrite_quotes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    policy_rewrite_revision_id = db.Column(
        db.Integer,
        db.ForeignKey("policy_rewrite_revisions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    policy_rewrite_cancellation_id = db.Column(
        db.Integer,
        db.ForeignKey("policy_rewrite_cancellations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    
    # Business/tax documents (agent's own receipts)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True
    )
    tax_category_id = db.Column(
        db.Integer,
        db.ForeignKey("tax_category.id"),
        nullable=True,
        index=True
    )
    expense_date = db.Column(db.Date, nullable=True, index=True)
    expense_amount = db.Column(db.Numeric(10, 2), nullable=True)
    
    # Template system
    template_id = db.Column(
        db.Integer,
        db.ForeignKey("document_templates.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )
    policy_rewrite_document_template_id = db.Column(
        db.Integer,
        db.ForeignKey("policy_rewrite_document_templates.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    
    # Common fields
    document_category_id = db.Column(
        db.Integer,
        db.ForeignKey("document_categories.id"),
        nullable=False
    )
    document_type = db.Column(db.String(50), nullable=False, default='client', index=True)
    filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False)
    file_path = db.Column(db.Text, nullable=False)
    file_size = db.Column(db.Integer)
    mime_type = db.Column(db.String(100))
    uploaded_by = db.Column(db.String(128))
    uploaded_at = db.Column(db.Date, default=date.today, nullable=False, index=True)
    notes = db.Column(db.Text)
    metadata_json = db.Column(db.Text)  # JSON string for certificate holder, etc.
    
    # PDF version (auto-generated for non-PDF files)
    pdf_version_path = db.Column(db.Text, nullable=True)  # Path to generated PDF
    pdf_version_filename = db.Column(db.String(255), nullable=True)  # PDF filename
    pdf_generated_at = db.Column(db.DateTime, nullable=True)  # When PDF was created
    
    # Relationships
    category = db.relationship('DocumentCategory', back_populates='documents')
    client = db.relationship('Account', foreign_keys=[client_customer_code])
    policy = db.relationship('PolicyTerm', foreign_keys=[policy_id])
    policy_rewrite_quote = db.relationship(
        "PolicyRewriteQuote", foreign_keys=[policy_rewrite_quote_id],
    )
    policy_rewrite_revision = db.relationship(
        "PolicyRewriteRevision", foreign_keys=[policy_rewrite_revision_id],
    )
    policy_rewrite_cancellation = db.relationship(
        "PolicyRewriteCancellation", foreign_keys=[policy_rewrite_cancellation_id],
    )
    user = db.relationship('User', foreign_keys=[user_id])
    tax_category = db.relationship('TaxCategory', foreign_keys=[tax_category_id])
    template = db.relationship('DocumentTemplate', back_populates='documents')
    rewrite_template = db.relationship(
        "PolicyRewriteDocumentTemplate",
        foreign_keys=[policy_rewrite_document_template_id],
        back_populates="documents",
    )
    
    def to_dict(self, include_metadata=False):
        """Convert document to dictionary.
        
        Args:
            include_metadata: If True, parse and include metadata_json
        """
        result = {
            'id': self.id,
            'document_type': self.document_type,
            'filename': self.filename,
            'stored_filename': self.stored_filename,
            'file_path': self.file_path,
            'file_size': self.file_size,
            'mime_type': self.mime_type,
            'uploaded_by': self.uploaded_by,
            'uploaded_at': self.uploaded_at.isoformat() if self.uploaded_at else None,
            'notes': self.notes,
        }
        
        # Add client document fields
        if self.document_type == 'client':
            result['client_customer_code'] = self.client_customer_code
            result['policy_id'] = self.policy_id
            result['policy_rewrite_quote_id'] = self.policy_rewrite_quote_id
            result['policy_rewrite_revision_id'] = self.policy_rewrite_revision_id
            result['policy_rewrite_cancellation_id'] = self.policy_rewrite_cancellation_id
            result['policy_rewrite_document_template_id'] = self.policy_rewrite_document_template_id
            if self.policy_rewrite_revision:
                result['policy_number'] = (
                    self.policy_rewrite_revision.contract_snapshot or {}
                ).get('policy_number')
            elif self.policy_rewrite_cancellation:
                result['policy_number'] = (
                    self.policy_rewrite_cancellation.contract_snapshot or {}
                ).get('policy_number')
            else:
                result['policy_number'] = self.policy.policy_number if self.policy else None
        
        # Add business/tax document fields
        elif self.document_type == 'business':
            result['user_id'] = self.user_id
            result['tax_category_id'] = self.tax_category_id
            result['expense_date'] = self.expense_date.isoformat() if self.expense_date else None
            result['expense_amount'] = float(self.expense_amount) if self.expense_amount else None
            
            # Include tax category details
            if self.tax_category:
                result['tax_category'] = {
                    'id': self.tax_category.id,
                    'value': self.tax_category.value,
                    'label': self.tax_category.label,
                    'category_group': self.tax_category.category_group,
                }
        
        # Add category details
        if self.category:
            result['category'] = self.category.to_dict()
            result['category_name'] = self.category.name
            result['document_category_id'] = self.document_category_id
        
        # Add metadata if requested
        if include_metadata and self.metadata_json:
            import json
            try:
                result['metadata'] = json.loads(self.metadata_json)
            except (json.JSONDecodeError, TypeError):
                result['metadata'] = None
        
        # Add PDF version info
        result['has_pdf_version'] = bool(self.pdf_version_path)
        if self.pdf_version_path:
            result['pdf_version_path'] = self.pdf_version_path
            result['pdf_version_filename'] = self.pdf_version_filename
        
        return result
    
    def __repr__(self):
        return f"<Document {self.id}: {self.filename} ({self.document_type})>"


# This is for commercial application templates only, not for general document generation
class CommAppDocumentTemplate(db.Model):
    """
    Uploadable Word document templates for dynamic document generation.
    Renamed from CommercialDocumentTemplate to avoid collision with general DocumentTemplate.
    """
    __tablename__ = "commapp_document_templates"
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    category = db.Column(db.String(100), index=True)  # 'commercial_application', 'certificate', 'letter'
    
    # File storage
    file_path = db.Column(db.String(500), nullable=False)
    file_size = db.Column(db.Integer)
    mime_type = db.Column(db.String(100))
    
    # Version control
    version = db.Column(db.Integer, default=1)
    is_active = db.Column(db.Boolean, default=True, index=True)
    parent_template_id = db.Column(db.Integer, db.ForeignKey("commapp_document_templates.id"), nullable=True)
    
    # Auto-detected metadata
    placeholder_count = db.Column(db.Integer, default=0)
    placeholders = db.Column(db.JSON)  # List of all {{placeholders}} found
    template_type = db.Column(db.String(20), default='docx')  # 'docx' or 'pdf_form'
    
    # Audit
    uploaded_by = db.Column(db.String(100))
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    parent = db.relationship("CommAppDocumentTemplate", remote_side=[id], backref="versions")
    
    def __repr__(self):
        return f"<CommAppDocumentTemplate {self.id} '{self.name}' v{self.version}>"

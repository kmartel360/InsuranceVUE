"""Client documents and document categories."""

from datetime import date

from app.extensions import db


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

    def to_dict(self, *, include_count: bool = True):
        data = {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'category_type': self.category_type,
            'requires_policy': self.requires_policy,
            'sort_order': self.sort_order,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_count:
            data['document_count'] = self.documents.count()
        return data

    def __repr__(self):
        return f"<DocumentCategory {self.name}>"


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
        nullable=False,
        index=True,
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
            result['policy_id'] = self.policy_rewrite_quote_id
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
            elif self.policy_rewrite_quote:
                result['policy_number'] = self.policy_rewrite_quote.policy_number
            else:
                result['policy_number'] = None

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

        # Add category details (omit per-row COUNT(*) N+1)
        if self.category:
            result['category'] = self.category.to_dict(include_count=False)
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

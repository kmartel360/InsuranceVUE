"""Accounts, members, links, activities, referrals, email templates, and Google contacts."""

from datetime import date

from sqlalchemy import CheckConstraint
from sqlalchemy.orm import validates

from app.db import utc_now
from app.extensions import db

from .base import VersionedMixin


class Account(VersionedMixin, db.Model):
    __tablename__ = 'account'
    # Make customer_code the single primary key (exactly 6 digits)
    customer_code = db.Column(db.String(6), primary_key=True, nullable=False)
    customer_type = db.Column(db.String(16))  # 'personal' or 'commercial'
    name = db.Column(db.String(128), nullable=False)  # computed from AccountMember records
    contact = db.Column(db.String(128))
    phones = db.Column(db.JSON, default=list)  # e.g. [{"type":"mobile","number":"555-1234"}, ...]
    emails = db.Column(db.JSON, default=list)  # e.g. [{"type":"personal","email":"addr@co"}, ...]
    # Expanded address fields (address1 is now the sole authoritative street-address field —
    # the legacy single-string `address` column was dropped, see migration 20261016_006)
    address1 = db.Column(db.String(256))
    address2 = db.Column(db.String(256))
    city = db.Column(db.String(128))
    province = db.Column(db.String(64))
    postal_code = db.Column(db.String(32))
    notes = db.Column(db.Text, nullable=True)
    active = db.Column(db.Boolean, default=True)
    policy_rewrite_enabled = db.Column(
        db.Boolean, nullable=False, default=False, server_default=db.false()
    )
    is_test_data = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    # Prospect / lifecycle fields (used to represent prospects without a separate table)
    is_prospect = db.Column(db.Boolean, nullable=False, default=False, index=True)
    lifecycle_status = db.Column(db.String(32), nullable=True, default='client')
    source = db.Column(db.String(64), nullable=True)
    prospect_stage = db.Column(db.String(64), nullable=True)
    converted_from_prospect_id = db.Column(db.Integer, nullable=True)
    do_not_solicit = db.Column(db.Boolean, nullable=False, default=False)
    follow_up_date = db.Column(db.Date, nullable=True)
    estimated_annual_premium = db.Column(db.Numeric(12, 2), nullable=True)
    # Timestamps
    created_at = db.Column(db.Date, default=date.today)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today)
    # Broker ownership — who manages this client
    brokerage_id    = db.Column(db.Integer, db.ForeignKey('brokerages.id',  ondelete='SET NULL'), nullable=True, index=True)
    branch_id       = db.Column(db.Integer, db.ForeignKey('branches.id',    ondelete='SET NULL'), nullable=True, index=True)
    writing_user_id = db.Column(db.Integer, db.ForeignKey('users.id',       ondelete='SET NULL'), nullable=True, index=True)

    brokerage_rel    = db.relationship('Brokerage', foreign_keys=[brokerage_id])
    branch_rel       = db.relationship('Branch',    foreign_keys=[branch_id])
    writing_user_rel = db.relationship('User',      foreign_keys=[writing_user_id])

    __table_args__ = (
        CheckConstraint("length(customer_code) = 6 AND customer_code >= '000000' AND customer_code <= '999999'", name="chk_customer_code_digits"),
        CheckConstraint(
            "phones IS NULL OR json_typeof(phones) = 'array'",
            name="ck_account_phones_array",
        ),
        CheckConstraint(
            "emails IS NULL OR json_typeof(emails) = 'array'",
            name="ck_account_emails_array",
        ),
    )

    # Helper properties for easy access to the preferred (primary) contact entry
    @property
    def primary_phone(self):
        """Get the primary phone number from phones JSON array"""
        if self.phones and isinstance(self.phones, list) and len(self.phones) > 0:
            # Find primary type first, otherwise return first phone
            primary = next((p.get('number') for p in self.phones if p.get('type') == 'primary'), None)
            if primary:
                return primary
            # Fallback to first phone
            return self.phones[0].get('number')
        return None
    
    @property
    def primary_email(self):
        """Get the primary email from emails JSON array"""
        if self.emails and isinstance(self.emails, list) and len(self.emails) > 0:
            # Find primary type first, otherwise return first email
            primary = next((e.get('email') for e in self.emails if e.get('type') == 'primary'), None)
            if primary:
                return primary
            # Fallback to first email
            return self.emails[0].get('email')
        return None

    @staticmethod
    def generate_customer_code():
        """Generate a unique 6-digit customer code"""
        import random

        while True:
            code = str(random.randint(100000, 999999))
            if not db.session.execute(
                db.select(Account.customer_code).where(Account.customer_code == code)
            ).first():
                return code

    @validates('customer_code')
    def validate_customer_code(self, key, value):
        if value is None:
            raise ValueError('customer_code cannot be null')
        if not isinstance(value, str) or not value.isdigit() or len(value) != 6:
            raise ValueError('customer_code must be exactly 6 digits (0-9)')
        return value

    def __repr__(self):
        return f"<Account {self.name} ({self.customer_code})>"


# Backward-compat alias — remove once all code uses Account directly
Client = Account


class MemberRelationshipType(db.Model):
    """Admin-managed lookup: defines the allowed relationship/role values for AccountMember."""
    __tablename__ = 'member_relationship_types'

    id          = db.Column(db.Integer, primary_key=True)
    code        = db.Column(db.String(64),  nullable=False, unique=True)   # e.g. 'spouse'
    label       = db.Column(db.String(128), nullable=False)                # e.g. 'Spouse'
    # Which member_type this relationship applies to
    member_type = db.Column(db.String(16),  nullable=False)                # 'insured' | 'contact' | 'both'
    is_active   = db.Column(db.Boolean,     nullable=False, default=True)
    sort_order  = db.Column(db.Integer,     nullable=False, default=0)

    def __repr__(self):
        return f"<MemberRelationshipType {self.code}>"


class AccountMember(VersionedMixin, db.Model):
    """
    A person (or entity) associated with a client account via AccountMemberLink.
    member_type ('insured' | 'contact' | 'entity') is scoped PER LINK — the
    same person can have a different role on different accounts — see
    AccountMemberLink.member_type and the primary_member_type property below.
    """
    __tablename__ = 'account_members'
    __table_args__ = (
        CheckConstraint(
            "phones IS NULL OR json_typeof(phones) = 'array'",
            name="ck_account_members_phones_array",
        ),
        CheckConstraint(
            "emails IS NULL OR json_typeof(emails) = 'array'",
            name="ck_account_members_emails_array",
        ),
        CheckConstraint(
            "addresses IS NULL OR json_typeof(addresses) = 'array'",
            name="ck_account_members_addresses_array",
        ),
    )

    id            = db.Column(db.Integer, primary_key=True)
    relationship  = db.Column(db.String(64),  nullable=True)     # FK code from member_relationship_types
    company_name  = db.Column(db.String(128), nullable=True)     # entity members only
    first_name    = db.Column(db.String(64),  nullable=True)     # null for entity members
    last_name     = db.Column(db.String(64),  nullable=True)
    dob           = db.Column(db.Date,         nullable=True)    # date of birth (useful for auto underwriting)
    phones        = db.Column(db.JSON,         default=list)     # [{"type":"mobile","number":"..."}]
    emails        = db.Column(db.JSON,         default=list)     # [{"type":"personal","email":"..."}]
    addresses     = db.Column(db.JSON,         default=list)     # [{"type":"mailing","is_primary":true,"address1":"","address2":null,"city":"","province":"","postal_code":""}]
    is_primary    = db.Column(db.Boolean,      default=False, nullable=False)
    notes         = db.Column(db.Text,         nullable=True)
    # Optional link to a synced Google contact
    google_contact_id = db.Column(
        db.Integer,
        db.ForeignKey('google_contact.id', ondelete='SET NULL'),
        nullable=True,
    )
    created_at    = db.Column(db.DateTime, default=utc_now, nullable=False)
    updated_at    = db.Column(db.DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    google_contact_rel = db.relationship('GoogleContact', foreign_keys=[google_contact_id])
    account_links      = db.relationship('AccountMemberLink', back_populates='member', cascade='all, delete-orphan')

    @property
    def primary_member_type(self):
        """Best overall type across this member's active account links
        (entity > insured > contact priority, matching the frontend's
        member-type grouping order), since member_type is scoped per-link —
        the same person can be 'insured' on their own account and 'contact'
        on another. Defaults to 'contact' when there's no active link (e.g.
        a driver-only member)."""
        active_types = {link.member_type for link in self.account_links if link.end_date is None}
        for t in ('entity', 'insured', 'contact'):
            if t in active_types:
                return t
        return 'contact'

    def __repr__(self):
        label = self.company_name or f"{self.first_name or ''} {self.last_name or ''}".strip()
        return f"<AccountMember {label} ({self.id})>"


class AccountMemberLink(db.Model):
    """
    Join table linking a global Member (AccountMember) to an Account (Client).
    A Member is a global entity — the same person can be linked to multiple
    accounts (e.g. a son who is a driver on his parents' policy but also has
    his own account), and can independently be an AutoDriver/PolicyInsured on
    any policy regardless of which account(s) they're linked to.

    An active link (end_date IS NULL) IS what makes a member show up in an
    account's "Contacts" list — there is no separate is_contact flag. Removing
    a member from an account's contacts soft-deletes this row (sets end_date)
    rather than touching the member or any of their policy driver/insured
    roles, so history is preserved and the member can be re-linked later
    (e.g. re-adding a son who moved back in, or an employee who returns).

    member_type ('insured' | 'contact' | 'entity') is scoped PER LINK, not on
    the global Member — the same person can be 'insured' (a named account
    holder) on their own account while being a 'contact' (dependent) on a
    different account (e.g. a son is insured on his own auto policy/account,
    but a mere contact/dependent on his parents' account). This drives
    Client._auto_name() and the Contacts list "Insured"/"Dependent" tagging.

    This is distinct from PolicyInsured, which is the per-POLICY named-insured
    designation (can differ from the account-level role — e.g. someone could
    be an account 'insured' but not listed as a named insured on every one of
    the account's policies).
    """
    __tablename__ = 'account_member_links'

    id            = db.Column(db.Integer, primary_key=True)
    customer_code = db.Column(
        db.String(6),
        db.ForeignKey('account.customer_code', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    member_id     = db.Column(
        db.Integer,
        db.ForeignKey('account_members.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    member_type   = db.Column(db.String(16),  nullable=False, default='contact', server_default='contact')  # 'insured' | 'contact' | 'entity'
    relationship  = db.Column(db.String(64),  nullable=True)  # FK code from member_relationship_types
    is_primary    = db.Column(db.Boolean,     default=False, nullable=False)
    end_date      = db.Column(db.Date,        nullable=True)  # NULL = active link
    created_at    = db.Column(db.DateTime, default=utc_now, nullable=False)
    updated_at    = db.Column(db.DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    __table_args__ = (
        db.Index(
            'ux_account_member_links_active',
            'customer_code', 'member_id',
            unique=True,
            postgresql_where=(end_date.is_(None)),
        ),
    )

    client = db.relationship('Account', foreign_keys=[customer_code])
    member = db.relationship('AccountMember', back_populates='account_links')

    def __repr__(self):
        status = 'active' if self.end_date is None else f'ended {self.end_date}'
        return f"<AccountMemberLink {self.customer_code}/member={self.member_id} ({status})>"


class ClientActivity(db.Model):
    """
    Comprehensive activity log for client interactions.
    Tracks both system-generated events (policy changes, documents) and manual activities.
    """
    __tablename__ = "client_activities"
    
    # Primary key
    id = db.Column(db.Integer, primary_key=True)
    
    # Activity classification
    activity_type = db.Column(db.String(32), nullable=False, index=True)
    # Types: manual, policy_change, policy_renewal, policy_cancellation, 
    #        document_generated, document_uploaded, email_sent, certificate_issued
    
    source = db.Column(db.String(16), default='manual', nullable=False)
    # Sources: manual (user-created), system (auto-generated)
    
    # Core content
    title = db.Column(db.String(256), nullable=False)
    description = db.Column(db.Text)
    notes = db.Column(db.Text, nullable=True)  # Closing/resolution note
    
    # Status tracking
    status = db.Column(db.String(16), default='open', nullable=False, index=True)
    # Status: open, closed
    
    priority = db.Column(db.String(16), default='medium', nullable=False, index=True)
    # Priority: low, medium, high, urgent
    
    # Relationships (client_customer_code is optional for standalone/general tasks)
    client_customer_code = db.Column(
        db.String(6), 
        db.ForeignKey("account.customer_code"), 
        nullable=True, 
        index=True
    )
    google_event_id = db.Column(db.String(255), nullable=True)
    
    related_policy_id = db.Column(
        db.Integer,
        db.ForeignKey("policy_rewrite_quotes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    
    related_document_id = db.Column(
        db.Integer,
        db.ForeignKey("documents.id", ondelete="SET NULL"),
        nullable=True
    )
    
    # User tracking
    created_by_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=True
    )
    
    assigned_to_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=True
    )
    # NOTE: assigned_to_user_id is for future use - not implemented in UI yet
    
    # Status change tracking
    closed_at = db.Column(db.DateTime, nullable=True)
    closed_by_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=True
    )
    
    # Follow-up and reminders
    follow_up_date = db.Column(db.Date, nullable=True)
    reminder_sent = db.Column(db.Boolean, default=False)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)
    updated_at = db.Column(db.DateTime, default=utc_now, onupdate=utc_now)
    
    # Relationships (backrefs)
    client = db.relationship('Account', backref='activities', foreign_keys=[client_customer_code])
    policy = db.relationship('PolicyRewriteQuote', backref='activities', foreign_keys=[related_policy_id])
    document = db.relationship('Document', backref='activities', foreign_keys=[related_document_id])
    created_by = db.relationship('User', foreign_keys=[created_by_user_id], backref='created_activities')
    assigned_to = db.relationship('User', foreign_keys=[assigned_to_user_id], backref='assigned_activities')
    closed_by = db.relationship('User', foreign_keys=[closed_by_user_id], backref='closed_activities')
    
    def __repr__(self):
        return f"<ClientActivity {self.id}: {self.activity_type} - {self.title[:30]}>"


class Referral(db.Model):
    """Track referrals from existing clients."""
    __tablename__ = "referral"
    id = db.Column(db.Integer, primary_key=True)
    referrer_customer_code = db.Column(db.String(10), db.ForeignKey("account.customer_code"), nullable=True, index=True)
    prospect_name = db.Column(db.String(256), nullable=False)
    prospect_phone = db.Column(db.String(32), nullable=True)
    prospect_email = db.Column(db.String(256), nullable=True)
    status = db.Column(db.String(32), nullable=False, default='new', index=True)  # new, contacted, scheduled, quoted, converted, lost
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.Date, default=date.today, nullable=False)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today, nullable=False)
    converted_customer_code = db.Column(db.String(10), db.ForeignKey("account.customer_code"), nullable=True)
    
    # Relationships
    referrer = db.relationship("Account", foreign_keys=[referrer_customer_code], backref="referrals_given")
    converted_client = db.relationship("Account", foreign_keys=[converted_customer_code], backref="referral_source")
    
    def __repr__(self):
        return f"<Referral {self.prospect_name} from {self.referrer_customer_code}>"
    
    def to_dict(self):
        return {
            "id": self.id,
            "referrer_customer_code": self.referrer_customer_code,
            "referrer_name": self.referrer.name if self.referrer else None,
            "prospect_name": self.prospect_name,
            "prospect_phone": self.prospect_phone,
            "prospect_email": self.prospect_email,
            "status": self.status,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "converted_customer_code": self.converted_customer_code,
        }


class EmailTemplate(db.Model):
    """Email templates for brokerage communication and workflows."""
    __tablename__ = "email_template"
    
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(64), unique=True, nullable=False, index=True)  # e.g., 'renewal', 'crossSellAuto'
    name = db.Column(db.String(128), nullable=False)  # Display name
    category = db.Column(db.String(32), nullable=False, default="general", server_default="general", index=True)
    subject = db.Column(db.String(256), nullable=False)
    body = db.Column(db.Text, nullable=False)
    is_system = db.Column(db.Boolean, default=False, nullable=False)  # System templates can't be deleted
    created_at = db.Column(db.DateTime, default=utc_now)
    updated_at = db.Column(db.DateTime, default=utc_now, onupdate=utc_now)
    
    def __repr__(self):
        return f"<EmailTemplate {self.key}: {self.name}>"
    
    def to_dict(self):
        return {
            "id": self.id,
            "key": self.key,
            "name": self.name,
            "category": self.category or "general",
            "subject": self.subject,
            "body": self.body,
            "is_system": self.is_system,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class EmailLog(db.Model):
    """History of outbound and inbound client/prospect emails logged in InsureManager."""
    __tablename__ = "email_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    customer_code = db.Column(
        db.String(6),
        db.ForeignKey("account.customer_code", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    policy_id = db.Column(
        db.Integer,
        db.ForeignKey("policy_rewrite_quotes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    activity_id = db.Column(
        db.Integer,
        db.ForeignKey("client_activities.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    direction = db.Column(
        db.String(16),
        nullable=False,
        default="outbound",
        server_default="outbound",
        index=True,
    )
    from_email = db.Column(db.String(256), nullable=True, index=True)
    from_name = db.Column(db.String(256), nullable=True)
    sent_at = db.Column(db.DateTime, nullable=True, index=True)
    message_id = db.Column(db.String(512), nullable=True, index=True)
    content_hash = db.Column(db.String(64), nullable=True, index=True)
    raw_file_path = db.Column(db.Text, nullable=True)
    raw_filename = db.Column(db.String(255), nullable=True)
    template_key = db.Column(db.String(64), nullable=True)
    delivery_method = db.Column(db.String(32), nullable=False, default="smtp")
    status = db.Column(db.String(24), nullable=False, default="sent")
    to_email = db.Column(db.String(256), nullable=False)
    cc_emails = db.Column(db.JSON, nullable=True)
    bcc_emails = db.Column(db.JSON, nullable=True)
    subject = db.Column(db.String(500), nullable=False)
    body_text = db.Column(db.Text, nullable=False, default="")
    attachments = db.Column(db.JSON, nullable=True)
    error_message = db.Column(db.String(500), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now, index=True)

    user = db.relationship("User", foreign_keys=[user_id])

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "customer_code": self.customer_code,
            "policy_id": self.policy_id,
            "activity_id": self.activity_id,
            "direction": self.direction or "outbound",
            "from_email": self.from_email,
            "from_name": self.from_name,
            "sent_at": self.sent_at.isoformat() if self.sent_at else None,
            "raw_filename": self.raw_filename,
            "has_raw_file": bool(self.raw_file_path),
            "template_key": self.template_key,
            "delivery_method": self.delivery_method,
            "status": self.status,
            "to_email": self.to_email,
            "cc_emails": list(self.cc_emails or []),
            "bcc_emails": list(self.bcc_emails or []),
            "subject": self.subject,
            "body_text": self.body_text or "",
            "attachments": list(self.attachments or []),
            "error_message": self.error_message,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class GoogleContact(db.Model):
    """
    A contact synced from a user's Google account via the People API.
    Stores raw contact data and tracks whether it has been matched to a Client.
    """
    __tablename__ = 'google_contact'

    id                   = db.Column(db.Integer, primary_key=True)
    user_id              = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    # Google People API resource name — e.g. "people/c1234567890"
    google_resource_name = db.Column(db.String(256), nullable=False)

    display_name   = db.Column(db.String(256), nullable=True)
    given_name     = db.Column(db.String(128), nullable=True)
    family_name    = db.Column(db.String(128), nullable=True)
    organization   = db.Column(db.String(256), nullable=True)
    photo_url      = db.Column(db.String(512), nullable=True)

    # JSON arrays of {"value": "...", "type": "..."} dicts as returned by People API
    emails         = db.Column(db.JSON, nullable=True, default=list)
    phone_numbers  = db.Column(db.JSON, nullable=True, default=list)

    # Address (from Google People API addresses field)
    google_address1  = db.Column(db.String(256), nullable=True)
    google_city      = db.Column(db.String(128), nullable=True)
    google_province  = db.Column(db.String(64),  nullable=True)
    google_postal_code = db.Column(db.String(32), nullable=True)

    # Date of birth from Google People API birthdays field
    google_dob = db.Column(db.Date, nullable=True)

    synced_at      = db.Column(db.DateTime, nullable=True)

    # --- Client matching ---
    # match_status:  'pending' | 'approved' | 'rejected'
    match_status      = db.Column(db.String(32), nullable=False, default='pending', index=True)
    match_score       = db.Column(db.Float, nullable=True)   # 0–1 score of best auto-candidate
    # Legacy: customer_code of the approved client (plain string, FK constraint dropped in account_members migration)
    matched_client_id = db.Column(db.String(6),  nullable=True, index=True)
    # Legacy: best fuzzy-match candidate customer_code (plain string, FK constraint dropped)
    best_candidate_id = db.Column(db.String(6),  nullable=True)
    # New canonical link: the specific AccountMember this Google contact maps to
    matched_member_id = db.Column(
        db.Integer,
        db.ForeignKey('account_members.id', ondelete='SET NULL'),
        nullable=True,
        index=True,
    )
    # Canonical link for insurer contacts: the specific InsuranceCompany this Google contact maps to
    matched_insurance_company_id = db.Column(
        db.Integer,
        db.ForeignKey('insurance_company.id', ondelete='SET NULL'),
        nullable=True,
        index=True,
    )

    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)
    updated_at = db.Column(db.DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    # Relationships
    user             = db.relationship('User', foreign_keys=[user_id], backref=db.backref('google_contacts', lazy='dynamic'))
    # matched_client_id and best_candidate_id are kept as plain string columns after the
    # account_members migration drops their FK constraints.  The canonical link direction
    # is now AccountMember.google_contact_id (many Google contacts → one member).
    matched_member   = db.relationship('AccountMember', foreign_keys=[matched_member_id], backref='google_contact_link')
    matched_insurance_company = db.relationship(
        'InsuranceCompany', foreign_keys=[matched_insurance_company_id], backref='google_contact_link'
    )

    __table_args__ = (
        db.UniqueConstraint('user_id', 'google_resource_name', name='uq_google_contact_user_resource'),
    )


class GoogleContactClient(db.Model):
    """
    Junction table: one GoogleContact may be linked to multiple Client files.
    E.g. Eduard's Google contact can link to both his personal client file
    and the Eclipse Roofing commercial file.
    """
    __tablename__ = 'google_contact_clients'

    id                = db.Column(db.Integer, primary_key=True)
    google_contact_id = db.Column(
        db.Integer,
        db.ForeignKey('google_contact.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    customer_code     = db.Column(
        db.String(6),
        db.ForeignKey('account.customer_code', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    # Optional human label to distinguish context, e.g. "personal" or "business"
    label             = db.Column(db.String(64), nullable=True)
    created_at        = db.Column(db.DateTime, default=utc_now, nullable=False)

    __table_args__ = (
        db.UniqueConstraint('google_contact_id', 'customer_code', name='uq_gc_client_link'),
    )

    def to_dict(self):
        return {
            'id': self.id,
            'policy_id': self.policy_id,
            'policy_event_id': self.policy_event_id,
            'insurance_company_id': self.insurance_company_id,
            'entry_type': self.entry_type,
            'amount': float(self.amount),
            'entry_date': self.entry_date.isoformat() if self.entry_date else None,
            'statement_month': self.statement_month,
            'reconciled': self.reconciled,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

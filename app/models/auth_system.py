"""Authentication, RBAC, audit log, system settings, and user profile models."""

from datetime import date

from app.db import utc_now
from app.extensions import db

# Association table for Users <-> Roles
roles_users = db.Table(
    'roles_users',
    db.Column('user_id', db.Integer(), db.ForeignKey('users.id'), primary_key=True),
    db.Column('role_id', db.Integer(), db.ForeignKey('roles.id'), primary_key=True),
)


class Role(db.Model):
    __tablename__ = 'roles'
    id = db.Column(db.Integer(), primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    description = db.Column(db.String(255))
    permissions = db.Column(db.JSON, nullable=True)

    def __repr__(self):
        return f"<Role {self.name}>"


class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(256), unique=True, nullable=False, index=True)
    username = db.Column(db.String(128), unique=True, nullable=True)
    # `password` stores the hashed password (Flask-Security expects this name)
    password = db.Column(db.String(255), nullable=False)
    active = db.Column(db.Boolean, default=True)
    confirmed_at = db.Column(db.DateTime, nullable=True)
    fs_uniquifier = db.Column(db.String(255), unique=True, nullable=True)
    is_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.Date, default=date.today)
    
    # Organizational structure (added by migration modify_existing_001)
    brokerage_id = db.Column(db.Integer, db.ForeignKey('brokerages.id'), nullable=True, index=True)
    branch_id = db.Column(db.Integer, db.ForeignKey('branches.id'), nullable=True, index=True)
    user_level = db.Column(db.String(20), nullable=True)  # agent, branch_manager, regional_manager, corporate
    department = db.Column(db.String(100), nullable=True)
    
    # Employment information
    employment_type = db.Column(db.String(20), nullable=True)  # full_time, part_time, contractor, commission_only
    hire_date = db.Column(db.Date, nullable=True)
    termination_date = db.Column(db.Date, nullable=True)
    employee_number = db.Column(db.String(50), nullable=True)
    reports_to_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    
    # Licensing
    license_number = db.Column(db.String(50), nullable=True)
    license_expiry = db.Column(db.Date, nullable=True)
    license_province = db.Column(db.String(2), nullable=True)
    
    # Compensation
    base_salary = db.Column(db.Numeric(12, 2), nullable=True)
    default_commission_structure_id = db.Column(db.Integer, db.ForeignKey('commission_structures.id'), nullable=True)
    
    # Permissions
    can_manage_branches = db.Column(db.Boolean, nullable=False, default=False)
    can_view_all_clients = db.Column(db.Boolean, nullable=False, default=False)
    accessible_branch_ids = db.Column(db.JSON, nullable=True)
    
    # Performance targets
    monthly_target_policies = db.Column(db.Integer, nullable=True)
    monthly_target_revenue = db.Column(db.Numeric(12, 2), nullable=True)

    # Google Calendar integration
    google_calendar_access_token  = db.Column(db.Text, nullable=True)
    google_calendar_refresh_token = db.Column(db.Text, nullable=True)
    google_calendar_token_expiry  = db.Column(db.DateTime, nullable=True)
    google_calendar_email         = db.Column(db.String(256), nullable=True)

    # Google Sign-In — explicit-link only, set via Account Settings while already
    # logged in. Separate from the Calendar/Contacts tokens above (different scopes,
    # different trust model — see app/services/google/oauth_service.py).
    google_sub         = db.Column(db.String(255), unique=True, nullable=True, index=True)
    google_login_email = db.Column(db.String(256), nullable=True)  # display only — lookup is by google_sub

    # GitHub Copilot account connection. Credentials are Fernet-encrypted at rest.
    github_copilot_access_token = db.Column(db.Text, nullable=True)
    github_copilot_refresh_token = db.Column(db.Text, nullable=True)
    github_copilot_access_token_expires_at = db.Column(db.DateTime, nullable=True)
    github_copilot_refresh_token_expires_at = db.Column(db.DateTime, nullable=True)
    github_copilot_user_id = db.Column(db.BigInteger, nullable=True, unique=True, index=True)
    github_copilot_username = db.Column(db.String(39), nullable=True)
    github_copilot_connected_at = db.Column(db.DateTime, nullable=True)

    # Buffer & Google Gemini per-user API connections (Fernet-encrypted at rest).
    buffer_api_key = db.Column(db.Text, nullable=True)
    buffer_organization_id = db.Column(db.String(128), nullable=True)
    buffer_organization_name = db.Column(db.String(255), nullable=True)
    buffer_connected_at = db.Column(db.DateTime, nullable=True)
    gemini_api_key = db.Column(db.Text, nullable=True)
    gemini_connected_at = db.Column(db.DateTime, nullable=True)

    # One-to-one relationship to PersonalInfo and HomeOfficeSettings
    personal_info = db.relationship(
        "PersonalInfo", uselist=False, backref="user", foreign_keys="PersonalInfo.user_id"
    )
    home_office_settings = db.relationship(
        "HomeOfficeSettings",
        uselist=False,
        backref="user",
        foreign_keys="HomeOfficeSettings.user_id",
    )
    # One-to-many: budgets owned by this user
    budgets = db.relationship("Budget", backref="user", foreign_keys="Budget.user_id")

    # Roles relationship used by Flask-Security
    roles = db.relationship('Role', secondary=roles_users, backref=db.backref('users', lazy='dynamic'))

    # Backwards-compatibility property for code referencing `password_hash`
    @property
    def password_hash(self):
        return self.password

    @password_hash.setter
    def password_hash(self, value):
        self.password = value


class TokenBlacklist(db.Model):
    """Server-side JWT blacklist.  One row per revoked token (identified by jti claim).

    On logout the token's jti is inserted here.  verify_token() rejects any
    token whose jti is present in this table even if the signature is valid.
    Rows are safe to delete once expires_at has passed.
    """
    __tablename__ = "token_blacklist"
    id = db.Column(db.Integer, primary_key=True)
    # UUID stored as string; indexed for O(1) look-up on every request
    jti = db.Column(db.String(36), nullable=False, unique=True, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    revoked_at = db.Column(db.DateTime, default=utc_now, nullable=False)
    # Copy of the JWT exp claim — used by purge-token-blacklist CLI to prune old rows
    expires_at = db.Column(db.DateTime, nullable=False)

    user = db.relationship("User", foreign_keys=[user_id], backref="revoked_tokens")

    def __repr__(self):
        return f"<TokenBlacklist jti={self.jti} user={self.user_id}>"


class RefreshToken(db.Model):
    """Server-side refresh token store.

    One row per issued refresh token.  On each use the old token is revoked
    and a fresh pair is issued (rotation).  On logout the token is revoked.
    Rows with ``revoked=True`` can be pruned once ``expires_at`` has passed.
    """
    __tablename__ = "refresh_tokens"
    id = db.Column(db.Integer, primary_key=True)
    jti = db.Column(db.String(36), nullable=False, unique=True, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    issued_at = db.Column(db.DateTime, default=utc_now, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    revoked = db.Column(db.Boolean, default=False, nullable=False, index=True)

    user = db.relationship("User", foreign_keys=[user_id], backref="refresh_tokens")

    def __repr__(self):
        return f"<RefreshToken jti={self.jti} user={self.user_id} revoked={self.revoked}>"


class AuditLog(db.Model):
    """Audit trail for tracking changes to entities."""
    __tablename__ = "audit_logs"
    __table_args__ = (
        db.Index("ix_audit_logs_timestamp", "timestamp"),
        db.Index("ix_audit_logs_entity_type_entity_id", "entity_type", "entity_id"),
        db.Index("ix_audit_logs_operator", "operator"),
    )
    id = db.Column(db.Integer, primary_key=True)
    operator = db.Column(db.String(128), nullable=False)  # User who performed the action
    operation = db.Column(db.String(64), nullable=False)  # create, update, delete, merge
    entity_type = db.Column(db.String(64), nullable=False)  # client, policy, etc.
    entity_id = db.Column(db.String(128), nullable=False)  # ID of affected entity
    changes = db.Column(db.Text, nullable=True)  # JSON string of changes
    note = db.Column(db.Text, nullable=True)  # Additional notes
    timestamp = db.Column(db.DateTime, default=utc_now, nullable=False)
    
    def __repr__(self):
        return f"<AuditLog {self.operation} {self.entity_type}:{self.entity_id} by {self.operator}>"


class SystemSettings(db.Model):
    """Application-wide configuration settings."""
    __tablename__ = 'system_settings'
    
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(128), unique=True, nullable=False, index=True)
    value = db.Column(db.Text, nullable=True)
    value_type = db.Column(db.String(32), nullable=False)  # string, int, float, bool, json
    category = db.Column(db.String(64), nullable=False, index=True)  # documents, certificates, system, etc.
    description = db.Column(db.String(512), nullable=True)
    is_editable = db.Column(db.Boolean, default=True, nullable=False)  # Some settings shouldn't be changed via UI
    created_at = db.Column(db.DateTime, default=utc_now)
    updated_at = db.Column(db.DateTime, default=utc_now, onupdate=utc_now)
    
    def get_typed_value(self):
        """Convert stored value to appropriate Python type."""
        if self.value is None:
            return None
        if self.value_type == 'int':
            return int(self.value)
        elif self.value_type == 'float':
            return float(self.value)
        elif self.value_type == 'bool':
            return self.value.lower() in ('true', '1', 'yes')
        elif self.value_type == 'json':
            import json
            return json.loads(self.value)
        return self.value
    
    def set_typed_value(self, val):
        """Convert Python value to string for storage."""
        if val is None:
            self.value = None
        elif self.value_type == 'json':
            import json
            self.value = json.dumps(val)
        else:
            self.value = str(val)
    
    def to_dict(self):
        return {
            'id': self.id,
            'key': self.key,
            'value': self.get_typed_value(),
            'value_type': self.value_type,
            'category': self.category,
            'description': self.description,
            'is_editable': self.is_editable,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
    
    def __repr__(self):
        return f"<SystemSettings {self.key}={self.get_typed_value()}>"


class TestAccountReset(db.Model):
    """Durable file cleanup receipt; deliberately survives deletion of its Account."""
    __tablename__ = "test_account_resets"

    id = db.Column(db.String(36), primary_key=True)
    customer_code = db.Column(db.String(6), nullable=False, index=True)
    file_manifest = db.Column(db.JSON, nullable=False)
    completed_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)


class PersonalInfo(db.Model):
    __tablename__ = "personal_info"
    id = db.Column(db.Integer, primary_key=True)
    # Associate personal info with a specific user (one-to-one)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, unique=False, index=True)
    first_name = db.Column(db.String(128))
    middle_name = db.Column(db.String(128))
    last_name = db.Column(db.String(128))
    business_name = db.Column(db.String(256))

    @property
    def full_name(self):
        """Computed full name from first + middle + last."""
        parts = [p for p in [self.first_name, self.middle_name, self.last_name] if p]
        return ' '.join(parts) if parts else ''
    email = db.Column(db.String(256))
    phone = db.Column(db.String(64))
    office_phone = db.Column(db.String(64))
    mobile_phone = db.Column(db.String(64))
    primary_phone_type = db.Column(db.String(16), nullable=True)  # 'office' or 'mobile'
    address = db.Column(db.String(512))
    city = db.Column(db.String(128))
    province = db.Column(db.String(64))
    postal_code = db.Column(db.String(16))
    country = db.Column(db.String(64), default="Canada")
    timezone = db.Column(db.String(128))
    # Tax fields: spouse and dependents
    has_spouse = db.Column(db.Boolean, default=False)
    num_dependent_children = db.Column(db.Integer, default=0)
    # Tax installments paid (scoped by year)
    tax_installments_2024 = db.Column(db.Numeric(10, 2), default=0)
    tax_installments_2025 = db.Column(db.Numeric(10, 2), default=0)
    tax_installments_2026 = db.Column(db.Numeric(10, 2), default=0)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today)

    def __repr__(self):
        return f"<PersonalInfo {self.full_name or self.business_name or self.id}>"

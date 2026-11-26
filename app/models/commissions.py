"""Brokerages, branches, commission agreements/calculations, and insurer statements."""

from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import CheckConstraint
from sqlalchemy.orm import backref as sa_backref, declared_attr, validates

from app.extensions import db


class Brokerage(db.Model):
    """Top-level organization entity"""
    __tablename__ = 'brokerages'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False, index=True)
    legal_name = db.Column(db.String(255))
    tax_id = db.Column(db.String(50))
    
    # Address
    address_line1 = db.Column(db.String(255))
    address_line2 = db.Column(db.String(255))
    city = db.Column(db.String(100))
    province = db.Column(db.String(2))
    postal_code = db.Column(db.String(10))
    country = db.Column(db.String(2), nullable=False, default='CA')
    
    # Contact
    phone = db.Column(db.String(20))
    email = db.Column(db.String(255))
    website = db.Column(db.String(255))
    
    # Branding
    logo_url = db.Column(db.String(500))
    primary_color = db.Column(db.String(7))
    
    # Default settings
    default_commission_structure_id = db.Column(db.Integer, db.ForeignKey('commission_structures.id'))
    settings = db.Column(db.JSON)
    
    # Status
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    branches = db.relationship('Branch', backref='brokerage', lazy='dynamic', foreign_keys='Branch.brokerage_id')
    users = db.relationship('User', backref='brokerage', lazy='dynamic', foreign_keys='User.brokerage_id')
    
    def __repr__(self):
        return f'<Brokerage {self.name}>'
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'legal_name': self.legal_name,
            'tax_id': self.tax_id,
            'address_line1': self.address_line1,
            'address_line2': self.address_line2,
            'city': self.city,
            'province': self.province,
            'postal_code': self.postal_code,
            'country': self.country,
            'phone': self.phone,
            'email': self.email,
            'website': self.website,
            'logo_url': self.logo_url,
            'primary_color': self.primary_color,
            'default_commission_structure_id': self.default_commission_structure_id,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
    
    @property
    def total_branches(self):
        """Count of active branches"""
        return self.branches.filter_by(is_active=True).count()
    
    @property
    def active_users(self):
        """Count of active users"""
        return self.users.filter_by(active=True).count()


class Branch(db.Model):
    """Branch/office entity"""
    __tablename__ = 'branches'
    
    id = db.Column(db.Integer, primary_key=True)
    brokerage_id = db.Column(db.Integer, db.ForeignKey('brokerages.id', ondelete='CASCADE'), nullable=False, index=True)
    office_code = db.Column(db.String(20), nullable=False, unique=True, index=True)
    name = db.Column(db.String(255), nullable=False)
    
    # Address
    address1 = db.Column(db.String(255))
    address2 = db.Column(db.String(255))
    city = db.Column(db.String(100))
    province = db.Column(db.String(2))
    postal_code = db.Column(db.String(10))
    
    # Contact
    phone = db.Column(db.String(20))
    email = db.Column(db.String(255))
    
    # Management
    manager_user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    commission_structure_id = db.Column(db.Integer, db.ForeignKey('commission_structures.id'))
    
    # Hierarchy
    branch_type = db.Column(db.String(20), nullable=False, default='standard')
    parent_branch_id = db.Column(db.Integer, db.ForeignKey('branches.id'))
    
    # Accounting
    cost_center_code = db.Column(db.String(50))
    region = db.Column(db.String(100))
    separate_accounting = db.Column(db.Boolean, nullable=False, default=False)
    bank_account = db.Column(db.String(100))
    
    # Operations
    operating_hours = db.Column(db.JSON)
    target_monthly_revenue = db.Column(db.Numeric(12, 2))
    target_monthly_policies = db.Column(db.Integer)
    
    # Status
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column(db.Date, nullable=False, default=date.today)
    updated_at = db.Column(db.Date, nullable=False, default=date.today, onupdate=date.today)
    
    # Relationships
    users = db.relationship('User', backref='branch', lazy='dynamic', foreign_keys='User.branch_id')
    policy_terms = db.relationship('PolicyTerm', backref='branch', lazy='dynamic', foreign_keys='PolicyTerm.branch_id')
    parent_branch = db.relationship('Branch', remote_side=[id], backref='sub_branches')
    
    def __repr__(self):
        return f'<Branch {self.office_code} - {self.name}>'
    
    def to_dict(self, include_users=False):
        data = {
            'id': self.id,
            'brokerage_id': self.brokerage_id,
            'office_code': self.office_code,
            'name': self.name,
            'address1': self.address1,
            'address2': self.address2,
            'city': self.city,
            'province': self.province,
            'postal_code': self.postal_code,
            'phone': self.phone,
            'email': self.email,
            'manager_user_id': self.manager_user_id,
            'commission_structure_id': self.commission_structure_id,
            'branch_type': self.branch_type,
            'parent_branch_id': self.parent_branch_id,
            'cost_center_code': self.cost_center_code,
            'region': self.region,
            'separate_accounting': self.separate_accounting,
            'target_monthly_revenue': float(self.target_monthly_revenue) if self.target_monthly_revenue else None,
            'target_monthly_policies': self.target_monthly_policies,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
        
        if include_users:
            data['users_count'] = self.users.filter_by(active=True).count()
        
        return data


class CommissionStructure(db.Model):
    """Three-way commission split definition"""
    __tablename__ = 'commission_structures'
    __table_args__ = (
        CheckConstraint(
            "brokerage_percentage + branch_percentage + user_percentage = 100.00",
            name="ck_commission_structure_total_100",
        ),
        CheckConstraint(
            "brokerage_percentage BETWEEN 0 AND 100 "
            "AND branch_percentage BETWEEN 0 AND 100 "
            "AND user_percentage BETWEEN 0 AND 100",
            name="ck_commission_structure_percentages_range",
        ),
        CheckConstraint(
            "effective_date IS NULL OR end_date IS NULL OR end_date >= effective_date",
            name="ck_commission_structure_dates",
        ),
    )
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    code = db.Column(db.String(50), nullable=False, unique=True, index=True)
    description = db.Column(db.Text)
    
    # Three-way split (must sum to 100%)
    brokerage_percentage = db.Column(db.Numeric(5, 2), nullable=False)
    branch_percentage = db.Column(db.Numeric(5, 2), nullable=False)
    user_percentage = db.Column(db.Numeric(5, 2), nullable=False)
    
    # Status
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    is_default = db.Column(db.Boolean, nullable=False, default=False)
    
    # Applicability
    transaction_types = db.Column(db.String(100))  # CSV: NBS,RWL,etc
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'))  # User-specific
    branch_id = db.Column(db.Integer, db.ForeignKey('branches.id', ondelete='CASCADE'))  # Branch-specific
    
    # Dates
    effective_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    
    # Audit
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'))
    
    # Relationships
    calculations = db.relationship('CommissionCalculation', backref='structure', lazy='dynamic')
    
    def __repr__(self):
        return f'<CommissionStructure {self.code} - {self.name}>'
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'code': self.code,
            'description': self.description,
            'brokerage_percentage': float(self.brokerage_percentage),
            'branch_percentage': float(self.branch_percentage),
            'user_percentage': float(self.user_percentage),
            'is_active': self.is_active,
            'is_default': self.is_default,
            'transaction_types': self.transaction_types,
            'user_id': self.user_id,
            'branch_id': self.branch_id,
            'effective_date': self.effective_date.isoformat() if self.effective_date else None,
            'end_date': self.end_date.isoformat() if self.end_date else None,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
    
    def calculate_for_premium(self, total_commission):
        """Apply three-way split to total commission"""
        return {
            'brokerage_amount': total_commission * (self.brokerage_percentage / Decimal('100')),
            'branch_amount': total_commission * (self.branch_percentage / Decimal('100')),
            'user_amount': total_commission * (self.user_percentage / Decimal('100'))
        }
    
    def is_applicable(self, transaction_type, check_date):
        """Check if structure applies to transaction type and date"""
        # Check transaction types (CSV field)
        if self.transaction_types:
            types = [t.strip() for t in self.transaction_types.split(',')]
            if transaction_type not in types:
                return False
        
        # Check effective date
        if self.effective_date and check_date < self.effective_date:
            return False
        
        # Check end date
        if self.end_date and check_date > self.end_date:
            return False
        
        return True


class CommissionCalculation(db.Model):
    """Audit record of commission calculation"""
    __tablename__ = 'commission_calculations'
    
    id = db.Column(db.Integer, primary_key=True)
    # NOTE: this model is superseded by CommissionAllocation (one row per recipient per
    # PolicyTransaction) and is no longer written to. policy_event_id is kept as a plain
    # (non-FK) historical column since the policy_event table it referenced was dropped
    # in the Phase C cutover.
    policy_event_id = db.Column(db.Integer, index=True)
    policy_id = db.Column(db.Integer, db.ForeignKey('policy_term.id', ondelete='CASCADE'), nullable=False, index=True)
    commission_structure_id = db.Column(db.Integer, db.ForeignKey('commission_structures.id'), nullable=True)
    
    # Calculation inputs
    premium = db.Column(db.Numeric(12, 2), nullable=False)
    commission_rate = db.Column(db.Numeric(5, 4), nullable=False)
    
    # Calculation results
    total_commission = db.Column(db.Numeric(12, 2), nullable=False)
    brokerage_amount = db.Column(db.Numeric(12, 2), nullable=False)
    branch_amount = db.Column(db.Numeric(12, 2), nullable=False)
    user_amount = db.Column(db.Numeric(12, 2), nullable=False)
    
    # Override tracking
    override_reason = db.Column(db.Text)
    
    # Audit
    calculated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)
    calculated_by = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'))
    notes = db.Column(db.Text)
    
    # Relationships
    policy = db.relationship('PolicyTerm', backref=sa_backref('commission_calculations', passive_deletes=True), foreign_keys=[policy_id])
    
    def __repr__(self):
        return f'<CommissionCalculation {self.id} - ${self.total_commission}>'
    
    def to_dict(self):
        return {
            'id': self.id,
            'policy_event_id': self.policy_event_id,
            'policy_id': self.policy_id,
            'commission_structure_id': self.commission_structure_id,
            'premium': float(self.premium),
            'commission_rate': float(self.commission_rate),
            'total_commission': float(self.total_commission),
            'brokerage_amount': float(self.brokerage_amount),
            'branch_amount': float(self.branch_amount),
            'user_amount': float(self.user_amount),
            'override_reason': self.override_reason,
            'calculated_at': self.calculated_at.isoformat() if self.calculated_at else None,
            'calculated_by': self.calculated_by,
            'notes': self.notes,
            'breakdown': self.breakdown_summary()
        }
    
    def breakdown_summary(self):
        """Formatted breakdown of commission split"""
        if self.total_commission == 0:
            return {'total': 0, 'splits': []}
        
        return {
            'total': float(self.total_commission),
            'splits': [
                {
                    'recipient': 'Brokerage',
                    'amount': float(self.brokerage_amount),
                    'percentage': float(self.brokerage_amount / self.total_commission * 100)
                },
                {
                    'recipient': 'Branch',
                    'amount': float(self.branch_amount),
                    'percentage': float(self.branch_amount / self.total_commission * 100)
                },
                {
                    'recipient': 'Agent',
                    'amount': float(self.user_amount),
                    'percentage': float(self.user_amount / self.total_commission * 100)
                }
            ]
        }


class CommissionCompanyAgreement(db.Model):
    """Insurance company-specific commission rates"""
    __tablename__ = 'commission_company_agreements'
    __table_args__ = (
        CheckConstraint(
            "commission_rate BETWEEN 0 AND 1",
            name="ck_commission_company_agreements_rate_range",
        ),
        CheckConstraint(
            "end_date IS NULL OR end_date >= effective_date",
            name="ck_commission_company_agreements_dates",
        ),
    )
    
    id = db.Column(db.Integer, primary_key=True)
    insurance_company_id = db.Column(db.Integer, db.ForeignKey('insurance_company.id', ondelete='CASCADE'), nullable=False)
    line_of_business_id = db.Column(db.Integer, db.ForeignKey('policy_type.id', ondelete='CASCADE'), nullable=False)
    # Human-readable label for this agreement (e.g. "Standard", "Young Driver", "Fleet-5+")
    label = db.Column(db.String(100), nullable=True)
    # CSV of applicable transaction types (NBS, RWL); null means applies to all
    transaction_types = db.Column(db.String(100), nullable=True)
    
    # Rate and structure
    commission_rate = db.Column(db.Numeric(5, 4), nullable=False)
    criteria = db.Column(db.JSON)  # Advanced matching rules
    commission_structure_id = db.Column(db.Integer, db.ForeignKey('commission_structures.id', ondelete='SET NULL'))
    
    # Date range
    effective_date = db.Column(db.Date, nullable=False, index=True)
    end_date = db.Column(db.Date)
    
    # Priority for conflicts
    priority = db.Column(db.Integer, nullable=False, default=0)
    
    # Audit
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'))
    
    # Relationships
    insurance_company = db.relationship('InsuranceCompany', backref='commission_agreements')
    line_of_business = db.relationship('LineOfBusiness', backref='commission_agreements')
    
    def __repr__(self):
        return f'<CommissionCompanyAgreement {self.insurance_company_id} - {self.line_of_business_id}>'
    
    def to_dict(self):
        return {
            'id': self.id,
            'insurance_company_id': self.insurance_company_id,
            'line_of_business_id': self.line_of_business_id,
            'label': self.label,
            'transaction_types': self.transaction_types,
            'commission_rate': float(self.commission_rate),
            'criteria': self.criteria,
            'commission_structure_id': self.commission_structure_id,
            'effective_date': self.effective_date.isoformat() if self.effective_date else None,
            'end_date': self.end_date.isoformat() if self.end_date else None,
            'priority': self.priority,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
    
    def matches_policy(self, insurance_company_id, line_of_business_id, transaction_type):
        """Check if agreement matches policy criteria"""
        if self.insurance_company_id != insurance_company_id:
            return False
        if self.line_of_business_id != line_of_business_id:
            return False

        # Null transaction_types means agreement applies to all types
        if self.transaction_types is None:
            return True
        types = [t.strip() for t in self.transaction_types.split(',')]
        return transaction_type in types


class BrokerageBranchAgreement(db.Model):
    """
    Defines how the gross commission is split between the brokerage and a branch.

    Example: brokerage keeps 10% → branch gets 90% for NBS transactions.
    A separate row covers RWL (renewals).

    branch_percentage is implicit = 100 − brokerage_percentage.
    """
    __tablename__ = 'brokerage_branch_agreements'
    __table_args__ = (
        CheckConstraint(
            "transaction_type IN ('NBS', 'RWL')",
            name="ck_brokerage_branch_agreements_transaction_type",
        ),
        CheckConstraint(
            "brokerage_percentage BETWEEN 0 AND 100",
            name="ck_brokerage_branch_agreements_percentage_range",
        ),
        CheckConstraint(
            "effective_date IS NULL OR end_date IS NULL OR end_date >= effective_date",
            name="ck_brokerage_branch_agreements_dates",
        ),
    )

    TRANSACTION_TYPES = ('NBS', 'RWL')

    id                  = db.Column(db.Integer, primary_key=True)
    brokerage_id        = db.Column(db.Integer, db.ForeignKey('brokerages.id', ondelete='CASCADE'),
                                    nullable=False, index=True)
    branch_id           = db.Column(db.Integer, db.ForeignKey('branches.id', ondelete='CASCADE'),
                                    nullable=False, index=True)
    transaction_type    = db.Column(db.String(10), nullable=False)   # NBS or RWL
    brokerage_percentage = db.Column(db.Numeric(5, 2), nullable=False)   # 0–100
    effective_date      = db.Column(db.Date, nullable=True)
    end_date            = db.Column(db.Date, nullable=True)
    is_active           = db.Column(db.Boolean, nullable=False, default=True)
    notes               = db.Column(db.String(512), nullable=True)
    created_at          = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    created_by          = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'),
                                    nullable=True)

    # Relationships
    brokerage_rel = db.relationship('Brokerage', foreign_keys=[brokerage_id])
    branch_rel    = db.relationship('Branch', foreign_keys=[branch_id])

    def __repr__(self):
        return (f'<BrokerageBranchAgreement branch={self.branch_id} '
                f'{self.transaction_type} brokerage={self.brokerage_percentage}%>')

    @property
    def branch_percentage(self):
        """Branch keeps the remainder after the brokerage cut."""
        return Decimal('100') - (self.brokerage_percentage or Decimal('0'))

    def is_current(self, on_date=None):
        """Return True if this agreement is active on the given date (default: today)."""
        check = on_date or date.today()
        if not self.is_active:
            return False
        if self.effective_date and check < self.effective_date:
            return False
        if self.end_date and check > self.end_date:
            return False
        return True

    def to_dict(self):
        return {
            'id': self.id,
            'brokerage_id': self.brokerage_id,
            'branch_id': self.branch_id,
            'transaction_type': self.transaction_type,
            'brokerage_percentage': float(self.brokerage_percentage),
            'branch_percentage': float(self.branch_percentage),
            'effective_date': self.effective_date.isoformat() if self.effective_date else None,
            'end_date': self.end_date.isoformat() if self.end_date else None,
            'is_active': self.is_active,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class UserCommissionAgreement(db.Model):
    """
    Defines what percentage of the total gross commission an individual
    user (agent, producer, branch owner) earns per transaction type.

    user_percentage is always out of 100% of total commission, not out of
    the branch's portion.

    Example: agent earns 65% of total commission on NBS.
    The branch entity retains: 100% − brokerage% − sum(all user%)  for that event.
    """
    __tablename__ = 'user_commission_agreements'
    __table_args__ = (
        CheckConstraint(
            "transaction_type IN ('NBS', 'RWL')",
            name="ck_user_commission_agreements_transaction_type",
        ),
        CheckConstraint(
            "user_percentage BETWEEN 0 AND 100",
            name="ck_user_commission_agreements_percentage_range",
        ),
        CheckConstraint(
            "effective_date IS NULL OR end_date IS NULL OR end_date >= effective_date",
            name="ck_user_commission_agreements_dates",
        ),
    )

    id               = db.Column(db.Integer, primary_key=True)
    branch_id        = db.Column(db.Integer, db.ForeignKey('branches.id', ondelete='CASCADE'),
                                 nullable=False, index=True)
    user_id          = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'),
                                 nullable=False, index=True)
    transaction_type = db.Column(db.String(10), nullable=False)   # NBS or RWL
    user_percentage  = db.Column(db.Numeric(5, 2), nullable=False)   # 0–100 of total
    effective_date   = db.Column(db.Date, nullable=True)
    end_date         = db.Column(db.Date, nullable=True)
    is_active        = db.Column(db.Boolean, nullable=False, default=True)
    # False = negative commission on cancellation is absorbed by branch/brokerage, not clawed back from agent
    allow_chargeback = db.Column(db.Boolean, nullable=False, default=True)
    notes            = db.Column(db.String(512), nullable=True)
    created_at       = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    created_by       = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'),
                                 nullable=True)

    # Relationships
    branch_rel = db.relationship('Branch', foreign_keys=[branch_id])
    user_rel   = db.relationship('User', foreign_keys=[user_id])

    def __repr__(self):
        return (f'<UserCommissionAgreement user={self.user_id} '
                f'branch={self.branch_id} {self.transaction_type} {self.user_percentage}%>')

    def is_current(self, on_date=None):
        check = on_date or date.today()
        if not self.is_active:
            return False
        if self.effective_date and check < self.effective_date:
            return False
        if self.end_date and check > self.end_date:
            return False
        return True

    def to_dict(self, include_user=False):
        d = {
            'id': self.id,
            'branch_id': self.branch_id,
            'user_id': self.user_id,
            'transaction_type': self.transaction_type,
            'user_percentage': float(self.user_percentage),
            'effective_date': self.effective_date.isoformat() if self.effective_date else None,
            'end_date': self.end_date.isoformat() if self.end_date else None,
            'is_active': self.is_active,
            'allow_chargeback': self.allow_chargeback,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }
        if include_user and self.user_rel:
            u = self.user_rel
            full_name = (u.personal_info.full_name if u.personal_info else None) or ''
            d['user'] = {
                'id': u.id,
                'username': u.username,
                'email': u.email,
                'full_name': full_name,
            }
        return d


class CommissionAllocation(db.Model):
    """
    One row per recipient per PolicyTransaction: brokerage, branch, agent.
    Replaces the single-row CommissionCalculation (which baked all three
    amounts into columns on one row).

    agreement_snapshot freezes the rates at calculation time so the audit
    record is immutable even if agreements change later.
    """
    __tablename__ = 'commission_allocations'

    RECIPIENT_TYPES = ('brokerage', 'branch', 'agent')

    id                  = db.Column(db.Integer, primary_key=True)
    transaction_id      = db.Column(db.Integer, db.ForeignKey('policy_transactions.id', ondelete='CASCADE'), nullable=False, index=True)
    recipient_type      = db.Column(db.String(20), nullable=False)   # brokerage | branch | agent
    recipient_id        = db.Column(db.Integer, nullable=True)       # brokerage_id | branch_id | user_id
    percentage          = db.Column(db.Numeric(5, 2), nullable=False)
    amount              = db.Column(db.Numeric(12, 2), nullable=False)  # signed — negative on chargeback
    allow_chargeback    = db.Column(db.Boolean, nullable=False, default=True)
    # Immutable snapshot of agreement rates at calculation time
    agreement_snapshot  = db.Column(db.JSON, nullable=True)
    calculated_at       = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    calculated_by       = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    notes               = db.Column(db.Text, nullable=True)

    transaction         = db.relationship('PolicyTransaction', back_populates='allocations')

    __table_args__ = (
        db.UniqueConstraint('transaction_id', 'recipient_type', name='uq_commission_allocation_recipient'),
    )

    def __repr__(self):
        return f'<CommissionAllocation {self.recipient_type} {self.amount} tx={self.transaction_id}>'


class InsurerStatement(db.Model):
    """
    A monthly statement received from an insurance company.

    Lifecycle:
        uploaded   → statement entered, items not yet matched
        in_review  → reconciliation in progress
        reconciled → all items matched and COMMISSION_RECEIVED ledger entries written
        discrepancy → closed with unresolved differences noted
    """
    __tablename__ = 'insurer_statements'

    STATUS_UPLOADED    = 'uploaded'
    STATUS_IN_REVIEW   = 'in_review'
    STATUS_RECONCILED  = 'reconciled'
    STATUS_DISCREPANCY = 'discrepancy'

    id = db.Column(db.Integer, primary_key=True)
    insurance_company_id = db.Column(
        db.Integer, db.ForeignKey('insurance_company.id', ondelete='CASCADE'),
        nullable=False, index=True
    )
    # YYYY-MM — the period this statement covers
    statement_month = db.Column(db.String(7), nullable=False, index=True)
    # Date printed on the document (optional)
    statement_date = db.Column(db.Date, nullable=True)

    # Totals as reported by the insurer
    reported_premium    = db.Column(db.Numeric(14, 2), nullable=True)
    reported_commission = db.Column(db.Numeric(14, 2), nullable=True)

    status       = db.Column(db.String(20), nullable=False, default='uploaded')
    file_name    = db.Column(db.String(255), nullable=True)
    notes        = db.Column(db.Text, nullable=True)

    created_at    = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    uploaded_by   = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    reconciled_at = db.Column(db.DateTime, nullable=True)
    reconciled_by = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)

    __table_args__ = (
        db.UniqueConstraint('insurance_company_id', 'statement_month',
                            name='uq_statement_company_month'),
        CheckConstraint(
            "statement_month ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'",
            name="ck_insurer_statements_statement_month",
        ),
    )

    # Relationships
    insurance_company = db.relationship('InsuranceCompany', backref='statements',
                                        foreign_keys=[insurance_company_id])
    items = db.relationship('StatementItem', back_populates='statement',
                            cascade='all, delete-orphan')

    def __repr__(self):
        return f'<InsurerStatement {self.insurance_company_id} {self.statement_month} [{self.status}]>'

    @property
    def item_count(self):
        return len(self.items)

    @property
    def matched_count(self):
        return sum(1 for i in self.items if i.match_status != 'unmatched')

    @property
    def total_raw_commission(self):
        try:
            return float(sum(i.raw_commission or 0 for i in self.items))
        except Exception:
            return 0.0

    def to_dict(self, include_items=False):
        d = {
            'id': self.id,
            'insurance_company_id': self.insurance_company_id,
            'insurance_company_name': self.insurance_company.name if self.insurance_company else None,
            'statement_month': self.statement_month,
            'statement_date': self.statement_date.isoformat() if self.statement_date else None,
            'reported_premium': float(self.reported_premium) if self.reported_premium else None,
            'reported_commission': float(self.reported_commission) if self.reported_commission else None,
            'status': self.status,
            'file_name': self.file_name,
            'notes': self.notes,
            'item_count': self.item_count,
            'matched_count': self.matched_count,
            'total_raw_commission': self.total_raw_commission,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'reconciled_at': self.reconciled_at.isoformat() if self.reconciled_at else None,
        }
        if include_items:
            d['items'] = [i.to_dict() for i in self.items]
        return d


class StatementItem(db.Model):
    """
    A single line on an insurer statement.

    Raw fields hold what the insurer reported.
    Matched fields link to internal Policy / PolicyEvent records.
    discrepancy_amount = raw_commission − expected_commission (from matched event)
    """
    __tablename__ = 'statement_items'

    MATCH_UNMATCHED = 'unmatched'
    MATCH_AUTO      = 'auto'
    MATCH_MANUAL    = 'manual'

    id           = db.Column(db.Integer, primary_key=True)
    statement_id = db.Column(
        db.Integer, db.ForeignKey('insurer_statements.id', ondelete='CASCADE'),
        nullable=False, index=True
    )

    # Raw data as reported by insurer
    raw_policy_number    = db.Column(db.String(64), nullable=False)
    raw_transaction_type = db.Column(db.String(32), nullable=True)
    raw_premium          = db.Column(db.Numeric(12, 2), nullable=True)
    raw_commission_rate  = db.Column(db.Numeric(5, 4), nullable=True)
    raw_commission       = db.Column(db.Numeric(12, 2), nullable=False)
    raw_insured_name     = db.Column(db.String(256), nullable=True)

    # Matched internal records
    policy_id       = db.Column(db.Integer, db.ForeignKey('policy_term.id', ondelete='SET NULL'),      nullable=True, index=True)
    policy_event_id = db.Column(db.Integer, db.ForeignKey('policy_transactions.id'), nullable=True, index=True)

    match_status      = db.Column(db.String(20), nullable=False, default='unmatched')
    discrepancy_amount = db.Column(db.Numeric(12, 2), nullable=True)

    # Linked ledger entry (written on reconciliation)
    ledger_entry_id = db.Column(
        db.Integer, db.ForeignKey('billing_ledger.id', ondelete='SET NULL'), nullable=True
    )

    notes      = db.Column(db.String(512), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    # Relationships
    statement        = db.relationship('InsurerStatement', back_populates='items')
    policy_rel       = db.relationship('PolicyTerm',      foreign_keys=[policy_id])
    policy_event_rel = db.relationship('PolicyTransaction', foreign_keys=[policy_event_id])
    ledger_entry_rel = db.relationship('BillingLedger', foreign_keys=[ledger_entry_id])

    def __repr__(self):
        return f'<StatementItem {self.raw_policy_number} {self.raw_commission} [{self.match_status}]>'

    def to_dict(self):
        return {
            'id': self.id,
            'statement_id': self.statement_id,
            'raw_policy_number': self.raw_policy_number,
            'raw_transaction_type': self.raw_transaction_type,
            'raw_premium': float(self.raw_premium) if self.raw_premium else None,
            'raw_commission_rate': float(self.raw_commission_rate) if self.raw_commission_rate else None,
            'raw_commission': float(self.raw_commission),
            'raw_insured_name': self.raw_insured_name,
            'policy_id': self.policy_id,
            'policy_event_id': self.policy_event_id,
            'policy_number': self.policy_rel.policy_number if self.policy_rel else None,
            'match_status': self.match_status,
            'discrepancy_amount': float(self.discrepancy_amount) if self.discrepancy_amount else None,
            'ledger_entry_id': self.ledger_entry_id,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class EarningsAdjustment(db.Model):
    """
    One-time manual adjustment to a single earnings payment month.

    Used to reconcile drift where accounting processes old/orphaned transactions
    that are no longer in the system, so the earnings totals match the insurer
    statements.  The adjustment is applied as a signed dollar amount on top of
    the calculated commission totals for the given payment_month.
    """
    __tablename__ = "earnings_adjustment"

    id          = db.Column(db.Integer, primary_key=True, autoincrement=True)
    # Payment month the adjustment belongs to (YYYY-MM), e.g. "2025-03"
    payment_month = db.Column(db.String(7), nullable=False, index=True)
    # Signed adjustment amount in dollars (positive = add, negative = deduct)
    amount      = db.Column(db.Numeric(14, 2), nullable=False)
    description = db.Column(db.String(500), nullable=True)
    # Optional attribution to a specific producer/user and/or branch
    user_id     = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    branch_id   = db.Column(db.Integer, db.ForeignKey("branches.id", ondelete="SET NULL"), nullable=True, index=True)
    created_by  = db.Column(db.String(200), nullable=True)
    created_at  = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at  = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<EarningsAdjustment {self.payment_month} {self.amount}>"

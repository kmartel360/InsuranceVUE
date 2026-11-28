"""Brokerages, branches, commission agreements/calculations, and insurer statements."""

from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint

from app.db import utc_now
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
    settings = db.Column(db.JSON)
    
    # Status
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(db.DateTime, nullable=False, default=utc_now, onupdate=utc_now)
    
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
    
    # Rate and matching rules
    commission_rate = db.Column(db.Numeric(5, 4), nullable=False)
    criteria = db.Column(db.JSON)  # Advanced matching rules
    
    # Date range
    effective_date = db.Column(db.Date, nullable=False, index=True)
    end_date = db.Column(db.Date)
    
    # Priority for conflicts
    priority = db.Column(db.Integer, nullable=False, default=0)
    
    # Audit
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(db.DateTime, nullable=False, default=utc_now, onupdate=utc_now)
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
    created_at          = db.Column(db.DateTime, nullable=False, default=utc_now)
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
        return not (self.end_date and check > self.end_date)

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
    created_at       = db.Column(db.DateTime, nullable=False, default=utc_now)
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
        return not (self.end_date and check > self.end_date)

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
    created_at  = db.Column(db.DateTime, default=utc_now)
    updated_at  = db.Column(db.DateTime, default=utc_now, onupdate=utc_now)

    def __repr__(self):
        return f"<EarningsAdjustment {self.payment_month} {self.amount}>"

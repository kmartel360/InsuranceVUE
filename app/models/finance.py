"""Personal finance, tax, expenses, and social content workspace models."""

from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import CheckConstraint
from sqlalchemy.orm import backref as sa_backref, declared_attr, validates

from app.extensions import db


class Budget(db.Model):
    """Budget with monthly tracking and rollover support."""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    category = db.Column(db.String(128), nullable=False)
    budget_type = db.Column(db.String(16), nullable=False, default='expense')  # 'income' | 'expense'
    budget_group = db.Column(db.String(64), nullable=True)  # e.g. 'Housing', 'Transport'
    tax_category_id = db.Column(db.Integer, db.ForeignKey("tax_category.id"), nullable=True, index=True)
    year = db.Column(db.Integer, nullable=False, index=True)
    is_deductible = db.Column(db.Boolean, default=False)
    description = db.Column(db.String(256))
    created_at = db.Column(db.Date, default=date.today)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today)
    
    # Relationships
    tax_category = db.relationship("TaxCategory", backref="budgets", foreign_keys=[tax_category_id])
    monthly_amounts = db.relationship("BudgetMonth", back_populates="budget", cascade="all, delete-orphan", order_by="BudgetMonth.month")

    def __repr__(self):
        return f"<Budget {self.category} {self.year}>"
    
    def to_dict(self, include_monthly=False):
        result = {
            "id": self.id,
            "user_id": self.user_id,
            "category": self.category,
            "tax_category_id": self.tax_category_id,
            "tax_category_value": self.tax_category.value if self.tax_category else None,
            "tax_category_label": self.tax_category.label if self.tax_category else None,
            "year": self.year,
            "is_deductible": self.is_deductible,
            "description": self.description,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_monthly:
            result["monthly"] = [m.to_dict() for m in self.monthly_amounts]
        return result


class BudgetMonth(db.Model):
    """Monthly budget amounts with rollover support."""
    __tablename__ = "budget_month"
    id = db.Column(db.Integer, primary_key=True)
    budget_id = db.Column(db.Integer, db.ForeignKey("budget.id", ondelete="CASCADE"), nullable=False, index=True)
    month = db.Column(db.Integer, nullable=False, index=True)  # 1-12
    amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    actual_amount = db.Column(db.Numeric(12, 2), nullable=True)  # what was actually spent/earned
    notes = db.Column(db.String(512))
    created_at = db.Column(db.Date, default=date.today)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today)
    
    __table_args__ = (
        db.UniqueConstraint('budget_id', 'month', name='uq_budget_month_budget_month'),
    )
    
    # Relationships
    budget = db.relationship("Budget", back_populates="monthly_amounts")
    
    def __repr__(self):
        return f"<BudgetMonth {self.budget_id} M{self.month}: ${self.amount}>"
    
    def to_dict(self):
        return {
            "id": self.id,
            "budget_id": self.budget_id,
            "month": self.month,
            "amount": float(self.amount),
            "actual_amount": float(self.actual_amount) if self.actual_amount is not None else None,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class Debt(db.Model):
    """Revolving debt tracking (credit cards, lines of credit) for payoff planning."""
    __tablename__ = "debt"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(128), nullable=False)
    debt_type = db.Column(db.String(32), nullable=False, default='credit_card')  # credit_card | loc | other
    balance = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    interest_rate = db.Column(db.Numeric(6, 4), nullable=False, default=0)  # annual rate e.g. 0.1999
    minimum_payment = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    credit_limit = db.Column(db.Numeric(12, 2), nullable=True)
    notes = db.Column(db.String(512), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.Date, default=date.today)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today)

    def __repr__(self):
        return f"<Debt {self.name} ${self.balance}>"


class VehicleExpense(db.Model):
    """Comprehensive vehicle expense tracking for T2125 Motor Vehicle Expenses."""
    __tablename__ = "vehicle_expense"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    year = db.Column(db.Integer, nullable=False, index=True)
    
    # Vehicle identification
    vehicle_description = db.Column(db.String(256))  # Make, model, year (e.g., "2020 Honda Civic")
    
    # Purchase/sale information for CCA
    purchase_date = db.Column(db.Date, nullable=True)
    purchase_price = db.Column(db.Numeric(12, 2), default=0)  # Original cost
    sale_date = db.Column(db.Date, nullable=True)
    sale_price = db.Column(db.Numeric(12, 2), default=0)
    
    # Odometer and usage
    odometer_start = db.Column(db.Integer, default=0)  # Start of year
    odometer_end = db.Column(db.Integer, default=0)    # End of year
    business_km = db.Column(db.Integer, default=0)
    personal_km = db.Column(db.Integer, default=0)
    
    # CCA (Capital Cost Allowance) tracking
    cca_class = db.Column(db.String(16), default='10')  # Usually Class 10 (30%) or 10.1 for passenger vehicles
    cca_rate = db.Column(db.Numeric(5, 4), default=0.30)  # 30% for Class 10
    ucc_beginning = db.Column(db.Numeric(12, 2), default=0)  # Undepreciated Capital Cost at start of year
    cca_claimed = db.Column(db.Numeric(12, 2), default=0)   # CCA claimed this year
    ucc_ending = db.Column(db.Numeric(12, 2), default=0)    # UCC at end of year
    
    # Operating expenses (annual totals)
    fuel = db.Column(db.Numeric(12, 2), default=0)
    insurance = db.Column(db.Numeric(12, 2), default=0)
    license_registration = db.Column(db.Numeric(12, 2), default=0)
    maintenance_repairs = db.Column(db.Numeric(12, 2), default=0)
    lease_payments = db.Column(db.Numeric(12, 2), default=0)  # If leasing
    loan_interest = db.Column(db.Numeric(12, 2), default=0)   # Interest portion only
    
    created_at = db.Column(db.Date, default=date.today)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today)
    
    __table_args__ = (db.UniqueConstraint('user_id', 'year', 'vehicle_description', name='uq_vehicle_user_year_desc'),)
    
    def __repr__(self):
        return f"<VehicleExpense {self.vehicle_description} {self.year}>"
    
    @property
    def total_km(self):
        """Calculate total kilometers driven."""
        return self.business_km + self.personal_km
    
    @property
    def business_percent(self):
        """Calculate business use percentage."""
        if self.total_km == 0:
            return 0
        return (self.business_km / self.total_km) * 100
    
    @property
    def total_expenses(self):
        """Calculate total vehicle expenses before business percentage."""
        return (self.fuel + self.insurance + self.license_registration + 
                self.maintenance_repairs + self.lease_payments + self.loan_interest)
    
    @property
    def deductible_expenses(self):
        """Calculate deductible expenses (operating expenses * business %)."""
        return self.total_expenses * (self.business_percent / 100)
    
    @property
    def deductible_cca(self):
        """Calculate deductible CCA (CCA * business %)."""
        return self.cca_claimed * (self.business_percent / 100)
    
    @property
    def total_deduction(self):
        """Total vehicle deduction for T2125."""
        return self.deductible_expenses + self.deductible_cca
    
    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "year": self.year,
            "vehicle_description": self.vehicle_description,
            "purchase_date": self.purchase_date.isoformat() if self.purchase_date else None,
            "purchase_price": float(self.purchase_price),
            "sale_date": self.sale_date.isoformat() if self.sale_date else None,
            "sale_price": float(self.sale_price),
            "odometer_start": self.odometer_start,
            "odometer_end": self.odometer_end,
            "business_km": self.business_km,
            "personal_km": self.personal_km,
            "total_km": self.total_km,
            "business_percent": round(self.business_percent, 2),
            "cca_class": self.cca_class,
            "cca_rate": float(self.cca_rate),
            "ucc_beginning": float(self.ucc_beginning),
            "cca_claimed": float(self.cca_claimed),
            "ucc_ending": float(self.ucc_ending),
            "fuel": float(self.fuel),
            "insurance": float(self.insurance),
            "license_registration": float(self.license_registration),
            "maintenance_repairs": float(self.maintenance_repairs),
            "lease_payments": float(self.lease_payments),
            "loan_interest": float(self.loan_interest),
            "total_expenses": float(self.total_expenses),
            "deductible_expenses": float(self.deductible_expenses),
            "deductible_cca": float(self.deductible_cca),
            "total_deduction": float(self.total_deduction),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class HomeOfficeExpense(db.Model):
    """Comprehensive home office expense tracking for T2125 Business Use of Home."""
    __tablename__ = "home_office_expense"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    year = db.Column(db.Integer, nullable=False, index=True)
    
    # Space calculation
    home_type = db.Column(db.String(32), default='rent')  # 'rent' or 'own'
    total_square_feet = db.Column(db.Numeric(10, 2), default=0)
    office_square_feet = db.Column(db.Numeric(10, 2), default=0)
    
    # Annual expenses
    rent = db.Column(db.Numeric(12, 2), default=0)  # If renting
    mortgage_interest = db.Column(db.Numeric(12, 2), default=0)  # Interest only, not principal
    property_tax = db.Column(db.Numeric(12, 2), default=0)
    home_insurance = db.Column(db.Numeric(12, 2), default=0)
    electricity = db.Column(db.Numeric(12, 2), default=0)
    heat = db.Column(db.Numeric(12, 2), default=0)
    water = db.Column(db.Numeric(12, 2), default=0)
    maintenance = db.Column(db.Numeric(12, 2), default=0)  # Cleaning, minor repairs
    other_expenses = db.Column(db.Numeric(12, 2), default=0)
    
    created_at = db.Column(db.Date, default=date.today)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today)
    
    __table_args__ = (db.UniqueConstraint('user_id', 'year', name='uq_home_office_user_year'),)
    
    def __repr__(self):
        return f"<HomeOfficeExpense {self.year} {self.business_percent}%>"
    
    @property
    def business_percent(self):
        """Calculate business use percentage based on square footage."""
        if self.total_square_feet == 0:
            return 0
        return (self.office_square_feet / self.total_square_feet) * 100
    
    @property
    def total_expenses(self):
        """Calculate total home expenses before business percentage."""
        return (self.rent + self.mortgage_interest + self.property_tax + 
                self.home_insurance + self.electricity + self.heat + 
                self.water + self.maintenance + self.other_expenses)
    
    @property
    def deductible_amount(self):
        """Calculate deductible home office expenses (total * business %)."""
        return self.total_expenses * (self.business_percent / 100)
    
    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "year": self.year,
            "home_type": self.home_type,
            "total_square_feet": float(self.total_square_feet),
            "office_square_feet": float(self.office_square_feet),
            "business_percent": round(self.business_percent, 2),
            "rent": float(self.rent),
            "mortgage_interest": float(self.mortgage_interest),
            "property_tax": float(self.property_tax),
            "home_insurance": float(self.home_insurance),
            "electricity": float(self.electricity),
            "heat": float(self.heat),
            "water": float(self.water),
            "maintenance": float(self.maintenance),
            "other_expenses": float(self.other_expenses),
            "total_expenses": float(self.total_expenses),
            "deductible_amount": float(self.deductible_amount),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class HomeOfficeSettings(db.Model):
    __tablename__ = "home_office_settings"
    id = db.Column(db.Integer, primary_key=True)
    # Link settings to a specific user (one-to-one)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, unique=False, index=True)
    total_rooms = db.Column(db.Numeric(5, 2), nullable=False)
    office_rooms = db.Column(db.Numeric(5, 2), nullable=False)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today)

    def __repr__(self):
        return f"<HomeOfficeSettings {self.office_rooms}/{self.total_rooms} rooms>"

    def to_dict(self):
        return {
            "id": self.id,
            "total_rooms": float(self.total_rooms) if self.total_rooms is not None else None,
            "office_rooms": float(self.office_rooms) if self.office_rooms is not None else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "user_id": self.user_id,
        }


class TaxCategory(db.Model):
    """Tax deductible expense categories for CRA T2125 and business use forms."""
    __tablename__ = "tax_category"
    id = db.Column(db.Integer, primary_key=True)
    value = db.Column(db.String(64), unique=True, nullable=False, index=True)  # 'advertising', 'meals', etc.
    label = db.Column(db.String(256), nullable=False)  # 'T2125 - Advertising'
    category_group = db.Column(db.String(64))  # 'T2125', 'vehicle', 'home'
    is_active = db.Column(db.Boolean, default=True, index=True)
    display_order = db.Column(db.Integer, default=0)
    created_at = db.Column(db.Date, default=date.today)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today)

    def to_dict(self):
        return {
            "id": self.id,
            "value": self.value,
            "label": self.label,
            "category_group": self.category_group,
            "is_active": self.is_active,
            "display_order": self.display_order,
        }

    def __repr__(self):
        return f"<TaxCategory {self.value}: {self.label}>"


class TaxBracket(db.Model):
    __tablename__ = "tax_bracket"
    id = db.Column(db.Integer, primary_key=True)
    year = db.Column(db.Integer, nullable=False, index=True)
    jurisdiction = db.Column(db.String(32), nullable=False)  # "FEDERAL", "ON", "BC", "AB", etc.
    bracket_min = db.Column(db.Numeric(12, 2), nullable=False)
    bracket_max = db.Column(db.Numeric(12, 2), nullable=True)  # NULL = top bracket
    rate = db.Column(db.Numeric(5, 4), nullable=False)  # e.g., 0.15 for 15%
    basic_personal_amount = db.Column(db.Numeric(12, 2), nullable=True)  # BPA for credit calculation
    lowest_rate = db.Column(db.Numeric(5, 4), nullable=True)  # For CPP credit calculation
    created_at = db.Column(db.Date, default=date.today)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today)

    __table_args__ = (db.UniqueConstraint('year', 'jurisdiction', 'bracket_min', name='uq_tax_bracket'),)

    def __repr__(self):
        return f"<TaxBracket {self.year} {self.jurisdiction} ${self.bracket_min}+ @{self.rate}>"


class TaxProfile(db.Model):
    """Tax profile settings per user per year for tax estimation."""
    __tablename__ = "tax_profile"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    year = db.Column(db.Integer, nullable=False, index=True)
    marital_status = db.Column(db.String(32))  # 'single', 'married'
    spouse_income = db.Column(db.Numeric(12, 2))
    number_of_children = db.Column(db.Integer, default=0)
    children_under_7 = db.Column(db.Integer, default=0)
    
    # Business percentages
    vehicle_business_percent = db.Column(db.Numeric(5, 2))
    home_office_business_percent = db.Column(db.Numeric(5, 2))
    
    # T2125 Operating Expenses (manually entered)
    advertising = db.Column(db.Numeric(12, 2), default=0)
    insurance = db.Column(db.Numeric(12, 2), default=0)
    interest_bank_charges = db.Column(db.Numeric(12, 2), default=0)
    professional_fees = db.Column(db.Numeric(12, 2), default=0)
    office_expenses = db.Column(db.Numeric(12, 2), default=0)
    supplies = db.Column(db.Numeric(12, 2), default=0)
    meals_entertainment = db.Column(db.Numeric(12, 2), default=0)
    rent = db.Column(db.Numeric(12, 2), default=0)
    salaries_wages = db.Column(db.Numeric(12, 2), default=0)
    telephone_utilities = db.Column(db.Numeric(12, 2), default=0)
    travel = db.Column(db.Numeric(12, 2), default=0)
    other_expenses = db.Column(db.Numeric(12, 2), default=0)
    cca = db.Column(db.Numeric(12, 2), default=0)
    
    # Manual vehicle expenses (not from budget)
    vehicle_fuel = db.Column(db.Numeric(12, 2), default=0)
    vehicle_license = db.Column(db.Numeric(12, 2), default=0)
    vehicle_maintenance = db.Column(db.Numeric(12, 2), default=0)
    
    # Tax deductions and credits
    rrsp_contributions = db.Column(db.Numeric(12, 2))
    childcare_expenses = db.Column(db.Numeric(12, 2))
    medical_expenses = db.Column(db.Numeric(12, 2))
    tuition_fees = db.Column(db.Numeric(12, 2))
    other_income = db.Column(db.Numeric(12, 2))
    tax_installments_paid = db.Column(db.Numeric(12, 2))
    created_at = db.Column(db.Date, default=date.today)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today)

    __table_args__ = (db.UniqueConstraint('user_id', 'year', name='uq_tax_profile_user_year'),)
    
    # Relationships to detailed expense tracking
    vehicle_expenses = db.relationship(
        "VehicleExpense",
        primaryjoin="and_(TaxProfile.user_id==VehicleExpense.user_id, TaxProfile.year==VehicleExpense.year)",
        foreign_keys="[VehicleExpense.user_id, VehicleExpense.year]",
        viewonly=True,
        overlaps="vehicle_expenses"
    )
    
    home_office_expense = db.relationship(
        "HomeOfficeExpense",
        primaryjoin="and_(TaxProfile.user_id==HomeOfficeExpense.user_id, TaxProfile.year==HomeOfficeExpense.year)",
        foreign_keys="[HomeOfficeExpense.user_id, HomeOfficeExpense.year]",
        uselist=False,  # One per year
        viewonly=True,
        overlaps="home_office_expense"
    )

    def __repr__(self):
        return f"<TaxProfile User:{self.user_id} Year:{self.year}>"
    
    def to_dict(self, include_expenses=False):
        """Convert to dictionary with optional detailed expenses."""
        result = {
            "id": self.id,
            "user_id": self.user_id,
            "year": self.year,
            "marital_status": self.marital_status,
            "spouse_income": float(self.spouse_income) if self.spouse_income else None,
            "number_of_children": self.number_of_children,
            "children_under_7": self.children_under_7,
            "rrsp_contributions": float(self.rrsp_contributions) if self.rrsp_contributions else None,
            "childcare_expenses": float(self.childcare_expenses) if self.childcare_expenses else None,
            "medical_expenses": float(self.medical_expenses) if self.medical_expenses else None,
            "tuition_fees": float(self.tuition_fees) if self.tuition_fees else None,
            "other_income": float(self.other_income) if self.other_income else None,
            "tax_installments_paid": float(self.tax_installments_paid) if self.tax_installments_paid else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        
        if include_expenses:
            result["vehicles"] = [v.to_dict() for v in self.vehicle_expenses] if self.vehicle_expenses else []
            result["home_office"] = self.home_office_expense.to_dict() if self.home_office_expense else None
        
        return result


class SocialContentAsset(db.Model):
    __tablename__ = "social_content_assets"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    original_filename = db.Column(db.String(255), nullable=False)
    storage_key = db.Column(db.String(64), nullable=False, unique=True)
    public_share_token = db.Column(db.String(96), nullable=True, unique=True, index=True)
    mime_type = db.Column(db.String(32), nullable=False)
    size_bytes = db.Column(db.Integer, nullable=False)
    width = db.Column(db.Integer, nullable=False)
    height = db.Column(db.Integer, nullable=False)
    alt_text = db.Column(db.String(500), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    user = db.relationship("User", foreign_keys=[user_id])


class SocialBrandProfile(db.Model):
    __tablename__ = "social_brand_profiles"

    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    settings = db.Column(db.JSON, nullable=False, default=dict)
    logo_asset_id = db.Column(db.Integer, db.ForeignKey("social_content_assets.id", ondelete="SET NULL"), nullable=True)


class SocialPostDraft(db.Model):
    __tablename__ = "social_post_drafts"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    asset_id = db.Column(db.Integer, db.ForeignKey("social_content_assets.id", ondelete="SET NULL"), nullable=True, index=True)
    title = db.Column(db.String(180), nullable=False)
    caption = db.Column(db.Text, nullable=False, default="")
    platforms = db.Column(db.JSON, nullable=False, default=list)
    status = db.Column(db.String(20), nullable=False, default="draft", index=True)
    published_at = db.Column(db.DateTime, nullable=True)
    published_url = db.Column(db.String(2048), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = db.relationship("User", foreign_keys=[user_id])
    asset = db.relationship("SocialContentAsset", foreign_keys=[asset_id])
    buffer_deliveries = db.relationship(
        "SocialPostBufferDelivery",
        back_populates="draft",
        cascade="all, delete-orphan",
        order_by="desc(SocialPostBufferDelivery.created_at), desc(SocialPostBufferDelivery.id)",
    )


class SocialPostBufferDelivery(db.Model):
    __tablename__ = "social_post_buffer_deliveries"

    id = db.Column(db.Integer, primary_key=True)
    draft_id = db.Column(
        db.Integer,
        db.ForeignKey("social_post_drafts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    channel_id = db.Column(db.String(128), nullable=False)
    channel_name = db.Column(db.String(255), nullable=False, default="")
    service = db.Column(db.String(32), nullable=False)
    buffer_post_id = db.Column(db.String(128), nullable=True, index=True)
    mode = db.Column(db.String(32), nullable=False)
    status = db.Column(db.String(32), nullable=False, default="queued")
    due_at = db.Column(db.DateTime, nullable=True)
    sent_at = db.Column(db.DateTime, nullable=True)
    external_link = db.Column(db.String(2048), nullable=True)
    error_message = db.Column(db.String(1000), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    draft = db.relationship("SocialPostDraft", back_populates="buffer_deliveries")
    user = db.relationship("User", foreign_keys=[user_id])

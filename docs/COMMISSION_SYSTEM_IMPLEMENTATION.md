# Commission System Implementation Plan

**Start Date:** February 17, 2026  
**Target Completion:** March 14, 2026 (20 business days)  
**Current Phase:** Planning

---

## Table of Contents

1. [Overview](#overview)
2. [System Architecture](#system-architecture)
3. [Implementation Phases](#implementation-phases)
4. [Detailed Task Breakdown](#detailed-task-breakdown)
5. [Testing Strategy](#testing-strategy)
6. [Migration Plan](#migration-plan)
7. [Rollback Plan](#rollback-plan)

---

## Overview

### Objective
Build a flexible three-tier commission system (Brokerage → Branch → User) that:
- Replaces hardcoded 65% agent commission with configurable structures
- Enables insurance company-specific commission rates
- Supports transaction-type-specific splits (NBS vs RWL)
- Tracks all commission calculations with full audit trail
- Provides organizational hierarchy (Brokerage → Branches → Users)

### Current State
- ✅ Basic user management exists
- ✅ Hardcoded 65% agent commission in PolicyEvent
- ✅ Simple commission_rate in Policy_Type table
- ❌ No organizational hierarchy
- ❌ No flexible commission structures
- ❌ No commission calculation audit trail

### Target State
- ✅ Full organizational hierarchy with multi-branch support
- ✅ Flexible commission structures with three-way splits
- ✅ Company-specific commission agreements
- ✅ Transaction-type-specific structures
- ✅ Complete commission calculation history
- ✅ User-friendly management UIs

---

## System Architecture

### Database Schema

```
┌─────────────────┐
│   Brokerage     │ (Top level organization)
└────────┬────────┘
         │ 1:N
         ▼
┌─────────────────┐
│     Branch      │ (Office/Location)
└────────┬────────┘
         │ 1:N
         ▼
┌─────────────────┐
│      User       │ (Agent/Employee)
└─────────────────┘

Commission Flow:
┌──────────────────────────────────┐
│  CompanyCommissionAgreement      │ (Insurance company rates)
└────────────┬─────────────────────┘
             │ Determines rate
             ▼
┌──────────────────────────────────┐
│  CommissionStructure             │ (Three-way split percentages)
│  - brokerage_percentage: 10%     │
│  - branch_percentage: 25%        │
│  - user_percentage: 65%          │
└────────────┬─────────────────────┘
             │ Applied to
             ▼
┌──────────────────────────────────┐
│  CommissionCalculation           │ (Audit record)
│  - total_commission: $250        │
│  - brokerage_amount: $25         │
│  - branch_amount: $62.50         │
│  - user_amount: $162.50          │
└──────────────────────────────────┘
```

### Commission Calculation Flow

```
1. Policy Event Created (e.g., NBS for $2,000 premium)
   ↓
2. Lookup Company Commission Agreement
   - Insurance Company ID + Policy Type ID + Transaction Type
   - Get commission_rate (e.g., 12.5%)
   ↓
3. Calculate Total Commission
   - total_commission = $2,000 × 0.125 = $250
   ↓
4. Find Applicable Commission Structure
   Priority:
   a. User-specific structure (user_id not NULL)
   b. Branch-specific structure (branch_id not NULL)
   c. Brokerage default structure
   Filter by: transaction_type, effective_date
   ↓
5. Apply Three-Way Split
   - brokerage_amount = $250 × 0.10 = $25.00
   - branch_amount = $250 × 0.25 = $62.50
   - user_amount = $250 × 0.65 = $162.50
   ↓
6. Create CommissionCalculation Record
   - Store all amounts
   - Link to policy_event_id
   - Audit: calculated_at, calculated_by
   ↓
7. Update PolicyEvent.actual_commission = user_amount ($162.50)
```

---

## Implementation Phases

### Phase 1: Database Foundation (Days 1-3)
**Status:** Not Started  
**Assignee:** Backend Developer  
**Dependencies:** None

#### Tasks
- [ ] Create database migration files
- [ ] Create new tables (8 tables)
- [ ] Modify existing tables (3 tables)
- [ ] Add database indexes
- [ ] Create seed data script
- [ ] Test migration up/down

### Phase 2: Backend Models & Services (Days 4-8)
**Status:** Not Started  
**Assignee:** Backend Developer  
**Dependencies:** Phase 1 complete

#### Tasks
- [ ] Create Python models for new tables
- [ ] Build CommissionCalculator service
- [ ] Build CompanyAgreementService
- [ ] Update PolicyEvent commission logic
- [ ] Add validation helpers
- [ ] Write unit tests for services

### Phase 3: Backend APIs (Days 9-12)
**Status:** Not Started  
**Assignee:** Backend Developer  
**Dependencies:** Phase 2 complete

#### Tasks
- [ ] Organization management APIs (8 endpoints)
- [ ] Commission structure APIs (12 endpoints)
- [ ] Commission calculation APIs (6 endpoints)
- [ ] Company agreement APIs (5 endpoints)
- [ ] Enhanced user APIs (4 endpoints)
- [ ] API documentation
- [ ] Integration tests

### Phase 4: Frontend Components (Days 13-16)
**Status:** Not Started  
**Assignee:** Frontend Developer  
**Dependencies:** Phase 3 complete

#### Tasks
- [ ] Organizational management UI
- [ ] Commission structure designer
- [ ] Company agreement manager
- [ ] User management enhancements
- [ ] Commission calculation viewer
- [ ] Dashboard enhancements
- [ ] Component testing

### Phase 5: Migration & Testing (Days 17-20)
**Status:** Not Started  
**Assignee:** Full Team  
**Dependencies:** Phases 1-4 complete

#### Tasks
- [ ] Data migration scripts
- [ ] Historical commission migration
- [ ] User assignment to branches
- [ ] End-to-end testing
- [ ] Performance testing
- [ ] User acceptance testing
- [ ] Documentation
- [ ] Production deployment

---

## Detailed Task Breakdown

### Phase 1: Database Foundation

#### Day 1: Schema Design & Migration Setup

**Task 1.1: Create Migration File - New Tables**
- **File:** `migrations/versions/2026_02_17_add_organizational_structure.py`
- **Estimated Time:** 2 hours

```python
"""Add organizational structure tables

Revision ID: org_structure_001
Revises: <previous_revision>
Create Date: 2026-02-17
"""

def upgrade():
    # Create brokerages table
    op.create_table('brokerages',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('legal_name', sa.String(length=255), nullable=True),
        sa.Column('tax_id', sa.String(length=50), nullable=True),
        sa.Column('address_line1', sa.String(length=255), nullable=True),
        sa.Column('address_line2', sa.String(length=255), nullable=True),
        sa.Column('city', sa.String(length=100), nullable=True),
        sa.Column('province', sa.String(length=2), nullable=True),
        sa.Column('postal_code', sa.String(length=10), nullable=True),
        sa.Column('country', sa.String(length=2), nullable=False, server_default='CA'),
        sa.Column('phone', sa.String(length=20), nullable=True),
        sa.Column('email', sa.String(length=255), nullable=True),
        sa.Column('website', sa.String(length=255), nullable=True),
        sa.Column('logo_url', sa.String(length=500), nullable=True),
        sa.Column('primary_color', sa.String(length=7), nullable=True),
        sa.Column('default_commission_structure_id', sa.Integer(), nullable=True),
        sa.Column('settings', sa.JSON(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_brokerages_name', 'brokerages', ['name'])
    
    # Create branches table
    op.create_table('branches',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('brokerage_id', sa.Integer(), nullable=False),
        sa.Column('office_code', sa.String(length=20), nullable=False, unique=True),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('address1', sa.String(length=255), nullable=True),
        sa.Column('address2', sa.String(length=255), nullable=True),
        sa.Column('city', sa.String(length=100), nullable=True),
        sa.Column('province', sa.String(length=2), nullable=True),
        sa.Column('postal_code', sa.String(length=10), nullable=True),
        sa.Column('phone', sa.String(length=20), nullable=True),
        sa.Column('email', sa.String(length=255), nullable=True),
        sa.Column('manager_user_id', sa.Integer(), nullable=True),
        sa.Column('commission_structure_id', sa.Integer(), nullable=True),
        sa.Column('branch_type', sa.String(length=20), nullable=False, server_default='standard'),
        sa.Column('parent_branch_id', sa.Integer(), nullable=True),
        sa.Column('cost_center_code', sa.String(length=50), nullable=True),
        sa.Column('region', sa.String(length=100), nullable=True),
        sa.Column('separate_accounting', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('bank_account', sa.String(length=100), nullable=True),
        sa.Column('operating_hours', sa.JSON(), nullable=True),
        sa.Column('target_monthly_revenue', sa.Numeric(12, 2), nullable=True),
        sa.Column('target_monthly_policies', sa.Integer(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('created_at', sa.Date(), nullable=False),
        sa.Column('updated_at', sa.Date(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['brokerage_id'], ['brokerages.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['parent_branch_id'], ['branches.id'], ondelete='SET NULL')
    )
    op.create_index('ix_branches_brokerage', 'branches', ['brokerage_id'])
    op.create_index('ix_branches_office_code', 'branches', ['office_code'])
    
    # More tables below...

def downgrade():
    # Drop tables in reverse order
    pass
```

**Task 1.2: Create Migration File - Commission Tables**
- **File:** `migrations/versions/2026_02_17_add_commission_system.py`
- **Estimated Time:** 2 hours

```python
"""Add commission system tables

Revision ID: commission_001
Revises: org_structure_001
Create Date: 2026-02-17
"""

def upgrade():
    # Create commission_structures table
    op.create_table('commission_structures',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('code', sa.String(length=50), nullable=False, unique=True),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('brokerage_percentage', sa.Numeric(5, 2), nullable=False),
        sa.Column('branch_percentage', sa.Numeric(5, 2), nullable=False),
        sa.Column('user_percentage', sa.Numeric(5, 2), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('is_default', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('transaction_types', sa.String(length=100), nullable=True),  # CSV
        sa.Column('user_id', sa.Integer(), nullable=True),  # User-specific
        sa.Column('branch_id', sa.Integer(), nullable=True),  # Branch-specific
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('effective_date', sa.Date(), nullable=True),
        sa.Column('end_date', sa.Date(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ondelete='CASCADE'),
        sa.CheckConstraint('brokerage_percentage + branch_percentage + user_percentage = 100.00')
    )
    op.create_index('ix_commission_structures_active', 'commission_structures', ['is_active', 'effective_date'])
    
    # Create commission_calculations table
    op.create_table('commission_calculations',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('policy_event_id', sa.Integer(), nullable=True),
        sa.Column('policy_id', sa.Integer(), nullable=False),
        sa.Column('commission_structure_id', sa.Integer(), nullable=False),
        sa.Column('premium', sa.Numeric(12, 2), nullable=False),
        sa.Column('commission_rate', sa.Numeric(5, 4), nullable=False),
        sa.Column('total_commission', sa.Numeric(12, 2), nullable=False),
        sa.Column('brokerage_amount', sa.Numeric(12, 2), nullable=False),
        sa.Column('branch_amount', sa.Numeric(12, 2), nullable=False),
        sa.Column('user_amount', sa.Numeric(12, 2), nullable=False),
        sa.Column('calculated_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('calculated_by', sa.Integer(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['policy_event_id'], ['policy_event.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['policy_id'], ['policy.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['commission_structure_id'], ['commission_structures.id']),
        sa.ForeignKeyConstraint(['calculated_by'], ['users.id'], ondelete='SET NULL')
    )
    op.create_index('ix_commission_calculations_policy_event', 'commission_calculations', ['policy_event_id'])
    op.create_index('ix_commission_calculations_date', 'commission_calculations', ['calculated_at'])
    
    # Create commission_company_agreements table
    op.create_table('commission_company_agreements',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('insurance_company_id', sa.Integer(), nullable=False),
        sa.Column('policy_type_id', sa.Integer(), nullable=False),
        sa.Column('transaction_types', sa.String(length=100), nullable=False),  # CSV
        sa.Column('commission_rate', sa.Numeric(5, 4), nullable=False),
        sa.Column('criteria', sa.JSON(), nullable=True),  # Advanced matching
        sa.Column('commission_structure_id', sa.Integer(), nullable=True),  # Optional default structure
        sa.Column('effective_date', sa.Date(), nullable=False),
        sa.Column('end_date', sa.Date(), nullable=True),
        sa.Column('priority', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('created_by', sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['insurance_company_id'], ['insurance_company.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['policy_type_id'], ['policy_type.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['commission_structure_id'], ['commission_structures.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], ondelete='SET NULL')
    )
    op.create_index('ix_commission_company_agreements_lookup', 
                    'commission_company_agreements', 
                    ['insurance_company_id', 'policy_type_id', 'transaction_types'])
    
    # More tables...

def downgrade():
    pass
```

**Task 1.3: Modify Existing Tables**
- **File:** `migrations/versions/2026_02_17_modify_existing_tables.py`
- **Estimated Time:** 1 hour

```python
"""Modify existing tables for organizational structure

Revision ID: modify_existing_001
Revises: commission_001
Create Date: 2026-02-17
"""

def upgrade():
    # Modify users table
    with op.batch_alter_table('users') as batch_op:
        batch_op.add_column(sa.Column('brokerage_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('branch_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('user_level', sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column('department', sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column('employment_type', sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column('hire_date', sa.Date(), nullable=True))
        batch_op.add_column(sa.Column('termination_date', sa.Date(), nullable=True))
        batch_op.add_column(sa.Column('employee_number', sa.String(length=50), nullable=True))
        batch_op.add_column(sa.Column('reports_to_user_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('license_number', sa.String(length=50), nullable=True))
        batch_op.add_column(sa.Column('license_expiry', sa.Date(), nullable=True))
        batch_op.add_column(sa.Column('license_province', sa.String(length=2), nullable=True))
        batch_op.add_column(sa.Column('base_salary', sa.Numeric(12, 2), nullable=True))
        batch_op.add_column(sa.Column('default_commission_structure_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('can_manage_branches', sa.Boolean(), nullable=False, server_default='0'))
        batch_op.add_column(sa.Column('can_view_all_clients', sa.Boolean(), nullable=False, server_default='0'))
        batch_op.add_column(sa.Column('accessible_branch_ids', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('monthly_target_policies', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('monthly_target_revenue', sa.Numeric(12, 2), nullable=True))
        
        batch_op.create_foreign_key('fk_users_brokerage', 'brokerages', ['brokerage_id'], ['id'])
        batch_op.create_foreign_key('fk_users_branch', 'branches', ['branch_id'], ['id'])
        batch_op.create_foreign_key('fk_users_reports_to', 'users', ['reports_to_user_id'], ['id'])
        batch_op.create_foreign_key('fk_users_commission_structure', 'commission_structures', 
                                    ['default_commission_structure_id'], ['id'])
    
    # Modify policy table
    with op.batch_alter_table('policy') as batch_op:
        batch_op.add_column(sa.Column('branch_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('commission_calculation_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key('fk_policy_branch', 'branches', ['branch_id'], ['id'])
        batch_op.create_foreign_key('fk_policy_commission_calc', 'commission_calculations', 
                                    ['commission_calculation_id'], ['id'])
    
    # Modify policy_event table
    with op.batch_alter_table('policy_event') as batch_op:
        batch_op.add_column(sa.Column('commission_calculation_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key('fk_policy_event_commission_calc', 'commission_calculations', 
                                    ['commission_calculation_id'], ['id'])

def downgrade():
    pass
```

#### Day 2: Seed Data & Indexes

**Task 1.4: Create Seed Data Script**
- **File:** `scripts/database/seed_default_organization.py`
- **Estimated Time:** 2 hours

```python
"""
Seed default organizational structure
- Creates default brokerage
- Creates default branch
- Creates default commission structure (10/25/65 split)
- Assigns existing users to default branch
"""
from app.extensions import db
from models import Brokerage, Branch, CommissionStructure, User
from datetime import date

def seed_default_organization():
    print("Creating default brokerage...")
    brokerage = Brokerage(
        name="Default Brokerage",
        legal_name="Default Brokerage Inc.",
        country="CA",
        is_active=True,
        settings={}
    )
    db.session.add(brokerage)
    db.session.flush()
    
    print("Creating default branch...")
    branch = Branch(
        brokerage_id=brokerage.id,
        office_code="MAIN",
        name="Main Office",
        branch_type="standard",
        is_active=True,
        created_at=date.today(),
        updated_at=date.today()
    )
    db.session.add(branch)
    db.session.flush()
    
    print("Creating default commission structure...")
    default_structure = CommissionStructure(
        name="Standard 10/25/65",
        code="STD_10_25_65",
        description="Standard commission split: 10% brokerage, 25% branch, 65% agent",
        brokerage_percentage=10.00,
        branch_percentage=25.00,
        user_percentage=65.00,
        is_active=True,
        is_default=True,
        effective_date=date.today()
    )
    db.session.add(default_structure)
    db.session.flush()
    
    # Link structures
    brokerage.default_commission_structure_id = default_structure.id
    branch.commission_structure_id = default_structure.id
    
    print("Assigning existing users to default branch...")
    users = User.query.all()
    for user in users:
        user.brokerage_id = brokerage.id
        user.branch_id = branch.id
        user.default_commission_structure_id = default_structure.id
        user.user_level = 'agent' if not user.is_admin else 'corporate'
    
    db.session.commit()
    print(f"✓ Created brokerage, branch, and assigned {len(users)} users")
    
if __name__ == '__main__':
    from run import app
    with app.app_context():
        seed_default_organization()
```

**Task 1.5: Add Database Indexes**
- **Estimated Time:** 1 hour

```python
# Additional indexes for performance
CREATE INDEX idx_users_branch_level ON users(branch_id, user_level);
CREATE INDEX idx_policy_branch_date ON policy(branch_id, start_date);
CREATE INDEX idx_commission_calculations_user ON commission_calculations(
    SELECT user_id FROM policy_events WHERE policy_events.id = policy_event_id
);
```

#### Day 3: Testing & Validation

**Task 1.6: Test Migrations**
- **Estimated Time:** 3 hours
- Run migrations up/down multiple times
- Verify foreign key constraints
- Test seed data script
- Validate percentage check constraint

**Task 1.7: Database Documentation**
- **File:** `docs/DATABASE_SCHEMA.md`
- **Estimated Time:** 2 hours
- Document all new tables
- Document relationships
- Document indexes

---

### Phase 2: Backend Models & Services

#### Day 4: Create Python Models

**Task 2.1: Add Models to models.py**
- **File:** `models.py`
- **Estimated Time:** 3 hours

```python
class Brokerage(db.Model):
    __tablename__ = 'brokerages'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    # ... all fields from migration
    
    # Relationships
    branches = db.relationship('Branch', backref='brokerage', lazy='dynamic')
    users = db.relationship('User', backref='brokerage', lazy='dynamic')
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'legal_name': self.legal_name,
            # ... all fields
        }
    
    @property
    def total_branches(self):
        return self.branches.filter_by(is_active=True).count()
    
    @property
    def active_users(self):
        return self.users.filter_by(active=True).count()

class Branch(db.Model):
    __tablename__ = 'branches'
    # ... fields
    
    # Relationships
    users = db.relationship('User', backref='branch', lazy='dynamic')
    policies = db.relationship('Policy', backref='branch', lazy='dynamic')
    manager = db.relationship('User', foreign_keys='Branch.manager_user_id')
    
    def performance_metrics(self, start_date, end_date):
        """Calculate branch performance for date range"""
        # Calculate total premium, commission, policy count
        pass

class CommissionStructure(db.Model):
    __tablename__ = 'commission_structures'
    # ... fields
    
    def calculate_for_premium(self, total_commission):
        """Apply three-way split to total commission"""
        return {
            'brokerage_amount': total_commission * (self.brokerage_percentage / 100),
            'branch_amount': total_commission * (self.branch_percentage / 100),
            'user_amount': total_commission * (self.user_percentage / 100)
        }
    
    def is_applicable(self, transaction_type, date):
        """Check if structure applies to transaction type and date"""
        # Check transaction_types CSV
        # Check effective_date and end_date
        pass

class CommissionCalculation(db.Model):
    __tablename__ = 'commission_calculations'
    # ... fields
    
    def to_dict(self):
        return {
            'id': self.id,
            'total_commission': float(self.total_commission),
            'brokerage_amount': float(self.brokerage_amount),
            'branch_amount': float(self.branch_amount),
            'user_amount': float(self.user_amount),
            'breakdown': self.breakdown_summary()
        }
    
    def breakdown_summary(self):
        """Formatted breakdown of commission split"""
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
    __tablename__ = 'commission_company_agreements'
    # ... fields
    
    def matches_policy(self, insurance_company_id, policy_type_id, transaction_type):
        """Check if agreement matches policy criteria"""
        pass
    
    @classmethod
    def get_rate_for(cls, insurance_company_id, policy_type_id, transaction_type, date):
        """Find applicable commission rate with priority"""
        pass

# Add more models...
```

#### Day 5: Build Commission Calculator Service

**Task 2.2: Create CommissionCalculator**
- **File:** `app/services/commission_calculator.py`
- **Estimated Time:** 4 hours

```python
from decimal import Decimal
from datetime import date, datetime
from models import (CommissionStructure, CommissionCalculation, 
                    CommissionCompanyAgreement, User, Branch, PolicyEvent)
from app.extensions import db

class CommissionCalculator:
    """
    Core commission calculation engine
    
    Responsibilities:
    1. Find applicable commission structure
    2. Lookup company-specific commission rate
    3. Calculate total commission
    4. Apply three-way split
    5. Create audit record
    """
    
    @staticmethod
    def calculate_for_policy_event(event: PolicyEvent, user_id: int = None) -> CommissionCalculation:
        """
        Main entry point for commission calculation
        
        Args:
            event: PolicyEvent that triggered calculation
            user_id: User who created the policy (agent)
            
        Returns:
            CommissionCalculation record
        """
        try:
            # 1. Get commission rate (company agreement or default)
            commission_rate = CommissionCalculator._get_commission_rate(
                event.policy.insurance_company_id,
                event.policy.line_of_business_id,
                event.transaction_type,
                event.transaction_date or date.today()
            )
            
            # 2. Calculate total commission
            total_commission = event.premium * commission_rate
            
            # 3. Find applicable commission structure
            structure = CommissionCalculator._find_structure(
                user_id=user_id,
                branch_id=event.policy.branch_id,
                transaction_type=event.transaction_type,
                effective_date=event.transaction_date or date.today()
            )
            
            # 4. Apply three-way split
            split = structure.calculate_for_premium(total_commission)
            
            # 5. Create calculation record
            calculation = CommissionCalculation(
                policy_event_id=event.id,
                policy_id=event.policy_id,
                commission_structure_id=structure.id,
                premium=event.premium,
                commission_rate=commission_rate,
                total_commission=total_commission,
                brokerage_amount=split['brokerage_amount'],
                branch_amount=split['branch_amount'],
                user_amount=split['user_amount'],
                calculated_at=datetime.utcnow(),
                calculated_by=user_id
            )
            
            db.session.add(calculation)
            db.session.flush()
            
            # Update event with user amount
            event.actual_commission = split['user_amount']
            event.commission_calculation_id = calculation.id
            
            return calculation
            
        except Exception as e:
            db.session.rollback()
            raise CommissionCalculationError(f"Failed to calculate commission: {str(e)}")
    
    @staticmethod
    def _get_commission_rate(insurance_company_id, policy_type_id, transaction_type, date):
        """
        Lookup commission rate from company agreement or default
        
        Priority:
        1. Company-specific agreement (highest priority)
        2. Policy type default commission_rate
        """
        # Try to find company agreement
        agreement = CommissionCompanyAgreement.query.filter(
            CommissionCompanyAgreement.insurance_company_id == insurance_company_id,
            CommissionCompanyAgreement.policy_type_id == policy_type_id,
            CommissionCompanyAgreement.effective_date <= date,
            (CommissionCompanyAgreement.end_date.is_(None) | 
             (CommissionCompanyAgreement.end_date >= date))
        ).filter(
            # Check if transaction_type matches (CSV field)
            CommissionCompanyAgreement.transaction_types.like(f'%{transaction_type}%')
        ).order_by(
            CommissionCompanyAgreement.priority.desc()
        ).first()
        
        if agreement:
            return agreement.commission_rate
        
        # Fallback to policy_type default
        from models import Policy_Type
        policy_type = Policy_Type.query.get(policy_type_id)
        return policy_type.commission_rate if policy_type else Decimal('0.00')
    
    @staticmethod
    def _find_structure(user_id, branch_id, transaction_type, effective_date):
        """
        Find applicable commission structure with priority
        
        Priority:
        1. User-specific structure (user_id not NULL)
        2. Branch-specific structure (branch_id not NULL)
        3. Default structure (is_default = True)
        """
        # Priority 1: User-specific
        if user_id:
            structure = CommissionStructure.query.filter(
                CommissionStructure.user_id == user_id,
                CommissionStructure.is_active == True,
                CommissionStructure.effective_date <= effective_date,
                (CommissionStructure.end_date.is_(None) | 
                 (CommissionStructure.end_date >= effective_date))
            ).filter(
                # Check transaction type if specified
                (CommissionStructure.transaction_types.is_(None) |
                 CommissionStructure.transaction_types.like(f'%{transaction_type}%'))
            ).first()
            
            if structure:
                return structure
        
        # Priority 2: Branch-specific
        if branch_id:
            branch = Branch.query.get(branch_id)
            if branch and branch.commission_structure_id:
                structure = CommissionStructure.query.get(branch.commission_structure_id)
                if structure and structure.is_active:
                    return structure
        
        # Priority 3: Default structure
        structure = CommissionStructure.query.filter(
            CommissionStructure.is_default == True,
            CommissionStructure.is_active == True
        ).first()
        
        if not structure:
            raise CommissionCalculationError("No applicable commission structure found")
        
        return structure
    
    @staticmethod
    def recalculate_for_date_range(start_date, end_date, user_id=None):
        """
        Bulk recalculation for historical events
        
        Args:
            start_date: Start of date range
            end_date: End of date range
            user_id: Optional filter to specific user
        """
        events = PolicyEvent.query.filter(
            PolicyEvent.transaction_date >= start_date,
            PolicyEvent.transaction_date <= end_date
        )
        
        if user_id:
            # Filter by user's policies
            events = events.join(Policy).filter(Policy.branch_id.in_(
                db.session.query(Branch.id).join(User).filter(User.id == user_id)
            ))
        
        results = {'success': 0, 'failed': 0, 'errors': []}
        
        for event in events:
            try:
                calc = CommissionCalculator.calculate_for_policy_event(event)
                db.session.commit()
                results['success'] += 1
            except Exception as e:
                db.session.rollback()
                results['failed'] += 1
                results['errors'].append({
                    'event_id': event.id,
                    'error': str(e)
                })
        
        return results

class CommissionCalculationError(Exception):
    """Custom exception for commission calculation errors"""
    pass
```

#### Day 6: Build Supporting Services

**Task 2.3: Create CompanyAgreementService**
- **File:** `app/services/company_agreement_service.py`
- **Estimated Time:** 2 hours

```python
class CompanyAgreementService:
    """
    Manage insurance company commission agreements
    """
    
    @staticmethod
    def create_agreement(data):
        """Create new company commission agreement"""
        pass
    
    @staticmethod
    def update_agreement(agreement_id, data):
        """Update existing agreement"""
        pass
    
    @staticmethod
    def end_agreement(agreement_id, end_date):
        """End agreement on specific date"""
        pass
    
    @staticmethod
    def find_conflicts(insurance_company_id, policy_type_id, 
                       transaction_types, effective_date, end_date):
        """Find overlapping agreements"""
        pass
```

**Task 2.4: Update PolicyEvent Logic**
- **File:** `models.py` (PolicyEvent class)
- **Estimated Time:** 1 hour

```python
# In PolicyEvent class
def calculate_commission(self):
    """
    Use new CommissionCalculator instead of hardcoded 65%
    
    This replaces the old paid_commission() method
    """
    from app.services.commission_calculator import CommissionCalculator
    
    # Find the user who created this policy
    user_id = None  # TODO: Get from policy or event context
    
    calc = CommissionCalculator.calculate_for_policy_event(self, user_id)
    return calc
```

#### Day 7-8: Unit Tests

**Task 2.5: Write Service Tests**
- **File:** `tests/test_commission_calculator.py`
- **Estimated Time:** 6 hours

```python
import pytest
from decimal import Decimal
from datetime import date, timedelta
from app.services.commission_calculator import CommissionCalculator
from models import CommissionStructure, PolicyEvent, Policy

class TestCommissionCalculator:
    
    def test_basic_calculation(self, db_session):
        """Test basic 10/25/65 split"""
        # Create structure
        structure = CommissionStructure(
            name="Test Structure",
            code="TEST",
            brokerage_percentage=Decimal('10.00'),
            branch_percentage=Decimal('25.00'),
            user_percentage=Decimal('65.00'),
            is_active=True,
            is_default=True
        )
        db_session.add(structure)
        db_session.commit()
        
        # Create policy event
        event = PolicyEvent(
            premium=Decimal('2000.00'),
            commission_rate=Decimal('0.125'),
            transaction_type='NBS'
        )
        
        # Calculate
        calc = CommissionCalculator.calculate_for_policy_event(event)
        
        # Verify
        assert calc.total_commission == Decimal('250.00')
        assert calc.brokerage_amount == Decimal('25.00')
        assert calc.branch_amount == Decimal('62.50')
        assert calc.user_amount == Decimal('162.50')
    
    def test_user_specific_structure(self, db_session):
        """Test user-specific structure takes priority"""
        pass
    
    def test_company_agreement_override(self, db_session):
        """Test company agreement overrides default rate"""
        pass
    
    def test_transaction_type_filtering(self, db_session):
        """Test different structures for NBS vs RWL"""
        pass
    
    def test_effective_date_filtering(self, db_session):
        """Test structure selection based on dates"""
        pass
    
    # Add 20+ more tests...
```

---

### Phase 3: Backend APIs

#### Day 9: Organization Management APIs

**Task 3.1: Create Organization Endpoints**
- **File:** `app/api/organization.py`
- **Estimated Time:** 4 hours

```python
from flask import jsonify, request
from apifairy import authenticate, body, response
from app.extensions import db
from . import api_bp
from .schemas_organization import (BrokerageSchema, BranchSchema, 
                                   UserBranchAccessSchema)
from app.api.user_management import require_admin
from models import Brokerage, Branch, UserBranchAccess
from app.utils.audit import create_audit_log

brokerage_schema = BrokerageSchema()
brokerages_schema = BrokerageSchema(many=True)
branch_schema = BranchSchema()
branches_schema = BranchSchema(many=True)

# ============================================================================
# Brokerage Management
# ============================================================================

@api_bp.route('/brokerages', methods=['POST'])
@authenticate
@body(brokerage_schema)
@response(brokerage_schema, 201)
def create_brokerage(data):
    """
    Create new brokerage (admin only)
    """
    require_admin()
    
    brokerage = Brokerage(**data)
    db.session.add(brokerage)
    db.session.commit()
    
    create_audit_log(
        db=db,
        operation='create',
        entity_type='brokerage',
        entity_id=brokerage.id,
        changes=data,
        note=f'Created brokerage: {brokerage.name}'
    )
    
    return brokerage

@api_bp.route('/brokerages', methods=['GET'])
@authenticate
@response(brokerages_schema)
def list_brokerages():
    """List all brokerages"""
    require_admin()
    brokerages = Brokerage.query.filter_by(is_active=True).all()
    return brokerages

@api_bp.route('/brokerages/<int:id>', methods=['GET'])
@authenticate
@response(brokerage_schema)
def get_brokerage(id):
    """Get brokerage details"""
    require_admin()
    brokerage = Brokerage.query.get_or_404(id)
    return brokerage

@api_bp.route('/brokerages/<int:id>', methods=['PUT'])
@authenticate
@body(brokerage_schema)
@response(brokerage_schema)
def update_brokerage(id, data):
    """Update brokerage"""
    require_admin()
    
    brokerage = Brokerage.query.get_or_404(id)
    
    for key, value in data.items():
        setattr(brokerage, key, value)
    
    db.session.commit()
    
    create_audit_log(
        db=db,
        operation='update',
        entity_type='brokerage',
        entity_id=brokerage.id,
        changes=data,
        note=f'Updated brokerage: {brokerage.name}'
    )
    
    return brokerage

# ============================================================================
# Branch Management
# ============================================================================

@api_bp.route('/branches', methods=['POST'])
@authenticate
@body(branch_schema)
@response(branch_schema, 201)
def create_branch(data):
    """Create new branch"""
    require_admin()
    # TODO: Allow branch managers to create sub-branches
    
    branch = Branch(**data)
    db.session.add(branch)
    db.session.commit()
    
    create_audit_log(
        db=db,
        operation='create',
        entity_type='branch',
        entity_id=branch.id,
        changes=data,
        note=f'Created branch: {branch.name}'
    )
    
    return branch

@api_bp.route('/branches', methods=['GET'])
@authenticate
@response(branches_schema)
def list_branches():
    """
    List branches
    
    Query params:
    - brokerage_id: Filter by brokerage
    - is_active: Filter by active status
    
    Returns only branches user has access to
    """
    from flask import g
    user = g.current_user
    
    query = Branch.query
    
    # Filter by user access
    if not user.can_view_all_clients:
        # User can only see their own branches
        accessible_ids = user.accessible_branch_ids or []
        if user.branch_id:
            accessible_ids.append(user.branch_id)
        query = query.filter(Branch.id.in_(accessible_ids))
    
    # Apply filters
    if request.args.get('brokerage_id'):
        query = query.filter_by(brokerage_id=request.args.get('brokerage_id'))
    
    if request.args.get('is_active'):
        query = query.filter_by(is_active=request.args.get('is_active') == 'true')
    
    branches = query.all()
    return branches

@api_bp.route('/branches/<int:id>/users', methods=['GET'])
@authenticate
def get_branch_users(id):
    """List users in branch"""
    branch = Branch.query.get_or_404(id)
    
    # Check access
    # TODO: Verify user has access to this branch
    
    users = branch.users.filter_by(active=True).all()
    
    return jsonify([{
        'id': u.id,
        'email': u.email,
        'username': u.username,
        'user_level': u.user_level
    } for u in users])

@api_bp.route('/branches/<int:id>/performance', methods=['GET'])
@authenticate
def get_branch_performance(id):
    """
    Get branch performance metrics
    
    Query params:
    - start_date: Date
    - end_date: Date
    """
    branch = Branch.query.get_or_404(id)
    
    # TODO: Check access
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    metrics = branch.performance_metrics(start_date, end_date)
    
    return jsonify(metrics)

# Add 5 more endpoints...
```

#### Day 10: Commission Structure APIs

**Task 3.2: Create Commission Structure Endpoints**
- **File:** `app/api/commissions.py`
- **Estimated Time:** 4 hours

```python
from flask import jsonify, request
from flask import g
from apifairy import authenticate, body, response
from app.extensions import db
from . import api_bp
from .schemas_commissions import (CommissionStructureSchema, 
                                  CommissionCalculationSchema)
from app.api.user_management import require_admin
from models import CommissionStructure, CommissionCalculation
from app.services.commission_calculator import CommissionCalculator

structure_schema = CommissionStructureSchema()
structures_schema = CommissionStructureSchema(many=True)
calculation_schema = CommissionCalculationSchema()
calculations_schema = CommissionCalculationSchema(many=True)

# ============================================================================
# Commission Structures
# ============================================================================

@api_bp.route('/commission-structures', methods=['POST'])
@authenticate
@body(structure_schema)
@response(structure_schema, 201)
def create_commission_structure(data):
    """Create new commission structure (admin only)"""
    require_admin()
    
    # Validate percentages sum to 100
    total = (data.get('brokerage_percentage', 0) + 
             data.get('branch_percentage', 0) + 
             data.get('user_percentage', 0))
    
    if total != 100:
        return jsonify({'error': 'Percentages must sum to 100%'}), 400
    
    structure = CommissionStructure(**data)
    db.session.add(structure)
    db.session.commit()
    
    return structure

@api_bp.route('/commission-structures', methods=['GET'])
@authenticate
@response(structures_schema)
def list_commission_structures():
    """
    List commission structures
    
    Query params:
    - is_active: Filter by active status
    - user_id: Filter by user-specific structures
    - branch_id: Filter by branch-specific structures
    - transaction_type: Filter by transaction type
    """
    query = CommissionStructure.query
    
    # Apply filters
    if request.args.get('is_active'):
        query = query.filter_by(is_active=request.args.get('is_active') == 'true')
    
    if request.args.get('user_id'):
        query = query.filter_by(user_id=request.args.get('user_id'))
    
    if request.args.get('branch_id'):
        query = query.filter_by(branch_id=request.args.get('branch_id'))
    
    if request.args.get('transaction_type'):
        tx_type = request.args.get('transaction_type')
        query = query.filter(
            (CommissionStructure.transaction_types.is_(None) |
             CommissionStructure.transaction_types.like(f'%{tx_type}%'))
        )
    
    structures = query.all()
    return structures

@api_bp.route('/commission-structures/<int:id>', methods=['GET'])
@authenticate
@response(structure_schema)
def get_commission_structure(id):
    """Get commission structure details"""
    structure = CommissionStructure.query.get_or_404(id)
    return structure

@api_bp.route('/commission-structures/<int:id>', methods=['PUT'])
@authenticate
@body(structure_schema)
@response(structure_schema)
def update_commission_structure(id, data):
    """Update commission structure (admin only)"""
    require_admin()
    
    structure = CommissionStructure.query.get_or_404(id)
    
    # Validate percentages if being updated
    if any(k in data for k in ['brokerage_percentage', 'branch_percentage', 'user_percentage']):
        total = (data.get('brokerage_percentage', structure.brokerage_percentage) +
                 data.get('branch_percentage', structure.branch_percentage) +
                 data.get('user_percentage', structure.user_percentage))
        
        if total != 100:
            return jsonify({'error': 'Percentages must sum to 100%'}), 400
    
    for key, value in data.items():
        setattr(structure, key, value)
    
    db.session.commit()
    return structure

# ============================================================================
# Commission Calculations
# ============================================================================

@api_bp.route('/commission-calculations', methods=['GET'])
@authenticate
@response(calculations_schema)
def list_commission_calculations():
    """
    List commission calculations (paginated)
    
    Query params:
    - page: Page number
    - per_page: Items per page
    - start_date: Filter by date range
    - end_date: Filter by date range
    - user_id: Filter by user
    - branch_id: Filter by branch
    """
    from app.utils.pagination import paginate
    
    query = CommissionCalculation.query
    
    # Apply filters
    if request.args.get('start_date'):
        query = query.filter(CommissionCalculation.calculated_at >= request.args.get('start_date'))
    
    if request.args.get('end_date'):
        query = query.filter(CommissionCalculation.calculated_at <= request.args.get('end_date'))
    
    # TODO: Add user and branch filters via joins
    
    # Order by date descending
    query = query.order_by(CommissionCalculation.calculated_at.desc())
    
    # Paginate
    result = paginate(query)
    
    return jsonify({
        'data': calculations_schema.dump(result.items),
        'pagination': result.to_dict()
    })

@api_bp.route('/commission-calculations/recalculate', methods=['POST'])
@authenticate
def recalculate_commissions():
    """
    Trigger bulk recalculation
    
    Body:
    {
        "start_date": "2026-01-01",
        "end_date": "2026-01-31",
        "user_id": 123  // optional
    }
    """
    require_admin()
    
    data = request.get_json()
    
    results = CommissionCalculator.recalculate_for_date_range(
        start_date=data.get('start_date'),
        end_date=data.get('end_date'),
        user_id=data.get('user_id')
    )
    
    return jsonify(results)

# Add 10 more endpoints...
```

#### Day 11-12: Additional APIs

**Task 3.3: Company Agreement APIs**
- **File:** `app/api/commissions.py` (continued)
- **Estimated Time:** 3 hours

**Task 3.4: Enhanced User APIs**
- **File:** `app/api/user_management.py` (extend)
- **Estimated Time:** 2 hours

**Task 3.5: Create Marshmallow Schemas**
- **File:** `app/api/schemas_organization.py`
- **File:** `app/api/schemas_commissions.py`
- **Estimated Time:** 3 hours

**Task 3.6: API Documentation**
- **File:** `docs/API_DOCUMENTATION.md`
- **Estimated Time:** 2 hours

**Task 3.7: Integration Tests**
- **File:** `tests/test_organization_api.py`
- **File:** `tests/test_commissions_api.py`
- **Estimated Time:** 4 hours

---

### Phase 4: Frontend Components

#### Day 13: Organizational Management UI

**Task 4.1: Create Branch Management Page**
- **File:** `frontend-new/src/views/pages/admin/BranchManagement.vue`
- **Estimated Time:** 4 hours

```vue
<template>
  <div>
    <VCard>
      <VCardTitle class="d-flex justify-space-between align-center">
        <span>Branch Management</span>
        <VBtn color="primary" @click="showCreateDialog = true">
          <VIcon start>ri-add-line</VIcon>
          Add Branch
        </VBtn>
      </VCardTitle>
      
      <VCardText>
        <!-- Search and filters -->
        <VRow>
          <VCol cols="12" md="4">
            <VTextField
              v-model="search"
              label="Search branches"
              prepend-inner-icon="ri-search-line"
              density="compact"
            />
          </VCol>
          <VCol cols="12" md="3">
            <VSelect
              v-model="filterBrokerage"
              label="Brokerage"
              :items="brokerages"
              item-title="name"
              item-value="id"
              density="compact"
              clearable
            />
          </VCol>
          <VCol cols="12" md="3">
            <VSelect
              v-model="filterActive"
              label="Status"
              :items="[
                { title: 'Active', value: true },
                { title: 'Inactive', value: false }
              ]"
              density="compact"
              clearable
            />
          </VCol>
        </VRow>
        
        <!-- Branches table -->
        <VDataTable
          :headers="headers"
          :items="filteredBranches"
          :loading="loading"
          density="comfortable"
        >
          <template #item.is_active="{ item }">
            <VChip
              :color="item.is_active ? 'success' : 'error'"
              size="small"
            >
              {{ item.is_active ? 'Active' : 'Inactive' }}
            </VChip>
          </template>
          
          <template #item.manager="{ item }">
            {{ item.manager?.username || '—' }}
          </template>
          
          <template #item.users_count="{ item }">
            <VChip size="small" variant="tonal">
              {{ item.users_count }} users
            </VChip>
          </template>
          
          <template #item.actions="{ item }">
            <VBtn
              icon
              size="small"
              variant="text"
              @click="editBranch(item)"
            >
              <VIcon>ri-edit-line</VIcon>
            </VBtn>
            <VBtn
              icon
              size="small"
              variant="text"
              @click="viewPerformance(item)"
            >
              <VIcon>ri-line-chart-line</VIcon>
            </VBtn>
          </template>
        </VDataTable>
      </VCardText>
    </VCard>
    
    <!-- Create/Edit Dialog -->
    <BranchDialog
      v-model="showCreateDialog"
      :branch="editingBranch"
      @saved="handleBranchSaved"
    />
    
    <!-- Performance Dialog -->
    <BranchPerformanceDialog
      v-model="showPerformanceDialog"
      :branch="selectedBranch"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import type { Ref, ComputedRef } from 'vue'
import { organizationApi } from '@/services/api'

// Component code...
</script>
```

**Task 4.2: Create Branch Dialog Component**
- **File:** `frontend-new/src/components/BranchDialog.vue`
- **Estimated Time:** 2 hours

#### Day 14: Commission Structure Management UI

**Task 4.3: Create Commission Structure Designer**
- **File:** `frontend-new/src/views/pages/admin/CommissionManagement.vue`
- **Estimated Time:** 4 hours

```vue
<template>
  <div>
    <VCard>
      <VCardTitle>Commission Structures</VCardTitle>
      
      <VCardText>
        <!-- Structure list -->
        <VDataTable
          :headers="structureHeaders"
          :items="structures"
          :loading="loading"
        >
          <template #item.split="{ item }">
            <div class="d-flex gap-2">
              <VChip size="small" color="primary">
                Brokerage: {{ item.brokerage_percentage }}%
              </VChip>
              <VChip size="small" color="success">
                Branch: {{ item.branch_percentage }}%
              </VChip>
              <VChip size="small" color="info">
                Agent: {{ item.user_percentage }}%
              </VChip>
            </div>
          </template>
          
          <template #item.transaction_types="{ item }">
            {{ item.transaction_types || 'All Types' }}
          </template>
          
          <template #item.actions="{ item }">
            <VBtn
              icon
              size="small"
              variant="text"
              @click="editStructure(item)"
            >
              <VIcon>ri-edit-line</VIcon>
            </VBtn>
          </template>
        </VDataTable>
      </VCardText>
    </VCard>
    
    <!-- Structure Editor Dialog -->
    <CommissionStructureDialog
      v-model="showEditor"
      :structure="editingStructure"
      @saved="handleStructureSaved"
    />
  </div>
</template>
```

**Task 4.4: Create Commission Structure Editor**
- **File:** `frontend-new/src/components/CommissionStructureDialog.vue`
- **Estimated Time:** 3 hours

```vue
<template>
  <VDialog v-model="localValue" max-width="600" persistent>
    <VCard>
      <VCardTitle>
        {{ structure ? 'Edit' : 'Create' }} Commission Structure
      </VCardTitle>
      
      <VCardText>
        <VForm v-model="valid">
          <VRow>
            <VCol cols="12">
              <VTextField
                v-model="form.name"
                label="Structure Name *"
                :rules="[rules.required]"
              />
            </VCol>
            
            <VCol cols="12">
              <VTextField
                v-model="form.code"
                label="Code *"
                :rules="[rules.required]"
              />
            </VCol>
            
            <VCol cols="12">
              <VTextarea
                v-model="form.description"
                label="Description"
                rows="2"
              />
            </VCol>
            
            <!-- Three-way split -->
            <VCol cols="12">
              <div class="text-h6 mb-2">Commission Split</div>
              <VAlert type="info" variant="tonal" class="mb-4">
                All percentages must sum to 100%
              </VAlert>
            </VCol>
            
            <VCol cols="12" md="4">
              <VTextField
                v-model.number="form.brokerage_percentage"
                label="Brokerage %"
                type="number"
                :rules="[rules.required, rules.percentage]"
                @update:model-value="calculateTotal"
              />
            </VCol>
            
            <VCol cols="12" md="4">
              <VTextField
                v-model.number="form.branch_percentage"
                label="Branch %"
                type="number"
                :rules="[rules.required, rules.percentage]"
                @update:model-value="calculateTotal"
              />
            </VCol>
            
            <VCol cols="12" md="4">
              <VTextField
                v-model.number="form.user_percentage"
                label="Agent %"
                type="number"
                :rules="[rules.required, rules.percentage]"
                @update:model-value="calculateTotal"
              />
            </VCol>
            
            <!-- Total validation -->
            <VCol cols="12">
              <VAlert
                :type="percentageTotal === 100 ? 'success' : 'error'"
                variant="tonal"
              >
                Total: {{ percentageTotal }}%
              </VAlert>
            </VCol>
            
            <!-- Example calculation -->
            <VCol cols="12">
              <div class="text-subtitle-2 mb-2">Example ($2,000 @ 12.5%)</div>
              <VCard variant="tonal">
                <VCardText>
                  <div><strong>Total Commission:</strong> $250.00</div>
                  <div><strong>Brokerage:</strong> ${{ exampleSplit.brokerage }}</div>
                  <div><strong>Branch:</strong> ${{ exampleSplit.branch }}</div>
                  <div><strong>Agent:</strong> ${{ exampleSplit.agent }}</div>
                </VCardText>
              </VCard>
            </VCol>
            
            <!-- Transaction types -->
            <VCol cols="12">
              <VSelect
                v-model="form.transaction_types"
                label="Transaction Types (leave empty for all)"
                :items="transactionTypes"
                multiple
                chips
              />
            </VCol>
            
            <!-- Effective dates -->
            <VCol cols="12" md="6">
              <VTextField
                v-model="form.effective_date"
                label="Effective Date"
                type="date"
              />
            </VCol>
            
            <VCol cols="12" md="6">
              <VTextField
                v-model="form.end_date"
                label="End Date (optional)"
                type="date"
              />
            </VCol>
          </VRow>
        </VForm>
      </VCardText>
      
      <VCardActions>
        <VSpacer />
        <VBtn variant="text" @click="localValue = false">Cancel</VBtn>
        <VBtn
          color="primary"
          :disabled="!valid || percentageTotal !== 100"
          :loading="saving"
          @click="save"
        >
          Save
        </VBtn>
      </VCardActions>
    </VCard>
  </VDialog>
</template>

<script setup lang="ts">
// Component logic with real-time validation
</script>
```

#### Day 15-16: Additional Frontend Components

**Task 4.5: Company Agreement Manager**
- **File:** `frontend-new/src/views/pages/admin/CompanyAgreements.vue`
- **Estimated Time:** 3 hours

**Task 4.6: Commission Calculation Viewer**
- **File:** `frontend-new/src/components/CommissionCalculationViewer.vue`
- **Estimated Time:** 2 hours

**Task 4.7: User Management Enhancements**
- **File:** Extend `frontend-new/src/views/pages/admin/UserManagement.vue`
- **Estimated Time:** 3 hours

**Task 4.8: Dashboard Enhancements**
- **File:** Extend `frontend-new/src/views/pages/dashboard.vue`
- **Estimated Time:** 2 hours

**Task 4.9: API Service Layer**
- **File:** `frontend-new/src/services/organizationApi.ts`
- **File:** `frontend-new/src/services/commissionsApi.ts`
- **Estimated Time:** 2 hours

**Task 4.10: TypeScript Types**
- **File:** `frontend-new/src/types/organization.ts`
- **File:** `frontend-new/src/types/commissions.ts`
- **Estimated Time:** 1 hour

**Task 4.11: Component Tests**
- **Estimated Time:** 3 hours

---

### Phase 5: Migration & Testing

#### Day 17: Data Migration

**Task 5.1: Historical Commission Migration**
- **File:** `scripts/database/migrate_commission_history.py`
- **Estimated Time:** 3 hours

```python
"""
Migrate existing PolicyEvent commissions to new system

Strategy:
1. Get all PolicyEvents with actual_commission or premium + commission_rate
2. For each event:
   - Use default "Standard 10/25/65" structure
   - Calculate splits retroactively
   - Create CommissionCalculation record
   - Link event to calculation
   - Preserve actual_commission in user_amount if it was explicitly set
"""
from models import PolicyEvent, CommissionStructure, CommissionCalculation, Policy
from app.extensions import db
from decimal import Decimal
from datetime import datetime

def migrate_historical_commissions():
    print("=== Historical Commission Migration ===")
    
    # Get default structure
    default_structure = CommissionStructure.query.filter_by(
        code="STD_10_25_65",
        is_default=True
    ).first()
    
    if not default_structure:
        print("ERROR: Default commission structure not found!")
        print("Run seed_default_organization.py first")
        return
    
    # Get all events
    events = PolicyEvent.query.all()
    print(f"Found {len(events)} policy events to migrate")
    
    migrated = 0
    skipped = 0
    errors = 0
    
    for event in events:
        try:
            # Skip if already has calculation
            if event.commission_calculation_id:
                skipped += 1
                continue
            
            # Calculate commission
            if event.actual_commission:
                # Use explicit value
                total_commission = event.actual_commission / Decimal('0.65')  # Reverse 65%
            elif event.premium and event.commission_rate:
                total_commission = event.premium * event.commission_rate
            else:
                skipped += 1
                continue
            
            # Apply splits
            split = default_structure.calculate_for_premium(total_commission)
            
            # Create calculation record
            calculation = CommissionCalculation(
                policy_event_id=event.id,
                policy_id=event.policy_id,
                commission_structure_id=default_structure.id,
                premium=event.premium or Decimal('0'),
                commission_rate=event.commission_rate or Decimal('0'),
                total_commission=total_commission,
                brokerage_amount=split['brokerage_amount'],
                branch_amount=split['branch_amount'],
                user_amount=split['user_amount'],
                calculated_at=event.transaction_date or datetime.utcnow(),
                calculated_by=None,
                notes="Migrated from existing commission data"
            )
            
            db.session.add(calculation)
            db.session.flush()
            
            # Link event
            event.commission_calculation_id = calculation.id
            
            migrated += 1
            
            if migrated % 100 == 0:
                print(f"Migrated {migrated} events...")
                db.session.commit()
        
        except Exception as e:
            print(f"Error migrating event {event.id}: {str(e)}")
            errors += 1
            db.session.rollback()
    
    db.session.commit()
    
    print(f"\n=== Migration Complete ===")
    print(f"Migrated: {migrated}")
    print(f"Skipped: {skipped}")
    print(f"Errors: {errors}")

if __name__ == '__main__':
    from run import app
    with app.app_context():
        migrate_historical_commissions()
```

**Task 5.2: User Assignment to Branches**
- **File:** `scripts/database/assign_users_to_branches.py`
- **Estimated Time:** 1 hour

#### Day 18-19: Testing

**Task 5.3: End-to-End Tests**
- **Estimated Time:** 6 hours
- Test complete user flow from policy creation to commission calculation
- Test structure priority (user > branch > default)
- Test company agreement overrides
- Test transaction type filtering
- Test percentage validation

**Task 5.4: Performance Testing**
- **Estimated Time:** 3 hours
- Test calculation speed with 1000+ events
- Test dashboard query performance
- Optimize slow queries

**Task 5.5: User Acceptance Testing**
- **Estimated Time:** 4 hours
- Create test scenarios document
- Walk through with stakeholders
- Collect feedback
- Make adjustments

#### Day 20: Documentation & Deployment

**Task 5.6: User Documentation**
- **File:** `docs/USER_GUIDE_COMMISSION_SYSTEM.md`
- **Estimated Time:** 3 hours

**Task 5.7: Admin Documentation**
- **File:** `docs/ADMIN_GUIDE_COMMISSION_SYSTEM.md`
- **Estimated Time:** 2 hours

**Task 5.8: Production Deployment**
- **Estimated Time:** 3 hours
- Backup database
- Run migrations
- Run seed script
- Run historical migration
- Verify data
- Deploy frontend
- Monitor for errors

---

## Testing Strategy

### Unit Tests
- [ ] CommissionCalculator service (20+ tests)
- [ ] CommissionStructure model methods
- [ ] CompanyAgreementService
- [ ] Percentage validation
- [ ] Date range filtering
- [ ] Structure priority logic

### Integration Tests
- [ ] Organization API endpoints
- [ ] Commission structure API endpoints
- [ ] Commission calculation API endpoints
- [ ] Company agreement API endpoints
- [ ] User API enhancements

### E2E Tests
- [ ] Create policy → commission calculated automatically
- [ ] Edit structure → existing calculations unaffected
- [ ] Add company agreement → new policies use agreement rate
- [ ] User-specific structure → takes priority
- [ ] Transaction type filtering works correctly

### Performance Tests
- [ ] 1000 commission calculations < 10 seconds
- [ ] Dashboard commission summary < 2 seconds
- [ ] Branch performance query < 1 second
- [ ] Commission history pagination < 500ms

---

## Migration Plan

### Pre-Migration Checklist
- [ ] Full database backup
- [ ] Test migrations on copy of production database
- [ ] Verify all foreign key constraints
- [ ] Document rollback procedure
- [ ] Schedule maintenance window
- [ ] Notify users of downtime

### Migration Steps

**Step 1: Database Preparation (30 min)**
1. Backup production database
2. Run migrations to create tables
3. Add indexes
4. Verify schema

**Step 2: Seed Default Data (15 min)**
1. Create default brokerage
2. Create default branch
3. Create default commission structure
4. Verify data

**Step 3: User Assignment (30 min)**
1. Run user assignment script
2. Verify all users have brokerage_id and branch_id
3. Verify default commission structure assigned

**Step 4: Historical Migration (2-4 hours)**
1. Run commission history migration
2. Monitor progress
3. Verify calculation totals match old system
4. Spot-check 50+ random calculations

**Step 5: Validation (1 hour)**
1. Test policy creation creates calculation
2. Test dashboard displays correctly
3. Test commission structure management
4. Test branch management
5. Run automated test suite

**Step 6: Deploy Frontend (30 min)**
1. Build frontend with new features
2. Deploy to production
3. Clear browser caches
4. Test UI functionality

**Step 7: Monitor (24 hours)**
1. Watch error logs
2. Monitor database performance
3. Track user feedback
4. Fix critical issues immediately

---

## Rollback Plan

### Scenario 1: Migration Fails
**Action:** Restore database from backup
**Steps:**
1. Stop application
2. Restore database from pre-migration backup
3. Restart application with old code
4. Investigate failure
5. Fix issues and retry

### Scenario 2: Calculation Errors Discovered
**Action:** Disable new system, use old logic
**Steps:**
1. Add feature flag to disable new commission calculator
2. Revert PolicyEvent to use old paid_commission() method
3. Investigate and fix calculation errors
4. Re-enable new system after fix

### Scenario 3: Performance Issues
**Action:** Add indexes, optimize queries
**Steps:**
1. Identify slow queries
2. Add missing indexes
3. Optimize calculation logic
4. Consider caching if needed

### Scenario 4: User Confusion
**Action:** Enhanced documentation and training
**Steps:**
1. Create video tutorials
2. Add in-app help tooltips
3. Provide one-on-one training
4. Gather feedback for UX improvements

---

## Success Criteria

### Functional
- [ ] All commission calculations match expected amounts
- [ ] Users can create and manage commission structures
- [ ] Branch managers can view their branch performance
- [ ] Company agreements override default rates correctly
- [ ] Transaction type filtering works as expected
- [ ] Historical commissions migrated accurately

### Performance
- [ ] Commission calculation < 100ms per event
- [ ] Dashboard loads < 2 seconds
- [ ] No noticeable slowdown from old system

### User Experience
- [ ] Intuitive UI for structure management
- [ ] Clear error messages
- [ ] Helpful documentation
- [ ] Positive user feedback

### Data Integrity
- [ ] All percentages sum to 100%
- [ ] No orphaned records
- [ ] Foreign keys valid
- [ ] Audit trail complete

---

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Migration data loss | Low | High | Full backup before migration, test on copy first |
| Calculation errors | Medium | High | Extensive testing, comparison with old system |
| Performance degradation | Low | Medium | Performance tests, add indexes, optimize queries |
| User confusion | High | Low | Training, documentation, in-app help |
| Frontend bugs | Medium | Medium | Component testing, E2E tests, gradual rollout |
| API issues | Low | High | Integration tests, error handling, monitoring |

---

## Timeline Summary

| Phase | Duration | Tasks | Status |
|-------|----------|-------|--------|
| Phase 1: Database | 3 days | Migrations, schema, seed data | Not Started |
| Phase 2: Backend Services | 5 days | Models, calculator, tests | Not Started |
| Phase 3: Backend APIs | 4 days | REST endpoints, schemas, docs | Not Started |
| Phase 4: Frontend | 4 days | Components, pages, types | Not Started |
| Phase 5: Migration | 4 days | Data migration, testing, deploy | Not Started |
| **Total** | **20 days** | **100+ tasks** | **Not Started** |

---

## Resource Requirements

### Development Team
- Backend Developer (full-time, 20 days)
- Frontend Developer (full-time, 15 days)
- QA Engineer (part-time, 10 days)
- Technical Writer (part-time, 3 days)

### Infrastructure
- Staging environment for testing
- Production database backup storage
- Additional monitoring tools

### External
- Stakeholder review sessions (3 × 1 hour)
- User training sessions (2 × 2 hours)

---

## Post-Implementation

### Week 1 After Launch
- [ ] Monitor error logs daily
- [ ] Track user feedback
- [ ] Fix critical bugs immediately
- [ ] Adjust documentation based on questions

### Week 2-4 After Launch
- [ ] Analyze performance metrics
- [ ] Gather user satisfaction data
- [ ] Plan UX improvements
- [ ] Optimize slow queries

### Month 2-3 After Launch
- [ ] Add advanced features based on feedback
- [ ] Improve reporting capabilities
- [ ] Enhance mobile experience
- [ ] Plan for multi-currency support (future)

---

**Document Version:** 1.0  
**Last Updated:** February 17, 2026  
**Status:** Planning Phase  
**Next Review:** Start of Phase 1

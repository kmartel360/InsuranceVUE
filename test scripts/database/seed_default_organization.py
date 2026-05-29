"""
Seed default organizational structure

Creates:
- Default brokerage
- Default branch (Main Office)
- Default commission structure (10/25/65 split)
- Assigns all existing users to default branch

Run this AFTER running the three migrations.

Usage:
    python scripts/database/seed_default_organization.py
"""
import sys
import os
from datetime import date, datetime
from decimal import Decimal

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from app.extensions import db
from models import Brokerage, Branch, CommissionStructure, User


def seed_default_organization():
    """Create default organizational structure"""
    
    print("\n" + "="*80)
    print("SEEDING DEFAULT ORGANIZATIONAL STRUCTURE")
    print("="*80 + "\n")
    
    # Check if already seeded
    existing_brokerage = Brokerage.query.first()
    if existing_brokerage:
        print("WARNING: Brokerage already exists!")
        print(f"   Found: {existing_brokerage.name} (ID: {existing_brokerage.id})")
        response = input("\nContinue anyway? This will create additional records. (yes/no): ")
        if response.lower() != 'yes':
            print("X Aborted by user")
            return False
    
    try:
        # ==================================================================
        # STEP 1: Create Default Brokerage
        # ==================================================================
        print("STEP 1: Creating default brokerage...")
        
        brokerage = Brokerage(
            name="Default Brokerage",
            legal_name="Default Brokerage Inc.",
            country="CA",
            is_active=True,
            settings={},
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        db.session.add(brokerage)
        db.session.flush()
        
        print(f"   OK Created brokerage: {brokerage.name} (ID: {brokerage.id})")
        
        # ==================================================================
        # STEP 2: Create Default Branch
        # ==================================================================
        print("\nSTEP 2: Creating default branch...")
        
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
        
        print(f"   OK Created branch: {branch.name} (Code: {branch.office_code}, ID: {branch.id})")
        
        # ==================================================================
        # STEP 3: Create Default Commission Structure
        # ==================================================================
        print("\nSTEP 3: Creating default commission structure...")
        
        default_structure = CommissionStructure(
            name="Standard 10/25/65",
            code="STD_10_25_65",
            description="Standard commission split: 10% brokerage, 25% branch, 65% agent",
            brokerage_percentage=Decimal('10.00'),
            branch_percentage=Decimal('25.00'),
            user_percentage=Decimal('65.00'),
            is_active=True,
            is_default=True,
            effective_date=date.today(),
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        db.session.add(default_structure)
        db.session.flush()
        
        print(f"   OK Created structure: {default_structure.name} (Code: {default_structure.code}, ID: {default_structure.id})")
        print(f"      Brokerage: {default_structure.brokerage_percentage}%")
        print(f"      Branch:    {default_structure.branch_percentage}%")
        print(f"      Agent:     {default_structure.user_percentage}%")
        
        # ==================================================================
        # STEP 4: Link Structures
        # ==================================================================
        print("\nSTEP 4: Linking structures...")
        
        brokerage.default_commission_structure_id = default_structure.id
        branch.commission_structure_id = default_structure.id
        
        print("   OK Linked brokerage -> default commission structure")
        print("   OK Linked branch -> default commission structure")
        
        # ==================================================================
        # STEP 5: Assign Existing Users
        # ==================================================================
        print("\nSTEP 5: Assigning existing users to default branch...")
        
        users = User.query.all()
        
        if not users:
            print("   INFO No users found in database")
        else:
            for user in users:
                user.brokerage_id = brokerage.id
                user.branch_id = branch.id
                user.default_commission_structure_id = default_structure.id
                
                # Set user level based on is_admin
                if hasattr(user, 'is_admin') and user.is_admin:
                    user.user_level = 'corporate'
                else:
                    user.user_level = 'agent'
            
            print(f"   OK Assigned {len(users)} users to branch")
            
            # Show sample assignments
            if len(users) <= 5:
                for user in users:
                    print(f"      - {user.username or user.email} -> {user.user_level}")
            else:
                print(f"      - First 3 users:")
                for user in users[:3]:
                    print(f"        {user.username or user.email} -> {user.user_level}")
                print(f"      ... and {len(users) - 3} more")
        
        # ==================================================================
        # STEP 6: Commit All Changes
        # ==================================================================
        print("\nSTEP 6: Committing changes to database...")
        
        db.session.commit()
        
        print("   OK All changes committed successfully!")
        
        # ==================================================================
        # SUMMARY
        # ==================================================================
        print("\n" + "="*80)
        print("SUCCESS - SEED COMPLETE")
        print("="*80)
        print(f"\nCreated:")
        print(f"  * Brokerage:   {brokerage.name} (ID: {brokerage.id})")
        print(f"  * Branch:      {branch.name} (ID: {branch.id}, Code: {branch.office_code})")
        print(f"  * Structure:   {default_structure.name} (ID: {default_structure.id})")
        print(f"  * Users:       {len(users)} assigned")
        
        print(f"\nCommission Structure Details:")
        print(f"  Code:         {default_structure.code}")
        print(f"  Brokerage:    {default_structure.brokerage_percentage}%")
        print(f"  Branch:       {default_structure.branch_percentage}%")
        print(f"  Agent:        {default_structure.user_percentage}%")
        print(f"  Total:        {default_structure.brokerage_percentage + default_structure.branch_percentage + default_structure.user_percentage}%")
        
        print(f"\nNext Steps:")
        print(f"  1. Run historical commission migration:")
        print(f"     python scripts/database/migrate_commission_history.py")
        print(f"  2. Verify data in admin UI")
        print(f"  3. Create additional branches/structures as needed")
        print()
        
        return True
        
    except Exception as e:
        db.session.rollback()
        print(f"\nERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == '__main__':
    # Import Flask app for context
    from run import app
    
    with app.app_context():
        success = seed_default_organization()
        sys.exit(0 if success else 1)

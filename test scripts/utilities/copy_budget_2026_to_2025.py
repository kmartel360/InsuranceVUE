"""
Script to copy budget items from 2026 to 2025.
Run this script to duplicate all budget entries from year 2026 to year 2025.
"""

from app.extensions import db
import models
from datetime import date


def copy_budget_year(from_year, to_year, user_id=None):
    """
    Copy budget items from one year to another.
    
    Args:
        from_year: Source year (e.g., 2026)
        to_year: Target year (e.g., 2025)
        user_id: Optional - specific user ID. If None, copies for all users.
    """
    # Build query
    query = models.Budget.query.filter_by(year=from_year)
    if user_id:
        query = query.filter_by(user_id=user_id)
    
    source_budgets = query.all()
    
    if not source_budgets:
        print(f"No budget items found for year {from_year}")
        if user_id:
            print(f"(User ID: {user_id})")
        return 0
    
    print(f"Found {len(source_budgets)} budget items in year {from_year}")
    
    # Check if target year already has budgets
    existing_query = models.Budget.query.filter_by(year=to_year)
    if user_id:
        existing_query = existing_query.filter_by(user_id=user_id)
    
    existing_count = existing_query.count()
    
    if existing_count > 0:
        print(f"WARNING: {existing_count} budget items already exist for year {to_year}")
        response = input("Do you want to continue anyway? This will create duplicates. (yes/no): ")
        if response.lower() != 'yes':
            print("Aborted.")
            return 0
    
    # Copy budget items
    copied_count = 0
    for source in source_budgets:
        new_budget = models.Budget(
            user_id=source.user_id,
            category=source.category,
            description=source.description,
            amount=source.amount,
            frequency=source.frequency,
            is_deductible=source.is_deductible,
            tax_category=source.tax_category,
            year=to_year,
            created_at=date.today()
        )
        db.session.add(new_budget)
        copied_count += 1
        
        print(f"Copied: {source.category} - ${source.amount} ({source.frequency}) - User: {source.user_id}")
    
    # Commit all at once
    db.session.commit()
    
    print(f"\nSuccessfully copied {copied_count} budget items from {from_year} to {to_year}")
    return copied_count


if __name__ == '__main__':
    from app import create_app
    
    app = create_app()
    with app.app_context():
        print("=" * 60)
        print("Budget Year Copy Utility")
        print("=" * 60)
        print()
        
        # Copy from 2026 to 2025 for all users
        print("Copying budget items from 2026 to 2025...")
        print()
        
        copied = copy_budget_year(from_year=2026, to_year=2025)
        
        print()
        print("=" * 60)
        print("Done!")
        print("=" * 60)

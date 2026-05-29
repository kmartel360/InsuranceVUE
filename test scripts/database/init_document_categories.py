"""
Initialize/Repopulate Document Categories

This script creates the default document categories in the database.
Based on migrations/versions/add_document_system.py seed data.
"""

import sys
import os
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

from app import create_app, db
from models import DocumentCategory

def init_document_categories():
    """Initialize document categories in the database"""
    
    app = create_app()
    
    with app.app_context():
        print("=== DOCUMENT CATEGORIES INITIALIZATION ===\n")
        
        # CLIENT DOCUMENT CATEGORIES (insurance-related)
        categories_client = [
            {'name': 'MVR', 'description': 'Motor Vehicle Records', 'sort_order': 1, 'category_type': 'client_document', 'requires_policy': False},
            {'name': 'AUTOPLUS', 'description': 'AutoPlus Reports', 'sort_order': 2, 'category_type': 'client_document', 'requires_policy': False},
            {'name': 'LICENSE', 'description': 'Driver Licenses', 'sort_order': 3, 'category_type': 'client_document', 'requires_policy': False},
            {'name': 'OWNERSHIP', 'description': 'Vehicle Ownership Documents', 'sort_order': 4, 'category_type': 'client_document', 'requires_policy': False},
            {'name': 'AUTO NB', 'description': 'Auto New Business', 'sort_order': 5, 'category_type': 'client_document', 'requires_policy': True},
            {'name': 'HOME NB', 'description': 'Home New Business', 'sort_order': 6, 'category_type': 'client_document', 'requires_policy': True},
            {'name': 'CANCELLATION', 'description': 'Policy Cancellation Documents', 'sort_order': 7, 'category_type': 'client_document', 'requires_policy': True},
            {'name': 'POLICY CHANGE', 'description': 'Policy Change Requests', 'sort_order': 8, 'category_type': 'client_document', 'requires_policy': True},
            {'name': 'QUOTE', 'description': 'Insurance Quotes', 'sort_order': 9, 'category_type': 'client_document', 'requires_policy': False},
            {'name': 'UNDERWRITING', 'description': 'Underwriting Documents', 'sort_order': 10, 'category_type': 'client_document', 'requires_policy': True},
            {'name': 'HOME NB CHECKLIST', 'description': 'Home New Business Checklist', 'sort_order': 11, 'category_type': 'client_document', 'requires_policy': True},
            {'name': 'AUTO NB CHECKLIST', 'description': 'Auto New Business Checklist', 'sort_order': 12, 'category_type': 'client_document', 'requires_policy': True},
            {'name': 'CERTIFICATE', 'description': 'Generated Insurance Certificates', 'sort_order': 13, 'category_type': 'client_document', 'requires_policy': True},
            {'name': 'COMMERCIAL CERTIFICATE', 'description': 'Commercial Insurance Certificates', 'sort_order': 14, 'category_type': 'client_document', 'requires_policy': True},
            {'name': 'AUTO BINDER', 'description': 'Auto Insurance Binders', 'sort_order': 15, 'category_type': 'client_document', 'requires_policy': True},
            {'name': 'HOME BINDER', 'description': 'Home Insurance Binders', 'sort_order': 16, 'category_type': 'client_document', 'requires_policy': True},
            {'name': 'LIABILITY SLIP', 'description': 'Liability Insurance Slips', 'sort_order': 17, 'category_type': 'client_document', 'requires_policy': True},
        ]
        
        # BUSINESS/TAX DOCUMENT CATEGORIES (agent expenses)
        categories_business = [
            {'name': 'RECEIPT', 'description': 'Business Expense Receipt', 'sort_order': 18, 'category_type': 'tax_document', 'requires_policy': False},
            {'name': 'INVOICE', 'description': 'Business Invoice', 'sort_order': 19, 'category_type': 'tax_document', 'requires_policy': False},
            {'name': 'BANK STATEMENT', 'description': 'Bank Statement', 'sort_order': 20, 'category_type': 'tax_document', 'requires_policy': False},
            {'name': 'TAX FORM', 'description': 'Tax Forms T4 T5 etc', 'sort_order': 21, 'category_type': 'tax_document', 'requires_policy': False},
            {'name': 'MILEAGE LOG', 'description': 'Vehicle Mileage Log', 'sort_order': 22, 'category_type': 'tax_document', 'requires_policy': False},
        ]
        
        all_categories = categories_client + categories_business
        
        created = 0
        updated = 0
        skipped = 0
        
        for cat_data in all_categories:
            # Check if category already exists
            existing = DocumentCategory.query.filter_by(name=cat_data['name']).first()
            
            if existing:
                # Update existing category
                existing.description = cat_data['description']
                existing.sort_order = cat_data['sort_order']
                existing.category_type = cat_data['category_type']
                existing.requires_policy = cat_data['requires_policy']
                existing.is_active = True
                existing.updated_at = datetime.utcnow()
                print(f"  Updated: {cat_data['name']:<20} - {cat_data['description']}")
                updated += 1
            else:
                # Create new category
                category = DocumentCategory(
                    name=cat_data['name'],
                    description=cat_data['description'],
                    sort_order=cat_data['sort_order'],
                    category_type=cat_data['category_type'],
                    requires_policy=cat_data['requires_policy'],
                    is_active=True
                )
                db.session.add(category)
                print(f"  Created: {cat_data['name']:<20} - {cat_data['description']}")
                created += 1
        
        try:
            db.session.commit()
            print(f"\n=== SUMMARY ===")
            print(f"Created: {created}")
            print(f"Updated: {updated}")
            print(f"Total Categories: {created + updated}")
            print("\nDocument categories initialized successfully!")
            
        except Exception as e:
            db.session.rollback()
            print(f"\nERROR: Failed to commit changes: {e}")
            return False
        
        # Verify categories in database
        print("\n=== VERIFICATION ===")
        total_categories = DocumentCategory.query.count()
        client_categories = DocumentCategory.query.filter_by(category_type='client_document').count()
        tax_categories = DocumentCategory.query.filter_by(category_type='tax_document').count()
        
        print(f"Total categories in database: {total_categories}")
        print(f"  - Client/Insurance: {client_categories}")
        print(f"  - Tax/Business: {tax_categories}")
        
        return True

if __name__ == '__main__':
    init_document_categories()

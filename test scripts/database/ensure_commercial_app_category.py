"""
Ensure Commercial Application document category exists.
Run this script to create the document category if it doesn't exist.
"""
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from models import db, DocumentCategory
from app import create_app

def ensure_commercial_app_category():
    """Create Commercial Application document category if it doesn't exist."""
    app = create_app()
    
    with app.app_context():
        # Check if category exists
        category = DocumentCategory.query.filter_by(
            name='Commercial Application'
        ).first()
        
        if category:
            print(f"✓ Commercial Application category already exists (ID: {category.id})")
            print(f"  Description: {category.description}")
            print(f"  Category Type: {category.category_type}")
            print(f"  Active: {category.is_active}")
            return category
        
        # Create new category
        print("Creating Commercial Application document category...")
        category = DocumentCategory(
            name='Commercial Application',
            description='Generated commercial insurance application documents',
            category_type='client_document',
            requires_policy=False,
            sort_order=10,
            is_active=True
        )
        
        db.session.add(category)
        db.session.commit()
        
        print(f"✓ Created Commercial Application category (ID: {category.id})")
        return category

if __name__ == '__main__':
    ensure_commercial_app_category()

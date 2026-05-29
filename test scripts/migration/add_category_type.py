"""Add category_type and requires_policy to document_categories table"""
from app import create_app
from app.extensions import db
from sqlalchemy import text

def upgrade():
    app = create_app()
    with app.app_context():
        # Add columns
        db.session.execute(text("""
            ALTER TABLE document_categories 
            ADD COLUMN category_type VARCHAR(50) NOT NULL DEFAULT 'client_document'
        """))
        
        db.session.execute(text("""
            ALTER TABLE document_categories 
            ADD COLUMN requires_policy BOOLEAN NOT NULL DEFAULT 0
        """))
        
        # Create index
        db.session.execute(text("""
            CREATE INDEX ix_document_categories_category_type 
            ON document_categories(category_type)
        """))
        
        # Update existing categories to proper types
        db.session.execute(text("""
            UPDATE document_categories 
            SET category_type = 'tax_document' 
            WHERE name IN ('TAX FORM', 'BANK STATEMENT', 'MILEAGE LOG', 'INVOICE', 'RECEIPT')
        """))
        
        # Policy-specific categories (require policy_id)
        db.session.execute(text("""
            UPDATE document_categories 
            SET requires_policy = 1
            WHERE name IN ('AUTOPLUS', 'MVR', 'LICENSE', 'OWNERSHIP', 'AUTO NB', 'HOME NB', 
                          'CANCELLATION', 'POLICY CHANGE', 'QUOTE', 'UNDERWRITING', 
                          'HOME NB CHECKLIST', 'AUTO NB CHECKLIST', 'CERTIFICATE', 'HOME BINDER')
        """))
        
        db.session.commit()
        print("✓ Migration completed successfully")
        print("✓ Added category_type and requires_policy columns")
        print("✓ Updated existing categories")

if __name__ == '__main__':
    upgrade()

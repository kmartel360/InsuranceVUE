"""Fix foreign key constraints on component_sections table"""
import sys
import os
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))
os.chdir(Path(__file__).parent.parent)

from app import create_app, db
from sqlalchemy import text

app = create_app()

with app.app_context():
    print("Fixing foreign key constraints on component_sections table...")
    
    # Drop the old constraints
    try:
        db.session.execute(text("ALTER TABLE component_sections DROP CONSTRAINT IF EXISTS section_components_section_id_fkey"))
        db.session.commit()
        print("✓ Dropped old section_id constraint")
    except Exception as e:
        db.session.rollback()
        print(f"Warning dropping section_id: {e}")
    
    try:
        db.session.execute(text("ALTER TABLE component_sections DROP CONSTRAINT IF EXISTS section_components_component_id_fkey"))
        db.session.commit()
        print("✓ Dropped old component_id constraint")
    except Exception as e:
        db.session.rollback()
        print(f"Warning dropping component_id: {e}")
    
    # Add correct constraints
    try:
        db.session.execute(text("""
            ALTER TABLE component_sections 
            ADD CONSTRAINT component_sections_section_id_fkey 
            FOREIGN KEY (section_id) REFERENCES section_library(id) ON DELETE CASCADE
        """))
        db.session.commit()
        print("✓ Added correct section_id constraint")
    except Exception as e:
        db.session.rollback()
        print(f"Info: section_id constraint - {e}")
    
    try:
        db.session.execute(text("""
            ALTER TABLE component_sections 
            ADD CONSTRAINT component_sections_component_id_fkey 
            FOREIGN KEY (component_id) REFERENCES application_components(id) ON DELETE CASCADE
        """))
        db.session.commit()
        print("✓ Added correct component_id constraint")
    except Exception as e:
        db.session.rollback()
        print(f"Info: component_id constraint - {e}")
    
    print("\n✅ Foreign key constraints check complete!")

"""
Reinitialize SQLite Database

This script will:
1. Check if database is accessible
2. Drop all tables (if accessible)
3. Create all tables from models.py
4. Seed initial data if needed
"""

import os
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app
from models import db

def reinitialize_database():
    """Reinitialize the SQLite database"""
    print("=" * 70)
    print("SQLite Database Reinitialization")
    print("=" * 70)
    
    app = create_app()
    db_path = Path("instance/data.db")
    
    with app.app_context():
        print(f"\nDatabase: {app.config['SQLALCHEMY_DATABASE_URI']}")
        
        # Check if database file exists
        if db_path.exists():
            print(f"Database file exists: {db_path}")
            print(f"Size: {db_path.stat().st_size:,} bytes")
            
            try:
                # Try to drop all tables
                print("\nDropping all existing tables...")
                db.drop_all()
                print("✅ All tables dropped")
            except Exception as e:
                print(f"⚠️  Could not drop tables: {e}")
                print("   Database may be corrupted or locked")
                print("\n   Please:")
                print("   1. Close all Flask/Python processes")
                print("   2. Manually delete: instance\\data.db")
                print("   3. Re-run this script")
                return False
        else:
            print(f"Database file does not exist (will be created)")
        
        # Create all tables
        print("\nCreating all tables from models.py...")
        db.create_all()
        print("✅ All tables created")
        
        # Verify tables were created
        from sqlalchemy import inspect
        inspector = inspect(db.engine)
        tables = inspector.get_table_names()
        
        print(f"\n✅ Database initialized successfully!")
        print(f"   Tables created: {len(tables)}")
        print(f"\n   Tables:")
        for table in sorted(tables):
            print(f"      • {table}")
        
        # Check for seed data functions
        print("\n📋 Next steps:")
        print("   1. Import your data (if you have backup)")
        print("   2. Run: python init_template_settings.py")
        print("   3. Run: python migrate_templates.py")
        print("   4. Start Flask: python run.py")
        
        return True


if __name__ == '__main__':
    try:
        success = reinitialize_database()
        if success:
            print("\n" + "=" * 70)
            print("✅ Database Ready!")
            print("=" * 70)
        else:
            print("\n" + "=" * 70)
            print("❌ Database initialization failed")
            print("=" * 70)
            sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

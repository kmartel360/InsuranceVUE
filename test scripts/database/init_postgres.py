#!/usr/bin/env python
"""
Initialize PostgreSQL database with fresh schema from models
Use this for first-time setup instead of migrations
"""
import os
from app import create_app, db

def init_db():
    """Create all tables from models"""
    # Set DATABASE_URL from environment or use default
    database_url = os.getenv('DATABASE_URL', 'postgresql://insurance_user:adminadmin@192.168.0.19:6332/insurance_db')
    
    print(f"🔧 Initializing database: {database_url.split('@')[1] if '@' in database_url else 'local'}")
    
    try:
        app = create_app()
        with app.app_context():
            print("📊 Creating all tables from models...")
            db.create_all()
            print("✅ All tables created successfully!")
            
            # List created tables
            from sqlalchemy import inspect
            inspector = inspect(db.engine)
            tables = inspector.get_table_names()
            print(f"\n📋 Created {len(tables)} tables:")
            for table in sorted(tables):
                print(f"   - {table}")
            
            return True
    except Exception as e:
        print(f"❌ Failed to initialize database: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    if init_db():
        print("\n✨ Database initialization complete!")
        print("   Next step: Run 'flask db stamp head' to mark migrations as applied")
    else:
        print("\n❌ Database initialization failed")

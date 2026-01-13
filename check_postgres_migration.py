"""
Quick script to check PostgreSQL migration status
"""
import os
from sqlalchemy import create_engine, inspect, text

# Use your production PostgreSQL connection string
# Replace with your actual credentials
DATABASE_URL = os.getenv('DATABASE_URL', 'postgresql://username:password@localhost:5432/insurance_db')

try:
    engine = create_engine(DATABASE_URL)
    inspector = inspect(engine)
    
    # Check if email_template table exists
    tables = inspector.get_table_names()
    print(f"✓ Connected to PostgreSQL database")
    print(f"✓ Total tables: {len(tables)}")
    
    if 'email_template' in tables:
        print(f"✓ email_template table EXISTS")
        
        # Check if it has data
        with engine.connect() as conn:
            result = conn.execute(text("SELECT COUNT(*) FROM email_template"))
            count = result.scalar()
            print(f"✓ email_template has {count} rows")
    else:
        print(f"✗ email_template table DOES NOT EXIST")
    
    # Check alembic_version
    if 'alembic_version' in tables:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT version_num FROM alembic_version"))
            version = result.scalar()
            print(f"✓ Current migration version: {version}")
    
except Exception as e:
    print(f"✗ Error: {e}")
    print("\n💡 Make sure to set DATABASE_URL environment variable")
    print("   Example: $env:DATABASE_URL='postgresql://user:pass@host:5432/dbname'")

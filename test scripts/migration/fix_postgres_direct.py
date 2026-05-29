"""
Direct PostgreSQL database fixer
Connects to PostgreSQL and fixes migration issues
"""
import psycopg2
from psycopg2 import sql

# Database connection details
DB_CONFIG = {
    'host': '192.168.0.19',
    'port': 6332,
    'database': 'insurance_db',
    'user': 'insurance_user',
    'password': 'adminadmin'
}

def connect_db():
    """Connect to PostgreSQL database"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        print("✓ Connected to PostgreSQL successfully")
        return conn
    except Exception as e:
        print(f"✗ Connection failed: {e}")
        return None

def get_existing_tables(conn):
    """Get list of all tables in the database"""
    cursor = conn.cursor()
    cursor.execute("""
        SELECT tablename 
        FROM pg_tables 
        WHERE schemaname = 'public'
        ORDER BY tablename;
    """)
    tables = [row[0] for row in cursor.fetchall()]
    cursor.close()
    return tables

def get_alembic_versions(conn):
    """Get current migration versions"""
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT version_num FROM alembic_version;")
        versions = [row[0] for row in cursor.fetchall()]
        cursor.close()
        return versions
    except Exception as e:
        cursor.close()
        return []

def fix_migrations(conn):
    """Fix the migration issues by stamping with the merge head"""
    cursor = conn.cursor()
    
    try:
        # Get current versions
        current_versions = get_alembic_versions(conn)
        print(f"\nCurrent migration versions: {current_versions}")
        
        # Clear alembic_version table
        print("\nClearing alembic_version table...")
        cursor.execute("TRUNCATE TABLE alembic_version;")
        
        # Insert the merge_heads revision (the one we created)
        print("Stamping database with merge_heads revision...")
        cursor.execute("INSERT INTO alembic_version (version_num) VALUES ('merge_heads');")
        
        # Commit the changes
        conn.commit()
        print("✓ Database stamped successfully!")
        
        # Verify
        cursor.execute("SELECT version_num FROM alembic_version;")
        new_versions = [row[0] for row in cursor.fetchall()]
        print(f"New migration version: {new_versions}")
        
        cursor.close()
        return True
        
    except Exception as e:
        conn.rollback()
        cursor.close()
        print(f"✗ Error fixing migrations: {e}")
        return False

def main():
    print("=" * 60)
    print("PostgreSQL Migration Fixer")
    print("=" * 60)
    
    # Connect to database
    conn = connect_db()
    if not conn:
        return
    
    # Get existing tables
    print("\nChecking existing tables...")
    tables = get_existing_tables(conn)
    print(f"Found {len(tables)} tables:")
    for table in tables:
        print(f"  - {table}")
    
    # Check if all required tables exist
    required_tables = [
        'users', 'roles', 'client', 'policy', 'insurance_company',
        'document_templates', 'document_categories', 'system_settings',
        'email_template', 'audit_logs', 'budget', 'alembic_version'
    ]
    
    missing_tables = [t for t in required_tables if t not in tables]
    if missing_tables:
        print(f"\n✗ Missing required tables: {missing_tables}")
        print("You may need to import postgres_data.sql first")
        conn.close()
        return
    
    print("\n✓ All required tables exist")
    
    # Fix migrations
    print("\n" + "=" * 60)
    print("Fixing Migration Issues")
    print("=" * 60)
    
    if fix_migrations(conn):
        print("\n" + "=" * 60)
        print("SUCCESS!")
        print("=" * 60)
        print("\nYour Docker container should now start successfully.")
        print("Restart your Docker container to verify.")
    else:
        print("\n✗ Failed to fix migrations")
    
    conn.close()

if __name__ == '__main__':
    main()

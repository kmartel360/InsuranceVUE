"""
Import data from postgres_data.sql into local SQLite database
Converts PostgreSQL syntax to SQLite and imports data
"""
import re
import sqlite3
from pathlib import Path

# Paths
POSTGRES_SQL_FILE = 'postgres_data.sql'
SQLITE_DB_FILE = 'instance/data.db'

def convert_postgres_to_sqlite(sql_content):
    """Convert PostgreSQL SQL to SQLite compatible SQL"""
    
    # Remove PostgreSQL-specific commands
    sql_content = re.sub(r'DROP SEQUENCE.*?;', '', sql_content, flags=re.DOTALL)
    sql_content = re.sub(r'CREATE SEQUENCE.*?;', '', sql_content, flags=re.DOTALL)
    sql_content = re.sub(r'WITH \(oids = false\);', ';', sql_content)
    
    # Remove DROP TABLE statements (we want to keep existing structure)
    sql_content = re.sub(r'DROP TABLE IF EXISTS.*?;', '', sql_content)
    sql_content = re.sub(r'DROP TYPE IF EXISTS.*?;', '', sql_content)
    
    # Remove CREATE TABLE statements (tables already exist)
    sql_content = re.sub(
        r'CREATE TABLE "public"\."[^"]+"\s*\([^;]*\);',
        '',
        sql_content,
        flags=re.DOTALL
    )
    
    # Remove CREATE INDEX statements (indexes already exist)
    sql_content = re.sub(r'CREATE.*?INDEX.*?;', '', sql_content, flags=re.DOTALL)
    sql_content = re.sub(r'CREATE UNIQUE INDEX.*?;', '', sql_content, flags=re.DOTALL)
    
    # Remove ALTER TABLE statements
    sql_content = re.sub(r'ALTER TABLE.*?;', '', sql_content, flags=re.DOTALL)
    
    # Remove COMMENT statements
    sql_content = re.sub(r'COMMENT ON.*?;', '', sql_content, flags=re.DOTALL)
    
    # Convert boolean values TRUE/FALSE to 1/0
    sql_content = re.sub(r"'t'", '1', sql_content)
    sql_content = re.sub(r"'f'", '0', sql_content)
    sql_content = re.sub(r'\bTRUE\b', '1', sql_content)
    sql_content = re.sub(r'\bFALSE\b', '0', sql_content)
    
    # Remove double quotes around table/column names (SQLite doesn't need them)
    # But keep them in string values
    # This is tricky, so we'll keep the quotes and SQLite will handle them
    
    return sql_content

def extract_insert_statements(sql_content):
    """Extract only INSERT statements from SQL"""
    # Match INSERT INTO statements
    pattern = r'INSERT INTO\s+"?([^"\s]+)"?\s*\([^)]+\)\s*VALUES\s*\([^;]*\);'
    matches = re.finditer(pattern, sql_content, re.MULTILINE | re.DOTALL)
    
    inserts = []
    for match in matches:
        table_name = match.group(1)
        full_statement = match.group(0)
        
        # Clean up the statement for SQLite
        clean_statement = full_statement.replace('"public".', '')
        clean_statement = clean_statement.replace('"', '')
        
        inserts.append({
            'table': table_name,
            'statement': clean_statement
        })
    
    return inserts

def clear_all_data(conn):
    """Clear all data from all tables"""
    cursor = conn.cursor()
    
    # Get all tables
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name != 'sqlite_sequence';")
    tables = [row[0] for row in cursor.fetchall()]
    
    print(f"\nClearing data from {len(tables)} tables...")
    
    # Disable foreign key constraints temporarily
    cursor.execute("PRAGMA foreign_keys = OFF;")
    
    for table in tables:
        try:
            cursor.execute(f"DELETE FROM {table};")
            print(f"  ✓ Cleared: {table}")
        except Exception as e:
            print(f"  ✗ Error clearing {table}: {e}")
    
    # Re-enable foreign key constraints
    cursor.execute("PRAGMA foreign_keys = ON;")
    
    conn.commit()
    print("✓ All data cleared")

def import_data(conn, inserts):
    """Import INSERT statements into SQLite"""
    cursor = conn.cursor()
    
    # Disable foreign key constraints temporarily
    cursor.execute("PRAGMA foreign_keys = OFF;")
    
    success_count = 0
    error_count = 0
    
    print(f"\nImporting {len(inserts)} INSERT statements...")
    
    # Group by table
    tables = {}
    for insert in inserts:
        table = insert['table']
        if table not in tables:
            tables[table] = []
        tables[table].append(insert['statement'])
    
    for table, statements in tables.items():
        print(f"\n  Importing {len(statements)} records into {table}...")
        table_success = 0
        
        for stmt in statements:
            try:
                cursor.execute(stmt)
                table_success += 1
                success_count += 1
            except Exception as e:
                error_count += 1
                if error_count <= 5:  # Only show first 5 errors
                    print(f"    ✗ Error: {str(e)[:100]}")
        
        print(f"    ✓ Imported {table_success} records")
    
    # Re-enable foreign key constraints
    cursor.execute("PRAGMA foreign_keys = ON;")
    
    conn.commit()
    
    print(f"\n" + "=" * 60)
    print(f"Import Summary:")
    print(f"  Success: {success_count}")
    print(f"  Errors: {error_count}")
    print("=" * 60)

def main():
    print("=" * 60)
    print("PostgreSQL to SQLite Data Importer")
    print("=" * 60)
    
    # Check if files exist
    if not Path(POSTGRES_SQL_FILE).exists():
        print(f"✗ Error: {POSTGRES_SQL_FILE} not found!")
        return
    
    if not Path(SQLITE_DB_FILE).exists():
        print(f"✗ Error: {SQLITE_DB_FILE} not found!")
        print("Run 'python run.py' first to create the database.")
        return
    
    # Read PostgreSQL SQL file
    print(f"\nReading {POSTGRES_SQL_FILE}...")
    with open(POSTGRES_SQL_FILE, 'r', encoding='utf-8') as f:
        postgres_sql = f.read()
    print(f"✓ Read {len(postgres_sql)} characters")
    
    # Extract INSERT statements
    print("\nExtracting INSERT statements...")
    inserts = extract_insert_statements(postgres_sql)
    print(f"✓ Found {len(inserts)} INSERT statements")
    
    if len(inserts) == 0:
        print("✗ No INSERT statements found!")
        return
    
    # Connect to SQLite
    print(f"\nConnecting to {SQLITE_DB_FILE}...")
    conn = sqlite3.connect(SQLITE_DB_FILE)
    print("✓ Connected to SQLite database")
    
    # Ask for confirmation
    print("\n" + "=" * 60)
    print("WARNING: This will DELETE all existing data in your SQLite database!")
    print("=" * 60)
    response = input("\nContinue? (yes/no): ")
    
    if response.lower() != 'yes':
        print("Cancelled.")
        conn.close()
        return
    
    try:
        # Clear existing data
        clear_all_data(conn)
        
        # Import new data
        import_data(conn, inserts)
        
        print("\n✓ Data import complete!")
        
    except Exception as e:
        print(f"\n✗ Error: {e}")
        conn.rollback()
    finally:
        conn.close()

if __name__ == '__main__':
    main()

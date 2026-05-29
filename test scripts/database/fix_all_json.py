"""
Fix invalid JSON in all database tables
"""
import sqlite3
import json

DB_PATH = 'instance/data.db'

def fix_json_column(cursor, table_name, column_name):
    """Fix invalid JSON in a specific column"""
    print(f"\nChecking {table_name}.{column_name}...")
    
    # Get primary key column
    cursor.execute(f"PRAGMA table_info({table_name})")
    pk_col = next((col[1] for col in cursor.fetchall() if col[5] == 1), 'id')
    
    # Get all rows with non-null JSON
    cursor.execute(f"SELECT {pk_col}, {column_name} FROM {table_name} WHERE {column_name} IS NOT NULL")
    rows = cursor.fetchall()
    
    if not rows:
        print(f"  No data in {column_name}")
        return 0
    
    print(f"  Found {len(rows)} rows with data")
    
    fixed_count = 0
    for pk_value, json_value in rows:
        if json_value:
            try:
                # Try to parse JSON
                if isinstance(json_value, str):
                    json.loads(json_value)
                elif isinstance(json_value, bytes):
                    json.loads(json_value.decode('utf-8'))
            except (json.JSONDecodeError, UnicodeDecodeError) as e:
                print(f"    ✗ {table_name}.{pk_col}={pk_value}: Invalid JSON")
                print(f"      Error: {e}")
                print(f"      Value: {str(json_value)[:100]}...")
                
                # Fix by setting to empty dict
                cursor.execute(f"UPDATE {table_name} SET {column_name} = ? WHERE {pk_col} = ?", ('{}', pk_value))
                fixed_count += 1
                print(f"      ✓ Fixed - set to empty dict")
    
    if fixed_count > 0:
        print(f"  ✓ Fixed {fixed_count} rows in {column_name}")
    else:
        print(f"  ✓ All JSON valid in {column_name}")
    
    return fixed_count

# Tables and their JSON columns
JSON_COLUMNS = {
    'policy': ['events_json'],
    'commercial_coverage': ['liability_data', 'property_data', 'additional_coverages', 'custom_coverages'],
    'insurance_company': ['emails'],
}

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

print("=" * 60)
print("Fixing Invalid JSON in All Tables")
print("=" * 60)

total_fixed = 0

for table_name, columns in JSON_COLUMNS.items():
    print(f"\n{'='*60}")
    print(f"Table: {table_name}")
    print('='*60)
    
    for column_name in columns:
        fixed = fix_json_column(cursor, table_name, column_name)
        total_fixed += fixed

if total_fixed > 0:
    conn.commit()
    print("\n" + "=" * 60)
    print(f"SUCCESS: Fixed {total_fixed} total JSON fields")
    print("=" * 60)
else:
    print("\n" + "=" * 60)
    print("✓ No invalid JSON found")
    print("=" * 60)

conn.close()

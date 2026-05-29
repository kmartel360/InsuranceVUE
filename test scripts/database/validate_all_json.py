"""
Comprehensive check and fix for ALL JSON fields in the database
Scans all tables and columns to find JSON data and validates it
"""
import sqlite3
import json

DB_PATH = 'instance/data.db'

def get_all_tables(cursor):
    """Get all table names"""
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")
    return [row[0] for row in cursor.fetchall()]

def get_table_columns(cursor, table_name):
    """Get all columns for a table with their types"""
    cursor.execute(f"PRAGMA table_info({table_name})")
    return [(col[1], col[2]) for col in cursor.fetchall()]  # (name, type)

def fix_json_column(cursor, table_name, column_name):
    """Fix invalid JSON in a specific column"""
    # Get primary key column
    cursor.execute(f"PRAGMA table_info({table_name})")
    pk_col = next((col[1] for col in cursor.fetchall() if col[5] == 1), 'id')
    
    # Get all rows with non-null data
    try:
        cursor.execute(f"SELECT {pk_col}, {column_name} FROM {table_name} WHERE {column_name} IS NOT NULL")
        rows = cursor.fetchall()
    except sqlite3.OperationalError:
        # Column might not exist or query failed
        return 0, 0
    
    if not rows:
        return 0, 0
    
    total_count = len(rows)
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
                fixed_count += 1
                # Fix by setting to empty dict or list
                default_value = '[]' if 'emails' in column_name.lower() else '{}'
                cursor.execute(f"UPDATE {table_name} SET {column_name} = ? WHERE {pk_col} = ?", (default_value, pk_value))
    
    return total_count, fixed_count

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

print("=" * 70)
print("COMPREHENSIVE JSON FIELD CHECK & FIX")
print("=" * 70)

# Known JSON columns from models.py
KNOWN_JSON_COLUMNS = {
    'policy': ['events_json'],
    'insurance_company': ['emails'],
    'commercial_coverage': ['liability_data', 'property_data', 'additional_coverages', 'custom_coverages'],
}

total_fixed = 0
total_checked = 0

print("\n" + "=" * 70)
print("Checking Known JSON Columns")
print("=" * 70)

for table_name, columns in KNOWN_JSON_COLUMNS.items():
    print(f"\nTable: {table_name}")
    print("-" * 70)
    
    for column_name in columns:
        count, fixed = fix_json_column(cursor, table_name, column_name)
        total_checked += count
        total_fixed += fixed
        
        if count > 0:
            if fixed > 0:
                print(f"  {column_name:40} {count:6} rows  |  FIXED: {fixed}")
            else:
                print(f"  {column_name:40} {count:6} rows  |  OK")
        else:
            print(f"  {column_name:40}      0 rows  |  EMPTY")

# Now scan ALL tables for any columns that might contain JSON
print("\n" + "=" * 70)
print("Scanning All Tables for Potential JSON Columns")
print("=" * 70)

all_tables = get_all_tables(cursor)
potential_json_found = False

for table_name in all_tables:
    # Skip tables we already checked
    if table_name in KNOWN_JSON_COLUMNS:
        continue
    
    columns = get_table_columns(cursor, table_name)
    
    for col_name, col_type in columns:
        # Check if column might contain JSON (by name or type)
        is_json_type = 'JSON' in col_type.upper()
        has_json_name = any(keyword in col_name.lower() for keyword in ['json', 'data', 'config', 'settings', 'metadata'])
        
        if is_json_type or has_json_name:
            if not potential_json_found:
                potential_json_found = True
            
            count, fixed = fix_json_column(cursor, table_name, col_name)
            
            if count > 0:
                print(f"\n  {table_name}.{col_name}")
                print(f"    Type: {col_type}")
                print(f"    Rows with data: {count}")
                if fixed > 0:
                    print(f"    FIXED: {fixed}")
                    total_fixed += fixed
                else:
                    print(f"    Status: OK")
                total_checked += count

if not potential_json_found:
    print("\n  No additional JSON columns found")

# Commit changes
if total_fixed > 0:
    conn.commit()
    print("\n" + "=" * 70)
    print(f"SUMMARY: Fixed {total_fixed} invalid JSON fields out of {total_checked} total")
    print("=" * 70)
else:
    print("\n" + "=" * 70)
    print(f"SUMMARY: All {total_checked} JSON fields are valid!")
    print("=" * 70)

conn.close()

print("\n" + "=" * 70)
print("Database JSON validation complete")
print("=" * 70)

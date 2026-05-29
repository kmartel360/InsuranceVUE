#!/usr/bin/env python
"""
SQLite to PostgreSQL Data Migration Script
Exports all data from SQLite and imports into PostgreSQL
"""
import os
import sys
import json
from datetime import datetime, date, timezone
from decimal import Decimal
from sqlalchemy import create_engine, MetaData, Table, inspect
from sqlalchemy.orm import sessionmaker

# Configuration
SQLITE_DB = os.getenv('SQLITE_PATH', 'instance/data.db')
POSTGRES_URL = os.getenv('DATABASE_URL', 'postgresql://insurance_user:adminadmin@192.168.0.19:6332/insurance_db')

def export_sqlite_to_json(sqlite_path, output_file='data_backup.json'):
    """Export all data from SQLite to JSON file"""
    print(f"📦 Exporting data from SQLite: {sqlite_path}")
    
    if not os.path.exists(sqlite_path):
        print(f"❌ SQLite database not found: {sqlite_path}")
        return False
    
    try:
        engine = create_engine(f'sqlite:///{sqlite_path}')
        metadata = MetaData()
        metadata.reflect(bind=engine)
        
        inspector = inspect(engine)
        table_names = inspector.get_table_names()
        
        data_export = {
            'metadata': {
                'exported_at': datetime.now(timezone.utc).isoformat(),
                'sqlite_path': sqlite_path,
                'table_count': len(table_names)
            },
            'tables': {}
        }
        
        connection = engine.connect()
        
        for table_name in table_names:
            print(f"  ├─ Exporting table: {table_name}")
            table = Table(table_name, metadata, autoload_with=engine)
            
            # Get all rows
            rows = connection.execute(table.select()).fetchall()
            
            # Convert to dict
            table_data = []
            for row in rows:
                row_dict = {}
                for column in table.columns:
                    value = getattr(row, column.name)
                    # Handle datetime, date, and Decimal objects
                    if isinstance(value, (datetime, date)):
                        value = value.isoformat()
                    elif isinstance(value, Decimal):
                        value = float(value)
                    
                    # Special handling for policy_event.statement_month
                    # SQLite has it as Date, PostgreSQL expects String(7) YYYY-MM format
                    if table_name == 'policy_event' and column.name == 'statement_month' and value:
                        # Convert YYYY-MM-DD to YYYY-MM
                        if isinstance(value, str) and len(value) >= 7:
                            value = value[:7]  # Take only YYYY-MM part
                    
                    row_dict[column.name] = value
                table_data.append(row_dict)
            
            data_export['tables'][table_name] = {
                'row_count': len(table_data),
                'rows': table_data
            }
            print(f"  │  ✓ Exported {len(table_data)} rows")
        
        connection.close()
        
        # Write to JSON file
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(data_export, f, indent=2, ensure_ascii=False)
        
        file_size = os.path.getsize(output_file) / (1024 * 1024)
        print(f"\n✅ Export complete!")
        print(f"   File: {output_file}")
        print(f"   Size: {file_size:.2f} MB")
        print(f"   Tables: {len(table_names)}")
        
        return True
        
    except Exception as e:
        print(f"❌ Export failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def import_json_to_postgres(json_file, postgres_url):
    """Import data from JSON file to PostgreSQL"""
    print(f"\n📥 Importing data to PostgreSQL")
    
    if not os.path.exists(json_file):
        print(f"❌ Backup file not found: {json_file}")
        return False
    
    try:
        # Load JSON data
        with open(json_file, 'r', encoding='utf-8') as f:
            data_export = json.load(f)
        
        print(f"   Backup created: {data_export['metadata']['exported_at']}")
        print(f"   Tables to import: {data_export['metadata']['table_count']}")
        
        # Connect to PostgreSQL
        engine = create_engine(postgres_url)
        metadata = MetaData()
        
        # First, drop all tables except sessions (will be created by init_db.sql)
        print("\n🗑️  Clearing existing tables...")
        
        # Use begin() for automatic transaction management and commit
        with engine.begin() as connection:
            # Define table import order (parent tables before children due to foreign keys)
            # Tables not in this list will be imported alphabetically after these
            table_order = [
                'roles',
                'users',
                'roles_users',
                'personal_info',
                'refresh_tokens',
                'insurance_company',
                'client',
                'policy_type',
                'policy',
                'policy_event',
                'commercial_coverage',
                'contacts',
                'client_document',
                'tax_profile',
                'tax_bracket',
                'tax_category',
                'budget',
                'budget_month',
                'home_office_settings',
                'home_office_expense',
                'vehicle_expense',
                'todo_items',
                'audit_logs'
            ]
            
            # Sort tables by dependency order
            tables_to_import = []
            remaining_tables = []
            
            for table_name in data_export['tables'].keys():
                # Skip system tables
                if table_name in ['sessions', 'alembic_version'] or table_name.startswith('_alembic_tmp_'):
                    continue
                
                if table_name in table_order:
                    tables_to_import.append((table_order.index(table_name), table_name))
                else:
                    remaining_tables.append(table_name)
            
            # Sort by dependency order, then add remaining alphabetically
            tables_to_import.sort()
            sorted_table_names = [t[1] for t in tables_to_import] + sorted(remaining_tables)
            
            # Import tables
            total_rows = 0
            for table_name in sorted_table_names:
                table_data = data_export['tables'][table_name]
                
                # Skip if already skipped above
                if table_name in ['sessions', 'alembic_version']:
                    print(f"  ├─ Skipping {table_name} (system table)")
                    continue
                if table_name.startswith('_alembic_tmp_'):
                    print(f"  ├─ Skipping {table_name} (temporary migration table)")
                    continue
                    
                print(f"  ├─ Importing table: {table_name}")
                
                # Reflect table structure
                table = Table(table_name, metadata, autoload_with=engine)
                
                # Insert data in batches
                rows = table_data['rows']
                if rows:
                    batch_size = 100
                    for i in range(0, len(rows), batch_size):
                        batch = rows[i:i+batch_size]
                        connection.execute(table.insert(), batch)
                    
                    total_rows += len(rows)
                    print(f"  │  ✓ Imported {len(rows)} rows")
                else:
                    print(f"  │  ⊘ No data to import")
            
            # Transaction will auto-commit when exiting the 'with' block
            
            print(f"\n✅ Import complete!")
            print(f"   Total rows imported: {total_rows}")
        
        return True
        
    except Exception as e:
        print(f"❌ Import failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Main migration workflow"""
    print("=" * 60)
    print("  Insurance Client Management - Data Migration Tool")
    print("  SQLite → PostgreSQL")
    print("=" * 60)
    
    # Step 1: Export from SQLite
    backup_file = f"data_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    
    if not export_sqlite_to_json(SQLITE_DB, backup_file):
        print("\n❌ Migration aborted: Export failed")
        sys.exit(1)
    
    # Step 2: Import to PostgreSQL
    print("\n" + "=" * 60)
    response = input("📋 Proceed with import to PostgreSQL? (yes/no): ")
    
    if response.lower() not in ['yes', 'y']:
        print("⚠️  Import cancelled. Backup file saved.")
        print(f"   You can import later using:")
        print(f"   python migrate_data.py import {backup_file}")
        sys.exit(0)
    
    if not import_json_to_postgres(backup_file, POSTGRES_URL):
        print("\n❌ Migration aborted: Import failed")
        print(f"   Backup file preserved: {backup_file}")
        sys.exit(1)
    
    print("\n" + "=" * 60)
    print("✅ Migration completed successfully!")
    print(f"   Backup file: {backup_file}")
    print("=" * 60)


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'export':
        # Export only
        backup_file = sys.argv[2] if len(sys.argv) > 2 else 'data_backup.json'
        export_sqlite_to_json(SQLITE_DB, backup_file)
    elif len(sys.argv) > 2 and sys.argv[1] == 'import':
        # Import only
        import_json_to_postgres(sys.argv[2], POSTGRES_URL)
    else:
        # Full migration
        main()

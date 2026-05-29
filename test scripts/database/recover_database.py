"""
Database Recovery Script

This script will:
1. Backup the corrupted database
2. Delete the corrupted database
3. Initialize a fresh database with all tables
4. Note: You'll need to restore data from backup or re-import
"""

import os
import shutil
from datetime import datetime

db_path = "instance/data.db"
backup_path = f"instance/data.db.backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

print("=" * 70)
print("Database Recovery")
print("=" * 70)

# Step 1: Backup corrupted database
if os.path.exists(db_path):
    print(f"\n1. Backing up corrupted database...")
    shutil.copy2(db_path, backup_path)
    print(f"   ✅ Backup created: {backup_path}")
    
    # Step 2: Delete corrupted database
    print(f"\n2. Deleting corrupted database...")
    os.remove(db_path)
    print(f"   ✅ Deleted: {db_path}")
else:
    print(f"\n1. Database file not found: {db_path}")

# Step 3: Initialize fresh database
print(f"\n3. Initializing fresh database...")
print("   Run these commands:")
print("   >>> python -m flask db stamp head")
print("   >>> python -m flask db downgrade base")
print("   >>> python -m flask db upgrade")
print("\n   Or simply:")
print("   >>> python init_postgres.py")

print("\n" + "=" * 70)
print("⚠️  IMPORTANT: Database has been reset!")
print("=" * 70)
print("\nNext steps:")
print("1. Run: python init_postgres.py")
print("2. Restore data from backup if available")
print("3. Or re-import your data")
print("4. Re-run: python init_template_settings.py")
print("5. Re-run: python migrate_templates.py")

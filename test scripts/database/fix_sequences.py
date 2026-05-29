"""
Fix PostgreSQL sequences that are out of sync with table data.

This script resets all sequences to match the maximum ID in their respective tables.
Common issue after manual data imports or database restores.

Usage:
    python scripts/database/fix_sequences.py
"""
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(project_root))

# Load environment variables from .env
from dotenv import load_dotenv
env_path = project_root / '.env'
if env_path.exists():
    load_dotenv(env_path)

from app import create_app
from app.extensions import db

app = create_app()

# List of tables with autoincrement IDs
TABLES_WITH_SEQUENCES = [
    ('audit_logs', 'audit_logs_id_seq'),
    ('policy_events', 'policy_events_id_seq'),
    ('policies', 'policies_id_seq'),
    ('todos', 'todos_id_seq'),
    ('budgets', 'budgets_id_seq'),
    ('budget_months', 'budget_months_id_seq'),
    ('documents', 'documents_id_seq'),
    ('client_documents', 'client_documents_id_seq'),
]

def fix_sequences():
    """Reset all sequences to match max IDs in tables."""
    with app.app_context():
        # Check if we're using PostgreSQL
        db_type = db.engine.dialect.name
        if db_type != 'postgresql':
            print(f"⚠️  This script is for PostgreSQL only. Current database: {db_type}")
            print("Skipping sequence fixes...")
            return
        
        print("🔧 Fixing PostgreSQL sequences...\n")
        
        fixed_count = 0
        for table_name, sequence_name in TABLES_WITH_SEQUENCES:
            try:
                # Get current max ID
                result = db.session.execute(db.text(f"SELECT MAX(id) FROM {table_name}"))
                max_id = result.scalar()
                
                if max_id is None:
                    print(f"ℹ️  {table_name}: No records, skipping")
                    continue
                
                # Get current sequence value
                result = db.session.execute(db.text(f"SELECT last_value FROM {sequence_name}"))
                current_seq = result.scalar()
                
                # Reset sequence if needed
                if current_seq < max_id:
                    db.session.execute(db.text(
                        f"SELECT setval('{sequence_name}', {max_id}, true)"
                    ))
                    db.session.commit()
                    print(f"✅ {table_name}: Fixed sequence (was {current_seq}, now {max_id})")
                    fixed_count += 1
                else:
                    print(f"✓  {table_name}: Sequence OK (current: {current_seq}, max_id: {max_id})")
                    
            except Exception as e:
                print(f"❌ {table_name}: Error - {e}")
                db.session.rollback()
        
        print(f"\n{'='*60}")
        print(f"Fixed {fixed_count} sequences")
        print(f"{'='*60}")

if __name__ == '__main__':
    try:
        fix_sequences()
    except Exception as e:
        print(f"\n❌ Fatal error: {e}")
        sys.exit(1)

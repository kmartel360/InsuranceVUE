"""
Database index management and creation utilities.

Provides functions to create performance indexes on frequently queried columns.
Run during app initialization or as a separate migration script.

Indexes to create:
- Client: name (case-insensitive), customer_code, email, province, created_at
- Term: client_id + is_active, policy_number, start_date, expiry_date, statement_month
- PolicyEvent: policy_id + statement_month, start_date
- TodoItem: follow_up_date (for incomplete todos)
"""

from sqlalchemy import text, inspect


def create_database_indexes(db):
    """
    Create performance indexes on database tables.
    
    This function is idempotent - it checks for existing indexes before creating.
    Safe to call multiple times.
    
    Args:
        db: SQLAlchemy database instance
    
    Usage:
        from utils.indexes import create_database_indexes
        
        with app.app_context():
            create_database_indexes(db)
    """
    inspector = inspect(db.engine)
    
    # Get existing indexes for each table
    existing_indexes = {}
    for table_name in inspector.get_table_names():
        existing_indexes[table_name] = {idx['name'] for idx in inspector.get_indexes(table_name)}
    
    # Define indexes to create
    indexes = [
        # Client table indexes
        {
            'name': 'idx_client_name_lower',
            'table': 'client',
            'sql': 'CREATE INDEX IF NOT EXISTS idx_client_name_lower ON client(LOWER(name))',
            'description': 'Case-insensitive name search'
        },
        {
            'name': 'idx_client_email',
            'table': 'client',
            'sql': 'CREATE INDEX IF NOT EXISTS idx_client_email ON client(email)',
            'description': 'Email lookup'
        },
        {
            'name': 'idx_client_phone',
            'table': 'client',
            'sql': 'CREATE INDEX IF NOT EXISTS idx_client_phone ON client(phone)',
            'description': 'Phone lookup'
        },
        {
            'name': 'idx_client_province',
            'table': 'client',
            'sql': 'CREATE INDEX IF NOT EXISTS idx_client_province ON client(province)',
            'description': 'Filter by province'
        },
        {
            'name': 'idx_client_active_created',
            'table': 'client',
            'sql': 'CREATE INDEX IF NOT EXISTS idx_client_active_created ON client(active, created_at)',
            'description': 'Active clients sorted by creation date'
        },
        
        # Term table indexes
        {
            'name': 'idx_policy_client_active',
            'table': 'policy',
            'sql': 'CREATE INDEX IF NOT EXISTS idx_policy_client_active ON policy(client_id, is_active)',
            'description': 'Active policies by client (covers foreign key + filter)'
        },
        {
            'name': 'idx_policy_policy_number',
            'table': 'policy',
            'sql': 'CREATE INDEX IF NOT EXISTS idx_policy_policy_number ON policy(policy_number)',
            'description': 'Policy number lookup'
        },
        {
            'name': 'idx_policy_dates',
            'table': 'policy',
            'sql': 'CREATE INDEX IF NOT EXISTS idx_policy_dates ON policy(start_date, expiry_date)',
            'description': 'Date range queries'
        },
        {
            'name': 'idx_policy_statement_month',
            'table': 'policy',
            'sql': 'CREATE INDEX IF NOT EXISTS idx_policy_statement_month ON policy(statement_month)',
            'description': 'Group by statement month'
        },
        {
            'name': 'idx_policy_lob_active',
            'table': 'policy',
            'sql': 'CREATE INDEX IF NOT EXISTS idx_policy_lob_active ON policy(line_of_business_id, is_active)',
            'description': 'Active policies by line of business'
        },
        {
            'name': 'idx_policy_insurer',
            'table': 'policy',
            'sql': 'CREATE INDEX IF NOT EXISTS idx_policy_insurer ON policy(insurance_company_id)',
            'description': 'Policies by insurance company'
        },
        
        # PolicyEvent table indexes
        {
            'name': 'idx_event_term_statement',
            'table': 'policy_event',
            'sql': 'CREATE INDEX IF NOT EXISTS idx_event_policy_statement ON policy_event(policy_id, statement_month)',
            'description': 'Events by term and month (covers foreign key + grouping)'
        },
        {
            'name': 'idx_event_dates',
            'table': 'policy_event',
            'sql': 'CREATE INDEX IF NOT EXISTS idx_event_dates ON policy_event(start_date, expiry_date)',
            'description': 'Event date range queries'
        },
        {
            'name': 'idx_event_type',
            'table': 'policy_event',
            'sql': 'CREATE INDEX IF NOT EXISTS idx_event_type ON policy_event(transaction_type)',
            'description': 'Filter by transaction type'
        },
        
        # TodoItem table indexes
        {
            'name': 'idx_todo_follow_up',
            'table': 'todo_items',
            'sql': 'CREATE INDEX IF NOT EXISTS idx_todo_follow_up ON todo_items(follow_up_date) WHERE completed = 0',
            'description': 'Incomplete todos sorted by follow-up date'
        },
        {
            'name': 'idx_todo_client',
            'table': 'todo_items',
            'sql': 'CREATE INDEX IF NOT EXISTS idx_todo_client ON todo_items(client_customer_code)',
            'description': 'Todos by client'
        },
        {
            'name': 'idx_todo_completed',
            'table': 'todo_items',
            'sql': 'CREATE INDEX IF NOT EXISTS idx_todo_completed ON todo_items(completed, follow_up_date)',
            'description': 'Todo completion status with date'
        },
    ]
    
    # Create indexes
    created_count = 0
    skipped_count = 0
    error_count = 0
    
    for idx in indexes:
        table_name = idx['table']
        index_name = idx['name']
        
        # Check if table exists
        if table_name not in existing_indexes:
            print(f"[SKIP] Table {table_name} does not exist")
            skipped_count += 1
            continue
        
        # Check if index already exists
        if index_name in existing_indexes[table_name]:
            print(f"[SKIP] Index {index_name} already exists on {table_name}")
            skipped_count += 1
            continue
        
        # Create index
        try:
            with db.engine.connect() as conn:
                conn.execute(text(idx['sql']))
                conn.commit()
            print(f"[OK] Created index {index_name} on {table_name}: {idx['description']}")
            created_count += 1
        except Exception as e:
            print(f"[ERROR] Failed to create index {index_name} on {table_name}: {e}")
            error_count += 1
    
    print(f"\nIndex creation summary:")
    print(f"  Created: {created_count}")
    print(f"  Skipped: {skipped_count}")
    print(f"  Errors: {error_count}")
    
    return created_count, skipped_count, error_count


def drop_database_indexes(db, index_names=None):
    """
    Drop specified indexes or all custom indexes.
    
    Args:
        db: SQLAlchemy database instance
        index_names: List of index names to drop (None = drop all custom indexes)
    
    Warning: Use with caution in production!
    """
    if index_names is None:
        # Drop all custom indexes (those starting with idx_)
        inspector = inspect(db.engine)
        index_names = []
        for table_name in inspector.get_table_names():
            for idx in inspector.get_indexes(table_name):
                if idx['name'].startswith('idx_'):
                    index_names.append(idx['name'])
    
    dropped_count = 0
    for index_name in index_names:
        try:
            with db.engine.connect() as conn:
                conn.execute(text(f'DROP INDEX IF EXISTS {index_name}'))
                conn.commit()
            print(f"[OK] Dropped index {index_name}")
            dropped_count += 1
        except Exception as e:
            print(f"[ERROR] Failed to drop index {index_name}: {e}")
    
    print(f"\nDropped {dropped_count} indexes")
    return dropped_count


def list_database_indexes(db):
    """
    List all indexes in the database.
    
    Returns:
        Dict mapping table names to list of index info dicts
    """
    inspector = inspect(db.engine)
    indexes_by_table = {}
    
    for table_name in inspector.get_table_names():
        indexes = inspector.get_indexes(table_name)
        if indexes:
            indexes_by_table[table_name] = indexes
    
    return indexes_by_table


def analyze_query_performance(db):
    """
    Analyze database statistics and suggest indexes.
    
    Note: SQLite has limited EXPLAIN capabilities.
    For production, use PostgreSQL's EXPLAIN ANALYZE.
    """
    print("Query performance analysis:")
    print("(Use EXPLAIN QUERY PLAN with your SQLite queries)")
    print("\nCommon slow queries to optimize:")
    print("  1. Client search by name (case-insensitive)")
    print("  2. Terms by client with active filter")
    print("  3. Events grouped by statement_month")
    print("  4. Todos by follow_up_date (incomplete only)")
    print("\nRun create_database_indexes() to add recommended indexes.")


if __name__ == '__main__':
    # Run as standalone script
    import sys
    sys.path.insert(0, '.')
    
    from app import create_app
    
    app = create_app()
    with app.app_context():
        from models import db
        
        print("Creating database indexes...")
        create_database_indexes(db)
        print("\nDone!")

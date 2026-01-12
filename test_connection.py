from sqlalchemy import create_engine, text

# This is what migrate_data.py uses by default
POSTGRES_URL = 'postgresql://insurance_user:adminadmin@192.168.0.19:6332/insurance_db'

engine = create_engine(POSTGRES_URL)

with engine.connect() as conn:
    result = conn.execute(text("""
        SELECT current_database(), 
               count(*) as table_count
        FROM information_schema.tables 
        WHERE table_schema = 'public'
    """))
    
    row = result.fetchone()
    print(f"\nConnected to database: {row[0]}")
    print(f"Number of tables: {row[1]}")
    
    # Check policy_event specifically
    result2 = conn.execute(text("""
        SELECT column_name, data_type, character_maximum_length 
        FROM information_schema.columns 
        WHERE table_name = 'policy_event' 
        AND column_name IN ('client_customer_code', 'policy_number')
        ORDER BY column_name
    """))
    
    print("\nPolicy_event columns:")
    for row in result2:
        print(f"  {row[0]}: {row[1]}({row[2]})")

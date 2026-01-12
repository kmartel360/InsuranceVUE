from sqlalchemy import create_engine, text

DATABASE_URL = "postgresql://insurance_user:adminadmin@192.168.0.19:6332/insurance_db"
engine = create_engine(DATABASE_URL)

with engine.connect() as conn:
    result = conn.execute(text("""
        SELECT column_name, data_type, character_maximum_length 
        FROM information_schema.columns 
        WHERE table_name = 'policy_event' 
        AND column_name IN ('client_customer_code', 'policy_number', 'transaction_type', 'statement_month')
        ORDER BY column_name
    """))
    
    print("\nCurrent policy_event column definitions:")
    print("-" * 60)
    rows = result.fetchall()
    for row in rows:
        print(f"{row[0]}: {row[1]}({row[2]})")
    
    if not rows:
        print("No rows returned - checking if table exists...")
        result2 = conn.execute(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public' AND tablename = 'policy_event'"))
        print(f"Table exists: {result2.fetchone() is not None}")

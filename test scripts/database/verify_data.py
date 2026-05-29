from sqlalchemy import create_engine, text

DATABASE_URL = "postgresql://insurance_user:adminadmin@192.168.0.19:6332/insurance_db"

engine = create_engine(DATABASE_URL)

with engine.connect() as conn:
    # Get all table names
    result = conn.execute(text("""
        SELECT table_name 
        FROM information_schema.tables 
        WHERE table_schema = 'public'
        ORDER BY table_name
    """))
    
    tables = [row[0] for row in result]
    
    print(f"\n📊 Database: insurance_db")
    print(f"📋 Tables found: {len(tables)}\n")
    
    total_rows = 0
    for table_name in tables:
        result = conn.execute(text(f"SELECT COUNT(*) FROM {table_name}"))
        count = result.scalar()
        total_rows += count
        
        status = "✓" if count > 0 else "⊘"
        print(f"  {status} {table_name}: {count} rows")
    
    print(f"\n📈 Total rows across all tables: {total_rows}")
    
    if total_rows == 0:
        print("\n⚠️  Database is empty! No data was imported.")
    else:
        print("\n✅ Database contains data.")

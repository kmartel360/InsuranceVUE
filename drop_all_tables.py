from sqlalchemy import create_engine, text

DATABASE_URL = "postgresql://insurance_user:adminadmin@192.168.0.19:6332/insurance_db"

engine = create_engine(DATABASE_URL)
with engine.begin() as conn:
    print("Dropping all tables...")
    conn.execute(text('''
        DROP SCHEMA public CASCADE;
        CREATE SCHEMA public;
        GRANT ALL ON SCHEMA public TO insurance_user;
        GRANT ALL ON SCHEMA public TO public;
    '''))
    
print('✅ All tables dropped, schema reset')
print('   Run: python init_postgres.py to recreate tables')

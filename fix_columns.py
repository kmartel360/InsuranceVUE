from sqlalchemy import create_engine, text

# Direct connection string
DATABASE_URL = "postgresql://insurance_user:adminadmin@192.168.0.19:6332/insurance_db"

engine = create_engine(DATABASE_URL)
with engine.begin() as conn:
    print("Widening policy_event columns...")
    conn.execute(text('ALTER TABLE policy_event ALTER COLUMN client_customer_code TYPE VARCHAR(20)'))
    conn.execute(text('ALTER TABLE policy_event ALTER COLUMN policy_number TYPE VARCHAR(64)'))
    # statement_month is YYYY-MM format, VARCHAR(7) is correct, no change needed
    
print('✅ Columns widened successfully:')
print('   - client_customer_code: VARCHAR(6) -> VARCHAR(20)')
print('   - policy_number: VARCHAR(7) -> VARCHAR(64)')

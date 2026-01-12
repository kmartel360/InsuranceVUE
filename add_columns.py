from app.extensions import db
from run import app
from sqlalchemy import text

app.app_context().push()

with db.engine.connect() as conn:
    try:
        conn.execute(text('ALTER TABLE policy_event ADD COLUMN policy_number VARCHAR(64)'))
        print('Added policy_number column')
    except Exception as e:
        print(f'policy_number: {e}')
    
    try:
        conn.execute(text('ALTER TABLE policy_event ADD COLUMN line_of_business_id INTEGER'))
        print('Added line_of_business_id column')
    except Exception as e:
        print(f'line_of_business_id: {e}')
    
    try:
        conn.execute(text('ALTER TABLE policy_event ADD COLUMN insurance_company_id INTEGER'))
        print('Added insurance_company_id column')
    except Exception as e:
        print(f'insurance_company_id: {e}')
    
    conn.commit()

print('Done!')

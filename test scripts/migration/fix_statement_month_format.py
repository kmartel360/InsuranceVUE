"""
Fix statement_month format in local database.
Converts YYYY-MM-DD dates to YYYY-MM strings to match production.
"""
from app import create_app
from app.extensions import db
from sqlalchemy import text

app = create_app()

with app.app_context():
    # Check current format
    result = db.session.execute(text(
        "SELECT COUNT(*), MIN(LENGTH(statement_month)), MAX(LENGTH(statement_month)) "
        "FROM policy_event WHERE statement_month IS NOT NULL"
    )).fetchone()
    
    print(f"Total records: {result[0]}")
    print(f"Min length: {result[1]}, Max length: {result[2]}")
    
    if result[2] > 7:
        print("\n⚠️  Found statement_month values longer than 7 characters")
        print("Converting YYYY-MM-DD to YYYY-MM format...\n")
        
        # Update all records: extract first 7 characters (YYYY-MM)
        update_result = db.session.execute(text(
            "UPDATE policy_event "
            "SET statement_month = SUBSTRING(statement_month, 1, 7) "
            "WHERE LENGTH(statement_month) > 7"
        ))
        
        db.session.commit()
        
        print(f"✓ Updated {update_result.rowcount} records")
        
        # Verify
        result = db.session.execute(text(
            "SELECT COUNT(*), MIN(LENGTH(statement_month)), MAX(LENGTH(statement_month)) "
            "FROM policy_event WHERE statement_month IS NOT NULL"
        )).fetchone()
        
        print(f"\nVerification:")
        print(f"Total records: {result[0]}")
        print(f"Min length: {result[1]}, Max length: {result[2]}")
        
        # Show samples
        samples = db.session.execute(text(
            "SELECT DISTINCT statement_month FROM policy_event "
            "ORDER BY statement_month DESC LIMIT 5"
        )).fetchall()
        
        print(f"\nSample values:")
        for row in samples:
            print(f"  {row[0]}")
        
        print("\n✓ Migration complete! Local DB now matches production format.")
    else:
        print("\n✓ All statement_month values are already in YYYY-MM format.")
        print("No migration needed.")

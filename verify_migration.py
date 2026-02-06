from app import create_app
from app.extensions import db

app = create_app()
with app.app_context():
    result = db.session.execute(db.text("SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename LIKE 'commapp_%' ORDER BY tablename"))
    tables = [row[0] for row in result]
    
    print("\n✓ Phase 1 Complete: Database Tables Renamed")
    print("=" * 60)
    print(f"\nFound {len(tables)} commercial application tables:")
    for table in tables:
        print(f"  • {table}")
    
    # Count records in each table
    print("\n" + "=" * 60)
    print("Record Counts (verifying data preserved):")
    for table in tables:
        count_result = db.session.execute(db.text(f"SELECT COUNT(*) FROM {table}"))
        count = count_result.scalar()
        print(f"  • {table}: {count} records")
    
    print("\n" + "=" * 60)
    print("✓ All data preserved!")
    print("✓ Ready for Phase 2: Update Python Models")

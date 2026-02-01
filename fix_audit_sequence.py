"""Fix audit_logs sequence that's out of sync"""
from app import create_app
from app.extensions import db

app = create_app()

with app.app_context():
    try:
        # Reset the audit_logs sequence to the max ID
        result = db.session.execute(db.text(
            "SELECT setval('audit_logs_id_seq', COALESCE((SELECT MAX(id) FROM audit_logs), 1), true)"
        ))
        db.session.commit()
        print("✅ Audit logs sequence reset successfully")
        
        # Show current sequence value
        result = db.session.execute(db.text("SELECT last_value FROM audit_logs_id_seq"))
        last_value = result.scalar()
        print(f"Current sequence value: {last_value}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        db.session.rollback()

from app import create_app
from app.extensions import db
from sqlalchemy import text

app = create_app()
with app.app_context():
    conn = db.engine.connect()
    try:
        conn.execute(text("ALTER TABLE account ADD COLUMN IF NOT EXISTS is_prospect BOOLEAN NOT NULL DEFAULT FALSE"))
        conn.execute(text("ALTER TABLE account ADD COLUMN IF NOT EXISTS lifecycle_status VARCHAR(32)"))
        conn.execute(text("ALTER TABLE account ADD COLUMN IF NOT EXISTS source VARCHAR(64)"))
        conn.execute(text("ALTER TABLE account ADD COLUMN IF NOT EXISTS prospect_stage VARCHAR(64)"))
        conn.execute(text("ALTER TABLE account ADD COLUMN IF NOT EXISTS converted_from_prospect_id INTEGER"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_account_is_prospect ON account (is_prospect)"))
        conn.commit()
        print('schema updated')
    except Exception as exc:
        conn.rollback()
        raise
    finally:
        conn.close()

import os

from sqlalchemy import create_engine, text


def main() -> None:
    url = os.getenv("DATABASE_URL")
    print("DATABASE_URL=", url)
    if not url:
        raise SystemExit("DATABASE_URL is not set")

    engine = create_engine(url, pool_pre_ping=True)
    with engine.connect() as conn:
        try:
            rows = conn.execute(text("select version_num from alembic_version")).fetchall()
            print("alembic_version:", rows)
        except Exception as exc:  # noqa: BLE001
            print("Failed to read alembic_version:", repr(exc))

        try:
            rows = conn.execute(text("select to_regclass('public.auto_coverage')")).fetchall()
            print("auto_coverage table:", rows)
        except Exception as exc:  # noqa: BLE001
            print("Failed to check auto_coverage table:", repr(exc))


if __name__ == "__main__":
    main()

import argparse
import os
import sqlite3
import sys
from pathlib import Path

from sqlalchemy import create_engine, select, text

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

def normalize_database_url(url: str) -> str:
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql://", 1)
    return url


def main() -> None:
    parser = argparse.ArgumentParser(description="Copy the local SQLite database to Neon PostgreSQL.")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    source_url = os.getenv("SQLITE_DATABASE_URL", "sqlite:///./bloomcraft.db")

    if args.dry_run:
        source_path = source_url.replace("sqlite:///./", "")
        with sqlite3.connect(source_path) as connection:
            tables = [
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
                )
            ]
            counts = {
                table: connection.execute(
                    f'SELECT COUNT(*) FROM "{table}"'
                ).fetchone()[0]
                for table in tables
            }
        print("SQLite source counts:")
        for name, count in counts.items():
            print(f"  {name}: {count}")
        return

    source = create_engine(source_url)
    destination_url = normalize_database_url(os.getenv("DATABASE_URL", ""))
    if not destination_url:
        raise SystemExit("DATABASE_URL is required.")
    if destination_url.startswith("sqlite"):
        raise SystemExit("DATABASE_URL must be a PostgreSQL URL.")

    from app import models
    from app.db import Base

    destination = create_engine(destination_url)

    Base.metadata.create_all(destination)
    with destination.begin() as connection:
        existing = connection.execute(
            text(
                "SELECT COUNT(*) FROM information_schema.tables "
                "WHERE table_schema='public' AND table_name='products'"
            )
        ).scalar()
        if existing:
            product_count = connection.execute(text("SELECT COUNT(*) FROM products")).scalar()
            if product_count:
                raise SystemExit("Destination database already contains products. Migration aborted.")

    with source.connect() as source_connection, destination.begin() as destination_connection:
        for table in Base.metadata.sorted_tables:
            rows = source_connection.execute(select(table)).mappings().all()
            if rows:
                destination_connection.execute(table.insert(), [dict(row) for row in rows])
            print(f"Copied {table.name}: {len(rows)} rows")


if __name__ == "__main__":
    main()

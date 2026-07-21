"""
Builds the persistent SQLite device-intelligence database at data/devices.db
(matching DATABASE_URL=sqlite:///./data/devices.db in .env).

Safe to re-run — deletes and recreates the file each time so the schema and
seed data always match app/services/llamaindex/device_seed_data.py.

Run with: python scripts/build_device_db.py
"""
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.llamaindex.device_seed_data import populate

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "devices.db"


def main():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    try:
        populate(conn)
    finally:
        conn.close()

    print(f"Built {DB_PATH} with tables: rooms, devices, events")


if __name__ == "__main__":
    main()

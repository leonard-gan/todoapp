"""Create todo.db, a SQLite database that mirrors the app's item shape.

Usage:  python init_db.py            (creates todo.db if it does not exist)
        python init_db.py --sample   (also inserts a few sample rows)

Safe to run more than once: it never drops or overwrites existing data.
"""
import os
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

DB_PATH = Path(os.environ.get("TODO_DB") or Path(__file__).with_name("todo.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id       INTEGER PRIMARY KEY,                       -- same ids as the app (ms timestamp)
    text     TEXT    NOT NULL CHECK (length(trim(text)) > 0),
    urgency  TEXT    CHECK (urgency IN ('low', 'medium', 'high')),  -- NULL = not set
    deadline TEXT    CHECK (deadline GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),  -- YYYY-MM-DD, NULL = none
    done     INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1)),
    tags     TEXT    NOT NULL DEFAULT '[]',                     -- JSON array of lowercase tag strings
    repeat   TEXT    CHECK (repeat IN ('daily', 'weekly', 'monthly'))  -- NULL = does not repeat
);

CREATE INDEX IF NOT EXISTS idx_items_deadline ON items (deadline);

-- Small key/value table for preferences, e.g. ('view', 'calendar').
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

# Columns added after the first release: (name, ADD COLUMN definition).
NEW_COLUMNS = [
    ("tags", "TEXT NOT NULL DEFAULT '[]'"),
    ("repeat", "TEXT CHECK (repeat IN ('daily', 'weekly', 'monthly'))"),
]


def migrate(con: sqlite3.Connection) -> None:
    """Upgrade an older items table in place. Idempotent; never drops data."""
    have = {r[1] for r in con.execute("PRAGMA table_info(items)")}
    for name, definition in NEW_COLUMNS:
        if name not in have:
            con.execute(f"ALTER TABLE items ADD COLUMN {name} {definition}")
    con.commit()


def main() -> None:
    con = sqlite3.connect(DB_PATH)
    con.executescript(SCHEMA)
    migrate(con)
    if "--sample" in sys.argv and con.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 0:
        today = date.today()
        day = lambda n: (today + timedelta(days=n)).isoformat()
        con.executemany(
            "INSERT INTO items (id, text, urgency, deadline, done, tags, repeat) VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (1, "Pay rent", "high", day(-2), 0, '["home"]', "monthly"),
                (2, "Email Sam", "low", day(8), 0, '["work"]', None),
                (3, "Prepare team presentation", "medium", day(3), 0, '["work"]', None),
                (4, "Buy groceries", None, None, 0, '["home"]', "weekly"),
                (5, "Book dentist", "medium", day(-5), 1, '[]', None),
            ],
        )
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM items").fetchone()[0]
    con.close()
    print(f"{DB_PATH.name} ready ({n} items)")


if __name__ == "__main__":
    main()

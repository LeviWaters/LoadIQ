"""
DATA TIER - database.py

Everything that talks to SQLite lives in this file. The rest of the app
never writes SQL directly; it calls these small functions instead.

Security note: every query uses "?" or ":name" placeholders. SQLite fills
in the values safely, which prevents SQL injection attacks.
"""
import sqlite3
from datetime import datetime

from flask import current_app, g

# The columns a user fills in on the load form (calculated values such as
# net profit are NOT stored; calculator.py works them out every time).
LOAD_FIELDS = [
    "load_number", "customer", "origin", "destination",
    "revenue", "loaded_miles", "empty_miles", "mpg",
    "fuel_price", "fuel_region", "fuel_price_source",
    "driver_pay_rate", "overhead_per_mile", "tolls", "other_expenses",
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS loads (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    load_number       TEXT    NOT NULL,
    customer          TEXT    NOT NULL,
    origin            TEXT    NOT NULL,
    destination       TEXT    NOT NULL,
    revenue           REAL    NOT NULL,
    loaded_miles      REAL    NOT NULL,
    empty_miles       REAL    NOT NULL DEFAULT 0,
    mpg               REAL    NOT NULL,
    fuel_price        REAL    NOT NULL,
    fuel_region       TEXT    NOT NULL DEFAULT 'NUS',
    fuel_price_source TEXT    NOT NULL DEFAULT 'Manual entry',
    driver_pay_rate   REAL    NOT NULL,
    overhead_per_mile REAL    NOT NULL DEFAULT 0,
    tolls             REAL    NOT NULL DEFAULT 0,
    other_expenses    REAL    NOT NULL DEFAULT 0,
    created_at        TEXT    NOT NULL,
    updated_at        TEXT    NOT NULL
);
"""


def get_db():
    """Open one database connection per web request and reuse it."""
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row  # lets us use row["customer"]
    return g.db


def close_db(error=None):
    """Flask calls this automatically at the end of every request."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Create the loads table if it does not exist yet."""
    get_db().executescript(SCHEMA)


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


# ---------- CREATE ----------
def create_load(data):
    """Insert a new load and return its new id."""
    values = {field: data[field] for field in LOAD_FIELDS}
    values["created_at"] = values["updated_at"] = _now()

    columns = ", ".join(values.keys())                     # load_number, customer, ...
    placeholders = ", ".join(":" + key for key in values)  # :load_number, :customer, ...
    db = get_db()
    cursor = db.execute(f"INSERT INTO loads ({columns}) VALUES ({placeholders})", values)
    db.commit()
    return cursor.lastrowid


# ---------- READ ----------
def get_load(load_id):
    """Return one load as a dict, or None if it does not exist."""
    row = get_db().execute("SELECT * FROM loads WHERE id = ?", (load_id,)).fetchone()
    return dict(row) if row else None


def get_all_loads():
    """Return every load, newest first."""
    rows = get_db().execute("SELECT * FROM loads ORDER BY id DESC").fetchall()
    return [dict(row) for row in rows]


def get_loads_by_ids(load_ids):
    """Return the loads whose ids are in the list (used by Compare)."""
    placeholders = ", ".join("?" for _ in load_ids)  # "?, ?, ?"
    rows = get_db().execute(
        f"SELECT * FROM loads WHERE id IN ({placeholders}) ORDER BY id", load_ids
    ).fetchall()
    return [dict(row) for row in rows]


# ---------- UPDATE ----------
def update_load(load_id, data):
    """Save edited values over an existing load."""
    values = {field: data[field] for field in LOAD_FIELDS}
    values["updated_at"] = _now()
    values["id"] = load_id

    assignments = ", ".join(f"{key} = :{key}" for key in values if key != "id")
    db = get_db()
    db.execute(f"UPDATE loads SET {assignments} WHERE id = :id", values)
    db.commit()


# ---------- DELETE ----------
def delete_load(load_id):
    db = get_db()
    db.execute("DELETE FROM loads WHERE id = ?", (load_id,))
    db.commit()

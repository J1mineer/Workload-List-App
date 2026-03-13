from __future__ import annotations
from .db import Database

SCHEMA_SQL = '''
CREATE TABLE IF NOT EXISTS entries (
    id INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    location TEXT NOT NULL,
    cae_no TEXT,
    oem TEXT,
    program TEXT,
    task_description TEXT,
    project_owner TEXT,
    status TEXT,
    received_date TEXT,
    planned_start_date TEXT,
    planned_due_date TEXT,
    actual_start_date TEXT,
    actual_due_date TEXT,
    date_closed TEXT,
    lead_group TEXT,
    engineers TEXT,
    remarks TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT
);

-- Ensure lookup tables exist (examples shown)
CREATE TABLE IF NOT EXISTS locations     (name TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS cae_values    (name TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS oems          (name TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS programs      (name TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS owners        (name TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS lead_groups   (name TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS engineers_lu  (name TEXT PRIMARY KEY);

-- Optional: location_prefixes for codegen (if not present)
CREATE TABLE IF NOT EXISTS location_prefixes (
    name   TEXT PRIMARY KEY,
    prefix TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sequences (
    location_prefix TEXT PRIMARY KEY,
    last_seq INTEGER NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_entries_code ON entries(code);
'''

def ensure_schema(db: Database) -> None:
    db.conn.executescript(SCHEMA_SQL)
    seed_lookups_from_entries(db)   # <- one-time (idempotent) safe seed
    db.commit()

def seed_lookups_from_entries(db: Database) -> None:
    """Fill lookup tables with distinct non-null values from entries (idempotent)."""
    # Map table -> column in entries
    pairs = [
        ('locations',     'location'),
        ('cae_values',    'cae_no'),
        ('oems',          'oem'),
        ('programs',      'program'),
        ('owners',        'project_owner'),
        ('lead_groups',   'lead_group'),
        ('engineers_lu',  'engineers')  # if you use comma-separated names, we still seed whole strings
    ]
    cur = db.conn.cursor()
    for table, col in pairs:
        cur.execute(f"INSERT OR IGNORE INTO {table}(name) SELECT DISTINCT {col} FROM entries WHERE {col} IS NOT NULL AND TRIM({col}) <> ''")
    db.conn.commit()
    
def add_column_if_missing(db: Database, table: str, column: str, sql_type: str, default_clause: str = "") -> None:
    cur = db.exec(f"PRAGMA table_info({table});")
    cols = [row['name'] for row in cur.fetchall()]
    if column not in cols:
        db.exec(f"ALTER TABLE {table} ADD COLUMN {column} {sql_type} {default_clause};")

def ensure_schema(db: Database) -> None:
    db.conn.executescript(SCHEMA_SQL)

    # Add 'active' flag to all lookup tables (default = 1)
    for t in ("locations","oems","programs","owners","lead_groups","engineers_lu","cae_values"):
        add_column_if_missing(db, t, "active", "INTEGER", "DEFAULT 1")

    db.commit()
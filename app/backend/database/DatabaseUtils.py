"""
All SQLite access for GSA goes through this module - no other file should
import sqlite3. The database location comes from [paths].database in config.
"""
import json
import sqlite3
from contextlib import contextmanager

from app.backend.config import get_config

# ALERT is for hardware faults (e.g. a rotator or SDR disconnecting) that the
# operator must see; the UI will surface these separately from ordinary logs.
LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "ALERT")

_SCHEMA = f"""
CREATE TABLE IF NOT EXISTS logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,                   -- UTC, "YYYY-MM-DD HH:MM:SS"
    source TEXT NOT NULL,
    level TEXT NOT NULL CHECK(level IN ({", ".join(f"'{lvl}'" for lvl in LOG_LEVELS)})),
    message TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS command_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    satellite TEXT NOT NULL,
    time_mode TEXT NOT NULL,                   -- 'passes' or 'manual'
    pass_count INTEGER,                        -- if time_mode == 'passes'
    start_time TEXT,                           -- if time_mode == 'manual', JSON [dd, mm, yyyy, hh, mm, ss]
    end_time TEXT,                             -- if time_mode == 'manual', JSON [dd, mm, yyyy, hh, mm, ss]
    is_transmit BOOLEAN NOT NULL,
    is_receive BOOLEAN NOT NULL,
    transmit_parameters TEXT,                  -- JSON list
    receive_parameters TEXT                    -- JSON list
);
"""


@contextmanager
def _connect():
    """Yields a connection that commits on success and rolls back on error."""
    conn = sqlite3.connect(get_config().paths.database, timeout=10)
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_db():
    """Create the database file and tables if they don't exist. Safe to call repeatedly."""
    get_config().paths.database.parent.mkdir(parents=True, exist_ok=True)
    with _connect() as conn:
        # WAL lets the web server read while the scheduler writes.
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(_SCHEMA)


# --- Logs -----------------------------------------------------------------

def add_log(timestamp, source, level, message):
    if level not in LOG_LEVELS:
        raise ValueError(f"Invalid log level {level!r}; use one of {LOG_LEVELS}")
    with _connect() as conn:
        conn.execute(
            "INSERT INTO logs (timestamp, source, level, message) VALUES (?, ?, ?, ?)",
            (timestamp, source, level, message),
        )


def fetch_logs():
    with _connect() as conn:
        return conn.execute("SELECT * FROM logs").fetchall()


def fetch_recent_logs(levels=LOG_LEVELS, limit=50):
    """Newest first."""
    placeholders = ", ".join("?" for _ in levels)
    with _connect() as conn:
        return conn.execute(
            f"SELECT * FROM logs WHERE level IN ({placeholders}) ORDER BY id DESC LIMIT ?",
            (*levels, limit),
        ).fetchall()


def clear_logs():
    with _connect() as conn:
        conn.execute("DELETE FROM logs")


# --- Command queue --------------------------------------------------------

def add_command(satellite, time_mode, pass_count, start_time, end_time,
                is_transmit, is_receive, transmit_params, receive_params):
    with _connect() as conn:
        conn.execute("""
            INSERT INTO command_queue (
                satellite, time_mode, pass_count, start_time, end_time,
                is_transmit, is_receive, transmit_parameters, receive_parameters
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            satellite,
            time_mode,
            pass_count,
            json.dumps(start_time) if start_time else None,
            json.dumps(end_time) if end_time else None,
            is_transmit,
            is_receive,
            json.dumps(transmit_params),
            json.dumps(receive_params),
        ))


def fetch_commands():
    with _connect() as conn:
        return conn.execute("SELECT * FROM command_queue").fetchall()


def fetch_queued_satellites():
    with _connect() as conn:
        return [row[0] for row in conn.execute("SELECT DISTINCT satellite FROM command_queue")]


def update_pass_count(command_id, pass_count):
    with _connect() as conn:
        conn.execute("UPDATE command_queue SET pass_count = ? WHERE id = ?", (pass_count, command_id))


def delete_command(command_id):
    with _connect() as conn:
        conn.execute("DELETE FROM command_queue WHERE id = ?", (command_id,))

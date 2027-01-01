import sys
from datetime import datetime, timezone

from app.backend.database import DatabaseUtils


def log(message, level="INFO"):
    """
    Prints a message and stores it in the logs table with a UTC timestamp,
    the calling module's name, and a level from DatabaseUtils.LOG_LEVELS
    (DEBUG, INFO, WARNING, ERROR, ALERT).
    """
    level = level.upper()
    if level not in DatabaseUtils.LOG_LEVELS:
        raise ValueError(f"Invalid log level {level!r}; use one of {DatabaseUtils.LOG_LEVELS}")

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    source = sys._getframe(1).f_globals.get("__name__", "unknown")

    print(f"[{timestamp}] [{source}] [{level}] {message}")

    # A failed log write must never take down tracking or reception.
    try:
        DatabaseUtils.add_log(timestamp, source, level, message)
    except Exception as e:
        print(f"[{timestamp}] [LogManager] [ERROR] Could not write log to database: {e}", file=sys.stderr)

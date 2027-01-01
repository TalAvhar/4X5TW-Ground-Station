"""
Downloads TLEs from the sources in [tle].sources, caches them on disk at
[paths].tle_cache, and serves them from memory via get_tle_lines().

Always read TLEs through get_tle_lines() - never `from TLECacheManager import`
the list itself, or you'll keep a stale copy after a refresh.
"""
import os
import threading
import time

import requests

from .config import get_config
from .LogManager import log

USER_AGENT = "GSA-GroundStation/0.1 (amateur satellite ground station)"

# Cleaned cache: [name, line1, line2, name, line1, line2, ...]
_tle_lines: list[str] = []


def get_tle_lines() -> list[str]:
    return _tle_lines


def _is_tle_line(line: str, number: str) -> bool:
    return len(line) == 69 and line.startswith(number + " ")


def parse_tle_text(text: str) -> list[str]:
    """Extract well-formed name/line1/line2 triplets, dropping headers, HTML error pages and other junk."""
    lines = [line.rstrip() for line in text.splitlines()]
    triplets = []
    i = 0
    while i < len(lines) - 2:
        name, line1, line2 = lines[i].strip(), lines[i + 1], lines[i + 2]
        if name and _is_tle_line(line1, "1") and _is_tle_line(line2, "2"):
            triplets.extend([name, line1, line2])
            i += 3
        else:
            i += 1
    return triplets


def download_and_save_tle() -> bool:
    """Fetch all sources and overwrite the cache file. Keeps the old cache if every source fails."""
    config = get_config()
    all_tle_lines = []

    for url in config.tle.sources:
        try:
            response = requests.get(url, timeout=20, headers={"User-Agent": USER_AGENT})
            response.raise_for_status()
            lines = parse_tle_text(response.text)
            if not lines:
                log(f"TLE source returned no valid TLEs: {url}", "WARNING")
                continue
            all_tle_lines.extend(lines)
            log(f"Fetched {len(lines) // 3} TLEs from {url}")
        except requests.RequestException as e:
            log(f"Failed to fetch TLEs from {url}: {e}", "WARNING")

    if not all_tle_lines:
        log("No TLEs fetched from any source. Keeping old cache.", "ERROR")
        return False

    cache_file = config.paths.tle_cache
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    tmp_file = cache_file.with_suffix(".tmp")
    tmp_file.write_text("\n".join(all_tle_lines) + "\n", encoding="utf-8")
    os.replace(tmp_file, cache_file)
    log(f"TLE cache updated: {len(all_tle_lines) // 3} entries")
    return True


def load_tle_into_memory():
    global _tle_lines
    cache_file = get_config().paths.tle_cache
    if not cache_file.exists():
        log(f"TLE cache file missing: {cache_file}", "ERROR")
        _tle_lines = []
        return
    _tle_lines = parse_tle_text(cache_file.read_text(encoding="utf-8"))
    log(f"Loaded {len(_tle_lines) // 3} TLEs into memory.")


def initialize_tle_cache():
    """Download TLEs if the cache is missing or older than [tle].refresh_hours, then load it."""
    config = get_config()
    cache_file = config.paths.tle_cache
    if not cache_file.exists():
        log("TLE cache not found. Downloading...")
        download_and_save_tle()
    else:
        age_hours = (time.time() - cache_file.stat().st_mtime) / 3600
        if age_hours >= config.tle.refresh_hours:
            log(f"TLE cache is {age_hours:.1f} hours old. Refreshing...")
            download_and_save_tle()
        else:
            log(f"TLE cache is fresh ({age_hours:.1f} hours old).")
    load_tle_into_memory()


def start_tle_manager():
    """Background thread that refreshes the cache every [tle].refresh_hours."""
    def tle_loop():
        while True:
            time.sleep(get_config().tle.refresh_hours * 3600)
            if download_and_save_tle():
                load_tle_into_memory()

    threading.Thread(target=tle_loop, daemon=True, name="tle-manager").start()
    log(f"TLE manager started (refresh every {get_config().tle.refresh_hours} h).")

import pytest

from app.backend import TLECacheManager, config

# Frozen TLE (epoch 2026-10-02) so pass predictions are deterministic.
ISS_TLE = [
    "ISS (ZARYA)",
    "1 25544U 98067A   26275.85265373  .00005805  00000+0  11452-3 0  9994",
    "2 25544  51.6313 127.2636 0006924 216.0999 143.9522 15.48720404588445",
]


@pytest.fixture(autouse=True)
def test_config(tmp_path, monkeypatch):
    """Default config, but with the database and caches in a temp directory."""
    local = tmp_path / "local.toml"
    local.write_text(
        "[paths]\n"
        f"database = '{(tmp_path / 'gsa.db').as_posix()}'\n"
        f"tle_cache = '{(tmp_path / 'tle_cache.txt').as_posix()}'\n"
    )
    monkeypatch.setenv("GSA_CONFIG", str(local))
    monkeypatch.setattr(TLECacheManager, "_tle_lines", list(ISS_TLE))
    return config.init_config()

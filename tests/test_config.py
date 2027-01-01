import pytest

from app.backend import config as C


def _load(tmp_path, text, **kwargs):
    f = tmp_path / "override.toml"
    f.write_text(text)
    return C.load_config(local_file=f, **kwargs)


@pytest.mark.parametrize("text", [
    "[station]\nlatitude = 1\n",                 # typo'd key
    "[rotator]\nmode = 'fake'\n",                # bad mode
    "[station]\nlatitude_deg = 'north'\n",       # wrong type
    "[stations]\nx = 1\n",                       # unknown section
    "[rotator]\npark_el = 120.0\n",              # park outside limits
    "[tracking]\nupdate_interval_s = 0\n",       # non-positive interval
])
def test_invalid_config_is_rejected(tmp_path, text):
    with pytest.raises(C.ConfigError):
        _load(tmp_path, text)


def test_local_overrides_merge_with_defaults(tmp_path):
    c = _load(tmp_path, "[station]\nname = 'Test'\n[rotator]\nmode = 'real'\n")
    assert c.station.name == "Test"
    assert c.station.latitude_deg == 32.1663
    assert c.rotator.mode == "real"


def test_simulate_flag_forces_enabled_devices(tmp_path):
    c = _load(tmp_path, "[rotator]\nmode = 'real'\n", simulate=True)
    assert c.rotator.mode == "simulated"
    assert c.antenna_switch.mode == "disabled"

"""Runs against the real Hamlib dummy rotator; skipped if rotctld isn't installed."""
import dataclasses
import socket
import time

import pytest

from app.backend.hardware import HardwareDisconnected, HardwareError
from app.backend.hardware.rotctld import RotctldRotator, find_rotctld

try:
    find_rotctld("auto")
except HardwareError:
    pytest.skip("rotctld not installed", allow_module_level=True)


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def rotator(test_config):
    cfg = dataclasses.replace(test_config.rotator, rotctld_port=_free_port())
    rot = RotctldRotator(cfg, simulated=True)
    rot.open()
    yield rot
    rot.close()


def test_dummy_rotator_moves(rotator):
    assert rotator.info.simulated
    rotator.set_position(30, 20)
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        az, el = rotator.get_position()
        if abs(az - 30) < 1 and abs(el - 20) < 1:
            break
        time.sleep(0.5)
    assert (az, el) == pytest.approx((30, 20), abs=1)
    rotator.check_alive()


def test_out_of_limits_is_refused(rotator):
    with pytest.raises(HardwareError):
        rotator.set_position(10, 95)


def test_killed_daemon_is_reported_not_retried(rotator):
    rotator._process.kill()
    rotator._process.wait()
    with pytest.raises(HardwareDisconnected):
        rotator.check_alive()

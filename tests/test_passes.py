from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from app.backend.passes import fit_to_rotator, plan_track, predict_passes
from app.backend.SatelliteTracker import doppler_factor, look_angles

START = datetime(2026, 10, 3, tzinfo=timezone.utc)


# --- fit_to_rotator: pure geometry ------------------------------------------

def test_track_inside_range_is_unchanged():
    az = np.array([100.0, 150.0, 200.0])
    el = np.array([5.0, 60.0, 5.0])
    mode, az_cmd, el_cmd = fit_to_rotator(az, el, 0, 360, 0, 90)
    assert mode == "normal"
    np.testing.assert_allclose(az_cmd, az)
    np.testing.assert_allclose(el_cmd, el)


def test_north_crossing_uses_overlap_without_jump():
    az = np.array([340.0, 355.0, 10.0, 25.0])
    el = np.array([5.0, 30.0, 30.0, 5.0])
    mode, az_cmd, _ = fit_to_rotator(az, el, 0, 450, 0, 90)
    assert mode == "normal"
    np.testing.assert_allclose(az_cmd, [340, 355, 370, 385])


def test_north_crossing_counterclockwise_shifts_into_overlap():
    az = np.array([25.0, 10.0, 355.0, 340.0])
    el = np.array([5.0, 30.0, 30.0, 5.0])
    mode, az_cmd, _ = fit_to_rotator(az, el, 0, 450, 0, 90)
    assert mode == "normal"
    np.testing.assert_allclose(az_cmd, [385, 370, 355, 340])


def test_north_crossing_without_overlap_flips_when_possible():
    az = np.array([340.0, 355.0, 10.0, 25.0])
    el = np.array([5.0, 30.0, 30.0, 5.0])
    mode, az_cmd, el_cmd = fit_to_rotator(az, el, 0, 360, 0, 180)
    assert mode == "flip"
    np.testing.assert_allclose(az_cmd, [160, 175, 190, 205])
    np.testing.assert_allclose(el_cmd, [175, 150, 150, 175])


def test_north_crossing_without_overlap_or_flip_swings():
    az = np.array([340.0, 355.0, 10.0, 25.0])
    el = np.array([5.0, 30.0, 30.0, 5.0])
    mode, az_cmd, _ = fit_to_rotator(az, el, 0, 360, 0, 90)
    assert mode == "swing"
    assert az_cmd.min() >= 0 and az_cmd.max() <= 360


# --- prediction and planning with a real orbit -------------------------------

def test_predict_passes_are_ordered_and_above_threshold(test_config):
    passes = predict_passes("ISS", START, START + timedelta(hours=24))
    assert len(passes) >= 3
    min_el = test_config.station.min_elevation_deg
    for p in passes:
        assert p.aos < p.tca < p.los
        assert timedelta(minutes=1) < p.duration < timedelta(minutes=15)
        assert p.max_elevation_deg >= min_el
        el_aos, _ = look_angles("ISS", p.aos)
        assert el_aos == pytest.approx(min_el, abs=0.5)
    assert all(a.los < b.aos for a, b in zip(passes, passes[1:]))


def test_pass_in_progress_starts_now():
    first = predict_passes("ISS", START, START + timedelta(hours=24))[0]
    mid = first.aos + first.duration / 2
    p = predict_passes("ISS", mid, mid + timedelta(hours=1))[0]
    assert p.aos == mid and p.los == pytest.approx(first.los, abs=timedelta(seconds=2))


def test_plan_stays_within_rotator_limits(test_config):
    rot = test_config.rotator
    for p in predict_passes("ISS", START, START + timedelta(hours=24)):
        plan = plan_track(p, rot)
        assert rot.az_min <= plan.azimuth.min() and plan.azimuth.max() <= rot.az_max
        assert rot.el_min <= plan.elevation.min() and plan.elevation.max() <= rot.el_max
        # Outside "swing" mode, consecutive 1 s steps never jump.
        if plan.mode != "swing":
            assert np.abs(np.diff(plan.azimuth)).max() < 20


# --- Doppler ------------------------------------------------------------------

def test_doppler_sign_and_magnitude():
    p = predict_passes("ISS", START, START + timedelta(hours=24))[0]
    approaching = doppler_factor("ISS", p.aos + timedelta(seconds=30))
    receding = doppler_factor("ISS", p.los - timedelta(seconds=30))
    assert approaching > 1 > receding
    # LEO range rate is at most ~7.5 km/s -> |shift| < 2.5e-5 of the carrier.
    assert abs(approaching - 1) < 2.6e-5 and abs(receding - 1) < 2.6e-5

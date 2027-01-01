"""
Pass prediction and rotator track planning. Pure computation - no hardware.

A TrackPlan is the az/el path for one pass, already converted into positions
the configured rotator can physically reach (see fit_to_rotator).
"""
import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import numpy as np

from .config import RotatorConfig, get_config
from .SatelliteTracker import load_satellite, station_observer, timescale

TRACK_STEP_S = 1.0


@dataclass(frozen=True)
class Pass:
    satellite: str
    aos: datetime            # acquisition of signal: rises above min elevation
    tca: datetime            # time of closest approach (highest elevation)
    los: datetime            # loss of signal: sets below min elevation
    max_elevation_deg: float

    @property
    def duration(self) -> timedelta:
        return self.los - self.aos


def predict_passes(satellite_name: str, start: datetime, end: datetime,
                   min_elevation_deg: float | None = None) -> list[Pass]:
    """
    Passes whose AOS falls between start and end. A pass already in progress
    at `start` is included with aos = start. Times are timezone-aware UTC.
    """
    if min_elevation_deg is None:
        min_elevation_deg = get_config().station.min_elevation_deg
    ts = timescale()
    satellite = load_satellite(satellite_name)
    observer = station_observer()
    difference = satellite - observer

    def elevation_at(t):
        return difference.at(t).altaz()[0].degrees

    # Search past `end` so a pass that starts before `end` also gets its LOS.
    t0, t1 = ts.from_datetime(start), ts.from_datetime(end + timedelta(hours=2))
    times, events = satellite.find_events(observer, t0, t1, altitude_degrees=min_elevation_deg)

    passes = []
    aos = start if elevation_at(t0) >= min_elevation_deg else None
    tca = None
    for t, event in zip(times, events):
        if event == 0:
            aos, tca = t.utc_datetime(), None
        elif event == 1 and aos is not None:
            # Keep the highest culmination if a pass has more than one.
            if tca is None or elevation_at(t) > elevation_at(ts.from_datetime(tca)):
                tca = t.utc_datetime()
        elif event == 2 and aos is not None:
            los = t.utc_datetime()
            if tca is None:
                tca = aos if elevation_at(ts.from_datetime(aos)) > elevation_at(t) else los
            if aos <= end:
                passes.append(Pass(satellite_name, aos, tca, los,
                                   float(elevation_at(ts.from_datetime(tca)))))
            aos, tca = None, None
    return passes


def sky_track(pass_: Pass, step_s: float = TRACK_STEP_S):
    """Raw (posix_times, azimuth_deg, elevation_deg) arrays across the pass."""
    ts = timescale()
    difference = load_satellite(pass_.satellite) - station_observer()
    start, end = pass_.aos.timestamp(), pass_.los.timestamp()
    posix = np.arange(start, end + step_s, step_s)
    posix[-1] = min(posix[-1], end)
    times = ts.from_datetimes([datetime.fromtimestamp(p, timezone.utc) for p in posix])
    alt, az, _ = difference.at(times).altaz()
    return posix, az.degrees, alt.degrees


def _fit_azimuth(az_unwrapped: np.ndarray, az_min: float, az_max: float) -> np.ndarray | None:
    """Shift a continuous azimuth track by a multiple of 360 so it fits [az_min, az_max], if possible."""
    k_low = math.ceil((az_min - az_unwrapped.min()) / 360)
    k_high = math.floor((az_max - az_unwrapped.max()) / 360)
    if k_low > k_high:
        return None
    return az_unwrapped + 360 * k_low


def fit_to_rotator(az_deg: np.ndarray, el_deg: np.ndarray, az_min: float, az_max: float,
                   el_min: float, el_max: float) -> tuple[str, np.ndarray, np.ndarray]:
    """
    Convert a sky track into rotator positions. Returns (mode, azimuth, elevation):
      "normal" - the track fits the rotator's azimuth range without a jump
      "flip"   - the rotator goes over the top (needs el_max ~180): az+180, el -> 180-el
      "swing"  - nothing fits; the rotator will swing around once mid-pass
    """
    az_unwrapped = np.degrees(np.unwrap(np.radians(az_deg)))

    fitted = _fit_azimuth(az_unwrapped, az_min, az_max)
    if fitted is not None:
        return "normal", fitted, np.clip(el_deg, el_min, el_max)

    el_flipped = 180.0 - el_deg
    if el_flipped.max() <= el_max and el_flipped.min() >= el_min:
        fitted = _fit_azimuth(az_unwrapped + 180.0, az_min, az_max)
        if fitted is not None:
            return "flip", fitted, el_flipped

    wrapped = az_min + np.mod(az_unwrapped - az_min, 360.0)
    return "swing", np.clip(wrapped, az_min, az_max), np.clip(el_deg, el_min, el_max)


@dataclass(frozen=True)
class TrackPlan:
    pass_: Pass
    mode: str
    times: np.ndarray        # posix seconds
    azimuth: np.ndarray      # rotator azimuth commands, degrees
    elevation: np.ndarray    # rotator elevation commands, degrees

    @property
    def start_position(self) -> tuple[float, float]:
        return float(self.azimuth[0]), float(self.elevation[0])

    def position_at(self, when: datetime) -> tuple[float, float]:
        """Interpolated rotator position at `when`, held at the ends outside the pass."""
        t = when.timestamp()
        return (float(np.interp(t, self.times, self.azimuth)),
                float(np.interp(t, self.times, self.elevation)))


def plan_track(pass_: Pass, rotator: RotatorConfig) -> TrackPlan:
    posix, az, el = sky_track(pass_)
    mode, az_cmd, el_cmd = fit_to_rotator(az, el, rotator.az_min, rotator.az_max,
                                          rotator.el_min, rotator.el_max)
    return TrackPlan(pass_, mode, posix, az_cmd, el_cmd)

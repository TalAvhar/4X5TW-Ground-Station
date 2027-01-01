"""
Drives the rotator through one planned pass: pre-position, wait for AOS,
follow the plan until LOS, then park. Any hardware error ends tracking and
is reported as a fault - it is never retried.
"""
import math
import threading
from datetime import datetime, timedelta, timezone

from .config import get_config
from .hardware import HardwareError, HardwareManager
from .LogManager import log
from .passes import TrackPlan


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _pointing_error(az1: float, el1: float, az2: float, el2: float) -> float:
    """Angle in degrees between two az/el directions (rotator coordinates, so flip mode works too)."""
    a1, e1, a2, e2 = map(math.radians, (az1, el1, az2, el2))
    cos_angle = (math.sin(e1) * math.sin(e2) + math.cos(e1) * math.cos(e2) * math.cos(a1 - a2))
    return math.degrees(math.acos(max(-1.0, min(1.0, cos_angle))))


def run_tracking(plan: TrackPlan, hardware: HardwareManager, stop_event: threading.Event) -> None:
    cfg = get_config().tracking
    rotator = hardware.rotator
    sat = plan.pass_.satellite
    try:
        az, el = plan.start_position
        log(f"Pre-positioning rotator for {sat}: az={az:.1f} el={el:.1f}")
        rotator.set_position(az, el)

        wait_s = (plan.pass_.aos - _now()).total_seconds()
        if wait_s > 0 and stop_event.wait(wait_s):
            return

        log(f"Tracking {sat} ({plan.mode} mode) until {plan.pass_.los:%H:%M:%S} UTC")
        last = None
        max_error = 0.0
        lead = timedelta(seconds=cfg.update_interval_s)
        while _now() < plan.pass_.los and not stop_event.is_set():
            # Reading the position every update shows the real pointing error and
            # catches a dead controller within one interval. (Hamlib's dummy
            # rotator also only advances its simulated motion when read.)
            current_az, current_el = rotator.get_position()
            want_az, want_el = plan.position_at(_now())
            max_error = max(max_error, _pointing_error(want_az, want_el, current_az, current_el))

            # Aim where the satellite will be by the next update, not where it was.
            az, el = plan.position_at(_now() + lead)
            if last is None or max(abs(az - last[0]), abs(el - last[1])) >= cfg.min_move_deg:
                rotator.set_position(az, el)
                last = (az, el)
            stop_event.wait(cfg.update_interval_s)

        log(f"Tracking of {sat} finished (max pointing error {max_error:.1f}°). Parking rotator.")
        rotator.park()
    except HardwareError as e:
        hardware.report_fault("rotator", e)

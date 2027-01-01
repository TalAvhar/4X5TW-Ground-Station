"""
Command scheduler: turns queued commands into concrete passes and runs a
session (pre-position, track, receive, transmit) for each.

Time modes of a queued command:
  "passes" - the next `pass_count` passes of the satellite
  "manual" - every pass whose AOS falls between start_time and end_time
             (just the first pass after start_time if there is no end_time)

Only one session runs at a time - there is one antenna. When passes overlap,
the one that starts first wins and the other is skipped with a warning.
"""
import json
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from .config import get_config
from .database import DatabaseUtils
from .hardware import HardwareManager
from .LogManager import log
from .passes import Pass, plan_track, predict_passes
from .tracking import run_tracking

TICK_S = 10
PREDICTION_CACHE_S = 600


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_time_list(value) -> datetime | None:
    """[dd, mm, yyyy, hh, mm, ss] (as stored by the UI) -> UTC datetime."""
    if not value:
        return None
    d, mo, y, h, mi, s = json.loads(value) if isinstance(value, str) else value
    return datetime(y, mo, d, h, mi, s, tzinfo=timezone.utc)


@dataclass(frozen=True)
class QueuedCommand:
    id: int
    satellite: str
    time_mode: str
    pass_count: int | None
    start_time: datetime | None
    end_time: datetime | None
    is_transmit: bool
    is_receive: bool
    transmit_params: list
    receive_params: list

    @classmethod
    def from_row(cls, row) -> "QueuedCommand":
        (id_, satellite, time_mode, pass_count, start, end,
         is_tx, is_rx, tx, rx) = row
        return cls(id_, satellite, time_mode, pass_count,
                   _parse_time_list(start), _parse_time_list(end),
                   bool(is_tx), bool(is_rx),
                   json.loads(tx) if tx else [], json.loads(rx) if rx else [])


@dataclass
class Session:
    command: QueuedCommand
    pass_: Pass
    stop_event: threading.Event
    thread: threading.Thread | None = None
    tracking_mode: str | None = None


class Scheduler:
    def __init__(self, hardware: HardwareManager):
        self.hardware = hardware
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._session: Session | None = None
        self._handled: list[tuple[int, Pass]] = []  # passes already run or skipped
        self._reported_errors: set[int] = set()    # command ids whose error was logged
        self._predictions: dict[str, tuple[float, list[Pass]]] = {}
        self._upcoming: list[tuple[Pass, QueuedCommand]] = []

    # --- lifecycle ----------------------------------------------------------

    def start(self) -> None:
        threading.Thread(target=self._loop, daemon=True, name="scheduler").start()
        log("Scheduler started.")

    def stop(self) -> None:
        self._stop.set()
        with self._lock:
            session = self._session
        if session:
            session.stop_event.set()
            if session.thread:
                session.thread.join(timeout=10)

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                self._tick(_now())
            except Exception as e:
                log(f"Scheduler error: {e}", "ERROR")
            self._stop.wait(TICK_S)

    # --- planning -----------------------------------------------------------

    def _passes_for(self, satellite: str, now: datetime) -> list[Pass]:
        """Predicted passes for the next horizon, cached for a few minutes."""
        cached = self._predictions.get(satellite)
        if cached is None or time.monotonic() - cached[0] > PREDICTION_CACHE_S:
            horizon = timedelta(hours=get_config().tracking.schedule_horizon_hours)
            cached = (time.monotonic(), predict_passes(satellite, now, now + horizon))
            self._predictions[satellite] = cached
        return [p for p in cached[1] if p.los > now]

    def _next_pass(self, cmd: QueuedCommand, now: datetime) -> Pass | None:
        if cmd.time_mode == "manual":
            if cmd.start_time is None:
                self._report_once(cmd, "manual command has no start time")
                return None
            if cmd.end_time is not None and now > cmd.end_time:
                log(f"Manual window for {cmd.satellite} (command {cmd.id}) has ended; removing it.")
                DatabaseUtils.delete_command(cmd.id)
                return None
            passes = [p for p in self._passes_for(cmd.satellite, now)
                      if p.los >= cmd.start_time and (cmd.end_time is None or p.aos <= cmd.end_time)]
        elif cmd.time_mode == "passes":
            if not cmd.pass_count or cmd.pass_count <= 0:
                DatabaseUtils.delete_command(cmd.id)
                return None
            passes = self._passes_for(cmd.satellite, now)
        else:
            self._report_once(cmd, f"unknown time mode {cmd.time_mode!r}")
            return None

        for p in passes:
            if not self._is_handled(cmd.id, p):
                return p
        return None

    def _is_handled(self, command_id: int, pass_: Pass) -> bool:
        # Matched by time window, not exact times: re-predicting a pass (new TLEs,
        # or a restart mid-pass) can shift its AOS/TCA slightly.
        return any(cid == command_id and h.aos <= pass_.tca <= h.los
                   for cid, h in self._handled)

    def _report_once(self, cmd: QueuedCommand, problem: str) -> None:
        if cmd.id not in self._reported_errors:
            self._reported_errors.add(cmd.id)
            log(f"Command {cmd.id} ({cmd.satellite}) can't be scheduled: {problem}. "
                "It stays in the queue.", "ERROR")

    def _consume(self, cmd: QueuedCommand) -> None:
        """Update the queue after a session for `cmd` starts."""
        if cmd.time_mode == "passes":
            if cmd.pass_count - 1 > 0:
                DatabaseUtils.update_pass_count(cmd.id, cmd.pass_count - 1)
            else:
                DatabaseUtils.delete_command(cmd.id)
        elif cmd.time_mode == "manual" and cmd.end_time is None:
            DatabaseUtils.delete_command(cmd.id)

    def _tick(self, now: datetime) -> None:
        with self._lock:
            if self._session and not self._session.thread.is_alive():
                self._session = None

        candidates = []
        for row in DatabaseUtils.fetch_commands():
            cmd = QueuedCommand.from_row(row)
            try:
                p = self._next_pass(cmd, now)
            except Exception as e:
                self._report_once(cmd, str(e))
                continue
            if p is not None:
                candidates.append((p, cmd))
        candidates.sort(key=lambda c: c[0].aos)

        lead = timedelta(seconds=get_config().tracking.preposition_lead_s)
        for p, cmd in candidates:
            if now < p.aos - lead:
                break
            self._handled.append((cmd.id, p))
            self._handled = [(cid, h) for cid, h in self._handled if h.los > now - timedelta(hours=1)]
            with self._lock:
                busy = self._session
            if busy:
                log(f"Skipping {p.satellite} pass at {p.aos:%H:%M} UTC (command {cmd.id}): "
                    f"antenna busy with {busy.pass_.satellite}.", "WARNING")
                continue
            self._start_session(cmd, p)
            self._consume(cmd)

        self._upcoming = [(p, cmd) for p, cmd in candidates if not self._is_handled(cmd.id, p)]

    # --- sessions -----------------------------------------------------------

    def _start_session(self, cmd: QueuedCommand, pass_: Pass) -> None:
        session = Session(cmd, pass_, threading.Event())
        session.thread = threading.Thread(target=self._run_session, args=(session,),
                                          daemon=True, name=f"session-{cmd.satellite}")
        with self._lock:
            self._session = session
        session.thread.start()

    def _run_session(self, session: Session) -> None:
        cmd, p = session.command, session.pass_
        log(f"Session for {p.satellite}: AOS {p.aos:%H:%M:%S}, LOS {p.los:%H:%M:%S} UTC, "
            f"max elevation {p.max_elevation_deg:.0f}°")

        workers = []
        if self.hardware.is_usable("rotator"):
            plan = plan_track(p, get_config().rotator)
            session.tracking_mode = plan.mode
            if plan.mode == "swing":
                log(f"{p.satellite} pass doesn't fit the rotator's range; "
                    "it will swing around once mid-pass.", "WARNING")
            workers.append(threading.Thread(target=run_tracking,
                                            args=(plan, self.hardware, session.stop_event),
                                            daemon=True, name=f"tracking-{p.satellite}"))
        else:
            log(f"No usable rotator - {p.satellite} pass runs without tracking.", "WARNING")

        if cmd.is_receive:
            log("Receive requested, but reception isn't available yet "
                "(GNU Radio integration is the next step).", "WARNING")
        if cmd.is_transmit:
            log("Transmit requested, but transmitting is disabled until the transmit step.", "WARNING")

        for worker in workers:
            worker.start()
        remaining = (p.los - _now()).total_seconds()
        if remaining > 0:
            session.stop_event.wait(remaining)
        session.stop_event.set()
        for worker in workers:
            worker.join(timeout=30)
        log(f"Session for {p.satellite} ended.")

    # --- status for the UI ----------------------------------------------------

    def status(self) -> dict:
        def pass_info(p: Pass, cmd: QueuedCommand) -> dict:
            return {
                "satellite": p.satellite,
                "command_id": cmd.id,
                "aos": p.aos.isoformat(),
                "tca": p.tca.isoformat(),
                "los": p.los.isoformat(),
                "max_elevation_deg": round(p.max_elevation_deg, 1),
            }

        with self._lock:
            session = self._session
        active = None
        if session and session.thread.is_alive():
            active = pass_info(session.pass_, session.command) | {"tracking_mode": session.tracking_mode}
        return {
            "active_session": active,
            "upcoming": [pass_info(p, cmd) for p, cmd in self._upcoming[:10]],
        }

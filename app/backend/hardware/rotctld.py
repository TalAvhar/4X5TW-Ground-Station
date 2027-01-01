"""
Rotator support through Hamlib's rotctld, which covers every rotator Hamlib
supports (GS-232, Easycomm, SPID, ...). Simulated mode runs rotctld with
model 1 (Hamlib's dummy rotator), which slews like a real one.

Talks rotctld's extended protocol: each command is prefixed with "+" and every
reply ends with a line "RPRT <code>" (0 = success, negative = Hamlib error).
"""
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path

import psutil
from serial.tools import list_ports

from ..config import PROJECT_ROOT, RotatorConfig, get_config
from ..LogManager import log
from .base import DeviceInfo, HardwareDisconnected, HardwareError, HardwareNotFound, Rotator

DUMMY_MODEL = 1
SOCKET_TIMEOUT_S = 10.0
DAEMON_START_TIMEOUT_S = 5.0
# Hamlib error codes meaning the controller stopped answering:
# timeout, I/O error, protocol error, bus error.
DISCONNECT_CODES = {5, 6, 8, 13}


def find_rotctld(configured: str) -> str:
    if configured != "auto":
        if Path(configured).exists() or shutil.which(configured):
            return configured
        raise HardwareNotFound(f"rotctld not found at [rotator].rotctld_path = {configured!r}")
    on_path = shutil.which("rotctld")
    if on_path:
        return on_path
    bundled = sorted(PROJECT_ROOT.glob("Tools/hamlib-*/bin/rotctld*"))
    if bundled:
        return str(bundled[-1])
    raise HardwareNotFound(
        "rotctld (Hamlib) not found. Install Hamlib, put it on PATH or in Tools/, "
        "or set [rotator].rotctld_path.")


def _port_in_use(host: str, port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex((host, port)) == 0


def _stop_leftover_rotctld(port: int) -> bool:
    """Stop a rotctld left listening on `port` by a previous GSA run that crashed. True if one was stopped."""
    stopped = False
    for proc in psutil.process_iter(["pid", "name", "cmdline"]):
        name = (proc.info["name"] or "").lower()
        cmdline = proc.info["cmdline"] or []
        if name.startswith("rotctld") and "-t" in cmdline and str(port) in cmdline:
            log(f"Stopping leftover rotctld (pid {proc.info['pid']}) from a previous run.", "WARNING")
            try:
                proc.terminate()
                proc.wait(timeout=3)
                stopped = True
            except psutil.Error:
                pass
    return stopped


class RotctldConnection:
    """A TCP connection to rotctld. Thread-safe: one command at a time."""

    def __init__(self, host: str, port: int):
        self._lock = threading.Lock()
        self._buffer = b""
        try:
            self._sock = socket.create_connection((host, port), timeout=SOCKET_TIMEOUT_S)
        except OSError as e:
            raise HardwareNotFound(f"Cannot connect to rotctld at {host}:{port}: {e}") from e

    def command(self, cmd: str) -> list[str]:
        """Send one command; return the reply lines before RPRT. Raises on any error."""
        with self._lock:
            try:
                self._sock.sendall(f"+{cmd}\n".encode())
                lines = []
                while True:
                    while b"\n" not in self._buffer:
                        chunk = self._sock.recv(4096)
                        if not chunk:
                            raise HardwareDisconnected("rotctld closed the connection")
                        self._buffer += chunk
                    raw, self._buffer = self._buffer.split(b"\n", 1)
                    line = raw.decode(errors="replace").strip()
                    if line.startswith("RPRT"):
                        code = abs(int(line.split()[1]))
                        break
                    lines.append(line)
            except OSError as e:
                raise HardwareDisconnected(f"Lost connection to rotctld: {e}") from e
        if code in DISCONNECT_CODES:
            raise HardwareDisconnected(f"Rotator stopped responding to {cmd!r} (Hamlib error -{code})")
        if code != 0:
            raise HardwareError(f"Rotator rejected {cmd!r} (Hamlib error -{code})")
        return lines

    def close(self):
        try:
            self._sock.close()
        except OSError:
            pass


class RotctldRotator(Rotator):
    def __init__(self, config: RotatorConfig, simulated: bool):
        self._config = config
        self._simulated = simulated
        self._process: subprocess.Popen | None = None
        self._connection: RotctldConnection | None = None
        self._description = "not opened"

    # --- lifecycle ----------------------------------------------------------

    def open(self) -> None:
        try:
            self._open()
        except BaseException:
            self.close()  # never leave a half-started rotctld behind
            raise

    def _open(self) -> None:
        cfg = self._config
        if not cfg.spawn_rotctld:
            self._connect_and_verify()
            self._description = f"external rotctld at {cfg.rotctld_host}:{cfg.rotctld_port}"
            return

        if _port_in_use(cfg.rotctld_host, cfg.rotctld_port) and _stop_leftover_rotctld(cfg.rotctld_port):
            time.sleep(0.5)
        if _port_in_use(cfg.rotctld_host, cfg.rotctld_port):
            raise HardwareError(
                f"Port {cfg.rotctld_port} is already in use - is another rotctld running? "
                "Stop it, or set [rotator].spawn_rotctld = false to use it.")

        if self._simulated:
            self._start_daemon(DUMMY_MODEL, serial_port=None)
            self._description = "Hamlib dummy rotator (simulated)"
            return

        candidates = [p.device for p in list_ports.comports()] if cfg.device == "auto" else [cfg.device]
        if not candidates:
            raise HardwareNotFound("No serial ports found - is the rotator controller plugged in?")
        failures = []
        for port in candidates:
            try:
                self._start_daemon(cfg.hamlib_model, serial_port=port)
                self._description = f"Hamlib model {cfg.hamlib_model} on {port}"
                return
            except HardwareError as e:
                failures.append(f"{port}: {e}")
                self.close()
        raise HardwareNotFound(
            f"No rotator (Hamlib model {cfg.hamlib_model}) answered on: " + "; ".join(failures))

    def _start_daemon(self, model: int, serial_port: str | None) -> None:
        """Start rotctld and wait until the rotator answers a position query."""
        cfg = self._config
        args = [find_rotctld(cfg.rotctld_path), "-m", str(model),
                "-T", cfg.rotctld_host, "-t", str(cfg.rotctld_port)]
        if serial_port:
            args += ["-r", serial_port, "-s", str(cfg.baud_rate)]

        log_path = get_config().paths.database.parent / "rotctld.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with open(log_path, "w") as log_file:
            self._process = subprocess.Popen(args, stdout=log_file, stderr=subprocess.STDOUT)

        # rotctld can refuse or drop connections while it is still starting up,
        # so the first contact is attempted until the startup deadline. This is
        # startup only - once running, any failure is reported, never retried.
        deadline = time.monotonic() + DAEMON_START_TIMEOUT_S
        last_error = None
        while time.monotonic() < deadline:
            if self._process.poll() is not None:
                tail = log_path.read_text(errors="replace").strip().splitlines()[-2:]
                raise HardwareNotFound(f"rotctld exited at startup: {' / '.join(tail)}")
            try:
                self._connect_and_verify()
                return
            except HardwareError as e:
                last_error = e
                if self._connection:
                    self._connection.close()
                    self._connection = None
                time.sleep(0.2)
        raise HardwareNotFound(f"rotctld started but the rotator did not answer: {last_error}")

    def _connect_and_verify(self) -> None:
        self._connection = RotctldConnection(self._config.rotctld_host, self._config.rotctld_port)
        self.get_position()

    def close(self) -> None:
        if self._connection:
            self._connection.close()
            self._connection = None
        if self._process and self._process.poll() is None:
            self._process.terminate()
            try:
                self._process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self._process.kill()
        self._process = None

    def check_alive(self) -> None:
        if self._process is not None and self._process.poll() is not None:
            raise HardwareDisconnected(f"rotctld exited unexpectedly (code {self._process.returncode})")
        self.get_position()

    @property
    def info(self) -> DeviceInfo:
        return DeviceInfo("rotator", self._description, self._simulated)

    # --- motion -------------------------------------------------------------

    def _command(self, cmd: str) -> list[str]:
        if self._connection is None:
            raise HardwareDisconnected("Rotator is not connected")
        return self._connection.command(cmd)

    def set_position(self, azimuth_deg: float, elevation_deg: float) -> None:
        cfg = self._config
        if not (cfg.az_min <= azimuth_deg <= cfg.az_max and cfg.el_min <= elevation_deg <= cfg.el_max):
            raise HardwareError(
                f"Position az={azimuth_deg:.1f} el={elevation_deg:.1f} is outside the rotator limits")
        self._command(f"P {azimuth_deg:.2f} {elevation_deg:.2f}")

    def get_position(self) -> tuple[float, float]:
        values = {}
        for line in self._command("p"):
            key, _, value = line.partition(":")
            if key in ("Azimuth", "Elevation"):
                values[key] = float(value)
        if len(values) != 2:
            raise HardwareError("Unexpected get_pos reply from rotctld")
        return values["Azimuth"], values["Elevation"]

    def stop(self) -> None:
        self._command("S")

    def park(self) -> None:
        self.set_position(self._config.park_az, self._config.park_el)

"""
Opens the configured devices, watches their health, and records faults.

A device that fails a health check is marked faulted and an ALERT is logged.
It is never reconnected automatically - fix the hardware and restart GSA.
"""
import threading

from ..config import Config
from ..LogManager import log
from .base import Device, HardwareError, HardwareNotFound
from .rotctld import RotctldRotator
from .simulated import SimulatedAntennaSwitch, SimulatedSDR

DEVICE_KINDS = ("rotator", "sdr", "antenna_switch")


def _build_device(kind: str, mode: str, config: Config) -> Device:
    if kind == "rotator":
        return RotctldRotator(config.rotator, simulated=(mode == "simulated"))
    if kind == "sdr":
        if mode == "simulated":
            return SimulatedSDR(config.sdr)
        raise HardwareNotFound(
            "Real SDR support arrives with the GNU Radio integration. "
            "For now set [sdr] mode to \"simulated\" or \"disabled\".")
    if kind == "antenna_switch":
        if mode == "simulated":
            return SimulatedAntennaSwitch(config.antenna_switch)
        raise HardwareNotFound(
            "No relay-board driver exists yet. "
            "For now set [antenna_switch] mode to \"simulated\" or \"disabled\".")
    raise ValueError(kind)


class HardwareManager:
    def __init__(self, config: Config):
        self._config = config
        self._devices: dict[str, Device] = {}
        self._faults: dict[str, str] = {}
        self._lock = threading.Lock()
        self._stop = threading.Event()

    @property
    def rotator(self):
        return self._devices.get("rotator")

    @property
    def sdr(self):
        return self._devices.get("sdr")

    @property
    def antenna_switch(self):
        return self._devices.get("antenna_switch")

    def open_all(self) -> None:
        """Open every enabled device. On any failure, closes what was opened and re-raises."""
        modes = self._config.device_modes()
        try:
            for kind in DEVICE_KINDS:
                mode = modes[kind]
                if mode == "disabled":
                    log(f"{kind}: disabled")
                    continue
                device = _build_device(kind, mode, self._config)
                device.open()
                self._devices[kind] = device
                log(f"{kind}: {device.info.description}",
                    "WARNING" if device.info.simulated else "INFO")
        except HardwareError:
            self.close_all()
            raise

    def close_all(self) -> None:
        self._stop.set()
        for kind, device in list(self._devices.items()):
            try:
                device.close()
            except Exception as e:
                log(f"Error closing {kind}: {e}", "WARNING")
        self._devices.clear()

    def is_usable(self, kind: str) -> bool:
        with self._lock:
            return kind in self._devices and kind not in self._faults

    def report_fault(self, kind: str, error: Exception) -> None:
        """Mark a device faulted and raise an ALERT (once per device)."""
        with self._lock:
            if kind in self._faults:
                return
            self._faults[kind] = str(error)
        log(f"{kind} fault: {error}. GSA will not retry - check the hardware and restart GSA.", "ALERT")

    def start_health_monitor(self) -> None:
        def monitor():
            interval = self._config.tracking.health_check_interval_s
            while not self._stop.wait(interval):
                for kind, device in list(self._devices.items()):
                    if not self.is_usable(kind):
                        continue
                    try:
                        device.check_alive()
                    except HardwareError as e:
                        self.report_fault(kind, e)

        threading.Thread(target=monitor, daemon=True, name="hardware-health").start()

    def status(self) -> dict:
        modes = self._config.device_modes()
        result = {}
        for kind in DEVICE_KINDS:
            device = self._devices.get(kind)
            with self._lock:
                fault = self._faults.get(kind)
            result[kind] = {
                "mode": modes[kind],
                "description": device.info.description if device else None,
                "state": "disabled" if modes[kind] == "disabled" else ("fault" if fault else "ok"),
                "fault": fault,
            }
        if self.is_usable("rotator"):
            try:
                az, el = self.rotator.get_position()
                result["rotator"]["position"] = {"azimuth": round(az, 1), "elevation": round(el, 1)}
            except HardwareError:
                pass  # the health monitor reports faults; status just omits the position
        return result

"""
Stand-ins used in "simulated" mode. (The simulated rotator is the Hamlib
dummy rotator - see rotctld.py.)
"""
from pathlib import Path

from ..config import PROJECT_ROOT, AntennaSwitchConfig, SDRConfig
from .base import AntennaSwitch, DeviceInfo, HardwareNotFound, SDR


class SimulatedSDR(SDR):
    """Plays back a recorded IQ file instead of receiving from a live device."""

    def __init__(self, config: SDRConfig):
        self._config = config
        self._iq_file: Path | None = None
        if config.iq_file:
            path = Path(config.iq_file)
            self._iq_file = path if path.is_absolute() else PROJECT_ROOT / path

    def open(self) -> None:
        if self._iq_file is not None and not self._iq_file.exists():
            raise HardwareNotFound(f"[sdr].iq_file not found: {self._iq_file}")

    def close(self) -> None:
        pass

    def check_alive(self) -> None:
        pass

    def source_args(self) -> str:
        return str(self._iq_file) if self._iq_file else ""

    @property
    def sample_rate(self) -> float:
        return self._config.iq_sample_rate

    @property
    def info(self) -> DeviceInfo:
        source = self._iq_file.name if self._iq_file else "no IQ file configured"
        return DeviceInfo("sdr", f"IQ file playback ({source})", simulated=True)


class SimulatedAntennaSwitch(AntennaSwitch):
    """Remembers the selected band; no relays."""

    def __init__(self, config: AntennaSwitchConfig):
        self._bands = config.bands
        self._active: str | None = None

    def open(self) -> None:
        pass

    def close(self) -> None:
        pass

    def check_alive(self) -> None:
        pass

    @property
    def bands(self) -> tuple[str, ...]:
        return self._bands

    def select_band(self, band: str) -> None:
        if band not in self._bands:
            raise ValueError(f"Unknown band {band!r}; configured bands are {self._bands}")
        self._active = band

    @property
    def active_band(self) -> str | None:
        return self._active

    @property
    def info(self) -> DeviceInfo:
        return DeviceInfo("antenna_switch", f"simulated switch ({', '.join(self._bands)})", simulated=True)

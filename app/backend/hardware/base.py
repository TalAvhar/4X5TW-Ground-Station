"""
Hardware abstraction interfaces.

The rest of GSA talks only to these interfaces, never to a specific rotator,
SDR or relay board. Concrete implementations:
  - Rotator:       Hamlib rotctld (any rotator Hamlib supports; model 1 = dummy)
  - SDR:           SoapySDR (RTL-SDR, Airspy, HackRF, LimeSDR, ...) or a recorded IQ file
  - AntennaSwitch: relay board selecting the active band's antenna feed

Fault policy: a device that disconnects or stops responding raises
HardwareDisconnected and is reported as an ALERT. Implementations must not
silently reconnect or retry - recovery is an explicit operator action.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass


class HardwareError(Exception):
    """A hardware operation failed."""


class HardwareNotFound(HardwareError):
    """Detection at startup found no matching device."""


class HardwareDisconnected(HardwareError):
    """A device that was working stopped responding. Never retried automatically."""


@dataclass(frozen=True)
class DeviceInfo:
    kind: str           # "rotator", "sdr", "antenna_switch"
    description: str    # human readable, e.g. "Yaesu GS-232B on /dev/ttyUSB0"
    simulated: bool


class Device(ABC):
    @abstractmethod
    def open(self) -> None:
        """Connect and verify the device responds. Raises HardwareNotFound / HardwareError."""

    @abstractmethod
    def close(self) -> None:
        """Release the device. Must be safe to call more than once."""

    @abstractmethod
    def check_alive(self) -> None:
        """Raise HardwareDisconnected if the device has stopped responding."""

    @property
    @abstractmethod
    def info(self) -> DeviceInfo:
        ...


class Rotator(Device):
    @abstractmethod
    def set_position(self, azimuth_deg: float, elevation_deg: float) -> None:
        """Command a position within the configured limits."""

    @abstractmethod
    def get_position(self) -> tuple[float, float]:
        """Current (azimuth, elevation) in degrees as reported by the controller."""

    @abstractmethod
    def stop(self) -> None:
        """Stop all motion immediately."""

    @abstractmethod
    def park(self) -> None:
        """Move to the configured park position."""


class SDR(Device):
    @abstractmethod
    def source_args(self) -> str:
        """
        What the receive flowgraph should open: a SoapySDR device string
        (e.g. "driver=rtlsdr,serial=00000001") for real hardware, or the
        recorded IQ file to play back in simulated mode.
        """

    @property
    @abstractmethod
    def sample_rate(self) -> float:
        ...


class AntennaSwitch(Device):
    @property
    @abstractmethod
    def bands(self) -> tuple[str, ...]:
        """Bands this switch can select, e.g. ("VHF", "UHF")."""

    @abstractmethod
    def select_band(self, band: str) -> None:
        """Route the antenna feed for `band`. Raises ValueError for an unknown band."""

    @property
    @abstractmethod
    def active_band(self) -> str | None:
        ...

"""
Central configuration for GSA.

Settings are layered: config/default.toml (committed, complete) is overridden
by config/local.toml (per-machine, gitignored). Set the GSA_CONFIG environment
variable to use a different local file. Unknown keys are rejected so a typo in
local.toml fails loudly instead of being silently ignored.

Nothing is read at import time: call init_config() once at startup, or let
get_config() load it lazily on first use.
"""
import copy
import dataclasses
import os
import tomllib
import typing
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = PROJECT_ROOT / "config"
DEFAULT_CONFIG_FILE = CONFIG_DIR / "default.toml"
LOCAL_CONFIG_FILE = CONFIG_DIR / "local.toml"

DEVICE_MODES = ("real", "simulated", "disabled")


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class StationConfig:
    name: str
    latitude_deg: float
    longitude_deg: float
    elevation_m: float
    min_elevation_deg: float


@dataclass(frozen=True)
class PathsConfig:
    database: Path
    tle_cache: Path


@dataclass(frozen=True)
class TLEConfig:
    refresh_hours: float
    sources: tuple[str, ...]


@dataclass(frozen=True)
class WebConfig:
    host: str
    port: int
    debug: bool


@dataclass(frozen=True)
class TrackingConfig:
    preposition_lead_s: float
    update_interval_s: float
    min_move_deg: float
    health_check_interval_s: float
    schedule_horizon_hours: float


@dataclass(frozen=True)
class RotatorConfig:
    mode: str
    hamlib_model: int
    device: str
    baud_rate: int
    spawn_rotctld: bool
    rotctld_path: str
    rotctld_host: str
    rotctld_port: int
    az_min: float
    az_max: float
    el_min: float
    el_max: float
    park_az: float
    park_el: float


@dataclass(frozen=True)
class SDRConfig:
    mode: str
    device_args: str
    sample_rate: float
    gain_db: float
    iq_file: str
    iq_sample_rate: float


@dataclass(frozen=True)
class AntennaSwitchConfig:
    mode: str
    bands: tuple[str, ...]
    device: str


@dataclass(frozen=True)
class Config:
    station: StationConfig
    paths: PathsConfig
    tle: TLEConfig
    web: WebConfig
    tracking: TrackingConfig
    rotator: RotatorConfig
    sdr: SDRConfig
    antenna_switch: AntennaSwitchConfig
    # The merged TOML, for layers that don't have a typed section yet
    # (e.g. future per-satellite presets).
    raw: dict = dataclasses.field(repr=False, compare=False)

    def device_modes(self) -> dict[str, str]:
        return {
            "rotator": self.rotator.mode,
            "sdr": self.sdr.mode,
            "antenna_switch": self.antenna_switch.mode,
        }


_SECTIONS = {f.name: f.type for f in dataclasses.fields(Config) if f.name != "raw"}


def _deep_merge(base: dict, override: dict) -> dict:
    merged = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _coerce(section: str, key: str, value, target_type):
    where = f"[{section}].{key}"
    if target_type is bool:
        if not isinstance(value, bool):
            raise ConfigError(f"{where} must be true or false, got {value!r}")
        return value
    if target_type in (int, float):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ConfigError(f"{where} must be a number, got {value!r}")
        if target_type is int and value != int(value):
            raise ConfigError(f"{where} must be a whole number, got {value!r}")
        return target_type(value)
    if target_type is str:
        if not isinstance(value, str):
            raise ConfigError(f"{where} must be a string, got {value!r}")
        return value
    if target_type is Path:
        path = Path(value)
        return path if path.is_absolute() else PROJECT_ROOT / path
    if typing.get_origin(target_type) is tuple:
        if not isinstance(value, list):
            raise ConfigError(f"{where} must be a list, got {value!r}")
        return tuple(value)
    raise ConfigError(f"{where}: unsupported type {target_type}")


def _build_section(name: str, cls, data) -> object:
    if not isinstance(data, dict):
        raise ConfigError(f"[{name}] is missing or not a table")
    expected = {f.name: f.type for f in dataclasses.fields(cls)}
    unknown = set(data) - set(expected)
    if unknown:
        raise ConfigError(f"Unknown key(s) in [{name}]: {', '.join(sorted(unknown))}")
    missing = set(expected) - set(data)
    if missing:
        raise ConfigError(f"Missing key(s) in [{name}]: {', '.join(sorted(missing))}")
    return cls(**{key: _coerce(name, key, data[key], t) for key, t in expected.items()})


def _validate(config: Config) -> None:
    station = config.station
    if not -90 <= station.latitude_deg <= 90:
        raise ConfigError("[station].latitude_deg must be between -90 and 90")
    if not -180 <= station.longitude_deg <= 180:
        raise ConfigError("[station].longitude_deg must be between -180 and 180")
    for device, mode in config.device_modes().items():
        if mode not in DEVICE_MODES:
            raise ConfigError(f"[{device}].mode must be one of {DEVICE_MODES}, got {mode!r}")
    rot = config.rotator
    if not (rot.az_min < rot.az_max and rot.el_min < rot.el_max):
        raise ConfigError("[rotator] limits must satisfy az_min < az_max and el_min < el_max")
    if not (rot.az_min <= rot.park_az <= rot.az_max and rot.el_min <= rot.park_el <= rot.el_max):
        raise ConfigError("[rotator] park position must be within the rotator limits")
    tracking = config.tracking
    if tracking.update_interval_s <= 0 or tracking.health_check_interval_s <= 0:
        raise ConfigError("[tracking] intervals must be positive")
    if config.antenna_switch.mode != "disabled" and not config.antenna_switch.bands:
        raise ConfigError("[antenna_switch].bands must list at least one band")


def _read_toml(path: Path) -> dict:
    try:
        with open(path, "rb") as f:
            return tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"{path}: {e}") from e


def load_config(local_file: Path | None = None, simulate: bool = False) -> Config:
    """Read and validate configuration. simulate=True forces every enabled device to "simulated"."""
    data = _read_toml(DEFAULT_CONFIG_FILE)

    if local_file is None:
        local_file = Path(os.environ.get("GSA_CONFIG", LOCAL_CONFIG_FILE))
    if local_file.exists():
        data = _deep_merge(data, _read_toml(local_file))

    unknown = set(data) - set(_SECTIONS)
    if unknown:
        raise ConfigError(f"Unknown section(s): {', '.join(sorted(unknown))}")

    if simulate:
        for device in ("rotator", "sdr", "antenna_switch"):
            if data[device].get("mode") != "disabled":
                data[device]["mode"] = "simulated"

    sections = {name: _build_section(name, cls, data.get(name)) for name, cls in _SECTIONS.items()}
    config = Config(**sections, raw=data)
    _validate(config)
    return config


_config: Config | None = None


def init_config(simulate: bool = False) -> Config:
    global _config
    _config = load_config(simulate=simulate)
    return _config


def get_config() -> Config:
    if _config is None:
        return init_config()
    return _config

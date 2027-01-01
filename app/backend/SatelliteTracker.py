"""
Satellite lookup and observer geometry: finding a satellite's TLE by name,
where it is in the sky right now, and its Doppler shift.
Pass prediction and rotator planning live in passes.py.
"""
from datetime import datetime

from skyfield.api import EarthSatellite, load, wgs84

from .config import get_config
from .TLECacheManager import get_tle_lines

SPEED_OF_LIGHT_M_S = 299_792_458

# Dictionary of alias names for satellites
TLE_NAME_ALIASES = {
    "TEVEL2-1": ["TEVEL11", "2025-052H"],
    "TEVEL2-2": ["TEVEL12", "2025-052J"],
    "TEVEL2-3": ["TEVEL13", "2025-052K"],
    "TEVEL2-4": ["TEVEL14", "2025-052D"],
    "TEVEL2-5": ["TEVEL15", "2025-052E"],
    "TEVEL2-6": ["TEVEL16", "2025-052F"],
    "TEVEL2-7": ["TEVEL17", "2025-052AD"],
    "TEVEL2-8": ["TEVEL18", "2025-052AE"],
    "TEVEL2-9": ["TEVEL19", "2025-052AF"],
    "ISS": ["ZARYA", "25544", "ISS (ZARYA)"],
    "TIANHE": ["CSS", "48274", "TIANHE-1"],
    "NOAA15": ["25338", "NOAA-15"],
    "NOAA18": ["28654", "NOAA-18"],
    "NOAA19": ["33591", "NOAA-19"],
    "AO07": ["7530", "AO-7", "AMSAT-OSCAR 7"],
    "AO91": ["43017", "FOX-1B", "AMSAT-OSCAR 91"],
    "AO92": ["43018", "FOX-1D", "AMSAT-OSCAR 92"],
    "FO29": ["24278", "JAS-2", "Fuji-OSCAR 29"],
    "SO50": ["27607", "SAUDISAT-1C", "SAUDISAT 1C"],
    "XW2A": ["40903", "CAS-3A", "CHINA ACADEMY SAT A"],
    "XW2B": ["40911", "CAS-3B"],
    "XW2C": ["40910", "CAS-3C"],
    "XW2D": ["40909", "CAS-3D"],
    "XW2F": ["40908", "CAS-3F"],
    "DELFI-N3XT": ["39428", "DELFI N3XT"],
    "FALCONSAT3": ["30776", "FALCONSAT-3", "FS3"],
    "LILACSAT2": ["40908", "LILAC SAT-2"],
    "PRISM": ["33493"],
    "ITUPSAT1": ["35935", "ITU-PSAT1"],
    "FUNcube1": ["39444", "AO-73", "AMSAT-OSCAR 73", "FUN-CUBE"],
    "HAMSAT": ["28650", "VO-52", "VUSat-1"],
    "PSAT": ["40654", "NO-84", "NAVY-OSCAR 84"],
    "PSAT2": ["44354", "NO-104", "NAVY-OSCAR 104"],
    "UKUBE1": ["40074"],
    "UWE3": ["39445"],
    "DelfiC3": ["32789", "DELFI-C3"],
    "FOX1A": ["40967", "AO-85", "FOX-1A", "AMSAT-OSCAR 85"],
    "EO88": ["42017", "AMSAT-OSCAR 88", "NAYIF-1"],
    "JO97": ["43743", "JY1SAT"],
    "MO112": ["52175", "HADES-D"],
    "RS44": ["44909", "DOSAAF-85"],
    "HUSKYSAT1": ["45119", "HO-107"],
    "NEE01": ["39436", "NEE-01 PEGASO"],
    "BUGSAT1": ["40014", "TITA N"],
    "LAPAN-A2": ["40931", "ORARI"],
    "LAPAN-A3": ["41603", "IPB"],
    "EXO-A": ["51069", "EXO-A1"],
    "EXO-B": ["51070", "EXO-B1"]
}

_timescale = None


def timescale():
    global _timescale
    if _timescale is None:
        _timescale = load.timescale()
    return _timescale


def normalize_sat_name(name):
    return name.upper().replace("-", "").replace(" ", "")


def expand_aliases(sat_name):
    sat_name_norm = normalize_sat_name(sat_name)
    aliases = [sat_name_norm]
    for canonical, alt_names in TLE_NAME_ALIASES.items():
        canonical_norm = normalize_sat_name(canonical)
        alt_names_norm = [normalize_sat_name(alt) for alt in alt_names]
        if sat_name_norm == canonical_norm or sat_name_norm in alt_names_norm:
            aliases = [canonical_norm] + alt_names_norm
            break
    return aliases


def station_observer():
    """Ground station position from [station] in config."""
    station = get_config().station
    return wgs84.latlon(station.latitude_deg, station.longitude_deg, elevation_m=station.elevation_m)


def fetch_tle(SatName):
    name_variants = expand_aliases(SatName)
    tle_lines = get_tle_lines()

    # The cache is clean name/line1/line2 triplets, so only name lines are matched.
    for i in range(0, len(tle_lines) - 2, 3):
        sat_name_norm = normalize_sat_name(tle_lines[i])
        if any(alias in sat_name_norm for alias in name_variants):
            return tle_lines[i], tle_lines[i + 1], tle_lines[i + 2]

    raise LookupError(f"No TLE found for {SatName!r} in the local cache.")


def load_satellite(sat_name) -> EarthSatellite:
    name, line1, line2 = fetch_tle(sat_name)
    return EarthSatellite(line1, line2, name, timescale())


def _skyfield_time(when: datetime | None):
    ts = timescale()
    return ts.now() if when is None else ts.from_datetime(when)


def look_angles(sat_name, when: datetime | None = None) -> tuple[float, float]:
    """(elevation, azimuth) in degrees as seen from the station, now or at `when` (timezone-aware)."""
    topocentric = (load_satellite(sat_name) - station_observer()).at(_skyfield_time(when))
    alt, az, _ = topocentric.altaz()
    return alt.degrees, az.degrees


def doppler_factor(sat_name, when: datetime | None = None) -> float:
    """
    Ratio of received to transmitted frequency: f_received = f_transmitted * factor.
    Above 1 while the satellite approaches, below 1 while it recedes.
    """
    observer = station_observer()
    topocentric = (load_satellite(sat_name) - observer).at(_skyfield_time(when))
    *_, range_rate = topocentric.frame_latlon_and_rates(observer)
    return 1 - range_rate.m_per_s / SPEED_OF_LIGHT_M_S

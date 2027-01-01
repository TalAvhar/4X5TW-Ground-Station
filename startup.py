"""
GSA entry point.

    python startup.py              # use hardware modes from config
    python startup.py --simulate   # force every enabled device into simulation
"""
import argparse
import sys

from app.backend.config import ConfigError, init_config


def main():
    parser = argparse.ArgumentParser(description="GSA ground station automation")
    parser.add_argument("--simulate", action="store_true",
                        help="run with simulated hardware (no rotator/SDR required)")
    args = parser.parse_args()

    try:
        config = init_config(simulate=args.simulate)
    except ConfigError as e:
        sys.exit(f"Configuration error: {e}")

    # Imported after config is loaded so nothing reads settings too early.
    from app.backend.database import DatabaseUtils
    from app.backend.LogManager import log
    from app.backend.TLECacheManager import initialize_tle_cache, start_tle_manager
    from app.backend.hardware import HardwareError, HardwareManager
    from app.backend.CommandManager import Scheduler
    from app.frontend.app import attach_runtime, run_web_server

    DatabaseUtils.init_db()

    station = config.station
    log(f"GSA starting - station {station.name} "
        f"({station.latitude_deg}, {station.longitude_deg}, {station.elevation_m} m)")

    initialize_tle_cache()
    start_tle_manager()

    hardware = HardwareManager(config)
    try:
        hardware.open_all()
    except HardwareError as e:
        log(f"Hardware setup failed: {e}", "ERROR")
        sys.exit("\nHardware setup failed (see above). Fix the connection, change the device's "
                 "mode in config/local.toml, or run with --simulate.")
    hardware.start_health_monitor()

    scheduler = Scheduler(hardware)
    scheduler.start()

    attach_runtime(hardware, scheduler)
    log(f"Web UI on http://{config.web.host}:{config.web.port}")
    try:
        run_web_server()
    finally:
        log("Shutting down...")
        scheduler.stop()
        hardware.close_all()


if __name__ == "__main__":
    main()

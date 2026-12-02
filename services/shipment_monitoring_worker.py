import os
import sys
import signal
import logging
import argparse
import msvcrt

from pathlib import Path
from threading import Event
from logging.handlers import RotatingFileHandler

from database.connection import SessionLocal

from database.shipment_notification_service import (
    process_shipment_notifications
)


# ============================================================
# CONFIGURATION
# ============================================================

DEFAULT_INTERVAL_SECONDS = 300
DEFAULT_APPROACHING_THRESHOLD_HOURS = 2.0

stop_event = Event()

PROJECT_ROOT = Path(__file__).resolve().parent.parent

LOG_DIRECTORY = PROJECT_ROOT / "logs"

LOG_FILE_PATH = LOG_DIRECTORY / "shipment_monitoring.log"

LOCK_FILE_PATH = Path(__file__).resolve().parent / (
    ".shipment_monitoring_worker.lock"
)

MAX_LOG_SIZE_BYTES = 5 * 1024 * 1024
LOG_BACKUP_COUNT = 5


# ============================================================
# LOGGING
# ============================================================

logger = logging.getLogger("OMNIX_SHIPMENT_MONITOR")


def configure_logging():

    LOG_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True
    )

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # Console logging.
    console_handler = logging.StreamHandler(sys.stdout)

    console_handler.setFormatter(formatter)

    # Persistent rotating file logging.
    file_handler = RotatingFileHandler(
        filename=LOG_FILE_PATH,
        maxBytes=MAX_LOG_SIZE_BYTES,
        backupCount=LOG_BACKUP_COUNT,
        encoding="utf-8"
    )

    file_handler.setFormatter(formatter)

    # Configure root logger.
    root_logger = logging.getLogger()

    root_logger.setLevel(logging.INFO)

    # Avoid duplicate handlers if configuration is called again.
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
        handler.close()

    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)

    logger.info("Logging configured.")
    logger.info("Log file: %s", LOG_FILE_PATH)


# ============================================================
# SINGLE-INSTANCE PROTECTION
# ============================================================

def acquire_worker_lock():

    try:

        lock_file = open(
            LOCK_FILE_PATH,
            "a+b"
        )

        # Ensure the file contains at least one byte.
        lock_file.seek(0, os.SEEK_END)

        if lock_file.tell() == 0:
            lock_file.write(b"0")
            lock_file.flush()

        lock_file.seek(0)

        try:

            # Acquire a non-blocking Windows file lock.
            msvcrt.locking(
                lock_file.fileno(),
                msvcrt.LK_NBLCK,
                1
            )

            logger.info(
                "Single-instance lock acquired."
            )

            return lock_file

        except OSError:

            lock_file.close()

            logger.error(
                "Another shipment monitoring worker "
                "is already running."
            )

            return None

    except Exception:

        logger.exception(
            "Unable to acquire shipment monitoring lock."
        )

        return None


def release_worker_lock(lock_file):

    if lock_file is None:
        return

    try:

        lock_file.seek(0)

        msvcrt.locking(
            lock_file.fileno(),
            msvcrt.LK_UNLCK,
            1
        )

        logger.info(
            "Single-instance lock released."
        )

    except OSError:

        logger.exception(
            "Error while releasing worker lock."
        )

    finally:

        lock_file.close()


# ============================================================
# CONFIGURATION HELPERS
# ============================================================

def get_worker_interval():

    value = os.getenv(
        "OMNIX_SHIPMENT_MONITOR_INTERVAL_SECONDS",
        str(DEFAULT_INTERVAL_SECONDS)
    )

    try:
        interval = int(value)

    except ValueError:
        raise ValueError(
            "Monitoring interval must be an integer."
        )

    if interval <= 0:
        raise ValueError(
            "Monitoring interval must be greater than zero."
        )

    return interval


def get_approaching_threshold():

    value = os.getenv(
        "OMNIX_SHIPMENT_APPROACHING_THRESHOLD_HOURS",
        str(DEFAULT_APPROACHING_THRESHOLD_HOURS)
    )

    try:
        threshold = float(value)

    except ValueError:
        raise ValueError(
            "Approaching deadline threshold must be numeric."
        )

    if threshold <= 0:
        raise ValueError(
            "Approaching deadline threshold must be greater than zero."
        )

    return threshold


# ============================================================
# SINGLE MONITORING CYCLE
# ============================================================

def run_monitoring_cycle(
    approaching_threshold_hours=None
):

    if approaching_threshold_hours is None:
        approaching_threshold_hours = get_approaching_threshold()

    if approaching_threshold_hours <= 0:
        raise ValueError(
            "Approaching deadline threshold must be greater than zero."
        )

    db = SessionLocal()

    try:

        logger.info(
            "Starting shipment monitoring cycle."
        )

        result = process_shipment_notifications(
            db,
            approaching_threshold_hours=approaching_threshold_hours
        )

        logger.info(
            "Approaching deadline notifications: %s",
            result["approaching_deadline_notifications"]
        )

        logger.info(
            "Delayed shipment notifications: %s",
            result["delayed_shipment_notifications"]
        )

        logger.info(
            "Total notifications created: %s",
            result["total_created"]
        )

        logger.info(
            "Shipment monitoring cycle completed."
        )

        return result

    except Exception:

        db.rollback()

        logger.exception(
            "Shipment monitoring cycle failed."
        )

        raise

    finally:

        db.close()


# ============================================================
# SHUTDOWN HANDLING
# ============================================================

def handle_shutdown(signum, frame):

    if not stop_event.is_set():

        logger.info(
            "Shutdown signal received. "
            "Finishing current operation and stopping worker."
        )

        stop_event.set()


# ============================================================
# BACKGROUND WORKER
# ============================================================

def run_worker(
    interval_seconds=None,
    approaching_threshold_hours=None
):

    if interval_seconds is None:
        interval_seconds = get_worker_interval()

    if interval_seconds <= 0:
        raise ValueError(
            "Monitoring interval must be greater than zero."
        )

    if approaching_threshold_hours is None:
        approaching_threshold_hours = get_approaching_threshold()

    if approaching_threshold_hours <= 0:
        raise ValueError(
            "Approaching deadline threshold must be greater than zero."
        )

    stop_event.clear()

    signal.signal(
        signal.SIGINT,
        handle_shutdown
    )

    if hasattr(signal, "SIGTERM"):
        signal.signal(
            signal.SIGTERM,
            handle_shutdown
        )

    logger.info("==========================================")
    logger.info("OMNIX SHIPMENT MONITORING WORKER")
    logger.info("==========================================")

    logger.info(
        "Monitoring interval: %s seconds",
        interval_seconds
    )

    logger.info(
        "Approaching deadline threshold: %s hours",
        approaching_threshold_hours
    )

    logger.info("Worker started.")

    try:

        while not stop_event.is_set():

            try:

                run_monitoring_cycle(
                    approaching_threshold_hours
                )

            except Exception:

                logger.exception(
                    "Monitoring cycle failed. "
                    "Worker will retry."
                )

            if stop_event.is_set():
                break

            logger.info(
                "Next monitoring cycle in %s seconds.",
                interval_seconds
            )

            stop_event.wait(interval_seconds)

    except KeyboardInterrupt:

        logger.info(
            "Keyboard interrupt received."
        )

        stop_event.set()

    finally:

        logger.info(
            "OMNIX shipment monitoring worker stopped."
        )


# ============================================================
# APPLICATION ENTRY POINT
# ============================================================

def main():

    configure_logging()

    parser = argparse.ArgumentParser(
        description="OMNIX Shipment Monitoring Worker"
    )

    parser.add_argument(
        "--once",
        action="store_true",
        help="Run one monitoring cycle and exit."
    )

    args = parser.parse_args()

    # Acquire lock before starting any monitoring operation.
    lock_file = acquire_worker_lock()

    if lock_file is None:
        return 1

    try:

        if args.once:

            logger.info(
                "Running one-time shipment monitoring."
            )

            run_monitoring_cycle()

            logger.info(
                "One-time monitoring completed."
            )

        else:

            run_worker()

        return 0

    finally:

        release_worker_lock(lock_file)


if __name__ == "__main__":
    raise SystemExit(main())
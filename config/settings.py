import os
from pathlib import Path

from dotenv import load_dotenv


# Project root directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment variables
load_dotenv(BASE_DIR / ".env")


# Application settings
APP_NAME = "OMNIX"
APP_VERSION = "0.1.0"
APP_ENV = os.getenv("APP_ENV", "development")


# Database configuration
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"sqlite:///{(BASE_DIR / 'data' / 'omnix_dev.db').as_posix()}"
)


# Local presentation mode. Disabled by default.
OMNIX_DEMO_MODE = os.getenv(
    "OMNIX_DEMO_MODE", "false"
).strip().lower() in ("1", "true", "yes", "on")

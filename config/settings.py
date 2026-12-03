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


# Demo mode configuration
# Supports both local .env and Streamlit Cloud Secrets.

try:
    import streamlit as st
    cloud_demo_mode = st.secrets.get("OMNIX_DEMO_MODE", "false")
except Exception:
    cloud_demo_mode = "false"

demo_mode_value = os.getenv(
    "OMNIX_DEMO_MODE",
    cloud_demo_mode
)

OMNIX_DEMO_MODE = str(demo_mode_value).strip().lower() in (
    "1", "true", "yes", "on"
)
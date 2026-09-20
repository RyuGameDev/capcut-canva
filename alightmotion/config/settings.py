import os
from pathlib import Path
from dotenv import load_dotenv

# Base Directory: alightmotion/
BASE_DIR = Path(__file__).parent.parent.resolve()
PARENT_DIR = BASE_DIR.parent.resolve()

# Directories
DATA_DIR = BASE_DIR / "data"
RESULTS_DIR = BASE_DIR / "results"
CONFIG_DIR = BASE_DIR / "config"

DATA_DIR.mkdir(parents=True, exist_ok=True)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

# Files
EMAILS_FILE = DATA_DIR / "emails.txt"
SUCCESS_OUTPUT = RESULTS_DIR / "am_success.txt"
SUCCESS_LINES_OUTPUT = RESULTS_DIR / "am_success_lines.txt"
FAILED_OUTPUT = RESULTS_DIR / "am_failed.txt"
ENV_FILE = BASE_DIR / ".env"
PARENT_ENV_FILE = PARENT_DIR / ".env"

# Load environment variables
if ENV_FILE.exists():
    load_dotenv(ENV_FILE)
if PARENT_ENV_FILE.exists():
    load_dotenv(PARENT_ENV_FILE, override=False)

# Alight Motion REST API
AMPRO_API_BASE = os.getenv("AMPRO_API_BASE", "https://restapidhan.vercel.app").rstrip("/")
AMPRO_API_KEY = os.getenv("AMPRO_API_KEY", "freeapikeydhan26")

# Mailback Service (Temp-Mail API)
MAILBACK_BASE_URL = os.getenv("MAILBACK_BASE_URL", "https://temp-mail-backend-production-0f7e.up.railway.app").rstrip("/")
MAILBACK_API_KEY = os.getenv("MAILBACK_API_KEY", "anjaymabarcuy")
MAILBACK_DEFAULT_DOMAIN = os.getenv("MAILBACK_DEFAULT_DOMAIN", "ryudev.site").lstrip("@")

# Defaults
DEFAULT_CONCURRENCY = int(os.getenv("DEFAULT_CONCURRENCY", "5"))
DEFAULT_TIMEOUT_SEC = int(os.getenv("DEFAULT_TIMEOUT_SEC", "45"))

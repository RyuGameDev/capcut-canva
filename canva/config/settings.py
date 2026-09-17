import os
from pathlib import Path
from dotenv import load_dotenv

# Base Directory: canva/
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
LINKCASHIER_FILE = DATA_DIR / "linkcashier.txt"
TRIAL_30D_OUTPUT = RESULTS_DIR / "trial_30d.txt"
AUTOPAY_SUCCESS_OUTPUT = RESULTS_DIR / "autopay_success.txt"
FAILED_OUTPUT = RESULTS_DIR / "failed.txt"
ENV_FILE = BASE_DIR / ".env"
PARENT_ENV_FILE = PARENT_DIR / ".env"

# Load environment variables: check canva/.env first, then parent .env
if ENV_FILE.exists():
    load_dotenv(ENV_FILE)
if PARENT_ENV_FILE.exists():
    load_dotenv(PARENT_ENV_FILE, override=False)

# Mailback Service (Temp-Mail API)
MAILBACK_API_KEY = os.getenv("MAILBACK_API_KEY", "anjaymabarcuy")
MAILBACK_DEFAULT_DOMAIN = os.getenv("MAILBACK_DEFAULT_DOMAIN", "ryudev.site")

# SMSCode.gg Nokos Service (Virtual Numbers)
SMSCODE_API_KEY = os.getenv("SMSCODE_API_KEY", "3f49897e8a85e2db6c819e41cc213e61be3885cd21bab3209e257637db281ea4")
MAX_NOKOS_RETRIES = int(os.getenv("MAX_NOKOS_RETRIES", "6"))

# IMAP Configuration
IMAP_USER = os.getenv("IMAP_USER", "")
IMAP_PASS = os.getenv("IMAP_PASS", "")
IMAP_SERVER = os.getenv("IMAP_SERVER", "imap.gmail.com")
IMAP_PORT = int(os.getenv("IMAP_PORT", "993"))

# Browser Automation Settings
DEFAULT_HEADLESS = os.getenv("DEFAULT_HEADLESS", "false").lower() == "true"
TIMEOUT = int(os.getenv("TIMEOUT", "180000"))
SLOW_MO = int(os.getenv("SLOW_MO", "80"))
PROXY = os.getenv("PROXY", "")
BLOCK_MEDIA = os.getenv("BLOCK_MEDIA", "false").lower() == "true"
BROWSER_PAUSE_SECONDS = int(os.getenv("BROWSER_PAUSE_SECONDS", "15"))

def get_effective_timeout(multiplier: float = 1.0) -> int:
    return int(TIMEOUT * multiplier)

def get_imap_config() -> dict:
    return {
        "user": IMAP_USER,
        "pass": IMAP_PASS,
        "server": IMAP_SERVER,
        "port": IMAP_PORT,
    }

def get_proxy_config() -> dict | None:
    from utils.helpers import parse_proxy
    return parse_proxy(PROXY)

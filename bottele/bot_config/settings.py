from pathlib import Path
import os
import sys
from dotenv import load_dotenv

BOT_DIR = Path(__file__).parent.parent.resolve()
ROOT_DIR = BOT_DIR  # Standalone: root direktori merujuk ke BOT_DIR

# Tambahkan BOT_DIR ke sys.path agar modul automation dan bot bisa di-import langsung
if str(BOT_DIR) not in sys.path:
    sys.path.insert(0, str(BOT_DIR))

# Load .env dari bottele
env_file = BOT_DIR / ".env"
if env_file.exists():
    load_dotenv(dotenv_path=env_file, override=True)

# Bot Configuration
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()

# MongoDB Configuration
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017").strip()
MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "capcut_canva_bot").strip()

# Admin IDs
raw_admins = os.getenv("ADMIN_IDS", "").strip()
ADMIN_IDS = [int(x.strip()) for x in raw_admins.split(",") if x.strip().isdigit()]

# Credit Pricing System
DEFAULT_USER_CREDITS = int(os.getenv("DEFAULT_USER_CREDITS", "10"))
COST_GETLINK = int(os.getenv("COST_GETLINK", "1"))
COST_PAY = int(os.getenv("COST_PAY", "2"))
COST_GETLINK_PAY = int(os.getenv("COST_GETLINK_PAY", "3"))
RATE_AM_PER_TOKEN = int(os.getenv("RATE_AM_PER_TOKEN", "10"))  # 1 Token = 10 Akun AM Pro
COST_AM_MANUAL = int(os.getenv("COST_AM_MANUAL", "1"))  # 1 Token per verifikasi manual

# Automation Default Configs
DEFAULT_HEADLESS = os.getenv("DEFAULT_HEADLESS", "true").lower() in ("true", "1", "yes")
DEFAULT_MAILBACK_DOMAIN = os.getenv("DEFAULT_MAILBACK_DOMAIN", "ryudev.site").strip().lstrip("@")
MAILBACK_API_KEY = os.getenv("MAILBACK_API_KEY", "anjaymabarcuy").strip()
SMSCODE_API_KEY = os.getenv("SMSCODE_API_KEY", "").strip()

# Alight Motion REST API
AMPRO_API_BASE = os.getenv("AMPRO_API_BASE", "https://restapidhan.vercel.app").rstrip("/")
AMPRO_API_KEY = os.getenv("AMPRO_API_KEY", "freeapikeydhan26").strip()

# IMAP Configuration
IMAP_USER = os.getenv("IMAP_USER", "").strip()
IMAP_PASS = os.getenv("IMAP_PASS", "").strip()
IMAP_SERVER = os.getenv("IMAP_SERVER", "imap.gmail.com").strip()
IMAP_PORT = int(os.getenv("IMAP_PORT", "993"))

# Plans
PLAN_TRIAL_7D = "trial_7d"
PLAN_TEAMS_7SEAT = "teams_7seat"
PLAN_CANVA_BUSINESS = "canva_business_30d"
PLAN_CANVA_PRO = "canva_pro_30d"


import os
from pathlib import Path

# Direktori Proyek (Root CAPCUT_CLI)
CONFIG_DIR = Path(__file__).resolve().parent
BASE_DIR = CONFIG_DIR.parent
DATA_DIR = BASE_DIR / "data"
RESULTS_DIR = BASE_DIR / "results"
ENV_FILE = BASE_DIR / ".env"

# Muat variabel lingkungan dari .env jika ada
try:
    from dotenv import load_dotenv
    load_dotenv(ENV_FILE)
except ImportError:
    # Fallback parser sederhana jika python-dotenv belum terpasang
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip("'\"")
                if k and k not in os.environ:
                    os.environ[k] = v

# File Input
GOOGLE_FILE = DATA_DIR / "google.txt"
RESET_FILE = DATA_DIR / "reset.txt"
LINKCASHIER_FILE = DATA_DIR / "linkcashier.txt"

# Konfigurasi IMAP & Change Email dari .env
IMAP_USER = os.getenv("IMAP_USER", "").strip()
IMAP_PASS = os.getenv("IMAP_PASS", "").strip()
IMAP_SERVER = os.getenv("IMAP_SERVER", "imap.gmail.com").strip()
NEW_EMAIL_DOMAIN = os.getenv("NEW_EMAIL_DOMAIN", "").strip().lstrip("@")
try:
    IMAP_PORT = int(os.getenv("IMAP_PORT", "993").strip())
except ValueError:
    IMAP_PORT = 993

# Proxy Config dari .env
PROXY_ENV = os.getenv("PROXY", "").strip() or os.getenv("HTTP_PROXY", "").strip()

# File Output
TRIAL_7D_OUTPUT = RESULTS_DIR / "trial_7d.txt"
TEAMS_7SEAT_OUTPUT = RESULTS_DIR / "teams_7seat.txt"
PRO_OUTPUT = TRIAL_7D_OUTPUT
TEAMS_OUTPUT = TEAMS_7SEAT_OUTPUT
RESET_OUTPUT = RESULTS_DIR / "reset_success.txt"
AUTOPAY_SUCCESS_OUTPUT = RESULTS_DIR / "autopay_success.txt"
FAILED_OUTPUT = RESULTS_DIR / "failed.txt"

# Pastikan folder data dan results selalu ada
DATA_DIR.mkdir(parents=True, exist_ok=True)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

# Parameter Browser & Sistem
try:
    TIMEOUT = int(os.getenv("TIMEOUT", "45000").strip())
except ValueError:
    TIMEOUT = 45_000

# Otomatis naikkan TIMEOUT jika ada proxy dan TIMEOUT saat ini di bawah 75 detik (75000ms)
if PROXY_ENV and TIMEOUT < 75000:
    TIMEOUT = 90_000

try:
    SLOW_MO = int(os.getenv("SLOW_MO", "80").strip())
except ValueError:
    SLOW_MO = 80

DEFAULT_HEADLESS = os.getenv("DEFAULT_HEADLESS", "false").lower() in ("true", "1", "yes")
BLOCK_MEDIA = os.getenv("BLOCK_MEDIA", "true").lower() in ("true", "1", "yes")
BLOCK_FONTS = os.getenv("BLOCK_FONTS", "false").lower() in ("true", "1", "yes")


def get_effective_timeout(custom_proxy_cfg: dict | None = None) -> int:
    """Mengembalikan timeout yang aman (jika ada proxy dan timeout < 75s, otomatis dinaikkan ke 90s)."""
    cur = TIMEOUT
    if (custom_proxy_cfg or PROXY_ENV) and cur < 75000:
        return 90_000
    return cur




def get_proxy_config(custom_proxy_str: str = None) -> dict | None:
    """Mengembalikan konfigurasi proxy Playwright dari .env atau string kustom."""
    from utils.helpers import parse_proxy
    proxy_str = custom_proxy_str or PROXY_ENV
    return parse_proxy(proxy_str)

def get_imap_config():
    """Mengembalikan kredensial IMAP dan domain change email yang dimuat dari .env"""
    return {
        "user": IMAP_USER,
        "pass": IMAP_PASS,
        "server": IMAP_SERVER,
        "port": IMAP_PORT,
        "IMAP_USER": IMAP_USER,
        "IMAP_PASS": IMAP_PASS,
        "IMAP_SERVER": IMAP_SERVER,
        "IMAP_PORT": IMAP_PORT,
        "NEW_EMAIL_DOMAIN": NEW_EMAIL_DOMAIN,
    }

# Parameter Paket & Promo CapCut
PLAN_TRIAL_7D = "trial_7d"
PLAN_TEAMS_7SEAT = "teams_7seat"

# Alias kompatibilitas
PLAN_PRO = PLAN_TRIAL_7D
PLAN_TEAMS = PLAN_TEAMS_7SEAT

PRO_VALID_PRICES = ["Rp0", "Rp 0", "S$0", "S$ 0", "$0", "$ 0", "US$0", "US$ 0", "0", "0.00", "0,00", "free", "gratis"]
TEAMS_VALID_PRICES = ["Rp17285.71", "Rp17285", "17285", "17.285", "17,285", "S$2.34", "2.34"]

# Tanggal lahir jika akun baru ditanyakan umur oleh CapCut
BIRTHDAY = {"year": "1995", "month": "6", "day": "15"}

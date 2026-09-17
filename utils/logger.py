from datetime import datetime

try:
    from colorama import init as colorama_init, Fore, Style
    colorama_init(autoreset=True)
except ImportError:
    class DummyColor:
        def __getattr__(self, name):
            return ""
    Fore = Style = DummyColor()

COLORS = {
    "INFO": Fore.CYAN,
    "STEP": Fore.YELLOW,
    "OK": Fore.GREEN + Style.BRIGHT,
    "WARN": Fore.LIGHTMAGENTA_EX,
    "ERROR": Fore.RED + Style.BRIGHT,
    "DEBUG": Fore.LIGHTBLACK_EX,
}

BADGES = {
    "INFO": "● INFO ",
    "STEP": "⚡ STEP ",
    "OK": "✔ OK   ",
    "WARN": "▲ WARN ",
    "ERROR": "✖ FAIL ",
    "DEBUG": "▪ DEBUG",
}

def log(msg: str, status: str = "INFO"):
    t = datetime.now().strftime("%H:%M:%S")
    st = status.upper()
    col = COLORS.get(st, Fore.WHITE)
    badge = BADGES.get(st, f"{st:<7}")
    print(f"{Fore.LIGHTBLACK_EX}[{t}] {col}{badge}{Style.RESET_ALL} {msg}")

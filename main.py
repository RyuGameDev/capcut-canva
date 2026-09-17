import asyncio
import os
import re
import time
from datetime import datetime
from pathlib import Path

try:
    from colorama import init as colorama_init, Fore, Style
    colorama_init(autoreset=True)
except ImportError:
    class DummyColor:
        def __getattr__(self, name):
            return ""
    Fore = Style = DummyColor()

from config.settings import (
    GOOGLE_FILE,
    RESET_FILE,
    LINKCASHIER_FILE,
    ENV_FILE,
    PRO_OUTPUT,
    TEAMS_OUTPUT,
    RESET_OUTPUT,
    AUTOPAY_SUCCESS_OUTPUT,
    FAILED_OUTPUT,
    PLAN_PRO,
    PLAN_TEAMS,
    PLAN_TRIAL_7D,
    PLAN_TEAMS_7SEAT,
    TRIAL_7D_OUTPUT,
    TEAMS_7SEAT_OUTPUT,
    DEFAULT_HEADLESS,
    BLOCK_MEDIA,
    BLOCK_FONTS,
    IMAP_USER,
    IMAP_PASS,
    IMAP_SERVER,
    IMAP_PORT,
    NEW_EMAIL_DOMAIN,
)
import config.settings
from services.checkout import CheckoutService
from services.reset import ResetService
from utils.logger import log


def set_terminal_title(title: str = "CAPCUT AUTOMATION ENGINE • BY RYUDEV"):
    """Mengatur judul jendela terminal / CMD di Windows."""
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.kernel32.SetConsoleTitleW(title)
        except Exception:
            os.system(f"title {title}")


def format_checkout_result(plan_name: str, email: str, password: str, cashier_url: str, new_email: str | None = None, new_password: str | None = None) -> str:
    """Format hasil checkout rapi per blok (bukan 1 baris lurus memanjang)."""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    sep = "=" * 70
    effective_pwd = new_password or password
    lines = [
        sep,
        f"WAKTU        : {now_str}",
        f"DEVELOPER    : ryudev (ryujin)",
        f"PLAN         : {plan_name}",
        f"AKUN GOOGLE  : {email}",
        f"PASSWORD AWAL: {password}",
    ]
    if new_email:
        lines.append(f"EMAIL CAPCUT : {new_email}")
        if new_password:
            lines.append(f"PASSWORD BARU: {new_password}")
        lines.append(f"LOGIN CAPCUT : {new_email}:{effective_pwd}")
    else:
        lines.append(f"FORMAT CEPAT : {email}:{password}")
    lines.append("LINK CHECKOUT:")
    lines.append(cashier_url)
    lines.append(sep + "\n")
    return "\n".join(lines)


def format_failed_result(email: str, password: str, reason: str) -> str:
    """Format log akun gagal rapi per blok."""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    sep = "-" * 70
    lines = [
        sep,
        f"WAKTU    : {now_str}",
        f"DEVELOPER: ryudev",
        f"AKUN     : {email}",
        f"PASSWORD : {password}",
        f"STATUS   : GAGAL",
        f"ALASAN   : {reason}",
        sep + "\n",
    ]
    return "\n".join(lines)


def format_reset_result(email: str, password: str, new_email: str, new_password: str = "") -> str:
    """Format akun ganti email & reset password rapi per blok."""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    sep = "=" * 70
    lines = [
        sep,
        f"WAKTU         : {now_str}",
        f"DEVELOPER     : ryudev",
        f"EMAIL GOOGLE  : {email}",
        f"PASSWORD AWAL : {password}",
        f"EMAIL BARU    : {new_email}",
        f"PASSWORD BARU : {new_password or '(tidak diubah)'}",
        f"STATUS        : GANTI EMAIL & RESET PASSWORD SUCCESS (@ryudev.site)",
        f"FORMAT CEPAT  : {new_email}:{new_password or password}",
        sep + "\n",
    ]
    return "\n".join(lines)


def format_autopay_result(label: str, cashier_url: str) -> str:
    """Format hasil autopay only rapi per blok."""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    sep = "=" * 70
    lines = [
        sep,
        f"WAKTU        : {now_str}",
        f"DEVELOPER    : ryudev (ryujin)",
        f"JENIS        : AUTOPAY ONLY (DANA SUCCESS)",
        f"LABEL / ID   : {label}",
        f"LINK CASHIER : {cashier_url}",
        sep + "\n",
    ]
    return "\n".join(lines)


def format_failed_autopay_result(label: str, cashier_url: str, reason: str) -> str:
    """Format log autopay gagal rapi per blok."""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    sep = "-" * 70
    lines = [
        sep,
        f"WAKTU        : {now_str}",
        f"DEVELOPER    : ryudev",
        f"STATUS       : GAGAL AUTOPAY",
        f"LABEL / ID   : {label}",
        f"LINK CASHIER : {cashier_url}",
        f"ALASAN       : {reason}",
        sep + "\n",
    ]
    return "\n".join(lines)


def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")


def ensure_templates():
    if not GOOGLE_FILE.exists():
        GOOGLE_FILE.write_text(
            "# Masukkan akun Google format email:password (1 baris per akun)\n"
            "# Contoh:\n"
            "# user1@gmail.com:Password123\n",
            encoding="utf-8",
        )
    if not RESET_FILE.exists():
        RESET_FILE.write_text(
            "# Masukkan akun Google CapCut format email:password atau email:password:custom_alias (1 baris per akun)\n"
            "# Contoh:\n"
            "# user1@gmail.com:Password123\n"
            "# user2@gmail.com:Password123:bayu_kusuma24@ryudev.site\n",
            encoding="utf-8",
        )
    if not LINKCASHIER_FILE.exists():
        LINKCASHIER_FILE.write_text(
            "# Masukkan link checkout Cashier Pipopay (1 baris per link atau email:link)\n"
            "# Contoh:\n"
            "# https://cashier-my4a.pipopay.com/obj/pipo-checkout-my4a/pipo/fe/payin_checkout/pipoux_checkout/1001754/agreement-cashier.html?...\n"
            "# akun1@astrora.me:https://cashier-my4a.pipopay.com/obj/...\n",
            encoding="utf-8",
        )
    if not ENV_FILE.exists():
        ENV_FILE.write_text(
            "# ==========================================\n"
            "# KONFIGURASI MAILBACK TEMP-MAIL SERVICE\n"
            "# ==========================================\n"
            "MAILBACK_API_KEY=anjaymabarcuy\n"
            "MAILBACK_DEFAULT_DOMAIN=ryudev.site\n"
            "\n"
            "DEFAULT_HEADLESS=false\n"
            "TIMEOUT=45000\n"
            "SLOW_MO=80\n",
            encoding="utf-8",
        )


def parse_account_line(line: str) -> tuple[str, str] | None:
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    for sep in ["----", "|", ":", "\t", ","]:
        if sep in line:
            parts = line.split(sep, 1)
            return parts[0].strip(), parts[1].strip()
    parts = line.split(None, 1)
    if len(parts) == 2:
        return parts[0].strip(), parts[1].strip()
    return line, ""


def parse_reset_account_line(line: str) -> tuple[str, str, str] | None:
    """Return tuple: (email, password, custom_alias)"""
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    for sep in ["----", "|", ":", "\t", ","]:
        if sep in line:
            parts = [p.strip() for p in line.split(sep) if p.strip()]
            if len(parts) >= 3:
                return parts[0], parts[1], parts[2]
            elif len(parts) == 2:
                return parts[0], parts[1], ""
            elif len(parts) == 1:
                return parts[0], "", ""
    parts = line.split(None, 2)
    if len(parts) >= 3:
        return parts[0].strip(), parts[1].strip(), parts[2].strip()
    elif len(parts) == 2:
        return parts[0].strip(), parts[1].strip(), ""
    return line, "", ""


def read_accounts(file_path: Path) -> list[tuple[str, str, str]]:
    """Return list of (raw_line, email, password)"""
    if not file_path.exists():
        return []
    results = []
    for line in file_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        parsed = parse_account_line(line)
        if parsed and parsed[0]:
            results.append((line, parsed[0], parsed[1]))
    return results


def read_reset_accounts(file_path: Path) -> list[tuple[str, str, str, str]]:
    """Return list of (raw_line, email, password, custom_alias)"""
    if not file_path.exists():
        return []
    results = []
    for line in file_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        parsed = parse_reset_account_line(line)
        if parsed and parsed[0]:
            results.append((line, parsed[0], parsed[1], parsed[2]))
    return results


def parse_cashier_line(line: str) -> tuple[str, str] | None:
    """Mengurai baris link cashier, mendukung direct URL atau format label:url / label|url."""
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    match = re.search(r'https?://[^\s"\'<>]+', line)
    if not match:
        return None
    url = match.group(0).strip()
    rest = line.replace(url, "").strip(" :|,\t-")
    if rest:
        label = rest
    else:
        m_order = re.search(r'pre_order_id=([a-zA-Z0-9]+)', url)
        if m_order:
            label = f"Order-{m_order.group(1)[-8:]}"
        else:
            label = "Cashier"
    return label, url


def read_cashier_links(file_path: Path) -> list[tuple[str, str, str]]:
    """Return list of (raw_line, label, cashier_url)"""
    if not file_path.exists():
        return []
    results = []
    for line in file_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        parsed = parse_cashier_line(line)
        if parsed and parsed[1]:
            results.append((line, parsed[0], parsed[1]))
    return results


def remove_line_from_file(file_path: Path, target_line: str):
    try:
        lines = file_path.read_text(encoding="utf-8", errors="ignore").splitlines()
        new_lines = [l for l in lines if l.strip() != target_line.strip()]
        file_path.write_text("\n".join(new_lines) + ("\n" if new_lines else ""), encoding="utf-8")
    except Exception as e:
        log(f"Gagal memotong baris dari {file_path.name}: {e}", "WARN")


def save_config_to_env(updates: dict[str, str]):
    """Menyimpan atau memperbarui variabel ke file .env"""
    for k, v in updates.items():
        os.environ[k] = str(v)
    lines = []
    if ENV_FILE.exists():
        lines = ENV_FILE.read_text(encoding="utf-8", errors="ignore").splitlines()

    updated_keys = set()
    new_lines = []
    for line in lines:
        stripped = line.strip()
        matched_key = None
        for k in updates:
            if stripped.startswith(f"{k}="):
                matched_key = k
                break
        if matched_key:
            new_lines.append(f"{matched_key}={updates[matched_key]}")
            updated_keys.add(matched_key)
        else:
            new_lines.append(line)

    for k, v in updates.items():
        if k not in updated_keys:
            new_lines.append(f"{k}={v}")

    ENV_FILE.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


def save_imap_to_env(user: str, password: str, domain: str = ""):
    """Menyimpan atau memperbarui konfigurasi IMAP ke file .env"""
    updates = {"IMAP_USER": user, "IMAP_PASS": password}
    if domain:
        updates["NEW_EMAIL_DOMAIN"] = domain
    save_config_to_env(updates)


def load_imap_config() -> tuple[str, str, str, int]:
    """Mengambil kredensial IMAP dari environment variable atau .env"""
    user = os.getenv("IMAP_USER", "").strip() or IMAP_USER
    pwd = os.getenv("IMAP_PASS", "").strip() or IMAP_PASS
    server = os.getenv("IMAP_SERVER", "imap.gmail.com").strip() or IMAP_SERVER
    try:
        port = int(os.getenv("IMAP_PORT", str(IMAP_PORT)).strip())
    except ValueError:
        port = 993
    return user, pwd, server, port


def show_banner():
    clear_screen()
    set_terminal_title("CAPCUT AUTOMATION ENGINE • BY RYUDEV")
    google_cnt = len(read_accounts(GOOGLE_FILE))
    cashier_cnt = len(read_cashier_links(LINKCASHIER_FILE))
    reset_cnt = len(read_reset_accounts(RESET_FILE))

    print(f"{Fore.CYAN}{Style.BRIGHT}")
    print("   ██████╗ █████╗ ██████╗  ██████╗██╗   ██╗████████╗")
    print("  ██╔════╝██╔══██╗██╔══██╗██╔════╝██║   ██║╚══██╔══╝")
    print("  ██║     ███████║██████╔╝██║     ██║   ██║   ██║   ")
    print("  ██║     ██╔══██║██╔═══╝ ██║     ██║   ██║   ██║   ")
    print("  ╚██████╗██║  ██║██║     ╚██████╗╚██████╔╝   ██║   ")
    print("   ╚═════╝╚═╝  ╚═╝╚═╝      ╚═════╝ ╚═════╝    ╚═╝   ")
    print(f"  {Fore.WHITE}PROFESSIONAL AUTOMATION ENGINE {Fore.LIGHTMAGENTA_EX}• {Fore.YELLOW}{Style.BRIGHT}BY RYUDEV{Style.RESET_ALL}")
    print(f"  {Fore.LIGHTBLACK_EX}Author: ryujin | Developer: ryudev | Native Chrome Stealth{Style.RESET_ALL}\n")

    cur_block_media = os.getenv("BLOCK_MEDIA", "true").lower() in ("true", "1", "yes")
    cur_block_fonts = os.getenv("BLOCK_FONTS", "false").lower() in ("true", "1", "yes")
    if not cur_block_media:
        media_status = f"{Fore.YELLOW}NON-AKTIF (Semua Dimuat)"
    elif cur_block_fonts:
        media_status = f"{Fore.GREEN}AKTIF (Gambar, Video & Font Diblokir)"
    else:
        media_status = f"{Fore.GREEN}AKTIF (Gambar & Video Diblokir)"

    print(f"{Fore.CYAN}┌─────────────────────────── [ STATUS SISTEM ] ───────────────────────────┐")
    print(f"│ {Fore.WHITE}Engine Browser  : {Fore.GREEN}Google Chrome (Official System Binary)               {Fore.CYAN}│")
    print(f"│ {Fore.WHITE}Anti-Detection  : {Fore.GREEN}Chrome 124-133 Random Fingerprints & Sec-CH-UA       {Fore.CYAN}│")
    print(f"│ {Fore.WHITE}Mode Hemat      : {media_status:<54}{Fore.CYAN}│")
    print(f"│ {Fore.WHITE}Data Google     : {Fore.YELLOW}{google_cnt:<4} Akun Siap{Fore.WHITE} (data/google.txt)                         {Fore.CYAN}│")
    print(f"│ {Fore.WHITE}Data Cashier    : {Fore.YELLOW}{cashier_cnt:<4} Link Siap{Fore.WHITE} (data/linkcashier.txt)                     {Fore.CYAN}│")
    print(f"│ {Fore.WHITE}Data Reset      : {Fore.YELLOW}{reset_cnt:<4} Akun Siap{Fore.WHITE} (data/reset.txt)                          {Fore.CYAN}│")
    print(f"├─────────────────────────── [ PILIHAN MENU ] ────────────────────────────┤")
    print(f"│                                                                         │")
    print(f"│  {Fore.GREEN}[1]{Fore.WHITE} GET LINK CHECKOUT ONLY {Fore.LIGHTBLACK_EX}(Trial 7D Rp 0 Elig / Teams 7 Seat)       {Fore.CYAN}│")
    print(f"│  {Fore.LIGHTGREEN_EX}[2]{Fore.WHITE} GET LINK + AUTOPAY DANA {Fore.LIGHTBLACK_EX}(Google Login -> Cashier -> DANA Nokos)  {Fore.CYAN}│")
    print(f"│  {Fore.CYAN}[3]{Fore.WHITE} AUTOPAY DANA ONLY {Fore.LIGHTBLACK_EX}(Lanjutkan dari data/linkcashier.txt)         {Fore.CYAN}│")
    print(f"│  {Fore.YELLOW}[4]{Fore.WHITE} TAUTKAN / GANTI EMAIL AKUN PRO {Fore.LIGHTBLACK_EX}(Google Login -> Link Email)    {Fore.CYAN}│")
    print(f"│  {Fore.BLUE}[5]{Fore.WHITE} PENGATURAN MEDIA BLOCKING & DOMAIN {Fore.LIGHTBLACK_EX}(Hemat Bandwidth/Domain)   {Fore.CYAN}│")
    print(f"│  {Fore.MAGENTA}[6]{Fore.WHITE} INFORMASI DEVELOPER & SPESIFIKASI SCRIPT {Fore.LIGHTBLACK_EX}(ryudev)             {Fore.CYAN}│")
    print(f"│  {Fore.RED}[0]{Fore.WHITE} KELUAR DARI PROGRAM                                              {Fore.CYAN}│")
    print(f"│                                                                         │")
    print(f"└─────────────────────────────────────────────────────────────────────────┘{Style.RESET_ALL}\n")


def show_about():
    clear_screen()
    print(f"{Fore.CYAN}{Style.BRIGHT}╔══════════════════════════════════════════════════════════════════════╗")
    print(f"║              INFORMASI SCRIPT & KREDENSIAL DEVELOPER                 ║")
    print(f"╠══════════════════════════════════════════════════════════════════════╣{Style.RESET_ALL}")
    print(f"{Fore.CYAN}║ {Fore.YELLOW}Nama Proyek    :{Fore.WHITE} {'CapCut Automation Suite (CLI Professional Edition)':<50} {Fore.CYAN}║")
    print(f"║ {Fore.YELLOW}Developer      :{Fore.GREEN}{Style.BRIGHT} {'ryudev':<50} {Fore.CYAN}{Style.NORMAL}║")
    print(f"║ {Fore.YELLOW}Author         :{Fore.GREEN}{Style.BRIGHT} {'ryujin':<50} {Fore.CYAN}{Style.NORMAL}║")
    print(f"║ {Fore.YELLOW}Hak Cipta / ID :{Fore.CYAN} {'github.com/ryudev • ryujin':<50} {Fore.CYAN}║")
    print(f"║ {Fore.YELLOW}Versi Rilis    :{Fore.WHITE} {'3.0.0 (High Performance Concurrency)':<50} {Fore.CYAN}║")
    print(f"║                                                                      ║")
    print(f"║ {Fore.YELLOW}Fitur Unggulan :{Fore.WHITE}                                                       {Fore.CYAN}║")
    print(f"║  {Fore.GREEN}✔{Fore.WHITE} Native Chrome Engine (Bebas deteksi bot & CAPTCHA Cloudflare)    {Fore.CYAN}║")
    print(f"║  {Fore.GREEN}✔{Fore.WHITE} Strict Trial 7D Zero-Price Validator (Tolak harga non-0)          {Fore.CYAN}║")
    print(f"║  {Fore.GREEN}✔{Fore.WHITE} Concurrency Multi-Tab Bersamaan dengan Thread-Safe File Lock     {Fore.CYAN}║")
    print(f"║  {Fore.GREEN}✔{Fore.WHITE} Dynamic User-Agent Pool (80+ Chrome 124-133 + Client Hints)      {Fore.CYAN}║")
    print(f"║  {Fore.GREEN}✔{Fore.WHITE} Structured Output Cards & Atomic Account Auto-Cut                 {Fore.CYAN}║")
    print(f"╚══════════════════════════════════════════════════════════════════════╝{Style.RESET_ALL}\n")
    input("Tekan Enter untuk kembali ke menu utama...")


def configure_settings():
    """Menu interaktif CLI untuk mengatur Mode Hemat Bandwidth, Pemblokiran Font, Timeout Browser, dan Domain Catch-All."""
    while True:
        clear_screen()
        cur_block_media = os.getenv("BLOCK_MEDIA", "true").lower() in ("true", "1", "yes")
        cur_block_fonts = os.getenv("BLOCK_FONTS", "false").lower() in ("true", "1", "yes")
        cur_domain = os.getenv("MAILBACK_DEFAULT_DOMAIN", "").strip().lstrip("@") or os.getenv("NEW_EMAIL_DOMAIN", "").strip().lstrip("@") or "ryudev.site"
        cur_proxy = os.getenv("PROXY", "").strip() or os.getenv("HTTP_PROXY", "").strip()
        try:
            cur_timeout = int(os.getenv("TIMEOUT", "45000").strip())
        except ValueError:
            cur_timeout = 45000

        effective_timeout_sec = (90 if (cur_proxy and cur_timeout < 75000) else cur_timeout // 1000)

        media_str = f"{Fore.GREEN}AKTIF (Gambar & Video Diblokir)" if cur_block_media else f"{Fore.YELLOW}NON-AKTIF (Semua Dimuat)"
        font_str = f"{Fore.RED}DIBLOKIR" if cur_block_fonts else f"{Fore.GREEN}DIIZINKAN (Default)"

        print(f"{Fore.CYAN}{Style.BRIGHT}╔══════════════════════════════════════════════════════════════════════╗")
        print(f"║            PENGATURAN CONFIG ENGINE & MEDIA BLOCKING                 ║")
        print(f"╠══════════════════════════════════════════════════════════════════════╣{Style.RESET_ALL}")
        print(f"{Fore.CYAN}║ {Fore.WHITE}1. Mode Hemat Bandwidth  : {media_str:<45} {Fore.CYAN}║")
        print(f"{Fore.CYAN}║ {Fore.WHITE}2. Pemblokiran Font      : {font_str:<45} {Fore.CYAN}║")
        print(f"{Fore.CYAN}║ {Fore.WHITE}3. Domain Catch-All      : {Fore.GREEN}@{cur_domain:<44} {Fore.CYAN}║")
        print(f"{Fore.CYAN}║ {Fore.WHITE}4. Browser Timeout       : {Fore.YELLOW}{effective_timeout_sec} Detik ({cur_timeout}ms){' [Auto-Proxy Auto Boost]' if cur_proxy and cur_timeout < 75000 else ''}{Fore.CYAN:<10} ║")
        print(f"{Fore.CYAN}╠══════════════════════════════════════════════════════════════════════╣")
        print(f"║  {Fore.GREEN}[1]{Fore.WHITE} Toggle Mode Hemat Bandwidth (On / Off)                         {Fore.CYAN}║")
        print(f"║  {Fore.YELLOW}[2]{Fore.WHITE} Toggle Pemblokiran Font (Blokir Font / Izinkan Font)            {Fore.CYAN}║")
        print(f"║  {Fore.BLUE}[3]{Fore.WHITE} Ubah Domain Catch-All Default Mailback Temp-Mail               {Fore.CYAN}║")
        print(f"║  {Fore.MAGENTA}[4]{Fore.WHITE} Ubah Browser Timeout (misal: 90 / 120 detik)                     {Fore.CYAN}║")
        print(f"║  {Fore.RED}[0]{Fore.WHITE} Kembali ke Menu Utama                                          {Fore.CYAN}║")
        print(f"╚══════════════════════════════════════════════════════════════════════╝{Style.RESET_ALL}\n")

        sub_choice = input(f"{Fore.YELLOW}[»] Pilih menu pengaturan [1/2/3/4/0]: {Style.RESET_ALL}").strip()
        if sub_choice == "1":
            new_val = "false" if cur_block_media else "true"
            save_config_to_env({"BLOCK_MEDIA": new_val})
            config.settings.BLOCK_MEDIA = (new_val == "true")
            status_label = "AKTIF" if new_val == "true" else "NON-AKTIF"
            print(f"\n{Fore.GREEN}[✓] Mode Hemat Bandwidth berhasil diubah ke: {status_label}{Style.RESET_ALL}")
            time.sleep(1.2)
        elif sub_choice == "2":
            new_val = "false" if cur_block_fonts else "true"
            save_config_to_env({"BLOCK_FONTS": new_val})
            config.settings.BLOCK_FONTS = (new_val == "true")
            status_label = "DIBLOKIR" if new_val == "true" else "DIIZINKAN"
            print(f"\n{Fore.GREEN}[✓] Pemblokiran Font berhasil diubah ke: {status_label}{Style.RESET_ALL}")
            time.sleep(1.2)
        elif sub_choice == "3":
            new_dom = input(f"\n{Fore.YELLOW}[»] Masukkan domain catch-all baru (misal: ryudev.site): {Style.RESET_ALL}").strip().lstrip("@")
            if new_dom:
                save_config_to_env({"MAILBACK_DEFAULT_DOMAIN": new_dom, "NEW_EMAIL_DOMAIN": new_dom})
                config.settings.NEW_EMAIL_DOMAIN = new_dom
                print(f"{Fore.GREEN}[✓] Domain Catch-All berhasil diubah ke @{new_dom}{Style.RESET_ALL}")
                time.sleep(1.2)
        elif sub_choice == "4":
            new_tout_str = input(f"\n{Fore.YELLOW}[»] Masukkan timeout browser dalam detik (misal: 90 atau 120): {Style.RESET_ALL}").strip()
            try:
                tout_sec = int(new_tout_str)
                tout_ms = tout_sec * 1000
                save_config_to_env({"TIMEOUT": str(tout_ms)})
                config.settings.TIMEOUT = tout_ms
                print(f"{Fore.GREEN}[✓] Timeout Browser berhasil diubah ke {tout_sec} Detik ({tout_ms}ms){Style.RESET_ALL}")
                time.sleep(1.2)
            except ValueError:
                print(f"{Fore.RED}[!] Input timeout tidak valid!{Style.RESET_ALL}")
                time.sleep(1.2)
        elif sub_choice == "0":
            break



async def run_checkout():
    accounts = read_accounts(GOOGLE_FILE)
    if not accounts:
        print(f"{Fore.RED}[!] File data/google.txt kosong atau belum ada!{Style.RESET_ALL}")
        print(f"{Fore.YELLOW}[i] Masukkan akun Google di: {GOOGLE_FILE.resolve()}{Style.RESET_ALL}")
        input("\nTekan Enter untuk kembali ke menu...")
        return

    print(f"{Fore.CYAN}┌─[ PENGATURAN PLAN CHECKOUT ]────────────────────────────────────────────┐")
    print(f"│  {Fore.GREEN}[1]{Fore.WHITE} Trial 7D      {Fore.LIGHTBLACK_EX}CapCut Pro 7 Hari (Wajib Harga Rp 0 / Elig)          {Fore.CYAN}│")
    print(f"│  {Fore.YELLOW}[2]{Fore.WHITE} Teams 7 Seat  {Fore.LIGHTBLACK_EX}CapCut Teams (7 Seat / Anggota Tim)                 {Fore.CYAN}│")
    print(f"└─────────────────────────────────────────────────────────────────────────┘{Style.RESET_ALL}")
    choice_plan = input(f"{Fore.YELLOW}[»] Pilih Plan [1/2, default 1]: {Style.RESET_ALL}").strip() or "1"
    plan = PLAN_TEAMS_7SEAT if choice_plan == "2" else PLAN_TRIAL_7D
    seats = 7 if plan == PLAN_TEAMS_7SEAT else 1
    plan_name = "Teams 7 Seat" if plan == PLAN_TEAMS_7SEAT else "Trial 7D"

    total_avail = len(accounts)
    max_acc_str = input(f"{Fore.YELLOW}[»] Berapa akun yang ingin diproses? [1-{total_avail}, default semua]: {Style.RESET_ALL}").strip()
    try:
        max_acc = int(max_acc_str) if max_acc_str else total_avail
    except ValueError:
        max_acc = total_avail
    accounts_to_process = accounts[:max_acc]

    tabs_str = input(f"{Fore.YELLOW}[»] Berapa tab/proses bersamaan? [1-{len(accounts_to_process)}, default 1]: {Style.RESET_ALL}").strip()
    try:
        max_tabs = max(1, min(int(tabs_str), len(accounts_to_process)))
    except ValueError:
        max_tabs = 1

    choice_gui = input(f"{Fore.YELLOW}[»] Tampilkan jendela browser Chrome (GUI)? [y/n, default: y]: {Style.RESET_ALL}").strip().lower()
    headless = choice_gui == "n"

    # Pengaturan Catch-All Domain untuk Ganti Email (Default: Mailback API @ryudev.site)
    current_domain = os.getenv("MAILBACK_DEFAULT_DOMAIN", "").strip().lstrip("@") or os.getenv("NEW_EMAIL_DOMAIN", "").strip().lstrip("@") or "ryudev.site"
    imap_user, imap_pass, imap_server, imap_port = load_imap_config()

    print(f"\n{Fore.CYAN}┌─[ PENGATURAN TAUTKAN / GANTI EMAIL CATCH-ALL ]──────────────────────────┐")
    print(f"│  Domain saat ini : {Fore.GREEN}@{current_domain:<51}{Fore.CYAN}│")
    print(f"└─────────────────────────────────────────────────────────────────────────┘{Style.RESET_ALL}")
    use_domain_input = input(f"{Fore.YELLOW}[»] Tautkan email baru (Temp-Mail Mailback API) setelah checkout? [y/n, default: y]: {Style.RESET_ALL}").strip().lower()
    use_change_email = (use_domain_input != "n")

    if not use_change_email:
        change_dom = input(f"{Fore.YELLOW}[»] Ubah domain catch-all? (kosongkan jika tetap nonaktif): {Style.RESET_ALL}").strip().lstrip("@")
        if change_dom:
            current_domain = change_dom
            use_change_email = True

    active_imap_cfg = None
    if use_change_email:
        active_imap_cfg = {
            "IMAP_USER": imap_user,
            "IMAP_PASS": imap_pass,
            "IMAP_SERVER": imap_server,
            "IMAP_PORT": imap_port,
            "NEW_EMAIL_DOMAIN": current_domain,
        }

    print("\n" + Fore.CYAN + "═" * 70)
    log(f"Memulai Checkout {len(accounts_to_process)} Akun (Plan: {plan_name})", "INFO")
    log(f"Browser Engine: GOOGLE CHROME ASLI | Concurrency: {max_tabs} Tab | GUI: {not headless}", "INFO")
    log("Script Ownership: ryudev (ryujin)", "INFO")
    if active_imap_cfg:
        log(f"Fitur Ganti Email: AKTIF -> Mailback API (@{current_domain})", "INFO")
    else:
        log("Fitur Ganti Email: NONAKTIF", "INFO")
    print(Fore.CYAN + "═" * 70 + Style.RESET_ALL + "\n")

    checkout_svc = CheckoutService()
    sem = asyncio.Semaphore(max_tabs)
    file_lock = asyncio.Lock()
    stats_lock = asyncio.Lock()
    success_count = 0
    fail_count = 0

    async def worker(idx: int, total: int, raw_line: str, email: str, password: str):
        nonlocal success_count, fail_count
        async with sem:
            tag = f"[{idx}/{total}][{email}]"
            print(f"\n{Fore.CYAN}╭─── {Fore.YELLOW}⚡ PROSES {idx}/{total}{Fore.CYAN} ────────────────────────────────────────────────────╮")
            print(f"│ {Fore.WHITE}{email:<62} {Fore.CYAN}│")
            print(f"╰───────────────────────────────────────────────────────────────────────╯{Style.RESET_ALL}")

            async def step_cb(step_text: str):
                log(f"{tag} {step_text}", "STEP")

            try:
                ok, result = await checkout_svc.generate(
                    email=email,
                    password=password,
                    plan=plan,
                    seats=seats,
                    progress_cb=step_cb,
                    imap_cfg=active_imap_cfg,
                    headless=headless,
                )

                if ok:
                    if isinstance(result, dict):
                        cashier_url = result.get("checkout_url", "")
                        new_email = result.get("new_email", None)
                    else:
                        cashier_url = str(result)
                        new_email = None

                    async with stats_lock:
                        success_count += 1

                    if new_email:
                        log(f"{tag} BERHASIL! New Email: {new_email} | URL: {cashier_url}", "OK")
                    else:
                        log(f"{tag} BERHASIL! URL: {cashier_url}", "OK")

                    block_to_write = format_checkout_result(
                        plan_name=plan_name,
                        email=email,
                        password=password,
                        cashier_url=cashier_url,
                        new_email=new_email,
                    )

                    async with file_lock:
                        out_file = TEAMS_7SEAT_OUTPUT if plan in (PLAN_TEAMS_7SEAT, PLAN_TEAMS) else TRIAL_7D_OUTPUT
                        with open(out_file, "a", encoding="utf-8") as f:
                            f.write(block_to_write)
                        if cashier_url:
                            with open(LINKCASHIER_FILE, "a", encoding="utf-8") as f_lc:
                                f_lc.write(f"{cashier_url.strip()}\n")
                        remove_line_from_file(GOOGLE_FILE, raw_line)

                    log(f"{tag} Tersimpan di {out_file.name} & data/linkcashier.txt (dipotong dari google.txt)", "OK")
                else:
                    async with stats_lock:
                        fail_count += 1
                    log(f"{tag} GAGAL: {result}", "ERROR")
                    fail_block = format_failed_result(email, password, str(result))
                    async with file_lock:
                        with open(FAILED_OUTPUT, "a", encoding="utf-8") as f:
                            f.write(fail_block)

            except Exception as e:
                async with stats_lock:
                    fail_count += 1
                log(f"{tag} ERROR: {e}", "ERROR")
                fail_block = format_failed_result(email, password, str(e))
                async with file_lock:
                    with open(FAILED_OUTPUT, "a", encoding="utf-8") as f:
                        f.write(fail_block)

    tasks = [
        worker(idx, len(accounts_to_process), raw_line, email, password)
        for idx, (raw_line, email, password) in enumerate(accounts_to_process, 1)
    ]
    await asyncio.gather(*tasks)

    print("\n" + Fore.CYAN + "╔" + "═" * 68 + "╗")
    print(f"║ {Fore.WHITE}{Style.BRIGHT}{'RINGKASAN PEMROSESAN SELESAI':^66} {Fore.CYAN}║")
    print("╠" + "═" * 68 + "╣")
    print(f"║  {Fore.WHITE}Total Akun Diproses  : {Fore.CYAN}{len(accounts_to_process):<43} {Fore.CYAN}║")
    print(f"║  {Fore.WHITE}Berhasil             : {Fore.GREEN}{success_count:<43} {Fore.CYAN}║")
    print(f"║  {Fore.WHITE}Gagal / Tidak Elig   : {Fore.RED}{fail_count:<43} {Fore.CYAN}║")
    print(f"║  {Fore.WHITE}Script Ownership     : {Fore.YELLOW}{Style.BRIGHT}{'ryudev':<43} {Fore.CYAN}{Style.NORMAL}║")
    print("╚" + "═" * 68 + "╝" + Style.RESET_ALL)
    input("\nTekan Enter untuk kembali ke menu utama...")


async def run_reset():
    accounts = read_reset_accounts(RESET_FILE)

    if not accounts:
        print(f"{Fore.RED}[!] File data/reset.txt kosong atau belum ada!{Style.RESET_ALL}")
        print(f"{Fore.YELLOW}[i] Masukkan akun Google di: {RESET_FILE.resolve()}{Style.RESET_ALL}")
        print(f"{Fore.YELLOW}[i] Format: email:password atau email:password:alias_kustom@ryudev.site{Style.RESET_ALL}")
        input("\nTekan Enter untuk kembali ke menu...")
        return

    current_domain = os.getenv("MAILBACK_DEFAULT_DOMAIN", "").strip().lstrip("@") or "ryudev.site"

    print(f"\n{Fore.CYAN}┌─[ PENGATURAN RESET PASSWORD & TAUTKAN EMAIL ]───────────────────────────┐")
    print(f"│  {Fore.GREEN}[1]{Fore.WHITE} Password Default {Fore.YELLOW}masuk123{Fore.LIGHTBLACK_EX} (Otomatis & Default)                       {Fore.CYAN}│")
    print(f"│  {Fore.YELLOW}[2]{Fore.WHITE} Tentukan Password Baru Sendiri {Fore.LIGHTBLACK_EX}(Ketik Manual Password Custom)       {Fore.CYAN}│")
    print(f"└─────────────────────────────────────────────────────────────────────────┘{Style.RESET_ALL}")
    pwd_choice = input(f"{Fore.YELLOW}[»] Pilihan Password Baru [1/2, default 1 (masuk123)]: {Style.RESET_ALL}").strip() or "1"
    custom_pwd = "masuk123"
    if pwd_choice == "2":
        inp_pwd = input(f"{Fore.YELLOW}[»] Masukkan password baru yang diinginkan: {Style.RESET_ALL}").strip()
        if inp_pwd:
            custom_pwd = inp_pwd

    total_avail = len(accounts)
    max_acc_str = input(f"{Fore.YELLOW}[»] Berapa akun yang ingin diproses? [1-{total_avail}, default semua]: {Style.RESET_ALL}").strip()
    try:
        max_acc = int(max_acc_str) if max_acc_str else total_avail
    except ValueError:
        max_acc = total_avail
    accounts_to_process = accounts[:max_acc]

    tabs_str = input(f"{Fore.YELLOW}[»] Berapa tab/proses bersamaan? [1-{len(accounts_to_process)}, default 1]: {Style.RESET_ALL}").strip()
    try:
        max_tabs = max(1, min(int(tabs_str), len(accounts_to_process)))
    except ValueError:
        max_tabs = 1

    choice_gui = input(f"{Fore.YELLOW}[»] Tampilkan jendela browser Chrome (GUI)? [y/n, default: y]: {Style.RESET_ALL}").strip().lower()
    headless = choice_gui == "n"

    print("\n" + Fore.CYAN + "═" * 70)
    log(f"Memulai Ganti Email & Reset Password {len(accounts_to_process)} Akun Pro CapCut", "INFO")
    log(f"Browser Engine: GOOGLE CHROME ASLI | Concurrency: {max_tabs} Tab | GUI: {not headless}", "INFO")
    log("Script Ownership: ryudev (ryujin)", "INFO")
    log(f"Target Email Service: Mailback Temp-Mail API (@{current_domain})", "INFO")
    print(Fore.CYAN + "═" * 70 + Style.RESET_ALL + "\n")

    checkout_svc = CheckoutService()
    sem = asyncio.Semaphore(max_tabs)
    file_lock = asyncio.Lock()
    stats_lock = asyncio.Lock()
    success_count = 0
    fail_count = 0

    active_imap_cfg = {"NEW_EMAIL_DOMAIN": current_domain}

    async def worker(idx: int, total: int, raw_line: str, email: str, password: str, custom_alias: str):
        nonlocal success_count, fail_count
        async with sem:
            tag = f"[{idx}/{total}][{email}]"
            print(f"\n{Fore.CYAN}╭─── {Fore.YELLOW}⚡ GANTI EMAIL & RESET PASSWORD {idx}/{total}{Fore.CYAN} ─────────────────────────────╮")
            print(f"│ {Fore.WHITE}{email:<62} {Fore.CYAN}│")
            print(f"╰───────────────────────────────────────────────────────────────────────╯{Style.RESET_ALL}")

            async def step_cb(step_text: str):
                log(f"{tag} {step_text}", "STEP")

            try:
                ok, result = await checkout_svc.link_email_only(
                    email=email,
                    password=password,
                    custom_alias=custom_alias,
                    custom_new_password=custom_pwd,
                    progress_cb=step_cb,
                    imap_cfg=active_imap_cfg,
                    headless=headless,
                )

                if ok:
                    if isinstance(result, dict):
                        new_email = result.get("new_email", "")
                        new_pwd = result.get("new_password", "")
                    else:
                        new_email = str(result)
                        new_pwd = ""

                    async with stats_lock:
                        success_count += 1
                    log(f"{tag} BERHASIL! New Email: {new_email} | New Password: {new_pwd}", "OK")

                    reset_block = format_reset_result(email, password, new_email, new_pwd)
                    async with file_lock:
                        with open(RESET_OUTPUT, "a", encoding="utf-8") as f:
                            f.write(reset_block)
                        remove_line_from_file(RESET_FILE, raw_line)
                    log(f"{tag} Tersimpan rapi di {RESET_OUTPUT.name} & dipotong dari reset.txt", "OK")
                else:
                    async with stats_lock:
                        fail_count += 1
                    log(f"{tag} GAGAL: {result}", "ERROR")
                    fail_block = format_failed_result(email, password, str(result))
                    async with file_lock:
                        with open(FAILED_OUTPUT, "a", encoding="utf-8") as f:
                            f.write(fail_block)

            except Exception as e:
                async with stats_lock:
                    fail_count += 1
                log(f"{tag} ERROR: {e}", "ERROR")
                fail_block = format_failed_result(email, password, str(e))
                async with file_lock:
                    with open(FAILED_OUTPUT, "a", encoding="utf-8") as f:
                        f.write(fail_block)

    tasks = [
        worker(idx, len(accounts_to_process), raw_line, email, password, custom_alias)
        for idx, (raw_line, email, password, custom_alias) in enumerate(accounts_to_process, 1)
    ]
    await asyncio.gather(*tasks)

    print("\n" + Fore.CYAN + "╔" + "═" * 68 + "╗")
    print(f"║ {Fore.WHITE}{Style.BRIGHT}{'RINGKASAN TAUTKAN EMAIL SELESAI':^66} {Fore.CYAN}║")
    print("╠" + "═" * 68 + "╣")
    print(f"║  {Fore.WHITE}Total Akun Diproses  : {Fore.CYAN}{len(accounts_to_process):<43} {Fore.CYAN}║")
    print(f"║  {Fore.WHITE}Berhasil Taut Email  : {Fore.GREEN}{success_count:<43} {Fore.CYAN}║")
    print(f"║  {Fore.WHITE}Gagal                : {Fore.RED}{fail_count:<43} {Fore.CYAN}║")
    print(f"║  {Fore.WHITE}Script Ownership     : {Fore.YELLOW}{Style.BRIGHT}{'ryudev':<43} {Fore.CYAN}{Style.NORMAL}║")
    print("╚" + "═" * 68 + "╝" + Style.RESET_ALL)
async def run_checkout_autopay():
    accounts = read_accounts(GOOGLE_FILE)
    if not accounts:
        print(f"{Fore.RED}[!] File data/google.txt kosong atau belum ada!{Style.RESET_ALL}")
        print(f"{Fore.YELLOW}[i] Masukkan akun Google di: {GOOGLE_FILE.resolve()}{Style.RESET_ALL}")
        input("\nTekan Enter untuk kembali ke menu...")
        return

    print(f"{Fore.CYAN}┌─[ PENGATURAN GET LINK + AUTOPAY DANA ]─────────────────────────────────┐")
    print(f"│  {Fore.GREEN}[1]{Fore.WHITE} Trial 7D      {Fore.LIGHTBLACK_EX}CapCut Pro 7 Hari (Wajib Harga Rp 0 / Elig)          {Fore.CYAN}│")
    print(f"│  {Fore.YELLOW}[2]{Fore.WHITE} Teams 7 Seat  {Fore.LIGHTBLACK_EX}CapCut Teams (7 Seat / Anggota Tim)                 {Fore.CYAN}│")
    print(f"└─────────────────────────────────────────────────────────────────────────┘{Style.RESET_ALL}")
    choice_plan = input(f"{Fore.YELLOW}[»] Pilih Plan [1/2, default 1]: {Style.RESET_ALL}").strip() or "1"
    plan = PLAN_TEAMS_7SEAT if choice_plan == "2" else PLAN_TRIAL_7D
    seats = 7 if plan == PLAN_TEAMS_7SEAT else 1
    plan_name = "Teams 7 Seat" if plan == PLAN_TEAMS_7SEAT else "Trial 7D"

    total_avail = len(accounts)
    max_acc_str = input(f"{Fore.YELLOW}[»] Berapa akun yang ingin diproses? [1-{total_avail}, default semua]: {Style.RESET_ALL}").strip()
    try:
        max_acc = int(max_acc_str) if max_acc_str else total_avail
    except ValueError:
        max_acc = total_avail
    accounts_to_process = accounts[:max_acc]

    tabs_str = input(f"{Fore.YELLOW}[»] Berapa tab/proses bersamaan? [1-{len(accounts_to_process)}, default 1]: {Style.RESET_ALL}").strip()
    try:
        max_tabs = max(1, min(int(tabs_str), len(accounts_to_process)))
    except ValueError:
        max_tabs = 1

    choice_gui = input(f"{Fore.YELLOW}[»] Tampilkan jendela browser Chrome (GUI)? [y/n, default: y]: {Style.RESET_ALL}").strip().lower()
    headless = choice_gui == "n"

    current_domain = os.getenv("MAILBACK_DEFAULT_DOMAIN", "").strip().lstrip("@") or os.getenv("NEW_EMAIL_DOMAIN", "").strip().lstrip("@") or "ryudev.site"
    imap_user, imap_pass, imap_server, imap_port = load_imap_config()

    use_domain_input = input(f"{Fore.YELLOW}[»] Tautkan email baru (Temp-Mail Mailback API) setelah checkout & autopay? [y/n, default: y]: {Style.RESET_ALL}").strip().lower()
    use_change_email = (use_domain_input != "n")

    active_imap_cfg = None
    if use_change_email:
        active_imap_cfg = {
            "IMAP_USER": imap_user,
            "IMAP_PASS": imap_pass,
            "IMAP_SERVER": imap_server,
            "IMAP_PORT": imap_port,
            "NEW_EMAIL_DOMAIN": current_domain,
        }

    print("\n" + Fore.CYAN + "═" * 70)
    log(f"Memulai Get Link + Autopay DANA {len(accounts_to_process)} Akun (Plan: {plan_name})", "INFO")
    log(f"Browser Engine: GOOGLE CHROME ASLI | Concurrency: {max_tabs} Tab | GUI: {not headless}", "INFO")
    log("Otomasi Pembayaran DANA via Nokos & Basketball Captcha Solver", "INFO")
    print(Fore.CYAN + "═" * 70 + Style.RESET_ALL + "\n")

    checkout_svc = CheckoutService()
    sem = asyncio.Semaphore(max_tabs)
    file_lock = asyncio.Lock()
    stats_lock = asyncio.Lock()
    success_count = 0
    fail_count = 0

    async def worker(idx: int, total: int, raw_line: str, email: str, password: str):
        nonlocal success_count, fail_count
        async with sem:
            tag = f"[{idx}/{total}][{email}]"
            print(f"\n{Fore.CYAN}╭─── {Fore.YELLOW}⚡ PROSES AUTOPAY {idx}/{total}{Fore.CYAN} ────────────────────────────────────────────────────╮")
            print(f"│ {Fore.WHITE}{email:<62} {Fore.CYAN}│")
            print(f"╰───────────────────────────────────────────────────────────────────────╯{Style.RESET_ALL}")

            async def step_cb(step_text: str):
                log(f"{tag} {step_text}", "STEP")

            try:
                ok, result = await checkout_svc.generate_with_autopay(
                    email=email,
                    password=password,
                    plan=plan,
                    seats=seats,
                    progress_cb=step_cb,
                    imap_cfg=active_imap_cfg,
                    headless=headless,
                )

                if ok:
                    if isinstance(result, dict):
                        cashier_url = result.get("checkout_url", "")
                        new_email = result.get("new_email", None)
                        new_password = result.get("new_password", None)
                        autopay_done = result.get("autopay", False)
                    else:
                        cashier_url = str(result)
                        new_email = None
                        new_password = None
                        autopay_done = True

                    async with stats_lock:
                        success_count += 1

                    if autopay_done:
                        if new_email and new_password:
                            log(f"{tag} GET LINK + AUTOPAY DANA BERHASIL! New Email: {new_email} | Password: {new_password}", "OK")
                        else:
                            log(f"{tag} GET LINK + AUTOPAY DANA BERHASIL!", "OK")
                        plan_title = f"{plan_name} + AUTOPAY DANA"
                    else:
                        log(f"{tag} ⚠️ GET LINK BERHASIL, TAPI AUTOPAY DANA GAGAL/TERKENDALA! Link kasir otomatis masuk ke data/linkcashier.txt", "WARN")
                        plan_title = f"{plan_name} (AUTOPAY DANA GAGAL/PENDING)"

                    block_to_write = format_checkout_result(
                        plan_name=plan_title,
                        email=email,
                        password=password,
                        cashier_url=cashier_url,
                        new_email=new_email,
                        new_password=new_password,
                    )

                    async with file_lock:
                        out_file = TEAMS_7SEAT_OUTPUT if plan in (PLAN_TEAMS_7SEAT, PLAN_TEAMS) else TRIAL_7D_OUTPUT
                        with open(out_file, "a", encoding="utf-8") as f:
                            f.write(block_to_write)
                        # Jika DANA gagal atau pending, otomatis simpan link cashier ke data/linkcashier.txt agar bisa dilanjutkan via Menu 3
                        if not autopay_done and cashier_url:
                            with open(LINKCASHIER_FILE, "a", encoding="utf-8") as f_lc:
                                f_lc.write(f"{cashier_url.strip()}\n")
                        remove_line_from_file(GOOGLE_FILE, raw_line)

                    if not autopay_done:
                        log(f"{tag} Tersimpan di {out_file.name} & data/linkcashier.txt (siap untuk dilanjutkan di Menu 3 Autopay)", "OK")
                    else:
                        log(f"{tag} Tersimpan di {out_file.name} & dipotong dari google.txt", "OK")
                else:
                    async with stats_lock:
                        fail_count += 1
                    log(f"{tag} GAGAL: {result}", "ERROR")
                    fail_block = format_failed_result(email, password, str(result))
                    async with file_lock:
                        with open(FAILED_OUTPUT, "a", encoding="utf-8") as f:
                            f.write(fail_block)

            except Exception as e:
                async with stats_lock:
                    fail_count += 1
                log(f"{tag} ERROR: {e}", "ERROR")
                fail_block = format_failed_result(email, password, str(e))
                async with file_lock:
                    with open(FAILED_OUTPUT, "a", encoding="utf-8") as f:
                        f.write(fail_block)

    tasks = [
        worker(idx, len(accounts_to_process), raw_line, email, password)
        for idx, (raw_line, email, password) in enumerate(accounts_to_process, 1)
    ]
    await asyncio.gather(*tasks)

    print("\n" + Fore.CYAN + "╔" + "═" * 68 + "╗")
    print(f"║ {Fore.WHITE}{Style.BRIGHT}{'RINGKASAN GET LINK + AUTOPAY DANA SELESAI':^66} {Fore.CYAN}║")
    print("╠" + "═" * 68 + "╣")
    print(f"║  {Fore.WHITE}Total Akun Diproses  : {Fore.CYAN}{len(accounts_to_process):<43} {Fore.CYAN}║")
    print(f"║  {Fore.WHITE}Berhasil             : {Fore.GREEN}{success_count:<43} {Fore.CYAN}║")
    print(f"║  {Fore.WHITE}Gagal                : {Fore.RED}{fail_count:<43} {Fore.CYAN}║")
    print(f"║  {Fore.WHITE}Script Ownership     : {Fore.YELLOW}{Style.BRIGHT}{'ryudev':<43} {Fore.CYAN}{Style.NORMAL}║")
    print("╚" + "═" * 68 + "╝" + Style.RESET_ALL)
    input("\nTekan Enter untuk kembali ke menu utama...")


async def run_autopay_only():
    links = read_cashier_links(LINKCASHIER_FILE)
    if not links:
        print(f"{Fore.RED}[!] File data/linkcashier.txt kosong atau belum ada link valid!{Style.RESET_ALL}")
        print(f"{Fore.YELLOW}[i] Masukkan link Cashier Pipopay di: {LINKCASHIER_FILE.resolve()}{Style.RESET_ALL}")
        print(f"{Fore.LIGHTBLACK_EX}Format per baris: https://cashier-my4a.pipopay.com/... atau label:https://...{Style.RESET_ALL}")
        input("\nTekan Enter untuk kembali ke menu...")
        return

    print(f"{Fore.CYAN}┌─[ PENGATURAN AUTOPAY DANA ONLY (DARI LINK CASHIER) ]───────────────────┐")
    print(f"│  {Fore.WHITE}Total link cashier terdeteksi: {Fore.GREEN}{len(links)} link                               {Fore.CYAN}│")
    print(f"│  {Fore.LIGHTBLACK_EX}Menjalankan otomasi pengisian nomor Nokos, OTP & PIN DANA langsung{Fore.CYAN}        │")
    print(f"└─────────────────────────────────────────────────────────────────────────┘{Style.RESET_ALL}")

    total_avail = len(links)
    max_acc_str = input(f"{Fore.YELLOW}[»] Berapa link yang ingin diproses? [1-{total_avail}, default semua]: {Style.RESET_ALL}").strip()
    try:
        max_acc = int(max_acc_str) if max_acc_str else total_avail
    except ValueError:
        max_acc = total_avail
    links_to_process = links[:max_acc]

    tabs_str = input(f"{Fore.YELLOW}[»] Berapa tab/proses bersamaan? [1-{len(links_to_process)}, default 1]: {Style.RESET_ALL}").strip()
    try:
        max_tabs = max(1, min(int(tabs_str), len(links_to_process)))
    except ValueError:
        max_tabs = 1

    choice_gui = input(f"{Fore.YELLOW}[»] Tampilkan jendela browser Chrome (GUI)? [y/n, default: y]: {Style.RESET_ALL}").strip().lower()
    headless = choice_gui == "n"

    print("\n" + Fore.CYAN + "═" * 70)
    log(f"Memulai Autopay DANA Only {len(links_to_process)} Link Cashier", "INFO")
    log(f"Browser Engine: GOOGLE CHROME ASLI | Concurrency: {max_tabs} Tab | GUI: {not headless}", "INFO")
    log("Otomasi Pembayaran DANA via Nokos & Basketball Captcha Solver", "INFO")
    print(Fore.CYAN + "═" * 70 + Style.RESET_ALL + "\n")

    checkout_svc = CheckoutService()
    sem = asyncio.Semaphore(max_tabs)
    file_lock = asyncio.Lock()
    stats_lock = asyncio.Lock()
    success_count = 0
    fail_count = 0

    async def worker(idx: int, total: int, raw_line: str, label: str, cashier_url: str):
        nonlocal success_count, fail_count
        async with sem:
            tag = f"[{idx}/{total}][{label}]"
            print(f"\n{Fore.CYAN}╭─── {Fore.YELLOW}⚡ PROSES AUTOPAY ONLY {idx}/{total}{Fore.CYAN} ────────────────────────────────────────────────╮")
            print(f"│ {Fore.WHITE}{label:<62} {Fore.CYAN}│")
            print(f"╰───────────────────────────────────────────────────────────────────────╯{Style.RESET_ALL}")

            async def step_cb(step_text: str):
                log(f"{tag} {step_text}", "STEP")

            try:
                ok, result_msg = await checkout_svc.autopay_from_cashier_link(
                    cashier_url=cashier_url,
                    progress_cb=step_cb,
                    headless=headless,
                )

                if ok:
                    async with stats_lock:
                        success_count += 1
                    log(f"{tag} AUTOPAY DANA BERHASIL!", "OK")

                    block_to_write = format_autopay_result(label=label, cashier_url=cashier_url)

                    async with file_lock:
                        with open(AUTOPAY_SUCCESS_OUTPUT, "a", encoding="utf-8") as f:
                            f.write(block_to_write)
                        remove_line_from_file(LINKCASHIER_FILE, raw_line)

                    log(f"{tag} Tersimpan di {AUTOPAY_SUCCESS_OUTPUT.name} & dipotong dari linkcashier.txt", "OK")
                else:
                    async with stats_lock:
                        fail_count += 1
                    log(f"{tag} GAGAL: {result_msg}", "ERROR")
                    fail_block = format_failed_autopay_result(label, cashier_url, str(result_msg))
                    async with file_lock:
                        with open(FAILED_OUTPUT, "a", encoding="utf-8") as f:
                            f.write(fail_block)

            except Exception as e:
                async with stats_lock:
                    fail_count += 1
                log(f"{tag} ERROR: {e}", "ERROR")
                fail_block = format_failed_autopay_result(label, cashier_url, str(e))
                async with file_lock:
                    with open(FAILED_OUTPUT, "a", encoding="utf-8") as f:
                        f.write(fail_block)

    tasks = [
        worker(idx, len(links_to_process), raw_line, label, cashier_url)
        for idx, (raw_line, label, cashier_url) in enumerate(links_to_process, 1)
    ]
    await asyncio.gather(*tasks)

    print("\n" + Fore.CYAN + "╔" + "═" * 68 + "╗")
    print(f"║ {Fore.WHITE}{Style.BRIGHT}{'RINGKASAN AUTOPAY DANA ONLY SELESAI':^66} {Fore.CYAN}║")
    print("╠" + "═" * 68 + "╣")
    print(f"║  {Fore.WHITE}Total Link Diproses  : {Fore.CYAN}{len(links_to_process):<43} {Fore.CYAN}║")
    print(f"║  {Fore.WHITE}Berhasil             : {Fore.GREEN}{success_count:<43} {Fore.CYAN}║")
    print(f"║  {Fore.WHITE}Gagal                : {Fore.RED}{fail_count:<43} {Fore.CYAN}║")
    print(f"║  {Fore.WHITE}Script Ownership     : {Fore.YELLOW}{Style.BRIGHT}{'ryudev':<43} {Fore.CYAN}{Style.NORMAL}║")
    print("╚" + "═" * 68 + "╝" + Style.RESET_ALL)
    input("\nTekan Enter untuk kembali ke menu utama...")


async def main():
    ensure_templates()
    set_terminal_title("CAPCUT AUTOMATION ENGINE • BY RYUDEV")
    while True:
        show_banner()
        choice = input(f"{Fore.YELLOW}[»] Pilih menu [1/2/3/4/5/6/0]: {Style.RESET_ALL}").strip()
        if choice == "1":
            await run_checkout()
        elif choice == "2":
            await run_checkout_autopay()
        elif choice == "3":
            await run_autopay_only()
        elif choice == "4":
            await run_reset()
        elif choice == "5":
            configure_settings()
        elif choice == "6":
            show_about()
        elif choice == "0":
            clear_screen()
            print(f"\n{Fore.CYAN}Terima kasih telah menggunakan CapCut Automation Suite.")
            print(f"{Fore.GREEN}{Style.BRIGHT}Developed by: ryudev (ryujin){Style.RESET_ALL}\n")
            break
        else:
            print(f"{Fore.RED}[!] Pilihan tidak valid!{Style.RESET_ALL}")
            time.sleep(1)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\nOperasi dibatalkan oleh pengguna.")

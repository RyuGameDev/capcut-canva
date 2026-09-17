import asyncio
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

# Add current directory to path
BASE_DIR = Path(__file__).parent.resolve()
sys.path.insert(0, str(BASE_DIR))

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

try:
    from colorama import init as colorama_init, Fore, Style
    colorama_init(autoreset=True)
except ImportError:
    class DummyColor:
        def __getattr__(self, name):
            return ""
    Fore = Style = DummyColor()

from config.settings import (
    EMAILS_FILE,
    LINKCASHIER_FILE,
    TRIAL_30D_OUTPUT,
    AUTOPAY_SUCCESS_OUTPUT,
    FAILED_OUTPUT,
    ENV_FILE,
    DEFAULT_HEADLESS,
    TIMEOUT,
    SLOW_MO,
    MAILBACK_API_KEY,
    MAILBACK_DEFAULT_DOMAIN,
    SMSCODE_API_KEY,
    MAX_NOKOS_RETRIES,
    IMAP_USER,
    IMAP_PASS,
    PROXY,
)
import config.settings
from services.checkout import CanvaCheckoutService
from utils.logger import log
from utils.mailback import MailbackClient

def set_terminal_title(title: str = "CANVA AUTOMATION ENGINE • BY RYUDEV"):
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.kernel32.SetConsoleTitleW(title)
        except Exception:
            os.system(f"title {title}")

def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")

def read_accounts(file_path: Path) -> list[tuple[str, str, str]]:
    """Return list of (raw_line, email, password)"""
    if not file_path.exists():
        return []
    results = []
    for line in file_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line_clean = line.strip()
        if not line_clean or line_clean.startswith("#"):
            continue
        email, pwd = "", ""
        for sep in [":", "|", "----", "\t", ","]:
            if sep in line_clean:
                parts = line_clean.split(sep, 1)
                email, pwd = parts[0].strip(), parts[1].strip()
                break
        if not email:
            email = line_clean
        if "@" in email:
            results.append((line, email, pwd or "RyudevPass123!"))
    return results

def read_cashier_links(file_path: Path) -> list[tuple[str, str, str]]:
    """Return list of (raw_line, label, cashier_url)"""
    if not file_path.exists():
        return []
    results = []
    for line in file_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line_clean = line.strip()
        if not line_clean or line_clean.startswith("#"):
            continue
        if "http://" in line_clean or "https://" in line_clean:
            if "::" in line_clean:
                parts = line_clean.split("::", 1)
                results.append((line, parts[0].strip(), parts[1].strip()))
            elif ":" in line_clean and not line_clean.startswith("http"):
                parts = line_clean.split(":", 1)
                results.append((line, parts[0].strip(), parts[1].strip()))
            else:
                label = f"LINK_{len(results)+1}"
                results.append((line, label, line_clean))
    return results

def remove_line_from_file(file_path: Path, target_line: str):
    if not file_path.exists():
        return
    lines = file_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    new_lines = []
    removed = False
    for line in lines:
        if line.strip() == target_line.strip() and not removed:
            removed = True
            continue
        new_lines.append(line)
    file_path.write_text("\n".join(new_lines) + ("\n" if new_lines else ""), encoding="utf-8")

def print_banner():
    set_terminal_title("CANVA AUTOMATION ENGINE • BY RYUDEV")
    email_cnt = len(read_accounts(EMAILS_FILE))
    cashier_cnt = len(read_cashier_links(LINKCASHIER_FILE))

    print(f"{Fore.CYAN}{Style.BRIGHT}")
    print(r"   ██████╗ █████╗ ███╗   ██╗██╗   ██╗ █████╗ ")
    print(r"  ██╔════╝██╔══██╗████╗  ██║██║   ██║██╔══██╗")
    print(r"  ██║     ███████║██╔██╗ ██║██║   ██║███████║")
    print(r"  ██║     ██╔══██║██║╚██╗██║╚██╗ ██╔╝██╔══██║")
    print(r"  ╚██████╗██║  ██║██║ ╚████║ ╚████╔╝ ██║  ██║")
    print(r"   ╚═════╝╚═╝  ╚═╝╚═╝  ╚═══╝  ╚═══╝  ╚═╝  ╚═╝")
    print(f"  {Fore.WHITE}PROFESSIONAL AUTOMATION ENGINE {Fore.LIGHTMAGENTA_EX}• {Fore.YELLOW}{Style.BRIGHT}BY RYUDEV{Style.RESET_ALL}")
    print(f"  {Fore.LIGHTBLACK_EX}Author: ryujin | Developer: ryudev | Native Chrome Stealth{Style.RESET_ALL}\n")

    print(f"{Fore.CYAN}┌─────────────────────────── [ STATUS SISTEM ] ───────────────────────────┐")
    print(f"│ {Fore.WHITE}Engine Browser  : {Fore.GREEN}Google Chrome (Official System Binary)               {Fore.CYAN}│")
    print(f"│ {Fore.WHITE}Anti-Detection  : {Fore.GREEN}Chrome 128-133 Random Fingerprints & Sec-CH-UA       {Fore.CYAN}│")
    print(f"│ {Fore.WHITE}Layanan OTP     : {Fore.GREEN}Mailback Temp-Mail API (@{MAILBACK_DEFAULT_DOMAIN:<19})     {Fore.CYAN}│")
    print(f"│ {Fore.WHITE}Layanan Nokos   : {Fore.GREEN}SMSCODE.GG (DANA Indonesia Virtual Numbers)          {Fore.CYAN}│")
    print(f"│ {Fore.WHITE}Data Target     : {Fore.YELLOW}{email_cnt:<4} Akun Siap{Fore.WHITE} (data/emails.txt)                         {Fore.CYAN}│")
    print(f"│ {Fore.WHITE}Data Cashier    : {Fore.YELLOW}{cashier_cnt:<4} Link Siap{Fore.WHITE} (data/linkcashier.txt)                     {Fore.CYAN}│")
    print(f"├─────────────────────────── [ PILIHAN MENU ] ────────────────────────────┤")
    print(f"│                                                                         │")
    print(f"│  {Fore.GREEN}[1]{Fore.WHITE} GET LINK CHECKOUT ONLY {Fore.LIGHTBLACK_EX}(Trial 30D Rp 0 / Canva Business)          {Fore.CYAN}│")
    print(f"│  {Fore.LIGHTGREEN_EX}[2]{Fore.WHITE} GET LINK + AUTOPAY DANA {Fore.LIGHTBLACK_EX}(Reg Canva -> Cashier -> DANA Nokos)      {Fore.CYAN}│")
    print(f"│  {Fore.CYAN}[3]{Fore.WHITE} AUTOPAY DANA ONLY {Fore.LIGHTBLACK_EX}(Lanjutkan dari data/linkcashier.txt)         {Fore.CYAN}│")
    print(f"│  {Fore.BLUE}[4]{Fore.WHITE} PENGATURAN CONFIG ENGINE & NOKOS {Fore.LIGHTBLACK_EX}(SMSCode / Mailback / Timeout)  {Fore.CYAN}│")
    print(f"│  {Fore.MAGENTA}[5]{Fore.WHITE} INFORMASI DEVELOPER & SPESIFIKASI SCRIPT {Fore.LIGHTBLACK_EX}(ryudev)             {Fore.CYAN}│")
    print(f"│  {Fore.RED}[0]{Fore.WHITE} KELUAR DARI PROGRAM                                              {Fore.CYAN}│")
    print(f"│                                                                         │")
    print(f"└─────────────────────────────────────────────────────────────────────────┘{Style.RESET_ALL}\n")

def show_about():
    clear_screen()
    print(f"{Fore.CYAN}{Style.BRIGHT}╔══════════════════════════════════════════════════════════════════════╗")
    print(f"║              INFORMASI SCRIPT & KREDENSIAL DEVELOPER                 ║")
    print(f"╠══════════════════════════════════════════════════════════════════════╣{Style.RESET_ALL}")
    print(f"{Fore.CYAN}║ {Fore.YELLOW}Nama Proyek    :{Fore.WHITE} {'Canva Automation Suite (CLI Professional Edition)':<50} {Fore.CYAN}║")
    print(f"║ {Fore.YELLOW}Developer      :{Fore.GREEN}{Style.BRIGHT} {'ryudev':<50} {Fore.CYAN}{Style.NORMAL}║")
    print(f"║ {Fore.YELLOW}Author         :{Fore.GREEN}{Style.BRIGHT} {'ryujin':<50} {Fore.CYAN}{Style.NORMAL}║")
    print(f"║ {Fore.YELLOW}Versi Rilis    :{Fore.WHITE} {'2.0.0 (Full Feature: Checkout + DANA Autopay)':<50} {Fore.CYAN}║")
    print(f"║                                                                      ║")
    print(f"║ {Fore.YELLOW}Fitur Unggulan :{Fore.WHITE}                                                       {Fore.CYAN}║")
    print(f"║  {Fore.GREEN}✔{Fore.WHITE} Native Chrome Engine (Bebas deteksi bot & CAPTCHA Cloudflare)    {Fore.CYAN}║")
    print(f"║  {Fore.GREEN}✔{Fore.WHITE} Strict DOM Element Flow sesuai rekaman manual canva/click.txt     {Fore.CYAN}║")
    print(f"║  {Fore.GREEN}✔{Fore.WHITE} Otomatisasi OTP via Mailback API (@ryudev.site) / IMAP           {Fore.CYAN}║")
    print(f"║  {Fore.GREEN}✔{Fore.WHITE} Auto-Capture Popup Window Gateway Pembayaran DANA Cashier         {Fore.CYAN}║")
    print(f"║  {Fore.GREEN}✔{Fore.WHITE} FULL AUTOPAY DANA: Order Nokos via SMSCODE.GG + DANA Captcha     {Fore.CYAN}║")
    print(f"║  {Fore.GREEN}✔{Fore.WHITE} Concurrency Multi-Tab Bersamaan dengan Thread-Safe File Lock     {Fore.CYAN}║")
    print(f"║  {Fore.GREEN}✔{Fore.WHITE} Structured Output Cards & Atomic Account Auto-Cut                 {Fore.CYAN}║")
    print(f"╚══════════════════════════════════════════════════════════════════════╝{Style.RESET_ALL}\n")
    input("Tekan Enter untuk kembali ke menu utama...")

def configure_settings():
    while True:
        clear_screen()
        cur_domain = os.getenv("MAILBACK_DEFAULT_DOMAIN", "").strip().lstrip("@") or "ryudev.site"
        cur_headless = os.getenv("DEFAULT_HEADLESS", "false").lower() in ("true", "1", "yes")
        cur_smscode = os.getenv("SMSCODE_API_KEY", "")
        cur_smscode_masked = (cur_smscode[:8] + "..." + cur_smscode[-6:]) if len(cur_smscode) > 14 else cur_smscode
        try:
            cur_timeout = int(os.getenv("TIMEOUT", "180000").strip())
        except ValueError:
            cur_timeout = 180000

        print(f"{Fore.CYAN}{Style.BRIGHT}╔══════════════════════════════════════════════════════════════════════╗")
        print(f"║            PENGATURAN CONFIG ENGINE & NOKOS SMSCODE                  ║")
        print(f"╠══════════════════════════════════════════════════════════════════════╣{Style.RESET_ALL}")
        print(f"{Fore.CYAN}║ {Fore.WHITE}1. Mode Headless Browser : {Fore.YELLOW}{str(cur_headless):<44} {Fore.CYAN}║")
        print(f"{Fore.CYAN}║ {Fore.WHITE}2. Domain Catch-All Mail : {Fore.GREEN}@{cur_domain:<43} {Fore.CYAN}║")
        print(f"{Fore.CYAN}║ {Fore.WHITE}3. SMSCODE.GG API Key    : {Fore.GREEN}{cur_smscode_masked:<44} {Fore.CYAN}║")
        print(f"{Fore.CYAN}║ {Fore.WHITE}4. Browser Timeout       : {Fore.YELLOW}{cur_timeout // 1000} Detik ({cur_timeout}ms){Fore.CYAN:<25} ║")
        print(f"{Fore.CYAN}╠══════════════════════════════════════════════════════════════════════╣")
        print(f"║  {Fore.GREEN}[1]{Fore.WHITE} Toggle Mode Headless (On / Off)                                 {Fore.CYAN}║")
        print(f"║  {Fore.YELLOW}[2]{Fore.WHITE} Ubah Domain Default Mailback (misal: ryudev.site)               {Fore.CYAN}║")
        print(f"║  {Fore.CYAN}[3]{Fore.WHITE} Ubah API Key SMSCODE.GG (Untuk Nokos Virtual DANA)             {Fore.CYAN}║")
        print(f"║  {Fore.BLUE}[4]{Fore.WHITE} Ubah Browser Timeout (misal: 120 atau 180 detik)                {Fore.CYAN}║")
        print(f"║  {Fore.RED}[0]{Fore.WHITE} Kembali ke Menu Utama                                          {Fore.CYAN}║")
        print(f"╚══════════════════════════════════════════════════════════════════════╝{Style.RESET_ALL}\n")

        sub_choice = input(f"{Fore.YELLOW}[»] Pilih menu pengaturan [1/2/3/4/0]: {Style.RESET_ALL}").strip()
        if sub_choice == "1":
            new_hl = "false" if cur_headless else "true"
            os.environ["DEFAULT_HEADLESS"] = new_hl
            config.settings.DEFAULT_HEADLESS = (new_hl == "true")
            print(f"\n{Fore.GREEN}[✓] Mode Headless diubah ke: {new_hl.upper()}{Style.RESET_ALL}")
            time.sleep(1)
        elif sub_choice == "2":
            new_dom = input(f"\n{Fore.YELLOW}[»] Masukkan domain catch-all baru (misal: ryudev.site): {Style.RESET_ALL}").strip().lstrip("@")
            if new_dom:
                os.environ["MAILBACK_DEFAULT_DOMAIN"] = new_dom
                config.settings.MAILBACK_DEFAULT_DOMAIN = new_dom
                print(f"{Fore.GREEN}[✓] Domain Mailback berhasil diubah ke @{new_dom}{Style.RESET_ALL}")
                time.sleep(1)
        elif sub_choice == "3":
            new_key = input(f"\n{Fore.YELLOW}[»] Masukkan SMSCODE.GG API Key baru: {Style.RESET_ALL}").strip()
            if new_key:
                os.environ["SMSCODE_API_KEY"] = new_key
                config.settings.SMSCODE_API_KEY = new_key
                print(f"{Fore.GREEN}[✓] API Key SMSCODE.GG berhasil diupdate!{Style.RESET_ALL}")
                time.sleep(1)
        elif sub_choice == "4":
            new_tout = input(f"\n{Fore.YELLOW}[»] Masukkan timeout browser dalam detik (misal: 120 atau 180): {Style.RESET_ALL}").strip()
            try:
                tout_sec = int(new_tout)
                tout_ms = tout_sec * 1000
                os.environ["TIMEOUT"] = str(tout_ms)
                config.settings.TIMEOUT = tout_ms
                print(f"{Fore.GREEN}[✓] Timeout Browser diubah ke {tout_sec} Detik ({tout_ms}ms){Style.RESET_ALL}")
                time.sleep(1)
            except ValueError:
                pass
        elif sub_choice == "0":
            break

async def run_checkout(autopay_dana: bool = False):
    accounts = read_accounts(EMAILS_FILE)

    title = "GET LINK + AUTOPAY DANA" if autopay_dana else "GET LINK CHECKOUT ONLY"
    print(f"{Fore.CYAN}┌─[ PENGATURAN PLAN CHECKOUT: {title} ]─────────────────────────┐")
    print(f"│  {Fore.GREEN}[1]{Fore.WHITE} Trial 30D (Canva Business) {Fore.LIGHTBLACK_EX}Canva Business (For Individuals & Teams) {Fore.CYAN}│")
    print(f"│  {Fore.YELLOW}[2]{Fore.WHITE} Trial 30D (Canva Pro)      {Fore.LIGHTBLACK_EX}Canva Pro 30 Hari (Rp 0 / DANA)          {Fore.CYAN}│")
    print(f"└─────────────────────────────────────────────────────────────────────────┘{Style.RESET_ALL}")
    choice_plan = input(f"{Fore.YELLOW}[»] Pilih Plan [1/2, default 1]: {Style.RESET_ALL}").strip() or "1"
    plan_name = "Canva Business 30D Trial" if choice_plan == "1" else "Canva Pro 30D Trial"

    # Jika accounts kosong, tawarkan auto-generate via Mailback
    if not accounts:
        print(f"\n{Fore.YELLOW}[i] File data/emails.txt kosong!{Style.RESET_ALL}")
        auto_gen = input(f"{Fore.YELLOW}[»] Buat akun otomatis via Mailback Temp-Mail (@{MAILBACK_DEFAULT_DOMAIN})? [y/n, default: y]: {Style.RESET_ALL}").strip().lower()
        if auto_gen == "n":
            print(f"{Fore.RED}[!] Masukkan email di: {EMAILS_FILE.resolve()}{Style.RESET_ALL}")
            input("\nTekan Enter untuk kembali ke menu...")
            return

        mb = MailbackClient(api_key=MAILBACK_API_KEY)
        how_many = input(f"{Fore.YELLOW}[»] Berapa akun baru yang ingin dibuat & diproses?: {Style.RESET_ALL}").strip()
        n_make = int(how_many) if how_many and how_many.isdigit() else 1

        print(f"\n{Fore.CYAN}[*] Membuat {n_make} akun baru via Mailback (@{MAILBACK_DEFAULT_DOMAIN})...{Style.RESET_ALL}")
        for i in range(n_make):
            try:
                info = mb.create_mailbox(domain_name=MAILBACK_DEFAULT_DOMAIN)
                em = info.get("address")
                if em:
                    accounts.append((em, em, "RyudevPass123!"))
                    print(f"    {Fore.GREEN}✔ Akun #{i+1}: {em}{Style.RESET_ALL}")
            except Exception as e:
                print(f"    {Fore.RED}✖ Gagal: {e}{Style.RESET_ALL}")

        if not accounts:
            print(f"{Fore.RED}[!] Gagal membuat akun mailback.{Style.RESET_ALL}")
            input("\nTekan Enter untuk kembali...")
            return

    total_avail = len(accounts)
    max_acc_str = input(f"\n{Fore.YELLOW}[»] Berapa akun yang ingin diproses? [1-{total_avail}, default semua]: {Style.RESET_ALL}").strip()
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
    headless = (choice_gui == "n")

    print("\n" + Fore.CYAN + "═" * 70)
    log(f"Memulai Checkout {len(accounts_to_process)} Akun (Plan: {plan_name})", "INFO")
    log(f"Browser Engine: GOOGLE CHROME ASLI | Concurrency: {max_tabs} Tab | GUI: {not headless}", "INFO")
    log("Script Ownership: ryudev (ryujin)", "INFO")
    log(f"Mode Pembayaran: {'AUTOPAY DANA VIA NOKOS/SMSCODE' if autopay_dana else 'GET LINK CHECKOUT ONLY'}", "INFO")
    print(Fore.CYAN + "═" * 70 + Style.RESET_ALL + "\n")

    checkout_svc = CanvaCheckoutService(headless=headless)
    sem = asyncio.Semaphore(max_tabs)
    stats = {"success": 0, "failed": 0}

    async def worker_wrapper(raw_line: str, email: str, password: str, worker_id: int):
        async with sem:
            res = await checkout_svc.run(
                target_email=email,
                target_password=password,
                worker_id=worker_id,
                autopay_dana=autopay_dana,
            )
            if res.get("status") == "SUCCESS":
                stats["success"] += 1
                remove_line_from_file(EMAILS_FILE, raw_line)
                # Simpan juga link ke linkcashier.txt jika belum diautopay
                cashier_url = res.get("data", {}).get("cashier_url", "")
                if cashier_url and not autopay_dana:
                    with open(LINKCASHIER_FILE, "a", encoding="utf-8") as f_lc:
                        f_lc.write(f"{email}::{cashier_url}\n")
            else:
                stats["failed"] += 1

    tasks = [
        worker_wrapper(
            raw_line=acc[0],
            email=acc[1],
            password=acc[2],
            worker_id=(i % max_tabs) + 1,
        )
        for i, acc in enumerate(accounts_to_process)
    ]

    start_time = time.time()
    await asyncio.gather(*tasks)
    elapsed = int(time.time() - start_time)

    print(f"\n{Fore.GREEN}{Style.BRIGHT}" + "=" * 70)
    print(f"  RINGKASAN EKSEKUSI CANVA AUTOMATION ENGINE")
    print(f"=" * 70)
    print(f"  {Fore.WHITE}Waktu Total : {elapsed} detik")
    print(f"  {Fore.GREEN}Sukses      : {stats['success']} akun")
    print(f"  {Fore.RED}Gagal       : {stats['failed']} akun")
    print(f"  {Fore.CYAN}Hasil Link  : canva/results/trial_30d.txt")
    if autopay_dana:
        print(f"  {Fore.GREEN}Hasil Autopay: canva/results/autopay_success.txt")
    print(f"  {Fore.YELLOW}Log Gagal   : canva/results/failed.txt")
    print(f"{Fore.GREEN}{Style.BRIGHT}" + "=" * 70 + f"{Style.RESET_ALL}\n")
    input("Tekan Enter untuk kembali ke menu utama...")

async def run_autopay_only_flow():
    links = read_cashier_links(LINKCASHIER_FILE)
    if not links:
        print(f"{Fore.RED}[!] File data/linkcashier.txt kosong atau belum ada link valid!{Style.RESET_ALL}")
        print(f"{Fore.YELLOW}[i] Masukkan link DANA Cashier di: {LINKCASHIER_FILE.resolve()}{Style.RESET_ALL}")
        print(f"{Fore.LIGHTBLACK_EX}Format per baris: https://m.dana.id/... atau email::https://...{Style.RESET_ALL}")
        input("\nTekan Enter untuk kembali ke menu...")
        return

    print(f"{Fore.CYAN}┌─[ PENGATURAN AUTOPAY DANA ONLY (DARI LINK CASHIER) ]───────────────────┐")
    print(f"│  {Fore.WHITE}Total link cashier terdeteksi: {Fore.GREEN}{len(links):<4} Link                               {Fore.CYAN}│")
    print(f"│  {Fore.LIGHTBLACK_EX}Otomasi pengisian nomor Nokos SMSCode, OTP & PIN DANA langsung{Fore.CYAN}        │")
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

    print("\n" + Fore.CYAN + "═" * 70)
    log(f"Memulai Autopay DANA Only {len(links_to_process)} Link Cashier", "INFO")
    log(f"Browser Engine: GOOGLE CHROME ASLI | Concurrency: {max_tabs} Tab", "INFO")
    log("Otomasi Pembayaran DANA via Nokos SMSCODE.GG & Basketball Captcha Solver", "INFO")
    print(Fore.CYAN + "═" * 70 + Style.RESET_ALL + "\n")

    checkout_svc = CanvaCheckoutService(headless=False)
    sem = asyncio.Semaphore(max_tabs)
    stats = {"success": 0, "failed": 0}

    async def worker(idx: int, total: int, raw_line: str, label: str, cashier_url: str):
        async with sem:
            tag = f"[{idx}/{total}][{label}]"
            print(f"\n{Fore.CYAN}╭─── {Fore.YELLOW}⚡ PROSES AUTOPAY ONLY {idx}/{total}{Fore.CYAN} ────────────────────────────────────────────────╮")
            print(f"│ {Fore.WHITE}{label:<62} {Fore.CYAN}│")
            print(f"╰───────────────────────────────────────────────────────────────────────╯{Style.RESET_ALL}")

            ok = await checkout_svc.run_autopay_only(
                cashier_url=cashier_url,
                label=label,
                worker_id=idx,
            )
            if ok:
                stats["success"] += 1
                remove_line_from_file(LINKCASHIER_FILE, raw_line)
                log(f"{tag} AUTOPAY DANA BERHASIL!", "OK")
            else:
                stats["failed"] += 1
                log(f"{tag} AUTOPAY DANA GAGAL", "ERROR")

    tasks = [
        worker(idx, len(links_to_process), raw_line, label, url)
        for idx, (raw_line, label, url) in enumerate(links_to_process, 1)
    ]

    start_time = time.time()
    await asyncio.gather(*tasks)
    elapsed = int(time.time() - start_time)

    print(f"\n{Fore.GREEN}{Style.BRIGHT}" + "=" * 70)
    print(f"  RINGKASAN AUTOPAY DANA ONLY SELESAI")
    print(f"=" * 70)
    print(f"  {Fore.WHITE}Waktu Total : {elapsed} detik")
    print(f"  {Fore.GREEN}Sukses      : {stats['success']} link")
    print(f"  {Fore.RED}Gagal       : {stats['failed']} link")
    print(f"  {Fore.CYAN}Hasil Sukses: canva/results/autopay_success.txt")
    print(f"{Fore.GREEN}{Style.BRIGHT}" + "=" * 70 + f"{Style.RESET_ALL}\n")
    input("Tekan Enter untuk kembali ke menu utama...")

def main():
    while True:
        clear_screen()
        print_banner()
        choice = input(f"{Fore.YELLOW}[»] Masukkan pilihan menu [1/2/3/4/5/0]: {Style.RESET_ALL}").strip()

        if choice == "1":
            asyncio.run(run_checkout(autopay_dana=False))
        elif choice == "2":
            asyncio.run(run_checkout(autopay_dana=True))
        elif choice == "3":
            asyncio.run(run_autopay_only_flow())
        elif choice == "4":
            configure_settings()
        elif choice == "5":
            show_about()
        elif choice == "0":
            clear_screen()
            print(f"\n{Fore.CYAN}Terima kasih telah menggunakan Canva Automation Suite • by ryudev!\n")
            break

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
======================================================================
           ALIGHT MOTION PRO GENERATOR (STANDALONE EDITION)
                 Pure REST API • Multi-Threaded Engine
                    Developer / Author: ryudev (ryujin)
======================================================================
"""

import asyncio
import os
import random
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple

# Fix Windows console encoding
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Colorama initialization
try:
    from colorama import init as colorama_init, Fore, Style
    colorama_init(autoreset=True)
except ImportError:
    class DummyColor:
        def __getattr__(self, name):
            return ""
    Fore = Style = DummyColor()

# Httpx check
try:
    import httpx
except ImportError:
    print(f"{Fore.RED}[!] Library 'httpx' belum terinstall. Menginstall httpx...{Style.RESET_ALL}")
    os.system(f'"{sys.executable}" -m pip install httpx')
    import httpx

# -----------------------------------------------------------------------------
# DIREKTORI & PATH
# -----------------------------------------------------------------------------
BASE_DIR = Path(__file__).parent.resolve()
DATA_DIR = BASE_DIR / "data"
RESULTS_DIR = BASE_DIR / "results"

DATA_DIR.mkdir(parents=True, exist_ok=True)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

SUCCESS_FILE = RESULTS_DIR / "am_success.txt"
SUCCESS_LINES_FILE = RESULTS_DIR / "am_success_lines.txt"
FAILED_FILE = RESULTS_DIR / "am_failed.txt"

# -----------------------------------------------------------------------------
# KONFIGURASI API (DEFAULT CONSTANTS)
# -----------------------------------------------------------------------------
AMPRO_API_BASE = os.getenv("AMPRO_API_BASE", "https://restapidhan.vercel.app").rstrip("/")
AMPRO_API_KEY = os.getenv("AMPRO_API_KEY", "freeapikeydhan26")

MAILBACK_BASE_URL = os.getenv("MAILBACK_BASE_URL", "https://temp-mail-backend-production-0f7e.up.railway.app").rstrip("/")
MAILBACK_API_KEY = os.getenv("MAILBACK_API_KEY", "anjaymabarcuy")
MAILBACK_DEFAULT_DOMAIN = os.getenv("MAILBACK_DEFAULT_DOMAIN", "ryudev.site").lstrip("@")

# -----------------------------------------------------------------------------
# NAMA-NAMA INDONESIA UNTUK GENERATOR EMAIL
# -----------------------------------------------------------------------------
INDO_FIRST_NAMES = [
    'budi', 'joko', 'agung', 'bayu', 'dani', 'rizky', 'aditya', 'fajar', 'gilang', 'hendra',
    'indra', 'kevin', 'lukman', 'mahendra', 'naufal', 'pratama', 'rahmat', 'satria', 'taufik',
    'wahyu', 'yudi', 'zidan', 'anisa', 'bunga', 'citra', 'dewi', 'elena', 'fitri', 'gita',
    'hana', 'indah', 'jessica', 'kartika', 'lestari', 'maya', 'nuria', 'putri', 'ratna', 'sari',
    'tania', 'wulan', 'yulia', 'dimas', 'bagus', 'alfin', 'arief', 'bagas', 'candra', 'donny'
]

INDO_LAST_NAMES = [
    'santoso', 'wijaya', 'saputra', 'hidayat', 'nugroho', 'susanto', 'kurniawan', 'wibowo',
    'pratama', 'setiawan', 'utomo', 'firmansyah', 'ramadhan', 'hidayatullah', 'lesmana', 'subakti',
    'perdana', 'kusuma', 'adams', 'maharani', 'lestari', 'rahmawati', 'syahputra', 'hakim',
    'prasetya', 'hadi', 'firmansyah', 'wibisono', 'purnomo', 'syah', 'subrata', 'subagyo'
]

# -----------------------------------------------------------------------------
# BADGE LOGGER
# -----------------------------------------------------------------------------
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

def set_terminal_title(title: str = "ALIGHT MOTION PRO ENGINE • BY RYUDEV"):
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.kernel32.SetConsoleTitleW(title)
        except Exception:
            os.system(f"title {title}")

def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")

# -----------------------------------------------------------------------------
# HELPER & GENERATOR
# -----------------------------------------------------------------------------
def generate_indo_email(domain: str = MAILBACK_DEFAULT_DOMAIN) -> Dict[str, str]:
    """Menghasilkan email acak bernuansa Indonesia: 2 kata + nomor 1-99 @ domain."""
    first = random.choice(INDO_FIRST_NAMES)
    last = random.choice(INDO_LAST_NAMES)
    num = random.randint(1, 99)
    raw_local = f"{first}{last}{num}".lower()
    local_part = re.sub(r'[^a-z0-9]', '', raw_local)
    clean_dom = domain.lstrip("@")
    return {
        "local_part": local_part,
        "email": f"{local_part}@{clean_dom}"
    }

def count_success_accounts() -> int:
    if not SUCCESS_LINES_FILE.exists():
        return 0
    try:
        lines = [line for line in SUCCESS_LINES_FILE.read_text(encoding="utf-8", errors="ignore").splitlines() if line.strip()]
        return len(lines)
    except Exception:
        return 0

def format_success_card(email: str, tempmail_url: str, verif_data: Optional[Dict[str, Any]] = None) -> str:
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    sep = "=" * 70
    
    expiry_str = "1 Tahun (Active Auto-Renew)"
    if verif_data and isinstance(verif_data, dict):
        result = verif_data.get("result", {})
        expiry_ms = result.get("expiryTimeMillis")
        if expiry_ms:
            try:
                expiry_str = datetime.fromtimestamp(int(expiry_ms) / 1000.0).strftime("%Y-%m-%d %H:%M:%S")
            except Exception:
                pass

    lines = [
        sep,
        f"WAKTU        : {now_str}",
        f"DEVELOPER    : ryudev (ryujin)",
        f"LAYANAN      : ALIGHT MOTION PRO (PURE REST API)",
        f"EMAIL TARGET : {email}",
        f"STATUS       : SUKSES (PRO AKTIF)",
        f"MASA BERLAKU : {expiry_str}",
        f"TEMPMAIL URL : {tempmail_url}",
        f"FORMAT CEPAT : {email}|{tempmail_url}",
        sep + "\n"
    ]
    return "\n".join(lines)

def format_failed_card(email: str, reason: str) -> str:
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    sep = "-" * 70
    lines = [
        sep,
        f"WAKTU    : {now_str}",
        f"DEVELOPER: ryudev",
        f"LAYANAN  : ALIGHT MOTION PRO",
        f"EMAIL    : {email}",
        f"STATUS   : GAGAL",
        f"ALASAN   : {reason}",
        sep + "\n"
    ]
    return "\n".join(lines)

# -----------------------------------------------------------------------------
# MAILBACK CLIENT (PURE REST API)
# -----------------------------------------------------------------------------
class MailbackClient:
    def __init__(self, base_url: str = MAILBACK_BASE_URL, api_key: str = MAILBACK_API_KEY):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.headers = {"x-api-key": api_key} if api_key else {}

    async def create_custom_mailbox(self, client: httpx.AsyncClient, local_part: str, domain: str = MAILBACK_DEFAULT_DOMAIN) -> Dict[str, Any]:
        clean_dom = domain.lstrip("@")
        try:
            res = await client.post(
                f"{self.base_url}/api/mailboxes/custom",
                json={"localPart": local_part, "domain": clean_dom},
                headers=self.headers,
                timeout=12.0
            )
            if res.status_code in (200, 201):
                data = res.json()
                mb = data.get("mailbox") or data
                return {
                    "id": mb.get("id") or mb.get("_id"),
                    "address": mb.get("address") or f"{local_part}@{clean_dom}",
                    "localPart": mb.get("localPart") or local_part,
                    "domain": mb.get("domain") or clean_dom
                }
        except Exception:
            pass

        # Fallback ke endpoint random
        try:
            res_rand = await client.post(
                f"{self.base_url}/api/mailboxes/random",
                json={"domain": clean_dom},
                headers=self.headers,
                timeout=12.0
            )
            if res_rand.status_code in (200, 201):
                data = res_rand.json()
                mb = data.get("mailbox") or data
                return {
                    "id": mb.get("id") or mb.get("_id"),
                    "address": mb.get("address") or f"{mb.get('localPart')}@{clean_dom}",
                    "localPart": mb.get("localPart"),
                    "domain": mb.get("domain") or clean_dom
                }
        except Exception as e:
            raise RuntimeError(f"Gagal membuat mailbox di Mailback: {e}")

        raise RuntimeError("Gagal membuat mailbox di Mailback service")

    async def wait_for_magic_link(
        self,
        client: httpx.AsyncClient,
        mailbox_id: str,
        timeout_sec: int = 45,
        poll_interval: float = 2.0
    ) -> str:
        start_time = time.time()
        while time.time() - start_time < timeout_sec:
            try:
                res = await client.get(
                    f"{self.base_url}/api/mailboxes/{mailbox_id}/emails",
                    headers=self.headers,
                    timeout=10.0
                )
                if res.status_code == 200:
                    data = res.json()
                    emails = data.get("emails") if isinstance(data, dict) else (data if isinstance(data, list) else [])

                    for email in emails:
                        content_str = f"{email.get('subject', '')} {email.get('textBody', '') or email.get('text', '')} {email.get('htmlBody', '') or email.get('html', '')}"

                        match = (
                            re.search(r'https?://[^\s"\'<>]+(?:oobCode|mode=signIn|alightcreative|alight-creative)[^\s"\'<>]*', content_str, re.IGNORECASE) or
                            re.search(r'https?://(?:alight-creative\.firebaseapp\.com|alightcreative\.com)[^\s"\'<>]*', content_str, re.IGNORECASE)
                        )
                        if match:
                            return match.group(0).replace("&amp;", "&")

                        # Cek detail jika ada id
                        em_id = email.get("id") or email.get("_id")
                        if em_id:
                            try:
                                r_det = await client.get(
                                    f"{self.base_url}/api/mailboxes/{mailbox_id}/emails/{em_id}",
                                    headers=self.headers,
                                    timeout=10.0
                                )
                                if r_det.status_code == 200:
                                    d_det = r_det.json().get("email", {})
                                    detail_str = f"{d_det.get('subject', '')} {d_det.get('textBody', '')} {d_det.get('htmlBody', '')}"
                                    match_det = (
                                        re.search(r'https?://[^\s"\'<>]+(?:oobCode|mode=signIn|alightcreative|alight-creative)[^\s"\'<>]*', detail_str, re.IGNORECASE) or
                                        re.search(r'https?://(?:alight-creative\.firebaseapp\.com|alightcreative\.com)[^\s"\'<>]*', detail_str, re.IGNORECASE)
                                    )
                                    if match_det:
                                        return match_det.group(0).replace("&amp;", "&")
                            except Exception:
                                pass
            except Exception:
                pass

            await asyncio.sleep(poll_interval)

        raise TimeoutError(f"Timeout menunggu email aktivasi Alight Creative ({timeout_sec}s)")

# -----------------------------------------------------------------------------
# ALIGHT MOTION API CLIENT
# -----------------------------------------------------------------------------
async def call_send_api(client: httpx.AsyncClient, email: str) -> Dict[str, Any]:
    url = f"{AMPRO_API_BASE}/api/am?action=send&apikey={AMPRO_API_KEY}&email={httpx.URL(email)}"
    try:
        res = await client.get(url, timeout=20.0)
        if res.status_code == 200:
            return res.json()
        return {"status": False, "error": f"HTTP {res.status_code}: {res.text}"}
    except Exception as e:
        return {"status": False, "error": str(e) or "Gagal menghubungi server aktivasi AM"}

async def call_verif_api(client: httpx.AsyncClient, email: str, magic_link: str) -> Dict[str, Any]:
    clean_url = magic_link.replace("&amp;", "&").strip()
    target_url = f"{AMPRO_API_BASE}/api/am"
    params = {
        "action": "verif",
        "apikey": AMPRO_API_KEY,
        "email": email,
        "url": clean_url
    }
    try:
        res = await client.get(target_url, params=params, timeout=25.0)
        if res.status_code == 200:
            return res.json()
        return {"status": False, "error": f"HTTP {res.status_code}: {res.text}"}
    except Exception as e:
        return {"status": False, "error": str(e) or "Gagal memverifikasi Magic Link"}

# -----------------------------------------------------------------------------
# TAMPILAN BANNER & STATUS SISTEM
# -----------------------------------------------------------------------------
def print_banner():
    set_terminal_title("ALIGHT MOTION PRO ENGINE • BY RYUDEV")
    success_cnt = count_success_accounts()

    print(f"{Fore.GREEN}{Style.BRIGHT}")
    print(r"  █████╗ ██╗     ██╗ ██████╗ ██╗  ██╗████████╗   ███╗   ███╗ ██████╗ ")
    print(r" ██╔══██╗██║     ██║██╔════╝ ██║  ██║╚══██╔══╝   ████╗ ████║██╔═══██╗")
    print(r" ███████║██║     ██║██║  ███╗███████║   ██║      ██╔████╔██║██║   ██║")
    print(r" ██╔══██║██║     ██║██║   ██║██╔══██║   ██║      ██║╚██╔╝██║██║   ██║")
    print(r" ██║  ██║███████╗██║╚██████╔╝██║  ██║   ██║      ██║ ╚═╝ ██║╚██████╔╝")
    print(r" ╚═╝  ╚═╝╚══════╝╚═╝ ╚═════╝ ╚═╝  ╚═╝   ╚═╝      ╚═╝     ╚═╝ ╚═════╝ ")
    print(f"  {Fore.WHITE}PROFESSIONAL ALIGHT MOTION ENGINE {Fore.LIGHTMAGENTA_EX}• {Fore.YELLOW}{Style.BRIGHT}BY RYUDEV{Style.RESET_ALL}")
    print(f"  {Fore.LIGHTBLACK_EX}Mode: Pure REST API (Super Fast & Light) | Temp-Mail: @{MAILBACK_DEFAULT_DOMAIN}{Style.RESET_ALL}\n")

    print(f"{Fore.CYAN}┌─────────────────────────── [ STATUS SISTEM ] ───────────────────────────┐")
    print(f"│ {Fore.WHITE}Engine Mode     : {Fore.GREEN}100% Pure REST API (Tanpa Browser / No Playwright)   {Fore.CYAN}│")
    print(f"│ {Fore.WHITE}Temp-Mail API   : {Fore.GREEN}Mailback Railway (@{MAILBACK_DEFAULT_DOMAIN:<18})        {Fore.CYAN}│")
    print(f"│ {Fore.WHITE}Total Akun Jadi : {Fore.YELLOW}{success_cnt:<4} Akun Sukses{Fore.WHITE} (results/am_success.txt)            {Fore.CYAN}│")
    print(f"├─────────────────────────── [ PILIHAN MENU ] ────────────────────────────┤")
    print(f"│                                                                         │")
    print(f"│  {Fore.GREEN}[1]{Fore.WHITE} AUTO MASS GENERATE {Fore.LIGHTBLACK_EX}(Multi-Thread Mailback + Auto Magic Link)      {Fore.CYAN}│")
    print(f"│  {Fore.YELLOW}[2]{Fore.WHITE} MANUAL GENERATE    {Fore.LIGHTBLACK_EX}(Input Email Sendiri + Input Magic Link)       {Fore.CYAN}│")
    print(f"│  {Fore.RED}[0]{Fore.WHITE} KELUAR DARI PROGRAM                                              {Fore.CYAN}│")
    print(f"│                                                                         │")
    print(f"└─────────────────────────────────────────────────────────────────────────┘{Style.RESET_ALL}\n")

# -----------------------------------------------------------------------------
# LOGIKA MENU 1: AUTO MASS GENERATE
# -----------------------------------------------------------------------------
async def run_auto_mass():
    print(f"{Fore.CYAN}┌─[ PENGATURAN AUTO MASS GENERATE ]─────────────────────────────────────┐")
    print(f"│ {Fore.WHITE}Mode otomatis: Buat mailbox @{MAILBACK_DEFAULT_DOMAIN} -> Kirim Magic Link ->               {Fore.CYAN}│")
    print(f"│ {Fore.WHITE}Tunggu & ekstrak Magic Link -> Auto Verif Pro 1 Tahun langsung!         {Fore.CYAN}│")
    print(f"└─────────────────────────────────────────────────────────────────────────┘{Style.RESET_ALL}")

    count_str = input(f"{Fore.YELLOW}[»] Berapa akun yang ingin digenerate? [1-100, default: 5]: {Style.RESET_ALL}").strip()
    try:
        count = max(1, min(int(count_str), 100)) if count_str else 5
    except ValueError:
        count = 5

    conc_str = input(f"{Fore.YELLOW}[»] Berapa proses bersamaan (concurrency)? [1-20, default: 5]: {Style.RESET_ALL}").strip()
    try:
        concurrency = max(1, min(int(conc_str), 20)) if conc_str else 5
    except ValueError:
        concurrency = 5

    print("\n" + Fore.CYAN + "═" * 70)
    log(f"Memulai Auto Mass AM Pro: {count} Akun | Concurrency: {concurrency} Worker", "INFO")
    log(f"Temp-Mail Provider: Railway Mailback (@{MAILBACK_DEFAULT_DOMAIN})", "INFO")
    log(f"Hasil akan disimpan di: results/am_success.txt & am_success_lines.txt", "INFO")
    print(Fore.CYAN + "═" * 70 + Style.RESET_ALL + "\n")

    mailback = MailbackClient()
    sem = asyncio.Semaphore(concurrency)
    stats = {"success": 0, "failed": 0}
    file_lock = asyncio.Lock()

    async def worker(idx: int, total: int):
        async with sem:
            tag = f"[{idx}/{total}]"
            email_info = generate_indo_email(MAILBACK_DEFAULT_DOMAIN)
            local_part = email_info["local_part"]
            email_addr = email_info["email"]
            tempmail_url = f"https://tempmail.ryudev.id/{email_addr}"

            async with httpx.AsyncClient(timeout=30.0) as client:
                try:
                    # 1. Buat Mailbox
                    log(f"{tag} Membuat mailbox: {email_addr} ...", "STEP")
                    mailbox = await mailback.create_custom_mailbox(client, local_part, MAILBACK_DEFAULT_DOMAIN)
                    mailbox_id = mailbox["id"]
                    mailbox_addr = mailbox["address"]

                    # 2. Kirim Link Aktivasi AM
                    log(f"{tag} Mengirim Magic Link ke: {mailbox_addr} ...", "STEP")
                    send_res = await call_send_api(client, mailbox_addr)
                    if not send_res.get("status"):
                        err_msg = send_res.get("error") or send_res.get("message") or "Gagal kirim link"
                        log(f"{tag} Gagal kirim email: {err_msg}", "ERROR")
                        async with file_lock:
                            stats["failed"] += 1
                            with open(FAILED_FILE, "a", encoding="utf-8") as f_fail:
                                f_fail.write(format_failed_card(mailbox_addr, err_msg))
                        return

                    # 3. Tunggu Magic Link masuk
                    log(f"{tag} Menunggu email aktivasi dari Alight Creative...", "STEP")
                    magic_link = await mailback.wait_for_magic_link(client, mailbox_id, timeout_sec=45, poll_interval=2.0)
                    log(f"{tag} Magic link didapatkan! Memverifikasi status Pro...", "STEP")

                    # 4. Verifikasi Magic Link
                    verif_res = await call_verif_api(client, mailbox_addr, magic_link)
                    if verif_res.get("status"):
                        log(f"{tag} BERHASIL! Alight Motion Pro Aktif: {mailbox_addr}", "OK")
                        card = format_success_card(mailbox_addr, tempmail_url, verif_res.get("data"))
                        line_entry = f"{mailbox_addr}|{tempmail_url}\n"

                        async with file_lock:
                            stats["success"] += 1
                            with open(SUCCESS_FILE, "a", encoding="utf-8") as f_succ:
                                f_succ.write(card)
                            with open(SUCCESS_LINES_FILE, "a", encoding="utf-8") as f_lines:
                                f_lines.write(line_entry)
                    else:
                        err_msg = verif_res.get("error") or verif_res.get("message") or "Gagal verifikasi magic link"
                        log(f"{tag} Gagal verifikasi: {err_msg}", "ERROR")
                        async with file_lock:
                            stats["failed"] += 1
                            with open(FAILED_FILE, "a", encoding="utf-8") as f_fail:
                                f_fail.write(format_failed_card(mailbox_addr, err_msg))

                except Exception as ex:
                    log(f"{tag} Error worker: {ex}", "ERROR")
                    async with file_lock:
                        stats["failed"] += 1
                        with open(FAILED_FILE, "a", encoding="utf-8") as f_fail:
                            f_fail.write(format_failed_card(email_addr, str(ex)))

    start_time = time.time()
    tasks = [worker(i, count) for i in range(1, count + 1)]
    await asyncio.gather(*tasks)
    elapsed = int(time.time() - start_time)

    print(f"\n{Fore.GREEN}{Style.BRIGHT}" + "=" * 70)
    print(f"  RINGKASAN EKSEKUSI AUTO MASS ALIGHT MOTION PRO")
    print(f"=" * 70)
    print(f"  {Fore.WHITE}Waktu Total : {elapsed} detik")
    print(f"  {Fore.GREEN}Sukses      : {stats['success']} akun")
    print(f"  {Fore.RED}Gagal       : {stats['failed']} akun")
    print(f"  {Fore.CYAN}Hasil Rapi  : alightmotion/results/am_success.txt")
    print(f"  {Fore.YELLOW}Hasil Cepat : alightmotion/results/am_success_lines.txt")
    if stats['failed'] > 0:
        print(f"  {Fore.RED}Log Gagal   : alightmotion/results/am_failed.txt")
    print(f"{Fore.GREEN}{Style.BRIGHT}" + "=" * 70 + f"{Style.RESET_ALL}\n")
    input("Tekan Enter untuk kembali ke menu utama...")

# -----------------------------------------------------------------------------
# LOGIKA MENU 2: MANUAL GENERATE (INPUT EMAIL + MAGIC LINK)
# -----------------------------------------------------------------------------
async def run_manual_flow():
    clear_screen()
    print(f"{Fore.CYAN}{Style.BRIGHT}╔══════════════════════════════════════════════════════════════════════╗")
    print(f"║               MANUAL GENERATE ALIGHT MOTION PRO                      ║")
    print(f"╠══════════════════════════════════════════════════════════════════════╣{Style.RESET_ALL}")
    print(f"{Fore.CYAN}║ {Fore.WHITE}Anda dapat memasukkan email Anda sendiri (Gmail, Yahoo, TempMail, dll) {Fore.CYAN}║")
    print(f"{Fore.CYAN}║ {Fore.WHITE}Kirim link aktivasi atau langsung paste Magic Link untuk verifikasi.    {Fore.CYAN}║")
    print(f"{Fore.CYAN}╚══════════════════════════════════════════════════════════════════════╝{Style.RESET_ALL}\n")

    email = input(f"{Fore.YELLOW}[»] Masukkan Email target: {Style.RESET_ALL}").strip()
    if not email or "@" not in email:
        print(f"{Fore.RED}[!] Format email tidak valid!{Style.RESET_ALL}")
        time.sleep(1.5)
        return

    async with httpx.AsyncClient(timeout=30.0) as client:
        # Tanyakan apakah ingin kirim magic link terlebih dahulu
        send_choice = input(f"{Fore.YELLOW}[»] Kirim Magic Link ke {email} sekarang? [y/n, default: y]: {Style.RESET_ALL}").strip().lower()
        if send_choice != "n":
            log(f"Mengirim permintaan Magic Link ke {email} ...", "STEP")
            send_res = await call_send_api(client, email)
            if send_res.get("status"):
                log("Magic Link berhasil dikirim ke email! Sesi berlaku 5 menit.", "OK")
                print(f"{Fore.GREEN}[✔] Silakan buka inbox/spam email {email} dan salin link aktivasinya.{Style.RESET_ALL}")
            else:
                err = send_res.get("error") or send_res.get("message") or "Gagal kirim link"
                log(f"Gagal mengirim magic link: {err}", "WARN")

        # Input Magic Link
        print(f"\n{Fore.CYAN}[i] Masukkan link dari email (format https://alightcreative.com/... atau https://alight-creative.firebaseapp.com/...){Style.RESET_ALL}")
        magic_link = input(f"{Fore.YELLOW}[»] Masukkan URL Magic Link: {Style.RESET_ALL}").strip()

        if not magic_link:
            print(f"{Fore.RED}[!] Magic Link tidak boleh kosong!{Style.RESET_ALL}")
            input("\nTekan Enter untuk kembali...")
            return

        log(f"Memverifikasi Magic Link untuk {email} ...", "STEP")
        verif_res = await call_verif_api(client, email, magic_link)

        if verif_res.get("status"):
            tempmail_url = f"https://tempmail.ryudev.id/{email}"
            card = format_success_card(email, tempmail_url, verif_res.get("data"))
            line_entry = f"{email}|{tempmail_url}\n"

            with open(SUCCESS_FILE, "a", encoding="utf-8") as f_succ:
                f_succ.write(card)
            with open(SUCCESS_LINES_FILE, "a", encoding="utf-8") as f_lines:
                f_lines.write(line_entry)

            print(f"\n{Fore.GREEN}{Style.BRIGHT}" + "=" * 70)
            print(f"  ✔ ALIGHT MOTION PRO BERHASIL DIAKTIFKAN!")
            print(f"=" * 70 + f"{Style.RESET_ALL}")
            print(card)
        else:
            err_msg = verif_res.get("error") or verif_res.get("message") or "Gagal verifikasi"
            log(f"Verifikasi Gagal: {err_msg}", "ERROR")
            with open(FAILED_FILE, "a", encoding="utf-8") as f_fail:
                f_fail.write(format_failed_card(email, err_msg))

    input("Tekan Enter untuk kembali ke menu utama...")

# -----------------------------------------------------------------------------
# MAIN LOOP
# -----------------------------------------------------------------------------
def main():
    while True:
        clear_screen()
        print_banner()
        choice = input(f"{Fore.YELLOW}[»] Masukkan pilihan menu [1/2/0]: {Style.RESET_ALL}").strip()

        if choice == "1":
            asyncio.run(run_auto_mass())
        elif choice == "2":
            asyncio.run(run_manual_flow())
        elif choice == "0":
            clear_screen()
            print(f"\n{Fore.CYAN}Terima kasih telah menggunakan Alight Motion Pro Engine • by ryudev!\n{Style.RESET_ALL}")
            break

if __name__ == "__main__":
    main()

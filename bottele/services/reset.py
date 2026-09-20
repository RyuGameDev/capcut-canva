import asyncio
import email as _email_lib
import imaplib
import os
from pathlib import Path
import random
import re
import string
import time
from typing import Callable, Awaitable
from playwright.async_api import async_playwright

import config.settings
from config.settings import (
    TIMEOUT,
    SLOW_MO,
    BLOCK_MEDIA,
    BLOCK_FONTS,
    IMAP_USER,
    IMAP_PASS,
    IMAP_SERVER,
    IMAP_PORT,
    get_proxy_config,
    get_effective_timeout,
)
try:
    from colorama import Fore, Style
except ImportError:
    class DummyColor:
        def __getattr__(self, name):
            return ""
    Fore = Style = DummyColor()

from utils.helpers import (
    get_chrome_executable,
    apply_browser_stealth,
    apply_media_blocking,
    human_type,
    human_click,
    human_mouse_move,
    capture_error_artifacts,
)
from utils.user_agent import get_random_user_agent, get_sec_ch_ua_headers
from utils.logger import log
from utils.mailback import MailbackClient


def gen_strong_password(length: int = 12) -> str:
    """Mengembalikan password default hardcode 'masuk123'."""
    return "masuk123"


def read_reset_link_imap(
    imap_user: str,
    imap_pass: str,
    target_email: str,
    imap_server: str = "imap.gmail.com",
    imap_port: int = 993,
    timeout: int = 120,
) -> str | None:
    """Cari link reset password CapCut dari inbox IMAP."""
    deadline = time.time() + timeout
    seen_ids: set = set()
    target_lower = target_email.lower().strip()
    target_encoded = target_lower.replace("@", "%40")

    while time.time() < deadline:
        try:
            with imaplib.IMAP4_SSL(imap_server, imap_port) as mail:
                mail.login(imap_user, imap_pass)
                mail.select("INBOX")

                _, data = mail.search(None, f'(TO "{target_email}")')
                ids = data[0].split() if data[0] else []
                if not ids:
                    _, data = mail.search(None, "ALL")
                    all_ids = data[0].split() if data[0] else []
                    ids = all_ids[-30:]

                new_ids = [i for i in ids if i not in seen_ids]
                seen_ids.update(ids)

                for eid in reversed(new_ids):
                    _, msg_data = mail.fetch(eid, "(RFC822)")
                    if not msg_data or not msg_data[0]:
                        continue
                    msg = _email_lib.message_from_bytes(msg_data[0][1])

                    body_plain = body_html = ""
                    if msg.is_multipart():
                        for part in msg.walk():
                            ct = part.get_content_type()
                            try:
                                payload = part.get_payload(decode=True).decode("utf-8", errors="ignore")
                                if ct == "text/plain" and not body_plain:
                                    body_plain = payload
                                elif ct == "text/html" and not body_html:
                                    body_html = payload
                            except Exception:
                                pass
                    else:
                        try:
                            body_plain = msg.get_payload(decode=True).decode("utf-8", errors="ignore")
                        except Exception:
                            pass

                    body_all = body_plain + body_html
                    body_all_low = body_all.lower()

                    if target_lower not in body_all_low and target_encoded not in body_all_low:
                        continue

                    # STRATEGI 1: Direct capcut.com/forget-password URL
                    direct = re.findall(
                        r'(https?://(?:www\.)?capcut\.com/forget-password\?[^\s<>"\'\\)]+)',
                        body_all,
                        re.IGNORECASE,
                    )
                    if direct:
                        return max(direct, key=len).replace("&amp;", "&").rstrip(".,;)>\"'")

                    # STRATEGI 2: href di HTML (click-tracking)
                    if body_html:
                        hrefs = re.findall(
                            r"""href=["'](https?://[^"']+)["']""",
                            body_html,
                            re.IGNORECASE,
                        )
                        for href in hrefs:
                            url = href.replace("&amp;", "&").rstrip(".,;)>\"'")
                            url_low = url.lower()
                            if "/wf/open" in url_low or "/unsubscribe" in url_low:
                                continue
                            if "capcut" in url_low and any(
                                kw in url_low for kw in ("forget", "reset", "password", "token", "/ls/click")
                            ):
                                return url

                    # STRATEGI 3: URL CapCut terpanjang (non-pixel)
                    all_urls = re.findall(r'https?://[^\s<>"\')]+', body_all)
                    capcut_urls = [
                        u.replace("&amp;", "&").rstrip(".,;)>\"'")
                        for u in all_urls
                        if "capcut" in u.lower() and "/wf/open" not in u.lower()
                    ]
                    if capcut_urls:
                        return max(capcut_urls, key=len)

        except Exception as e:
            log(f"IMAP check error: {e}", "DEBUG")

        time.sleep(5)

    return None


class ResetService:
    """Service otomasi reset password CapCut via Playwright + Mailback Temp-Mail / IMAP."""

    async def reset(
        self,
        email: str,
        custom_new_pwd: str | None = None,
        progress_cb: Callable[[str], Awaitable[None]] | None = None,
        imap_user: str = "",
        imap_pass: str = "",
        imap_server: str = "",
        imap_port: int = 0,
        headless: bool = False,
    ) -> tuple[bool, str]:
        """Melakukan reset password CapCut menggunakan Google Chrome asli."""
        imap_user = (imap_user or IMAP_USER).strip()
        imap_pass = (imap_pass or IMAP_PASS).strip()
        imap_server = (imap_server or IMAP_SERVER).strip() or "imap.gmail.com"
        imap_port = imap_port or IMAP_PORT or 993

        async def notify(step_text: str):
            log(f"[RESET: {email}] {step_text}", "STEP")
            if progress_cb:
                try:
                    await progress_cb(step_text)
                except Exception:
                    pass

        new_password = (custom_new_pwd or "").strip() or "masuk123"
        mb_client = MailbackClient(os.getenv("MAILBACK_API_KEY", "anjaymabarcuy"))
        browser = None
        ctx = None
        ret_ok = False
        ret_result = None

        proxy_cfg = get_proxy_config()
        if not headless and os.name != "nt":
            try:
                from utils.helpers import ensure_xvfb
                ensure_xvfb(":99")
            except Exception:
                pass
            os.environ["DISPLAY"] = os.environ.get("DISPLAY", ":99")
        if proxy_cfg:
            await notify(f"🌐 Menginisialisasi Chrome (Headless={headless}, Proxy={proxy_cfg.get('server')})...")
        else:
            await notify(f"🌐 Menginisialisasi Chrome (Headless={headless})...")

        async with async_playwright() as pw:
            try:
                chrome_args = [
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-gpu",
                    "--log-level=3",
                    "--silent-debugger-extension-api",
                    "--disable-logging",
                    "--disable-extensions",
                ]
                chrome_exe = get_chrome_executable()
                launch_kwargs = {
                    "headless": headless,
                    "slow_mo": SLOW_MO,
                    "args": chrome_args,
                }
                if chrome_exe:
                    launch_kwargs["executable_path"] = chrome_exe
                if proxy_cfg:
                    launch_kwargs["proxy"] = proxy_cfg

                try:
                    browser = await pw.chromium.launch(channel="chrome", **launch_kwargs)
                except Exception:
                    browser = await pw.chromium.launch(**launch_kwargs)

                random_ua = get_random_user_agent()
                context_kwargs = {
                    "viewport": {"width": 1280, "height": 800},
                    "user_agent": random_ua,
                    "locale": "en-US",
                    "timezone_id": "Asia/Jakarta",
                    "service_workers": "block",
                }
                if proxy_cfg:
                    context_kwargs["proxy"] = proxy_cfg

                effective_timeout = get_effective_timeout(proxy_cfg)
                ctx = await browser.new_context(**context_kwargs)
                await apply_browser_stealth(ctx)
                await apply_media_blocking(ctx, config.settings.BLOCK_MEDIA, config.settings.BLOCK_FONTS)
                page = await ctx.new_page()
                page.set_default_timeout(effective_timeout)

                # 1. Buka Forget Password
                await notify(f"🚀 Membuka halaman forget-password CapCut (Timeout={effective_timeout // 1000}s)...")
                await page.goto("https://www.capcut.com/forget-password", wait_until="domcontentloaded", timeout=effective_timeout)
                await human_mouse_move(page)
                await asyncio.sleep(1.5)

                # 2. Isi Email
                await notify(f"📧 Mengisi email: {email}...")
                email_input = page.locator('input[type="email"], input[name="email"], input[placeholder*="email" i]').first
                await email_input.wait_for(state="visible", timeout=8000)
                await human_type(email_input, email)
                await asyncio.sleep(0.5)

                # 3. Klik Kirim / Continue
                await notify("📩 Mengirim permintaan reset password...")
                send_btn = page.locator(
                    'button[type="submit"], '
                    'button:has-text("Continue"), '
                    'button:has-text("Lanjutkan"), '
                    'button:has-text("Kirim"), '
                    'button:has-text("Send")'
                ).first
                await human_click(send_btn)
                await asyncio.sleep(3)

                # 4. Tunggu email masuk (Utamakan Mailback Temp-Mail API, Fallback ke IMAP)
                reset_link = None
                await notify(f"📬 Membaca link reset password untuk {email}...")
                try:
                    reset_link = await asyncio.get_event_loop().run_in_executor(
                        None,
                        lambda: mb_client.wait_for_reset_link(target_email=email, timeout_sec=60)
                    )
                except Exception as ex_mb:
                    log(f"Polling reset link Mailback warning: {ex_mb}", "WARN")

                if not reset_link and imap_user and imap_pass:
                    await notify("📬 Menunggu link reset dari CapCut di inbox IMAP (fallback)...")
                    reset_link = await asyncio.get_event_loop().run_in_executor(
                        None,
                        lambda: read_reset_link_imap(
                            imap_user=imap_user,
                            imap_pass=imap_pass,
                            target_email=email,
                            imap_server=imap_server,
                            imap_port=imap_port,
                            timeout=60,
                        )
                    )

                if not reset_link:
                    return False, f"Link reset tidak ditemukan via Mailback API atau IMAP untuk email {email}"

                log(f"Link reset ditemukan: {reset_link[:80]}...", "OK")

                log(f"Link reset ditemukan: {reset_link[:80]}...", "OK")

                # 5. Buka link reset di browser
                await notify("🔗 Membuka link reset password...")
                await page.goto(reset_link, wait_until="domcontentloaded", timeout=TIMEOUT)
                await human_mouse_move(page)
                await asyncio.sleep(1.5)

                # 6. Masukkan password baru
                await notify("🔐 Memasukkan password baru...")
                pwd_inputs = page.locator('input[type="password"]')
                cnt = await pwd_inputs.count()
                if cnt >= 2:
                    await human_type(pwd_inputs.nth(0), new_password)
                    await asyncio.sleep(0.3)
                    await human_type(pwd_inputs.nth(1), new_password)
                elif cnt == 1:
                    await human_type(pwd_inputs.first, new_password)
                else:
                    return False, "Input password baru tidak ditemukan pada halaman reset."

                await asyncio.sleep(0.5)

                # 7. Submit konfirmasi password baru
                conf_btn = page.locator(
                    'button[type="submit"], '
                    'button:has-text("Save"), '
                    'button:has-text("Confirm"), '
                    'button:has-text("Konfirmasi"), '
                    'button:has-text("Simpan")'
                ).first
                await human_click(conf_btn)
                await asyncio.sleep(3)

                await notify("🎉 Password berhasil di-reset!")
                ret_ok = True
                ret_result = new_password

            except Exception as e:
                err_msg = str(e)
                log(f"Reset error [{email}]: {err_msg}", "ERROR")
                try:
                    await capture_error_artifacts(ctx or page, prefix=f"capcut_reset_{email.split('@')[0]}")
                except Exception:
                    pass
                ret_ok = False
                ret_result = err_msg
            finally:
                if not headless and browser:
                    if os.environ.get("BOT_AUTO_CLOSE") == "1":
                        log("[⏸️] Browser Chrome terbuka untuk inspeksi. Menutup otomatis dalam 15 detik...", "INFO")
                        await asyncio.sleep(15)
                    else:
                        try:
                            await asyncio.to_thread(
                                input,
                                f"\n{Fore.YELLOW}======================================================================{Style.RESET_ALL}\n"
                                f"{Fore.YELLOW}[⏸️] Browser Chrome tetap terbuka untuk Anda inspeksi.{Style.RESET_ALL}\n"
                                f"{Fore.CYAN}[»] Tekan ENTER di terminal ini untuk menutup browser dan melanjutkan...{Style.RESET_ALL} "
                            )
                        except Exception:
                            pass
                if ctx:
                    try:
                        await ctx.close()
                    except Exception:
                        pass
                if browser:
                    try:
                        await browser.close()
                    except Exception:
                        pass

        return ret_ok, ret_result

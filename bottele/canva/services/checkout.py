import asyncio
import os
import random
import re
import shutil
import subprocess
import tempfile
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, Awaitable
from playwright.async_api import async_playwright, Page, BrowserContext, TimeoutError as PlaywrightTimeout

try:
    from canva.config.settings import (
        TIMEOUT,
        SLOW_MO,
        DEFAULT_HEADLESS,
        PROXY,
        MAILBACK_API_KEY,
        MAILBACK_DEFAULT_DOMAIN,
        TRIAL_30D_OUTPUT,
        AUTOPAY_SUCCESS_OUTPUT,
        FAILED_OUTPUT,
        MAX_NOKOS_RETRIES,
        BROWSER_PAUSE_SECONDS,
        get_imap_config,
        get_proxy_config,
    )
    from canva.utils.helpers import (
        get_chrome_executable,
        apply_browser_stealth,
        human_type,
        human_click,
        human_mouse_move,
        is_dana_url,
        solve_dana_captcha,
    )
    from utils.helpers import capture_error_artifacts
    from canva.utils.logger import log
    from canva.utils.mailback import MailbackClient, read_canva_code_imap
    from canva.utils.user_agent import get_random_user_agent, get_sec_ch_ua_headers
    from canva.utils.smscode import (
        order_smscode_number,
        get_smscode_otp,
        cancel_smscode_order,
        finish_smscode_order,
    )
except ImportError:
    from config.settings import (
        TIMEOUT,
        SLOW_MO,
        DEFAULT_HEADLESS,
        PROXY,
        MAILBACK_API_KEY,
        MAILBACK_DEFAULT_DOMAIN,
        TRIAL_30D_OUTPUT,
        AUTOPAY_SUCCESS_OUTPUT,
        FAILED_OUTPUT,
        MAX_NOKOS_RETRIES,
        BROWSER_PAUSE_SECONDS,
        get_imap_config,
        get_proxy_config,
    )
    from utils.helpers import (
        get_chrome_executable,
        apply_browser_stealth,
        human_type,
        human_click,
        human_mouse_move,
        is_dana_url,
        solve_dana_captcha,
    )
    from utils.logger import log
    from utils.mailback import MailbackClient, read_canva_code_imap
    from utils.user_agent import get_random_user_agent, get_sec_ch_ua_headers
    from utils.smscode import (
        order_smscode_number,
        get_smscode_otp,
        cancel_smscode_order,
        finish_smscode_order,
    )

class CanvaCheckoutService:
    """Service otomasi registrasi & klaim Canva Trial 30 Hari (DANA).
    Alur mengacu penuh pada D:\\ryudev_area\\capcut\\capcut2\\canva\\click.txt
    Dilengkapi Autopay DANA via SMSCode.gg Nokos Virtual Number persis seperti capcut2.
    """

    def __init__(self, headless: bool = DEFAULT_HEADLESS):
        self.headless = headless
        self.mailback = MailbackClient(api_key=MAILBACK_API_KEY)

    async def run(
        self,
        target_email: str,
        target_password: str | None = None,
        worker_id: int = 1,
        notify_cb: Callable[[str], Awaitable[None]] | None = None,
        autopay_dana: bool = False,
    ) -> dict:
        """Menjalankan otomasi untuk 1 akun Canva.
        Jika autopay_dana=True, setelah link didapat akan langsung diproses pembayaran DANA-nya.
        """
        prefix = f"[WORKER-{worker_id}]"

        async def notify(msg: str, status: str = "INFO"):
            log(f"{prefix} {msg}", status=status)
            if notify_cb:
                await notify_cb(f"{prefix} {msg}")

        proxy_cfg = get_proxy_config()
        email = target_email.strip()
        pwd = target_password or "RyudevPass123!"

        await notify(f"Memulai proses Canva Trial 30D untuk: {email}", status="INFO")

        proc = None
        chrome_path = get_chrome_executable()
        debug_port = random.randint(9222, 10222)
        temp_user_data = os.path.join(
            tempfile.gettempdir(),
            f"chrome-canva-{int(time.time() * 1000)}"
        )
        os.makedirs(temp_user_data, exist_ok=True)

        chrome_args = [
            f"--remote-debugging-port={debug_port}",
            f"--user-data-dir={temp_user_data}",
            "--disable-blink-features=AutomationControlled",
            "--window-size=1280,800",
            "--lang=en-US,en;q=0.9",
            "--no-first-run",
            "--no-default-browser-check",
            "--no-sandbox",
            "--disable-dev-shm-usage",
        ]
        effective_headless = bool(self.headless)
        if not effective_headless and os.name != "nt":
            try:
                from utils.helpers import ensure_xvfb
                ensure_xvfb(":99")
            except Exception:
                pass
            os.environ["DISPLAY"] = os.environ.get("DISPLAY", ":99")

        if effective_headless:
            chrome_args.append("--headless=new")
        if proxy_cfg and proxy_cfg.get("server"):
            chrome_args.append(f"--proxy-server={proxy_cfg.get('server')}")

        if chrome_path:
            await notify(f"Menjalankan Real Chrome stealth process (Port={debug_port}, Headless={effective_headless})...", status="INFO")
            proc = subprocess.Popen([chrome_path] + chrome_args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=os.environ.copy())
            await asyncio.sleep(2.5)

        async with async_playwright() as pw:
            browser = None
            ctx = None
            if proc:
                try:
                    await notify(f"Menghubungkan Playwright via CDP port {debug_port}...", status="INFO")
                    browser = await pw.chromium.connect_over_cdp(f"http://127.0.0.1:{debug_port}")
                    ctx = browser.contexts[0]
                    page = ctx.pages[0] if ctx.pages else await ctx.new_page()
                except Exception as e_cdp:
                    await notify(f"CDP connect notice: {e_cdp}, beralih ke channel='chrome'...", status="WARN")
                    browser = None

            if not browser:
                launch_kwargs = {
                    "headless": effective_headless,
                    "slow_mo": SLOW_MO,
                    "args": [
                        "--disable-blink-features=AutomationControlled",
                        "--no-sandbox",
                        "--disable-dev-shm-usage",
                        "--log-level=3",
                        "--silent-debugger-extension-api",
                        "--disable-logging",
                        "--disable-extensions",
                    ],
                    "ignore_default_args": ["--enable-automation"],
                }
                if chrome_path:
                    launch_kwargs["executable_path"] = chrome_path
                else:
                    sys_chrome = shutil.which("chromium") or shutil.which("chromium-browser") or "/usr/bin/chromium"
                    if sys_chrome and Path(sys_chrome).exists():
                        launch_kwargs["executable_path"] = str(sys_chrome)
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
                }
                if proxy_cfg:
                    context_kwargs["proxy"] = proxy_cfg

                ctx = await browser.new_context(**context_kwargs)
                await apply_browser_stealth(ctx)
                page = await ctx.new_page()

            page.set_default_timeout(TIMEOUT)

            captured_cashier_url = None
            dana_page_obj = None

            async def handle_popup(p: Page):
                nonlocal captured_cashier_url, dana_page_obj
                try:
                    await p.wait_for_load_state("domcontentloaded", timeout=30000)
                    for _ in range(40):
                        u = p.url
                        if is_dana_url(u) and "canva.com" not in u:
                            captured_cashier_url = u
                            dana_page_obj = p
                            await notify(f"Link DANA Cashier terdeteksi: {u[:80]}...", status="OK")
                            await solve_dana_captcha(p, notify_cb=notify)
                            break
                        await asyncio.sleep(0.5)
                except Exception:
                    pass

            ctx.on("page", handle_popup)

            try:
                # ── STEP 1: Buka Halaman Login Canva ──────────────────────────
                await notify(f"Membuka canva.com/login...", status="STEP")
                await page.goto("https://www.canva.com/login/", wait_until="domcontentloaded", timeout=TIMEOUT)
                await human_mouse_move(page)
                await asyncio.sleep(2)

                # Verifikasi & Tunggu jika ada Cloudflare Turnstile Challenge
                for cf_step in range(12):
                    try:
                        p_title = await page.title()
                    except Exception:
                        p_title = ""
                    if "Just a moment" in p_title or "Cloudflare" in p_title:
                        await notify("Mendeteksi proteksi Cloudflare Turnstile, menunggu verifikasi...", status="WARN")
                        await human_mouse_move(page, steps=3)
                        try:
                            for cf_sel in ['iframe[src*="cloudflare"]', 'iframe[src*="turnstile"]', '#cf-turnstile', '.cf-turnstile', '#challenge-stage']:
                                cf_loc = page.locator(cf_sel).first
                                if await cf_loc.is_visible(timeout=1000):
                                    await cf_loc.click()
                                    break
                        except Exception:
                            pass
                        await asyncio.sleep(1.5)
                    else:
                        break

                # ── STEP 2: Klik 'Continue with email' (click.txt baris 1) ───────
                await notify("Mencari tombol 'Continue with email'...", status="STEP")
                btn_email = None
                for sel in [
                    'p:has-text("Continue with email")',
                    'text="Continue with email"',
                    'button:has-text("Continue with email")',
                    'div:has-text("Continue with email")',
                    'button:has-text("Lanjutkan dengan email")',
                    'text="Lanjutkan dengan email"',
                ]:
                    try:
                        loc = page.locator(sel).first
                        if await loc.is_visible(timeout=4000):
                            btn_email = loc
                            break
                    except Exception:
                        pass

                if btn_email:
                    await human_click(btn_email)
                    await asyncio.sleep(1.5)

                # ── STEP 3: Isi Email Input (click.txt baris 2: id=_r_sf_ / name=username)
                await notify(f"Mengisi email: {email}...", status="STEP")
                input_email = None
                for sel in [
                    'input[name="username"]',
                    'input#_r_sf_',
                    'input[type="email"]',
                    'input[inputmode="email"]',
                    'input[autocomplete*="username"]',
                ]:
                    try:
                        loc = page.locator(sel).first
                        if await loc.is_visible(timeout=5000):
                            input_email = loc
                            break
                    except Exception:
                        pass

                if not input_email:
                    raise Exception("Input email (name=username / id=_r_sf_) tidak ditemukan di halaman Canva")

                await human_type(input_email, email)
                await asyncio.sleep(1)

                # ── STEP 4: Klik tombol 'Continue' (click.txt baris 3: button.a2l15A)
                await notify("Klik tombol 'Continue'...", status="STEP")
                btn_cont1 = None
                for sel in [
                    'button.a2l15A',
                    'button[type="submit"]:has-text("Continue")',
                    'button:has-text("Continue")',
                    'button[type="submit"]:has-text("Lanjutkan")',
                    'button:has-text("Lanjutkan")',
                ]:
                    try:
                        loc = page.locator(sel).first
                        if await loc.is_visible(timeout=3000):
                            btn_cont1 = loc
                            break
                    except Exception:
                        pass

                if btn_cont1:
                    await human_click(btn_cont1)
                else:
                    await page.keyboard.press("Enter")

                # ── STEP 5: Tunggu 2 detik (click.txt baris 4: tunggu 2 detik) ─
                await notify("Tunggu 2 detik sesuai alur...", status="INFO")
                await asyncio.sleep(2.0)

                # Terima cookie jika popup consent muncul agar tidak menghalangi
                for cookie_sel in ['button:has-text("Accept all cookies")', 'button:has-text("Terima semua cookie")']:
                    try:
                        c_btn = page.locator(cookie_sel).first
                        if await c_btn.is_visible(timeout=1500):
                            await human_click(c_btn)
                            await asyncio.sleep(1)
                            break
                    except Exception:
                        pass

                # ── STEP 6: Klik 'Continue' konfirmasi jika muncul (click.txt baris 5: button._6TrfRQ)
                btn_cont2 = None
                for sel in [
                    'button._6TrfRQ',
                    'button[type="submit"]:has-text("Continue")',
                    'button:has-text("Continue")',
                    'button[type="submit"]:has-text("Lanjutkan")',
                    'button:has-text("Lanjutkan")',
                ]:
                    try:
                        loc = page.locator(sel).first
                        if await loc.is_visible(timeout=3000):
                            btn_cont2 = loc
                            break
                    except Exception:
                        pass

                if btn_cont2:
                    await notify("Klik tombol konfirmasi 'Continue' (Name/Account)...", status="STEP")
                    await human_click(btn_cont2)
                    await asyncio.sleep(2.5)

                # ── STEP 7: Ambil & Isi Kode OTP (click.txt baris 6 & 7: id=_r_t0_)
                await notify(f"Menunggu kode OTP 6-digit untuk {email}...", status="STEP")
                otp_code = None

                try:
                    otp_code = self.mailback.wait_for_otp(email, timeout_sec=80)
                    await notify(f"OTP berhasil didapatkan dari Mailback: {otp_code}", status="OK")
                except Exception as e_mb:
                    await notify(f"Mailback notice: {e_mb}. Mencoba fallback IMAP...", status="WARN")
                    imap_cfg = get_imap_config()
                    if imap_cfg.get("user") and imap_cfg.get("pass"):
                        otp_code = read_canva_code_imap(
                            imap_user=imap_cfg["user"],
                            imap_pass=imap_cfg["pass"],
                            target_email=email,
                            imap_server=imap_cfg.get("server", "imap.gmail.com"),
                            imap_port=imap_cfg.get("port", 993),
                            timeout=60,
                        )

                if not otp_code:
                    raise Exception(f"Gagal mendapatkan kode OTP 6-digit untuk email: {email}")

                input_otp = None
                for sel in [
                    'input#_r_t0_',
                    'input[autocomplete="one-time-code"]',
                    'input[inputmode="numeric"]',
                    'input[maxlength="6"]',
                ]:
                    try:
                        loc = page.locator(sel).first
                        if await loc.is_visible(timeout=5000):
                            input_otp = loc
                            break
                    except Exception:
                        pass

                if not input_otp:
                    raise Exception("Input OTP (id=_r_t0_) tidak ditemukan di halaman Canva")

                await notify(f"Memasukkan kode OTP {otp_code}...", status="STEP")
                await human_type(input_otp, otp_code)
                await asyncio.sleep(1)

                # ── STEP 8: Klik Continue setelah OTP (click.txt baris 8: button.ak_kbw)
                btn_cont3 = None
                for sel in [
                    'button.ak_kbw',
                    'button[type="submit"]:has-text("Continue")',
                    'button:has-text("Continue")',
                ]:
                    try:
                        loc = page.locator(sel).first
                        if await loc.is_visible(timeout=3000):
                            btn_cont3 = loc
                            break
                    except Exception:
                        pass

                if btn_cont3:
                    await human_click(btn_cont3)
                else:
                    await page.keyboard.press("Enter")

                await asyncio.sleep(3.5)

                # ── STEP 8.5: Tunggu & Pilih 'Personal projects' (What will you be using Canva for?)
                await notify("Menunggu layar 'What will you be using Canva for?'...", status="STEP")
                personal_clicked = False
                start_wait_personal = time.time()
                while time.time() - start_wait_personal < 20:
                    personal_btn = None
                    for sel in [
                        'button:has(p:has-text("Personal projects"))',
                        'button.fkz5vw:has-text("Personal projects")',
                        'button:has-text("Personal projects")',
                        'p:has-text("Personal projects")',
                        'text="Personal projects"',
                        'button:has-text("Proyek pribadi")',
                    ]:
                        try:
                            loc = page.locator(sel).first
                            if await loc.is_visible(timeout=1000):
                                personal_btn = loc
                                break
                        except Exception:
                            pass

                    if personal_btn:
                        await notify("Klik opsi 'Personal projects'...", status="STEP")
                        await human_click(personal_btn)
                        personal_clicked = True
                        await asyncio.sleep(2.0)
                        break

                    # Jika tombol skip sudah langsung muncul tanpa memilih
                    try:
                        if await page.locator('button.Vr0vVA, button:has-text("Skip")').first.is_visible(timeout=500):
                            break
                    except Exception:
                        pass

                    await asyncio.sleep(1.0)

                # ── STEP 9: Tunggu & Klik tombol 'Skip' (click.txt baris 9: button.Vr0vVA)
                await notify("Menunggu tombol 'Skip' muncul setelah memilih Personal projects...", status="STEP")
                skip_clicked = False
                start_wait_skip = time.time()
                while time.time() - start_wait_skip < 15:
                    btn_skip = None
                    for sel in [
                        'button.Vr0vVA',
                        'button:has-text("Skip")',
                        'text="Skip"',
                        'button:has-text("Lewati")',
                        'button:has-text("Maybe later")',
                        'button:has-text("Not now")',
                    ]:
                        try:
                            loc = page.locator(sel).first
                            if await loc.is_visible(timeout=1200):
                                btn_skip = loc
                                break
                        except Exception:
                            pass

                    if btn_skip:
                        await notify("Klik tombol 'Skip'...", status="STEP")
                        await human_click(btn_skip)
                        skip_clicked = True
                        await asyncio.sleep(2.0)
                        break

                    await asyncio.sleep(0.8)

                # ── STEP 10: Handle modal onboarding lanjutan jika ada (Got it, next / Not now / Skip / Messaging Preferences)
                for _ in range(4):
                    btn_next = None
                    for sel in [
                        'button:has-text("Not now")',
                        'button:has-text("Skip")',
                        'button:has-text("Maybe later")',
                        'button:has-text("Got it, next")',
                        'text="Got it, next"',
                        'button:has-text("Next")',
                        'button:has-text("Berikutnya")',
                    ]:
                        try:
                            loc = page.locator(sel).first
                            if await loc.is_visible(timeout=1200):
                                btn_next = loc
                                break
                        except Exception:
                            pass
                    if btn_next:
                        btn_txt = ""
                        try:
                            btn_txt = await btn_next.inner_text()
                        except Exception:
                            pass
                        await notify(f"Klik tombol dialog berikutnya ({btn_txt or 'Next'})...", status="STEP")
                        await human_click(btn_next)
                        await asyncio.sleep(1.5)

                # ── STEP 11: Klik 'Start your free trial' (click.txt baris 11: button._5lYgfw)
                await notify("Mencari tombol 'Start your free trial'...", status="STEP")
                btn_trial = None
                for sel in [
                    'button._5lYgfw',
                    'button[aria-label="Start your free trial"]',
                    'button:has-text("Start your free trial")',
                    'text="Start your free trial"',
                    'button:has-text("Try Canva Pro")',
                    'a:has-text("Start your free trial")',
                    'button:has-text("Mulai uji coba gratis")',
                ]:
                    try:
                        loc = page.locator(sel).first
                        if await loc.is_visible(timeout=4000):
                            btn_trial = loc
                            break
                    except Exception:
                        pass

                if not btn_trial:
                    await notify("Navigasi ke canva.com/pricing untuk memicu modal trial...", status="INFO")
                    await page.goto("https://www.canva.com/pricing/", wait_until="domcontentloaded", timeout=30000)
                    await asyncio.sleep(2)
                    btn_trial = page.locator('button:has-text("Start your free trial"), button:has-text("Try free"), button:has-text("Try Canva Pro")').first

                if btn_trial and await btn_trial.is_visible(timeout=5000):
                    await human_click(btn_trial)
                    await asyncio.sleep(2)

                # ── STEP 12: Pilih Canva Business / Paket (click.txt baris 12) ──
                await notify("Memilih opsi Canva Business / Plan...", status="STEP")
                plan_opt = None
                for sel in [
                    'label[for="_r_ue_"]',
                    'p:has-text("Canva Business")',
                    'text="Canva Business"',
                    'text="For individuals and teams"',
                    'label:has-text("Canva Business")',
                ]:
                    try:
                        loc = page.locator(sel).first
                        if await loc.is_visible(timeout=3000):
                            plan_opt = loc
                            break
                    except Exception:
                        pass

                if plan_opt:
                    await human_click(plan_opt)
                    await asyncio.sleep(1.5)

                # ── STEP 13: Klik 'Try it free for 30 days' (click.txt baris 13: button._1dGD2w)
                await notify("Klik 'Try it free for 30 days'...", status="STEP")
                btn_try30 = None
                for sel in [
                    'button._1dGD2w',
                    'button:has-text("Try it free for 30 days")',
                    'text="Try it free for 30 days"',
                    'button:has-text("Try it free")',
                    'button:has-text("Coba gratis selama 30 hari")',
                ]:
                    try:
                        loc = page.locator(sel).first
                        if await loc.is_visible(timeout=3000):
                            btn_try30 = loc
                            break
                    except Exception:
                        pass

                if btn_try30:
                    await human_click(btn_try30)
                    await asyncio.sleep(1.5)

                # ── STEP 14: Klik 'Next' (click.txt baris 14: button.SjfYWQ) ────
                await notify("Klik tombol 'Next'...", status="STEP")
                btn_next2 = None
                for sel in [
                    'button.SjfYWQ',
                    'button[type="submit"]:has-text("Next")',
                    'button:has-text("Next")',
                    'button[type="submit"]:has-text("Berikutnya")',
                ]:
                    try:
                        loc = page.locator(sel).first
                        if await loc.is_visible(timeout=3000):
                            btn_next2 = loc
                            break
                    except Exception:
                        pass

                if btn_next2:
                    await human_click(btn_next2)
                    await asyncio.sleep(2)

                # ── STEP 15: Pilih Pembayaran DANA (click.txt baris 15: BOKU_DANA)
                await notify("Memilih metode pembayaran DANA...", status="STEP")
                dana_opt = None
                for sel in [
                    '[data-provider="BOKU_DANA"]',
                    'span[data-provider="BOKU_DANA"]',
                    'label[for="_r_12a_"]',
                    'img[alt="Dana"]',
                    'p:has-text("Dana")',
                    'label:has-text("Dana")',
                    'text="Dana"',
                ]:
                    try:
                        loc = page.locator(sel).first
                        if await loc.is_visible(timeout=3000):
                            dana_opt = loc
                            break
                    except Exception:
                        pass

                if dana_opt:
                    await human_click(dana_opt)
                    await asyncio.sleep(1.5)

                # ── STEP 16: Klik 'Get your free trial' (click.txt baris 16: button._4il9ow)
                await notify("Klik 'Get your free trial'...", status="STEP")
                btn_get_trial = None
                for sel in [
                    'button._4il9ow',
                    'button[type="submit"]:has-text("Get your free trial")',
                    'button:has-text("Get your free trial")',
                    'text="Get your free trial"',
                    'button:has-text("Dapatkan uji coba gratis")',
                ]:
                    try:
                        loc = page.locator(sel).first
                        if await loc.is_visible(timeout=4000):
                            btn_get_trial = loc
                            break
                    except Exception:
                        pass

                if not btn_get_trial:
                    raise Exception("Tombol 'Get your free trial' tidak ditemukan")

                # ── STEP 17: Tunggu Jendela Popup / Redirect DANA (click.txt baris 17)
                await notify("Memicu popup gateway pembayaran DANA...", status="STEP")
                await human_click(btn_get_trial)

                start_wait = time.time()
                while time.time() - start_wait < 35:
                    if captured_cashier_url:
                        break

                    cur_u = page.url
                    if is_dana_url(cur_u) and "canva.com" not in cur_u:
                        captured_cashier_url = cur_u
                        dana_page_obj = page
                        break

                    for p in ctx.pages:
                        if is_dana_url(p.url) and "canva.com" not in p.url:
                            captured_cashier_url = p.url
                            dana_page_obj = p
                            await solve_dana_captcha(p, notify_cb=notify)
                            break

                    if captured_cashier_url:
                        break
                    await asyncio.sleep(1)

                if not captured_cashier_url:
                    raise Exception("Tidak berhasil mendapatkan link pembayaran DANA Cashier")

                await notify(f"SUKSES! Link DANA: {captured_cashier_url}", status="OK")

                result_data = {
                    "email": email,
                    "password": pwd,
                    "cashier_url": captured_cashier_url,
                    "plan": "Canva Business 30D Trial",
                    "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                }
                self._save_success_result(result_data)

                # ── STEP 18: AUTOPAY DANA NOKOS (JIKA MODE AUTOPAY DIAKTIFKAN) ────
                if autopay_dana and dana_page_obj:
                    await notify("Memulai alur AUTOPAY DANA otomatis via Virtual Number / Nokos...", status="STEP")
                    dana_ok = await self.process_dana_checkout_flow(
                        page=dana_page_obj,
                        notify_cb=notify,
                        max_nokos_retries=MAX_NOKOS_RETRIES,
                    )
                    if dana_ok:
                        await notify(f"AUTOPAY DANA BERHASIL UNTUK: {email}", status="OK")
                        self._save_autopay_success(email, pwd, captured_cashier_url)
                        result_data["autopay"] = "SUCCESS"
                    else:
                        await notify(f"Autopay DANA belum selesai atau butuh konfirmasi manual.", status="WARN")
                        result_data["autopay"] = "MANUAL_CHECK"

                return {"status": "SUCCESS", "data": result_data}

            except Exception as ex:
                err_msg = str(ex)
                await notify(f"GAGAL: {err_msg}", status="ERROR")
                try:
                    target_p = dana_page_obj or (ctx.pages[-1] if ctx and ctx.pages else page)
                    await capture_error_artifacts(target_p, prefix=f"canva_{email.split('@')[0]}")
                except Exception:
                    pass
                self._save_failed_result(email, pwd, err_msg)
                return {"status": "FAILED", "reason": err_msg}

            finally:
                pause_sec = BROWSER_PAUSE_SECONDS if BROWSER_PAUSE_SECONDS > 0 else 15
                if not self.headless and pause_sec > 0:
                    await notify(f"⏸️ Menahan browser tetap terbuka selama {pause_sec}s agar Anda dapat memeriksa layar/hasil...", status="INFO")
                    try:
                        await asyncio.sleep(pause_sec)
                    except Exception:
                        pass
                try:
                    if ctx:
                        await ctx.close()
                    if browser:
                        await browser.close()
                except Exception:
                    pass
                if proc:
                    try:
                        if os.name == "nt":
                            subprocess.run(f"taskkill /pid {proc.pid} /f /t", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        else:
                            proc.kill()
                    except Exception:
                        pass
                try:
                    shutil.rmtree(temp_user_data, ignore_errors=True)
                except Exception:
                    pass

    async def run_autopay_only(
        self,
        cashier_url: str,
        label: str = "CASHIER",
        worker_id: int = 1,
        notify_cb: Callable[[str], Awaitable[None]] | None = None,
        use_proxy: bool = False,
    ) -> bool:
        """Menjalankan AUTOPAY DANA ONLY langsung dari link cashier (data/linkcashier.txt).
        PENTING: DANA WAF memblokir proxy. Portal pembayaran DANA WAJIB menggunakan koneksi langsung (DIRECT).
        """
        prefix = f"[WORKER-{worker_id}]"

        async def notify(msg: str, status: str = "INFO"):
            log(f"{prefix} {msg}", status=status)
            if notify_cb:
                await notify_cb(f"{prefix} {msg}")

        proxy_cfg = get_proxy_config() if use_proxy else None
        await notify(f"Memproses Autopay DANA Only (Direct / Tanpa Proxy) untuk: {label}...", status="STEP")

        proc = None
        chrome_path = get_chrome_executable()
        debug_port = random.randint(9222, 10222)
        temp_user_data = os.path.join(
            tempfile.gettempdir(),
            f"chrome-dev-dana-{int(time.time() * 1000)}"
        )
        os.makedirs(temp_user_data, exist_ok=True)

        chrome_args = [
            f"--remote-debugging-port={debug_port}",
            f"--user-data-dir={temp_user_data}",
            "--disable-blink-features=AutomationControlled",
            "--window-size=1280,800",
            "--lang=id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7",
            "--no-first-run",
            "--no-default-browser-check",
            "--no-sandbox",
            "--disable-dev-shm-usage",
        ]
        if proxy_cfg and proxy_cfg.get("server"):
            chrome_args.append(f"--proxy-server={proxy_cfg.get('server')}")

        effective_headless = self.headless if (os.name == "nt" or os.environ.get("DISPLAY")) else True
        if effective_headless:
            chrome_args.append("--headless=new")

        if chrome_path:
            await notify(f"Spawning Real Chrome process di port {debug_port} (Headless={effective_headless})...", status="INFO")
            proc = subprocess.Popen([chrome_path] + chrome_args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            await asyncio.sleep(2.5)

        async with async_playwright() as pw:
            browser = None
            ctx = None
            if proc:
                try:
                    await notify(f"Menghubungkan Playwright via CDP port {debug_port}...", status="INFO")
                    browser = await pw.chromium.connect_over_cdp(f"http://127.0.0.1:{debug_port}")
                    ctx = browser.contexts[0]
                    page = ctx.pages[0] if ctx.pages else await ctx.new_page()
                except Exception as e_cdp:
                    await notify(f"CDP connect notice: {e_cdp}, fallback...", status="WARN")
                    browser = None

            if not browser:
                launch_kwargs = {
                    "headless": effective_headless,
                    "slow_mo": SLOW_MO,
                    "args": chrome_args,
                    "ignore_default_args": ["--enable-automation"],
                }
                if chrome_path:
                    launch_kwargs["executable_path"] = chrome_path
                else:
                    sys_chrome = shutil.which("chromium") or shutil.which("chromium-browser") or "/usr/bin/chromium"
                    if sys_chrome and Path(sys_chrome).exists():
                        launch_kwargs["executable_path"] = str(sys_chrome)
                if proxy_cfg:
                    launch_kwargs["proxy"] = proxy_cfg

                try:
                    browser = await pw.chromium.launch(channel="chrome", **launch_kwargs)
                except Exception:
                    browser = await pw.chromium.launch(**launch_kwargs)

                random_ua = get_random_user_agent()
                ctx = await browser.new_context(
                    viewport={"width": 1280, "height": 800},
                    user_agent=random_ua,
                    locale="id-ID",
                    timezone_id="Asia/Jakarta",
                )
                await apply_browser_stealth(ctx)
                page = await ctx.new_page()

            try:
                await notify(f"Membuka link DANA Cashier...", status="INFO")
                await page.goto(cashier_url, wait_until="domcontentloaded", timeout=TIMEOUT)
                await asyncio.sleep(2)

                dana_ok = await self.process_dana_checkout_flow(
                    page=page,
                    notify_cb=notify,
                    max_nokos_retries=MAX_NOKOS_RETRIES,
                )
                if dana_ok:
                    self._save_autopay_success(label, "-", cashier_url)
                    await notify(f"AUTOPAY DANA BERHASIL: {label}", status="OK")
                    return True
                else:
                    try:
                        await capture_error_artifacts(ctx or page, prefix="canva_dana")
                    except Exception:
                        pass
                    return False
            except Exception as e:
                await notify(f"Gagal Autopay DANA: {e}", status="ERROR")
                try:
                    await capture_error_artifacts(ctx or page, prefix="canva_dana")
                except Exception:
                    pass
                return False
            finally:
                pause_sec = BROWSER_PAUSE_SECONDS if BROWSER_PAUSE_SECONDS > 0 else 15
                if pause_sec > 0:
                    await notify(f"⏸️ Menahan browser tetap terbuka selama {pause_sec}s agar Anda dapat memeriksa layar/hasil...", status="INFO")
                    try:
                        await asyncio.sleep(pause_sec)
                    except Exception:
                        pass
                try:
                    if ctx:
                        await ctx.close()
                    if browser:
                        await browser.close()
                except Exception:
                    pass
                if proc:
                    try:
                        if os.name == "nt":
                            subprocess.run(f"taskkill /pid {proc.pid} /f /t", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        else:
                            proc.kill()
                    except Exception:
                        pass
                try:
                    shutil.rmtree(temp_user_data, ignore_errors=True)
                except Exception:
                    pass

    async def process_dana_checkout_flow(
        self,
        page: Page,
        notify_cb: Callable[[str], Awaitable[None]],
        max_nokos_retries: int = 6,
    ) -> bool:
        """Alur lengkap DANA Autopay via SMSCODE.GG (100% persis bot.js / capcut2):
        1. Order Nokos DANA dari SMSCODE.GG
        2. Input nomor telepon ke DANA Cashier
        3. Selesaikan Captcha Basket DANA
        4. Tangani Popup 'isn't registered' -> Klik REGISTER
        5. Tunggu cooldown 60s -> Klik 'RESEND VIA SMS'
        6. Polling SMS OTP dari SMSCODE.GG
        7. Input OTP & Setup PIN (951236)
        8. Selesaikan verifikasi binding DANA
        """
        kk_retry_count = 1
        current_dana_phone = None
        order_id = None
        otp_verified = False

        while not otp_verified and kk_retry_count <= max_nokos_retries:
            await solve_dana_captcha(page, notify_cb)

            # 1. Memesan Nomor Nokos jika belum ada
            if not current_dana_phone:
                await notify_cb(f"Memesan nomor Nokos Virtual DANA (Percobaan {kk_retry_count}/{max_nokos_retries})...")
                try:
                    order_id, current_dana_phone = await order_smscode_number()
                    await notify_cb(f"Nomor Nokos didapatkan: +62{current_dana_phone} (Order ID: {order_id})")
                except Exception as err_nokos:
                    await notify_cb(f"Gagal pesan Nokos otomatis: {err_nokos}. Input manual nomor DANA.")
                    current_dana_phone = await asyncio.to_thread(input, "\n[»] Masukkan nomor DANA (tanpa 62, contoh 81234567890): ").strip()
                    if current_dana_phone.startswith("0"):
                        current_dana_phone = current_dana_phone[1:]
                    elif current_dana_phone.startswith("62"):
                        current_dana_phone = current_dana_phone[2:]

            # 2. Mengisi Nomor DANA
            try:
                dana_phone_input = page.locator('input.txt-input-phone-number-field, input[type="tel"][placeholder*="123"], input.phone-number-field').first
                if await dana_phone_input.is_visible(timeout=15000):
                    await notify_cb(f"Mengisi nomor DANA: +62{current_dana_phone}...")
                    await dana_phone_input.click()
                    await dana_phone_input.focus()
                    await page.keyboard.press("ControlOrMeta+a")
                    await page.keyboard.press("Backspace")
                    for ch in current_dana_phone:
                        await page.keyboard.type(ch)
                        await asyncio.sleep(0.05)
                    await asyncio.sleep(1)

                    cont_btn = page.locator('button.btn-continue, button:has-text("CONTINUE"), button:has-text("LANJUTKAN")').first
                    if await cont_btn.is_visible(timeout=3000):
                        await human_click(cont_btn)
                        await asyncio.sleep(2)
            except Exception as ex_type:
                await notify_cb(f"Note input phone: {ex_type}")

            # Solve Basketball Captcha
            await solve_dana_captcha(page, notify_cb)
            await asyncio.sleep(2)

            # 3. Check Register Pop-up / Unregistered Card
            unregistered_card = page.locator('.unregistered-number, .unregistered-number__title, button.btn-register-pop-up').first
            is_unregistered = False
            try:
                if await unregistered_card.is_visible(timeout=6000):
                    is_unregistered = True
            except Exception:
                pass

            if is_unregistered:
                await notify_cb("Pop-up 'isn't registered' terdeteksi -> Nomor FRESH! Klik REGISTER...")
                register_btn = page.locator('button.btn-register-pop-up, button:has-text("REGISTER"), button:has-text("DAFTAR")').first
                try:
                    await register_btn.wait_for(state="visible", timeout=5000)
                    await human_click(register_btn)
                except Exception:
                    pass

                await solve_dana_captcha(page, notify_cb)
                await asyncio.sleep(3)
                await solve_dana_captcha(page, notify_cb)

                # 4. Handle OTP Screen
                otp_input_locator = page.locator('input.txt-input-otp, .txt-input-otp, input[type="tel"].password-focus, .digital-password').first
                otp_loaded = False
                try:
                    if await otp_input_locator.is_visible(timeout=30000):
                        otp_loaded = True
                except Exception:
                    pass

                if otp_loaded:
                    await notify_cb("Halaman OTP DANA berhasil dimuat.")
                    await notify_cb("Menunggu cooldown OTP WA (60 detik) hingga tombol 'RESEND VIA SMS' aktif...")

                    resend_clicked = False
                    start_wait = time.time()
                    while time.time() - start_wait < 95:
                        elapsed = time.time() - start_wait
                        btn_resend = page.locator('.risk-otp-footer button.btn-resend, button.btn-resend').first
                        try:
                            if await btn_resend.is_visible(timeout=500):
                                txt = (await btn_resend.text_content() or "").strip()
                                numbers = re.findall(r'\d+', txt)
                                is_counting = len(numbers) > 0 and any(int(n) > 0 for n in numbers)

                                # Log countdown setiap kelipatan ~10 detik
                                if is_counting and int(elapsed) % 10 == 0:
                                    await notify_cb(f"⏳ Cooldown OTP WA aktif: tersisa {numbers[0]}s ({int(elapsed)}s berjalan)...")

                                # KUNCI ANTI-RACE CONDITION:
                                # DANA WA cooldown SELALU 60 detik. Kita WAJIB menunggu minimal 55 detik
                                # sebelum mengizinkan klik tombol resend. Ini mencegah tombol statis di detik ke-0 memicu race condition!
                                if elapsed >= 55 and not is_counting:
                                    await notify_cb(f"🔘 Cooldown 60s selesai ({int(elapsed)}s berlalu, Tombol: '{txt}')! Mengklik RESEND VIA SMS...")
                                    await btn_resend.click(force=True, timeout=3000)
                                    resend_clicked = True
                                    break
                        except Exception:
                            pass
                        await asyncio.sleep(2)

                    # Pengaman jika waktu sudah lewat 55s tapi belum sempat keklik
                    if not resend_clicked and (time.time() - start_wait >= 55):
                        try:
                            btn_resend = page.locator('.risk-otp-footer button.btn-resend, button.btn-resend').first
                            if await btn_resend.is_visible(timeout=1000):
                                await notify_cb("🔘 Memaksa klik tombol RESEND VIA SMS setelah cooldown 60s...")
                                await btn_resend.click(force=True, timeout=3000)
                                resend_clicked = True
                        except Exception:
                            pass

                    if resend_clicked:
                        await asyncio.sleep(2)
                        # Cek jika muncul popup konfirmasi 'RESEND CODE' (<div class="resend-otp__footer"><button class="btn-resend resend-otp__btn-send">RESEND CODE</button></div>)
                        btn_resend_code_t1 = page.locator(
                            '.resend-otp__footer button.resend-otp__btn-send, '
                            'button.resend-otp__btn-send, '
                            '.resend-otp__footer button, '
                            'button:has-text("RESEND CODE"), '
                            'button:has-text("KIRIM ULANG KODE")'
                        ).first
                        try:
                            if await btn_resend_code_t1.is_visible(timeout=4000):
                                await notify_cb("🔘 Mengonfirmasi klik tombol popup 'RESEND CODE' (Tahap 1)...")
                                await btn_resend_code_t1.click(force=True)
                                await asyncio.sleep(1)
                        except Exception:
                            pass

                        # Cek apakah muncul bottom sheet pilihan channel SMS
                        sheet_sms_btn = page.locator(
                            '.resend-otp-sheet div[role="button"]:has-text("SMS"), '
                            '.resend-otp-sheet button:has-text("SMS"), '
                            '.resend-otp-sheet p:has-text("SMS"), '
                            '.resend-otp-sheet span:has-text("SMS")'
                        ).first
                        try:
                            if await sheet_sms_btn.is_visible(timeout=3000):
                                await notify_cb("🔘 Memilih opsi pengiriman via SMS dari bottom sheet...")
                                await sheet_sms_btn.click(force=True)
                                await asyncio.sleep(1)
                        except Exception:
                            pass

                        await solve_dana_captcha(page, notify_cb)
                        await asyncio.sleep(2)
                    else:
                        await notify_cb("⚠️ Tombol RESEND VIA SMS tidak terdeteksi setelah cooldown.")

                    # ── TAHAP 2: Polling SMSCODE.GG Tahap 1 (75 detik) ──
                    otp_code = None
                    if order_id:
                        try:
                            await notify_cb("⏳ Polling kode OTP SMS DANA (tahap 1: 75 detik)...")
                            otp_code = await get_smscode_otp(order_id, timeout_sec=75)
                            await notify_cb(f"OTP SMS DANA Diterima: {otp_code}")
                        except Exception as ex_otp1:
                            await notify_cb(f"⚠️ SMS OTP belum masuk pada tahap 1 (75s): {ex_otp1}")

                    # ── TAHAP 3: Klik tombol RESEND kedua & Polling 60s (100% persis capcut2) ──
                    if not otp_code and order_id:
                        await notify_cb("🔄 Mengklik tombol 'RESEND' kedua untuk memicu ulang SMS OTP...")
                        start_wait2 = time.time()
                        clicked_second_resend = False
                        while time.time() - start_wait2 < 70:
                            # Cek dulu apakah popup 'RESEND CODE' sudah langsung aktif di layar
                            popup_direct = page.locator(
                                '.resend-otp__footer button.resend-otp__btn-send, '
                                'button.resend-otp__btn-send, '
                                '.resend-otp__footer button, '
                                'button:has-text("RESEND CODE"), '
                                'button:has-text("KIRIM ULANG KODE")'
                            ).first
                            try:
                                if await popup_direct.is_visible(timeout=500):
                                    await notify_cb("🔘 Popup 'RESEND CODE' terdeteksi! Mengonfirmasi klik...")
                                    await popup_direct.click(force=True)
                                    await asyncio.sleep(1)
                                    clicked_second_resend = True
                                    break
                            except Exception:
                                pass

                            # Cek tombol resend di halaman
                            btn_r2 = None
                            for cand in [
                                page.locator('.risk-otp-footer button.btn-resend, button.btn-resend').nth(1),
                                page.locator('.risk-otp-footer button.btn-resend, button.btn-resend').first,
                            ]:
                                try:
                                    if await cand.is_visible(timeout=500):
                                        btn_r2 = cand
                                        break
                                except Exception:
                                    pass

                            try:
                                if btn_r2 and await btn_r2.is_visible(timeout=500):
                                    txt2 = (await btn_r2.text_content() or "").strip()
                                    is_counting2 = bool(re.search(r'\(\d+\)', txt2))
                                    if not is_counting2:
                                        await notify_cb(f"🔘 Mengklik tombol RESEND kedua ('{txt2}')...")
                                        await btn_r2.click(force=True, timeout=3000)
                                        clicked_second_resend = True
                                        await asyncio.sleep(2)

                                        # Cek jika muncul popup konfirmasi 'RESEND CODE' (<div class="resend-otp__footer"><button class="btn-resend resend-otp__btn-send">RESEND CODE</button></div>)
                                        btn_resend_code = page.locator(
                                            '.resend-otp__footer button.resend-otp__btn-send, '
                                            'button.resend-otp__btn-send, '
                                            '.resend-otp__footer button, '
                                            'button:has-text("RESEND CODE"), '
                                            'button:has-text("KIRIM ULANG KODE")'
                                        ).first
                                        try:
                                            if await btn_resend_code.is_visible(timeout=4000):
                                                await notify_cb("🔘 Mengonfirmasi klik tombol popup 'RESEND CODE'...")
                                                await btn_resend_code.click(force=True)
                                                await asyncio.sleep(1)
                                        except Exception:
                                            pass

                                        # Cek jika muncul bottom sheet pilihan channel pengiriman (pilih SMS)
                                        sheet_sms_btn = page.locator(
                                            '.resend-otp-sheet div[role="button"]:has-text("SMS"), '
                                            '.resend-otp-sheet button:has-text("SMS"), '
                                            '.resend-otp-sheet p:has-text("SMS"), '
                                            '.resend-otp-sheet span:has-text("SMS")'
                                        ).first
                                        try:
                                            if await sheet_sms_btn.is_visible(timeout=3000):
                                                await notify_cb("🔘 Memilih opsi pengiriman via SMS dari bottom sheet...")
                                                await sheet_sms_btn.click(force=True)
                                                await asyncio.sleep(1)
                                        except Exception:
                                            pass

                                        await solve_dana_captcha(page, notify_cb)
                                        await asyncio.sleep(2)
                                        break
                            except Exception:
                                pass
                            await asyncio.sleep(2)

                        # Polling SMS OTP Tahap 2 (60 detik)
                        try:
                            await notify_cb("⏳ Polling kode OTP SMS DANA (tahap 2: 60 detik)...")
                            otp_code = await get_smscode_otp(order_id, timeout_sec=60)
                            await notify_cb(f"OTP SMS DANA Diterima: {otp_code}")
                        except Exception as ex_otp2:
                            await notify_cb(f"⚠️ Gagal menerima SMS OTP setelah 2 tahap resend: {ex_otp2}")

                    if not otp_code and order_id:
                        await cancel_smscode_order(order_id)
                        order_id = None
                        if kk_retry_count >= max_nokos_retries:
                            raise Exception(f"Gagal menerima OTP DANA setelah {max_nokos_retries}x percobaan.")
                        kk_retry_count += 1
                        current_dana_phone = None
                        await notify_cb(f"Ganti nomor baru (Retry {kk_retry_count}/{max_nokos_retries})...")
                        await page.go_back()
                        await asyncio.sleep(2)
                        continue

                    if order_id and otp_code:
                        try:
                            await finish_smscode_order(order_id)
                        except Exception:
                            pass
                        order_id = None

                    # Ketik digit OTP (100% persis capcut2)
                    if otp_code:
                        clean_otp = str(otp_code).strip()
                        await notify_cb(f"🔑 Mengisi kode OTP DANA: {clean_otp}...")

                        # 1. Pastikan input terfokus via JS tanpa trigger scroll jitter
                        await page.evaluate("""() => {
                            const inp = document.querySelector('input.txt-input-otp, input.password-focus, input[type="tel"]');
                            if (inp) {
                                inp.focus({ preventScroll: true });
                                inp.click();
                            } else {
                                const wrap = document.querySelector('.digital-password, .input-wrapper, .password-item');
                                if (wrap) wrap.click();
                            }
                        }""")
                        await asyncio.sleep(0.3)

                        # 2. Force click Playwright locator
                        try:
                            await otp_input_locator.click(force=True, timeout=2000)
                        except Exception:
                            pass

                        # 3. Ketik digit per digit
                        for ch in clean_otp:
                            await page.keyboard.press(ch)
                            await asyncio.sleep(0.12)

                        # 4. Fallback jika Vue binding belum sync
                        await page.evaluate("""(code) => {
                            const inp = document.querySelector('input.txt-input-otp, input.password-focus, input[type="tel"]');
                            if (inp && inp.value !== code) {
                                inp.focus({ preventScroll: true });
                                inp.value = code;
                                inp.dispatchEvent(new Event('input', { bubbles: true }));
                                inp.dispatchEvent(new Event('change', { bubbles: true }));
                            }
                        }""", clean_otp)

                        await asyncio.sleep(4)
                        await solve_dana_captcha(page, notify_cb)
                        otp_verified = True
            else:
                # Nomor tidak fresh / sudah terdaftar
                await notify_cb("Nomor DANA tidak fresh (sudah terdaftar). Membatalkan order...")
                if order_id:
                    await cancel_smscode_order(order_id)
                    order_id = None

                await solve_dana_captcha(page, notify_cb)
                await asyncio.sleep(2)
                try:
                    await page.go_back()
                except Exception:
                    pass
                await asyncio.sleep(2)

                if kk_retry_count >= max_nokos_retries:
                    raise Exception(f"Gagal mendapatkan nomor DANA fresh setelah {max_nokos_retries} kali mencoba.")

                kk_retry_count += 1
                current_dana_phone = None
                continue

        # 5. Create DANA PIN Setup (951236 persis capcut2)
        await notify_cb("Memeriksa halaman set PIN DANA...")
        pin_digits = "951236"
        setup_pin_input = page.locator('.txt-input-pin, input.txt-input-pin, input[type="password"]').first
        confirm_pin_input = page.locator('.txt-confirm-pin, input.txt-confirm-pin, input[type="password"]').first

        try:
            if await setup_pin_input.is_visible(timeout=10000):
                await notify_cb(f"Mengisi PIN DANA baru: {pin_digits}...")
                try:
                    await setup_pin_input.click(force=True, timeout=2000)
                except Exception:
                    pass
                for ch in pin_digits:
                    await page.keyboard.press(ch)
                    await asyncio.sleep(0.15)
                await asyncio.sleep(3)

                if await confirm_pin_input.is_visible(timeout=5000):
                    await notify_cb("Konfirmasi PIN DANA baru...")
                    try:
                        await confirm_pin_input.click(force=True, timeout=2000)
                    except Exception:
                        pass
                    for ch in pin_digits:
                        await page.keyboard.press(ch)
                        await asyncio.sleep(0.15)
                    await asyncio.sleep(3)

                await solve_dana_captcha(page, notify_cb)
                await asyncio.sleep(2)
        except Exception as ex_pin:
            await notify_cb(f"Note PIN setup: {ex_pin}")

        await notify_cb("🎉 Autopay DANA selesai! Memeriksa konfirmasi pembayaran...")
        await asyncio.sleep(3)
        return True

    def _save_success_result(self, res: dict):
        sep = "=" * 70
        email = res.get('email', '')
        tempmail_url = f"https://tempmail.ryudev.id/{email}" if email and "@" in email else ""
        block = [
            sep,
            f"WAKTU        : {res['time']}",
            f"DEVELOPER    : ryudev (ryujin)",
            f"PLAN         : {res['plan']}",
            f"EMAIL CANVA  : {email}",
            f"AKSES EMAIL  : {tempmail_url}",
            f"FORMAT CEPAT : {email}|{tempmail_url}" if tempmail_url else f"{email}:{res.get('password','')}",
            f"LINK DANA CASHIER:",
            res['cashier_url'],
            sep + "\n",
        ]
        with open(TRIAL_30D_OUTPUT, "a", encoding="utf-8") as f:
            f.write("\n".join(block))

    def _save_autopay_success(self, email_or_label: str, pwd: str, cashier_url: str):
        sep = "=" * 70
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        tempmail_url = f"https://tempmail.ryudev.id/{email_or_label}" if "@" in email_or_label else ""
        block = [
            sep,
            f"WAKTU        : {now_str}",
            f"DEVELOPER    : ryudev (ryujin)",
            f"JENIS        : AUTOPAY DANA SUCCESS (VIRTUAL NUMBER / NOKOS)",
            f"AKUN / LABEL : {email_or_label}",
        ]
        if tempmail_url:
            block.append(f"AKSES EMAIL  : {tempmail_url}")
            block.append(f"FORMAT CEPAT : {email_or_label}|{tempmail_url}")
        else:
            block.append(f"PASSWORD     : {pwd}")
        block.extend([
            f"LINK CASHIER : {cashier_url}",
            sep + "\n",
        ])
        with open(AUTOPAY_SUCCESS_OUTPUT, "a", encoding="utf-8") as f:
            f.write("\n".join(block))

        if tempmail_url:
            try:
                from canva.config.settings import RESULTS_DIR
                lines_file = RESULTS_DIR / "canva_success_lines.txt"
                with open(lines_file, "a", encoding="utf-8") as f:
                    f.write(f"{email_or_label}|{tempmail_url}\n")
            except Exception:
                pass

    def _save_failed_result(self, email: str, password: str, reason: str):
        sep = "-" * 70
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        block = [
            sep,
            f"WAKTU    : {now_str}",
            f"DEVELOPER: ryudev",
            f"EMAIL    : {email}",
            f"PASSWORD : {password}",
            f"STATUS   : GAGAL",
            f"ALASAN   : {reason}",
            sep + "\n",
        ]
        with open(FAILED_OUTPUT, "a", encoding="utf-8") as f:
            f.write("\n".join(block))

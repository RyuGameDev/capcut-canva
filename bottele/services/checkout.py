import asyncio
import email as _email_lib
import imaplib
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
import random
import re
import string
import time
from typing import Callable, Awaitable
from urllib.parse import urlparse
from playwright.async_api import (
    async_playwright,
    Page,
    BrowserContext,
    TimeoutError as PlaywrightTimeout,
)

import config.settings
from config.settings import (
    TIMEOUT,
    SLOW_MO,
    BLOCK_MEDIA,
    BLOCK_FONTS,
    PLAN_PRO,
    PLAN_TEAMS,
    PLAN_TRIAL_7D,
    PLAN_TEAMS_7SEAT,
    PRO_VALID_PRICES,
    TEAMS_VALID_PRICES,
    BIRTHDAY,
    get_imap_config,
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
    is_checkout_success,
    is_price_zero,
    apply_browser_stealth,
    apply_media_blocking,
    solve_dana_captcha,
    human_type,
    human_click,
    human_mouse_move,
    capture_error_artifacts,
)
from utils.smscode import (
    order_smscode_number,
    get_smscode_otp,
    cancel_smscode_order,
    finish_smscode_order,
)
from utils.user_agent import get_random_user_agent, get_sec_ch_ua_headers
from utils.logger import log


def is_capcut_url(url: str) -> bool:
    """Memeriksa apakah hostname URL benar-benar domain capcut.com, bukan sekadar query parameter."""
    if not url:
        return False
    try:
        parsed = urlparse(url)
        return "capcut.com" in parsed.netloc.lower()
    except Exception:
        return False


def is_google_url(url: str) -> bool:
    """Memeriksa apakah hostname URL adalah domain Google."""
    if not url:
        return False
    try:
        parsed = urlparse(url)
        netloc = parsed.netloc.lower()
        return "google.com" in netloc or "google." in netloc or "gstatic.com" in netloc
    except Exception:
        return False


def _generate_email(domain: str) -> str:
    """Buat email acak 7 huruf + @domain."""
    domain = domain.strip().lstrip("@")
    prefix = "".join(random.choices(string.ascii_lowercase, k=7))
    return f"{prefix}@{domain}"


def _read_capcut_code_imap(
    imap_user: str,
    imap_pass: str,
    target_email: str,
    imap_server: str = "imap.gmail.com",
    imap_port: int = 993,
    timeout: int = 120,
) -> str | None:
    """Baca kode verifikasi 6-digit CapCut dari inbox IMAP (sync)."""
    deadline = time.time() + timeout
    last_ids: set = set()
    while time.time() < deadline:
        try:
            with imaplib.IMAP4_SSL(imap_server, imap_port) as mail:
                mail.login(imap_user, imap_pass)
                mail.select("INBOX")
                _, data = mail.search(None, f'(TO "{target_email}")')
                ids = data[0].split() if data[0] else []
                if not ids:
                    _, data = mail.search(None, "UNSEEN")
                    ids = data[0].split() if data[0] else []
                if not ids:
                    _, data = mail.search(None, "ALL")
                    all_ids = data[0].split() if data[0] else []
                    ids = all_ids[-15:]
                new_ids = [i for i in ids if i not in last_ids]
                last_ids.update(ids)
                for eid in reversed(new_ids[-5:]):
                    _, msg_data = mail.fetch(eid, "(RFC822)")
                    if not msg_data or not msg_data[0]:
                        continue
                    msg = _email_lib.message_from_bytes(msg_data[0][1])
                    to_field = (msg.get("To", "") or "") + (msg.get("Delivered-To", "") or "") + (msg.get("X-Original-To", "") or "")
                    if target_email.lower() not in to_field.lower():
                        continue
                    body = ""
                    if msg.is_multipart():
                        for part in msg.walk():
                            if part.get_content_type() in ("text/plain", "text/html"):
                                try:
                                    body = part.get_payload(decode=True).decode("utf-8", errors="ignore")
                                    break
                                except Exception:
                                    pass
                    else:
                        try:
                            body = msg.get_payload(decode=True).decode("utf-8", errors="ignore")
                        except Exception:
                            pass
                    codes = re.findall(r"\b(\d{6})\b", body)
                    if codes:
                        return codes[0]
        except Exception:
            pass
        time.sleep(4)
    return None


class CheckoutService:
    """Service otomasi browser CapCut Standalone CLI untuk generate link checkout Pro / Teams."""

    async def _handle_google_login(
        self,
        gp: Page,
        email: str,
        password: str,
        notify_cb: Callable[[str], Awaitable[None]],
    ):
        """Menangani seluruh alur login Google (Account Chooser, Email, Password, Workspace ToS, Consent)."""
        try:
            await gp.wait_for_load_state("domcontentloaded", timeout=10000)
        except Exception:
            pass
        await asyncio.sleep(1)

        # ── 1. Cek apakah halaman Account Chooser ("Pilih akun") ──────
        is_chooser = False
        try:
            cur_u = gp.url.lower()
            if "accountchooser" in cur_u or "selectemail" in cur_u:
                is_chooser = True
            elif await gp.locator('text="Pilih akun", text="Choose an account"').first.is_visible(timeout=1500):
                is_chooser = True
        except Exception:
            pass

        account_selected = False
        if is_chooser:
            await notify_cb(f"🔍 Terdeteksi layar 'Pilih Akun' Google...")
            # Cek apakah akun email tujuan sudah ada di daftar akun yang tampil
            acc_selectors = [
                f'[data-identifier="{email}"]',
                f'[data-email="{email}"]',
                f'div.yAlK0b[jsname="bQIQze"]:has-text("{email}")',
                f'div[role="link"]:has-text("{email}")',
                f'div[role="button"]:has-text("{email}")',
                f'li:has-text("{email}")',
                f'div:has-text("{email}")',
            ]
            for sel in acc_selectors:
                try:
                    el = gp.locator(sel).first
                    if await el.is_visible(timeout=1000):
                        await notify_cb(f"👤 Memilih akun sesuai email: {email}...")
                        if await human_click(el):
                            account_selected = True
                            await asyncio.sleep(2)
                            break
                except Exception:
                    pass

            if not account_selected:
                try:
                    text_el = gp.get_by_text(email, exact=False).first
                    if await text_el.is_visible(timeout=1000):
                        await notify_cb(f"👤 Memilih akun sesuai email: {email}...")
                        if await human_click(text_el):
                            account_selected = True
                            await asyncio.sleep(2)
                except Exception:
                    pass

            # Jika email target TIDAK ada di daftar, baru klik 'Gunakan akun lain' / 'Use another account'
            if not account_selected:
                await notify_cb("➕ Email tidak ada di daftar, klik 'Gunakan akun lain'...")
                clicked_other = False
                for sel in [
                    'div[role="link"]:has-text("Gunakan akun lain")',
                    'div[role="button"]:has-text("Gunakan akun lain")',
                    'span:has-text("Gunakan akun lain")',
                    'div:has-text("Gunakan akun lain")',
                    'li:has-text("Gunakan akun lain")',
                    'text="Gunakan akun lain"',
                    'div[role="link"]:has-text("Use another account")',
                    'div[role="button"]:has-text("Use another account")',
                    'span:has-text("Use another account")',
                    'div:has-text("Use another account")',
                    'li:has-text("Use another account")',
                    'text="Use another account"',
                    '#use-another-account',
                ]:
                    try:
                        btn = gp.locator(sel).first
                        if await btn.is_visible(timeout=1000):
                            if await human_click(btn):
                                clicked_other = True
                                await asyncio.sleep(2)
                                break
                    except Exception:
                        pass

                if not clicked_other and ("accountchooser" in gp.url.lower() or "selectemail" in gp.url.lower()):
                    try:
                        await gp.goto(
                            gp.url.replace("accountchooser", "identifier").replace("SelectEmail", "identifier"),
                            timeout=10000
                        )
                        await asyncio.sleep(2)
                    except Exception:
                        pass

        # ── 2. Input Email (hanya jika belum memilih akun atau form email muncul) ──
        need_email = not account_selected
        if not need_email:
            try:
                need_email = await gp.locator('input[name="identifier"], input[type="email"]').first.is_visible(timeout=1000)
            except Exception:
                need_email = False

        if need_email:
            await notify_cb("📧 Mengisi email Google...")
            try:
                inp = gp.locator('input[name="identifier"], input[type="email"]').first
                await inp.wait_for(state="visible", timeout=10000)
                await human_type(inp, email)
                await asyncio.sleep(0.5)

                for sel in [
                    'div#identifierNext button',
                    'button:has-text("Next")',
                    'span:has-text("Next")',
                    'button:has-text("Berikutnya")',
                    'span:has-text("Berikutnya")',
                    'button[type="button"]',
                ]:
                    try:
                        b = gp.locator(sel).first
                        if await b.is_visible(timeout=2000):
                            if await human_click(b):
                                break
                    except Exception:
                        pass
                await asyncio.sleep(1.5)
            except Exception:
                pass

        # ── 3. Input Password (jika diminta) ─────────────────────────
        try:
            pwd = gp.locator('input[name="Passwd"], input[type="password"]').first
            is_pwd_needed = False
            try:
                is_pwd_needed = await pwd.is_visible(timeout=5000)
            except Exception:
                is_pwd_needed = False

            if is_pwd_needed:
                await notify_cb("🔒 Mengisi password Google...")
                await human_type(pwd, password)
                await asyncio.sleep(0.5)

                for sel in [
                    'div#passwordNext button',
                    'button:has-text("Next")',
                    'span:has-text("Next")',
                    'button:has-text("Berikutnya")',
                    'span:has-text("Berikutnya")',
                    'button[type="button"]',
                ]:
                    try:
                        b = gp.locator(sel).first
                        if await b.is_visible(timeout=2000):
                            if await human_click(b):
                                break
                    except Exception:
                        pass
                await asyncio.sleep(2)
        except Exception:
            pass

        # ── 4. Handle Workspace ToS jika ada (custom domain / speedbump) ──
        await asyncio.sleep(1)
        if not gp.is_closed():
            try:
                curr_u = gp.url.lower()
                if "workspacetermsofservice" in curr_u or "speedbump" in curr_u or await gp.locator('text="I understand", text="Saya mengerti"').first.is_visible(timeout=2000):
                    await notify_cb("📜 Workspace ToS terdeteksi, scroll + 'I understand'...")
                    for _ in range(3):
                        try:
                            await gp.evaluate("""
                                const el = document.querySelector('.Qk3oof, .BSlI8, [class*="Qk3oof"]');
                                if (el) {
                                    const btn = el.closest('button,[role="button"],[jsaction]') || el.parentElement;
                                    (btn || el).click();
                                }
                            """)
                        except Exception:
                            pass
                        await asyncio.sleep(0.8)
                    try:
                        await gp.keyboard.press("End")
                        await asyncio.sleep(0.5)
                    except Exception:
                        pass
                    try:
                        _iund = gp.locator(
                            'span[jsname="V67aGc"]:has-text("I understand"), '
                            'button:has-text("I understand"), '
                            'span[jsname="V67aGc"]:has-text("Saya mengerti"), '
                            'button:has-text("Saya mengerti")'
                        ).first
                        if await _iund.is_visible(timeout=4000):
                            await human_click(_iund, force=True)
                            await asyncio.sleep(2)
                    except Exception:
                        pass
            except Exception:
                pass

        # ── 5. Klik Continue (consent) jika muncul ──────────────────
        if not gp.is_closed():
            try:
                cont = gp.locator(
                    'span[jsname="V67aGc"]:has-text("Continue"), '
                    'button:has-text("Continue"), '
                    'span[jsname="V67aGc"]:has-text("Lanjutkan"), '
                    'button:has-text("Lanjutkan")'
                ).first
                if await cont.is_visible(timeout=3000):
                    await human_click(cont)
                    await asyncio.sleep(1.5)
            except Exception:
                pass

        # ── 6. Polling sampai redirect atau tutup (maks 25 detik) ────
        await notify_cb("⏳ Sinkronisasi sesi Google & CapCut...")
        for _ in range(25):
            if gp.is_closed():
                break

            try:
                # Cek jika popup terlempar ke accountchooser lagi
                if "accountchooser" in gp.url.lower():
                    for sel in [
                        f'[data-identifier="{email}"]',
                        f'[data-email="{email}"]',
                        f'div.yAlK0b[jsname="bQIQze"]:has-text("{email}")',
                        f'div[role="link"]:has-text("{email}")',
                        f'li:has-text("{email}")',
                    ]:
                        try:
                            acc_t = gp.locator(sel).first
                            if await acc_t.is_visible(timeout=500):
                                await human_click(acc_t)
                                await asyncio.sleep(1.5)
                                break
                        except Exception:
                            pass

                # Workspace ToS ulang jika ada
                if "workspacetermsofservice" in gp.url or "speedbump" in gp.url:
                    for _ in range(2):
                        try:
                            await gp.evaluate("""
                                const el = document.querySelector('.Qk3oof, .BSlI8');
                                if (el) {
                                    const btn = el.closest('button,[role="button"],[jsaction]') || el.parentElement;
                                    btn.click();
                                }
                            """)
                        except Exception:
                            pass
                        await asyncio.sleep(0.5)

                    _iund = gp.locator('span[jsname="V67aGc"]:has-text("I understand"), button:has-text("I understand"), span[jsname="V67aGc"]:has-text("Saya mengerti"), button:has-text("Saya mengerti")').first
                    if await _iund.is_visible(timeout=1000):
                        await human_click(_iund, force=True)
                        await asyncio.sleep(1)

                cont = gp.locator('span[jsname="V67aGc"]:has-text("Continue"), button:has-text("Continue"), span[jsname="V67aGc"]:has-text("Lanjutkan"), button:has-text("Lanjutkan")').first
                if await cont.is_visible(timeout=1000):
                    await human_click(cont)
                    await asyncio.sleep(1)

                # Handle password challenge jika diminta ulang
                if "challenge/pwd" in gp.url or "challenge" in gp.url:
                    pwd_ch = gp.locator('input[name="Passwd"], input[type="password"]').first
                    if await pwd_ch.is_visible(timeout=1000):
                        await human_type(pwd_ch, password)
                        next_pwd_btn = gp.locator('div#passwordNext button, button:has-text("Next"), button:has-text("Berikutnya")').first
                        await human_click(next_pwd_btn)
                        await asyncio.sleep(2)

                if is_capcut_url(gp.url):
                    break
            except Exception:
                pass
            await asyncio.sleep(1)

        # Tunggu popup benar-benar tertutup (CapCut memproses token)
        try:
            await gp.wait_for_event("close", timeout=8000)
        except Exception:
            pass
        await asyncio.sleep(2)

    async def _handle_birthday(self, page, ctx, notify_cb: Callable[[str], Awaitable[None]], email: str = ""):
        """Menangani form tanggal lahir CapCut."""
        try:
            year_inp = page.locator('input.gate_birthday-picker-input[placeholder="Year"], input.gate_birthday-picker-input[placeholder*="Tahun"], input.gate_birthday-picker-input').first
            await year_inp.wait_for(state="visible", timeout=6000)
            await notify_cb("🎂 Form tanggal lahir terdeteksi, mengisi data...")

            # Year
            await human_type(year_inp, BIRTHDAY["year"])
            await asyncio.sleep(0.5)

            # Month dropdown
            m_trigger = page.locator('span.lv-select-view-value-mirror:has-text("Month"), span.lv-select-view-value-mirror:has-text("Bulan")').first
            await human_click(m_trigger)
            await asyncio.sleep(0.5)
            for _ in range(int(BIRTHDAY["month"])):
                await page.keyboard.press("ArrowDown")
                await asyncio.sleep(0.05)
            await page.keyboard.press("Enter")
            await asyncio.sleep(0.3)

            # Day dropdown
            d_trigger = page.locator('span.lv-select-view-value-mirror:has-text("Day"), span.lv-select-view-value-mirror:has-text("Hari"), span.lv-select-view-value-mirror:has-text("Tanggal")').first
            await human_click(d_trigger)
            await asyncio.sleep(0.5)
            for _ in range(int(BIRTHDAY["day"])):
                await page.keyboard.press("ArrowDown")
                await asyncio.sleep(0.03)
            await page.keyboard.press("Enter")
            await asyncio.sleep(0.3)

            # Klik Continue Birthday
            cont_btn = page.locator('button.lv_sign_in_panel_wide-birthday-next').first
            await cont_btn.wait_for(state="visible", timeout=5000)

            try:
                async with ctx.expect_page(timeout=10000) as popup_info:
                    await human_click(cont_btn)

                acct_popup = await popup_info.value
                await acct_popup.wait_for_load_state("domcontentloaded")
                await asyncio.sleep(1.5)

                acct_selectors = []
                if email:
                    acct_selectors.extend([
                        f'div.yAlK0b[jsname="bQIQze"]:has-text("{email}")',
                        f'[data-identifier="{email}"]',
                        f'[data-email="{email}"]',
                        f'div[role="link"]:has-text("{email}")',
                    ])
                acct_selectors.append('div.yAlK0b[jsname="bQIQze"]')

                acct_div = acct_popup.locator(", ".join(acct_selectors)).first
                await acct_div.wait_for(state="visible", timeout=8000)
                await human_click(acct_div)
                await asyncio.sleep(1.5)

                try:
                    await acct_popup.wait_for_event("close", timeout=8000)
                except Exception:
                    pass
            except Exception:
                try:
                    await human_click(cont_btn)
                except Exception:
                    pass

            try:
                await page.wait_for_url(lambda url: "login" not in url.lower() and "account-center" not in url.lower(), timeout=8000)
            except Exception:
                pass
            await asyncio.sleep(1.5)

        except PlaywrightTimeout:
            pass
        except Exception as e:
            log(f"Birthday note: {e}", "DEBUG")

    async def _is_subscription_modal_open(self, page) -> bool:
        """Cek apakah modal pemilihan paket/langganan sedang terbuka di DOM."""
        for sel in [
            '[class*="subscriptionProductSection"]',
            '[class*="SubscriptionModal"]',
            '[class*="subscription-modal"]',
            '[class*="plan-chooser"]',
            '.subscriptionSeatSelector-trigger',
            'button.subscriptionProductSection-actionDark',
            '[class*="subscriptionProductSection-actionDark"]',
            'div[role="dialog"]:has-text("Pro")',
            'div[role="dialog"]:has-text("Teams")',
        ]:
            try:
                el = page.locator(sel).first
                if await el.is_visible(timeout=200):
                    return True
            except Exception:
                pass
        return False

    async def _dismiss_blocking_popups(self, page):
        """Menutup popup promosi, onboarding, dialog yang menghalangi halaman tanpa menutup modal paket atau promo offer."""
        if await self._is_subscription_modal_open(page):
            return

        # Tangani popup Seedance 2.5 jika muncul
        try:
            seedance = await page.query_selector('div:has-text("Seedance 2.5")')
            if seedance:
                await page.keyboard.press("Escape")
                await asyncio.sleep(1)
                close_svgs = await page.query_selector_all('svg[viewBox="0 0 36 36"]')
                if len(close_svgs) >= 2:
                    await close_svgs[1].click()
                    await asyncio.sleep(1)
        except Exception:
            pass

        for sel in [
            'div.skip-mrkR37',
            'button:has-text("Skip")',
            'span:has-text("Skip")',
            'button:has-text("Lewati")',
            'span:has-text("Lewati")',
            'button:has-text("Got it")',
            'button:has-text("Mengerti")',
            'button:has-text("Not now")',
            'button:has-text("Later")',
            'button:has-text("Nanti")',
            'button:has-text("Accept")',
            'button:has-text("I agree")',
        ]:
            try:
                btn = page.locator(sel).first
                if await btn.is_visible(timeout=400):
                    await btn.click(force=True)
                    await asyncio.sleep(0.4)
                    break
            except Exception:
                pass

        for close_sel in [
            'svg.lv-icon-lv-close',
            '.lv-icon-lv-close',
            'button:has(svg.lv-icon-lv-close)',
            '.semi-modal-close',
            'button.semi-button-close',
            'button[aria-label*="close" i]',
        ]:
            try:
                x_btn = page.locator(close_sel).first
                if await x_btn.is_visible(timeout=400):
                    await x_btn.click(force=True)
                    await asyncio.sleep(0.4)
                    break
            except Exception:
                pass

    async def _click_upgrade_or_offer(self, page, plan: str) -> bool:
        """Mencari dan mengklik tombol Upgrade atau promo offer."""
        # 1. Tombol promo offer
        offer_sel = (
            'button:has-text("Get the offer"), span:has-text("Get the offer"), a:has-text("Get the offer"), '
            'button:has-text("Dapatkan penawaran"), span:has-text("Dapatkan penawaran")'
        )
        try:
            offer_el = page.locator(offer_sel).first
            if await offer_el.is_visible(timeout=1500):
                if await human_click(offer_el, force=True):
                    log("Offer promo button diklik", "OK")
                    return True
        except Exception:
            pass

        # 2. Tombol Upgrade / Pro di header
        upg_sel = (
            'span.LvHeaderUpgradeVipNewFullLabel, '
            'span.upgrade-text, '
            '[class*="LvHeaderUpgrade"], '
            '[class*="HeaderUpgrade"], '
            '[class*="upgrade-text"], '
            'button:has-text("Join Pro"), a:has-text("Join Pro"), span:has-text("Join Pro"), '
            'button:has-text("Try Pro"), a:has-text("Try Pro"), span:has-text("Try Pro"), '
            'button:has-text("Get Pro"), a:has-text("Get Pro"), span:has-text("Get Pro"), '
            'button:has-text("Upgrade to Pro"), a:has-text("Upgrade to Pro"), '
            'button:has-text("Upgrade"), a:has-text("Upgrade"), '
            'header button:has-text("Pro"), nav button:has-text("Pro")'
        )
        try:
            upg_btn = page.locator(upg_sel).first
            if await upg_btn.is_visible(timeout=2500):
                if await human_click(upg_btn, force=True):
                    log("Header Upgrade / Pro button diklik via Playwright", "OK")
                    return True
        except Exception:
            pass

        # 3. Fallback JS click
        try:
            clicked_js = await page.evaluate('''() => {
                const selectors = [
                    'span.LvHeaderUpgradeVipNewFullLabel',
                    'span.upgrade-text',
                    '[class*="LvHeaderUpgrade"]',
                    '[class*="HeaderUpgrade"]',
                    'button:has-text("Join Pro")',
                    'button:has-text("Try Pro")',
                    'button:has-text("Upgrade")'
                ];
                for (const s of selectors) {
                    const el = document.querySelector(s);
                    if (el && el.offsetParent !== null) {
                        el.click();
                        return true;
                    }
                }
                return false;
            }''')
            if clicked_js:
                log("Header Upgrade button diklik via JS", "OK")
                return True
        except Exception:
            pass

        return False

    async def _get_plan_details(self, page) -> dict:
        """Mengambil detail lengkap harga, kartu produk, dan status trial dari plan chooser."""
        try:
            details = await page.evaluate('''() => {
                const res = {
                    prices: [],
                    proPrice: null,
                    proBtnText: null,
                    teamsPrice: null,
                    isAlreadyPro: false,
                };

                const bodyText = document.body ? document.body.innerText : '';
                if (bodyText.includes('Pro VIP') || bodyText.includes('PRO VIP') || bodyText.includes('Manage subscription')) {
                    res.isAlreadyPro = true;
                }

                // 1. Ambil semua elemen teks harga
                const priceEls = document.querySelectorAll(
                    'span.subscriptionProductSection-price, ' +
                    '[class*="subscriptionProductSection-price"], ' +
                    '[class*="ProductSection-price"], ' +
                    '[class*="subscription-plan"] [class*="price"]'
                );
                for (const el of priceEls) {
                    const txt = (el.innerText || el.textContent || '').trim();
                    if (txt && (txt.includes('Rp') || txt.includes('$') || txt.includes('IDR') || /\\d/.test(txt))) {
                        res.prices.push(txt);
                    }
                }

                // 2. Ambil info kartu produk spesifik (Pro vs Teams)
                const sections = document.querySelectorAll(
                    '[class*="subscriptionProductSection"], ' +
                    '[class*="ProductSection"], ' +
                    '[class*="subscription-plan"]'
                );

                for (const sec of sections) {
                    const text = (sec.innerText || '').toLowerCase();
                    const priceEl = sec.querySelector('[class*="price"]');
                    const priceText = priceEl ? (priceEl.innerText || '').trim() : '';
                    const btn = sec.querySelector('button, [role="button"], [class*="action"], a');
                    const btnText = btn ? (btn.innerText || '').trim() : '';
                    const isTeams = text.includes('team') || sec.querySelector('.subscriptionSeatSelector-trigger') !== null;
                    const isPro = (text.includes('pro') || text.includes('vip')) && !isTeams;

                    if (isPro && !res.proPrice) {
                        res.proPrice = priceText;
                        res.proBtnText = btnText;
                    }
                    if (isTeams && !res.teamsPrice) {
                        res.teamsPrice = priceText;
                    }
                }

                return res;
            }''')
            return details or {}
        except Exception:
            return {}

    async def _get_subscription_prices(self, page) -> list[str]:
        """Mengambil teks harga dari plan chooser."""
        details = await self._get_plan_details(page)
        if details.get("prices"):
            return details["prices"]

        for p_sel in [
            'span.subscriptionProductSection-price',
            '[class*="subscriptionProductSection-price"]',
            '[class*="ProductSection-price"]',
        ]:
            try:
                texts = await page.locator(p_sel).all_inner_texts()
                clean = [t.strip() for t in texts if t and t.strip()]
                if clean:
                    return clean
            except Exception:
                pass
        return []

    async def _handle_upgrade_and_checkout(
        self,
        page,
        ctx,
        plan: str,
        seats: int,
        notify_cb: Callable[[str], Awaitable[None]]
    ) -> str:
        """Alur pemilihan paket, verifikasi harga, dan ekstraksi URL Checkout Cashier persis sample/run.py."""
        # 1. Skip popup jika ada
        await notify_cb("⏩ Melewati popup promosi awal...")
        for sel in ['div.skip-mrkR37', 'button:has-text("Skip")', 'span:has-text("Skip")']:
            try:
                el = page.locator(sel).first
                if await el.is_visible(timeout=2000):
                    await el.click()
                    await asyncio.sleep(1.5)
                    break
            except Exception:
                pass

        # 2. Tutup popup Seedance jika ada
        await asyncio.sleep(0.5)
        try:
            _seedance_check = page.locator(':text("Seedance")').first
            if await _seedance_check.is_visible(timeout=2000):
                await page.keyboard.press("Escape")
                await asyncio.sleep(1)
                if await _seedance_check.is_visible(timeout=1000):
                    for _sx_sel in [
                        'svg.lv-icon-lv-close',
                        'button:has(svg.lv-icon-lv-close)',
                        '.lv-icon-lv-close',
                    ]:
                        try:
                            _x2 = page.locator(_sx_sel).nth(1)
                            if await _x2.is_visible(timeout=1000):
                                await _x2.click(force=True)
                                await asyncio.sleep(1)
                                break
                        except Exception:
                            pass
        except Exception:
            pass

        # 3. Klik 'Get the offer' atau fallback ke Upgrade header
        plan_label = "TEAMS 7 SEAT" if plan in (PLAN_TEAMS_7SEAT, PLAN_TEAMS, "teams_7seat", "teams") else "TRIAL 7D"
        await notify_cb(f"🎯 Membuka penawaran paket {plan_label}...")
        offer_found = False
        for sel in [
            'span:has-text("Get the offer")',
            'button:has-text("Get the offer")',
            'a:has-text("Get the offer")',
            'button:has-text("Dapatkan penawaran")',
            'span:has-text("Dapatkan penawaran")',
        ]:
            try:
                el = page.locator(sel).first
                if await el.is_visible(timeout=5000):
                    await el.click()
                    offer_found = True
                    await asyncio.sleep(2)
                    break
            except Exception:
                pass

        if not offer_found:
            for close_sel in ['svg.lv-icon-lv-close', '.lv-icon-lv-close', 'button:has(svg.lv-icon-lv-close)']:
                try:
                    x_btn = page.locator(close_sel).first
                    if await x_btn.is_visible(timeout=2000):
                        await x_btn.click()
                        await asyncio.sleep(1)
                        break
                except Exception:
                    pass

            for upg_sel in [
                'span.LvHeaderUpgradeVipNewFullLabel',
                'span.upgrade-text',
                'button:has(span.upgrade-text)',
                'a:has-text("Upgrade")',
                'button:has-text("Upgrade")',
            ]:
                try:
                    upg_btn = page.locator(upg_sel).first
                    if await upg_btn.is_visible(timeout=3000):
                        await upg_btn.click()
                        offer_found = True
                        await asyncio.sleep(2)
                        break
                except Exception:
                    pass

        # 4. Tunggu harga dimuat
        await notify_cb(f"⏳ Menunggu daftar harga paket {plan_label}...")
        all_prices_clean = []
        for _wait in range(15):
            try:
                all_prices = await page.locator('span.subscriptionProductSection-price').all_inner_texts()
                all_prices_clean = [p.strip() for p in all_prices]

                if plan in (PLAN_TEAMS_7SEAT, PLAN_TEAMS, "teams_7seat", "teams"):
                    if len(all_prices_clean) > 3 and all_prices_clean[3] not in ("Rp0", "0", ""):
                        break
                else:
                    if len(all_prices_clean) >= 2:
                        break
            except Exception:
                pass
            await asyncio.sleep(1)

        # 5. Seat selection untuk Teams (SEBELUM validasi harga)
        if plan in (PLAN_TEAMS_7SEAT, PLAN_TEAMS, "teams_7seat", "teams"):
            seats = 7
            await notify_cb(f"👥 Memilih {seats} seats Teams...")
            try:
                await page.wait_for_selector('button.subscriptionSeatSelector-trigger', timeout=6000)
                seat_btn = page.locator('button.subscriptionSeatSelector-trigger').first
                if await seat_btn.is_visible(timeout=3000):
                    await seat_btn.click()
                    await asyncio.sleep(1)

                    seat_label = f"{seats} seat" if seats == 1 else f"{seats} seats"
                    seat_option = page.locator(
                        f'[role="option"]:has-text("{seat_label}"), '
                        f'li:has-text("{seat_label}"), '
                        f'div[class*="option"]:has-text("{seat_label}")'
                    ).first

                    if await seat_option.is_visible(timeout=5000):
                        await seat_option.click()
                        await asyncio.sleep(2)
                    else:
                        for _ in range(20):
                            try:
                                curr = await page.locator('[aria-selected="true"], [class*="selected"]').first.inner_text()
                                if str(seats) in curr:
                                    await page.keyboard.press("Enter")
                                    break
                            except Exception:
                                pass
                            await page.keyboard.press("ArrowDown")
                            await asyncio.sleep(0.1)
                        await asyncio.sleep(1)

                    all_prices_clean = [p.strip() for p in await page.locator('span.subscriptionProductSection-price').all_inner_texts()]
            except Exception as e:
                log(f"Seat selector error: {e}", "WARN")

        # 6. Validasi harga
        await notify_cb("💰 Memverifikasi kelayakan promo & harga...")
        if not all_prices_clean:
            all_prices_clean = [p.strip() for p in await page.locator('span.subscriptionProductSection-price').all_inner_texts()]

        if not all_prices_clean:
            raise Exception("Plan chooser tidak terbuka (harga kosong). Tombol Upgrade mungkin tidak ditemukan.")

        log(f"Harga terdeteksi: {all_prices_clean}", "INFO")

        if plan in (PLAN_TRIAL_7D, PLAN_PRO, "trial_7d", "pro"):
            actual_price = all_prices_clean[1] if len(all_prices_clean) > 1 else ""
            log(f"Harga Pro [idx 1]: '{actual_price}'", "INFO")
            if not actual_price:
                raise Exception("Plan chooser tidak terbuka (idx 1 kosong).")
            # Validasi ketat: Harga HARUS benar-benar 0 (Free / Trial Rp 0)
            is_valid_pro = is_price_zero(actual_price)
            if not is_valid_pro:
                raise Exception(f"HARGA TIDAK SESUAI: Wajib Rp 0 / Gratis! Akun Anda terdeteksi berbayar '{actual_price}' dan tidak memenuhi syarat promo Trial 7D.")
            log(f"✓ Harga Pro valid Rp 0: {actual_price}", "OK")

        elif plan in (PLAN_TEAMS_7SEAT, PLAN_TEAMS, "teams_7seat", "teams"):
            actual_price = all_prices_clean[3] if len(all_prices_clean) > 3 else ""
            log(f"Harga Teams [idx 3]: '{actual_price}'", "INFO")
            if not actual_price:
                raise Exception("Plan chooser tidak terbuka (idx 3 kosong).")
            is_valid_teams = any(tp in actual_price for tp in TEAMS_VALID_PRICES)
            if not is_valid_teams:
                raise Exception(f"HARGA TEAMS TIDAK SESUAI! Expected ({TEAMS_VALID_PRICES}), dapat '{actual_price}'.")
            log(f"✓ Harga Teams valid: {actual_price}", "OK")

        # Klik Upgrade & Tangkap URL Checkout Cashier
        await notify_cb("🚀 Mengklik Upgrade dan menangkap URL Cashier...")
        checkout_url = ""
        checkout_page = None
        try:
            async with ctx.expect_page(timeout=15000) as new_tab_info:
                if plan in (PLAN_TRIAL_7D, PLAN_PRO, "trial_7d", "pro"):
                    clicked = False
                    try:
                        pro_btn = page.locator('button.subscriptionProductSection-actionDark').nth(0)
                        if await pro_btn.is_visible(timeout=5000):
                            clicked = await human_click(pro_btn)
                    except Exception:
                        pass

                    if not clicked:
                        fallback_upg = page.locator('button:has-text("Upgrade")').first
                        await human_click(fallback_upg)

                elif plan in (PLAN_TEAMS_7SEAT, PLAN_TEAMS, "teams_7seat", "teams"):
                    clicked = False
                    try:
                        teams_btn = page.locator('button.subscriptionProductSection-actionDark').nth(2)
                        if await teams_btn.is_visible(timeout=5000):
                            clicked = await human_click(teams_btn)
                    except Exception:
                        pass

                    if not clicked:
                        try:
                            await page.evaluate("""
                                const seat = document.querySelector('.subscriptionSeatSelector-trigger');
                                if (seat) {
                                    const section = seat.closest('[class*="Product"], [class*="product"], [class*="plan"], [class*="Section"]');
                                    if (section) {
                                        const btn = section.querySelector('[class*="actionDark"], [class*="Upgrade"]');
                                        if (btn) btn.click();
                                    }
                                }
                            """)
                        except Exception:
                            pass

            checkout_page = await new_tab_info.value
            log("Tab checkout baru terbuka, menunggu proses pembuatan sesi Cashier...", "INFO")

        except Exception as e:
            log(f"Tab baru tidak terbuka via expect_page ({e}), memeriksa seluruh tab...", "WARN")

        # Polling hingga 30 detik untuk menangkap URL Cashier Pipopay (menghindari 'about:blank' premature exit)
        await notify_cb("⏳ Menunggu URL Cashier Pipopay selesai dimuat...")
        for _round in range(60):  # 60 x 0.5s = 30 detik
            # 1. Cek tab checkout jika ada
            if checkout_page and not checkout_page.is_closed():
                u = checkout_page.url
                if u and u != "about:blank" and is_checkout_success(u):
                    checkout_url = u
                    break

            # 2. Cek seluruh tab terbuka di context
            for p in ctx.pages:
                if p != page and not p.is_closed():
                    pu = p.url
                    if pu and pu != "about:blank" and is_checkout_success(pu):
                        checkout_url = pu
                        break
            if checkout_url:
                break

            # 3. Cek halaman utama jika redirect
            if is_checkout_success(page.url):
                checkout_url = page.url
                break

            await asyncio.sleep(0.5)

        if checkout_url:
            log(f"Checkout tab valid: {checkout_url}", "OK")
        else:
            all_urls = [p.url for p in ctx.pages]
            log(f"Semua URL tab terbuka saat timeout: {all_urls}", "WARN")

        if not checkout_url or not is_checkout_success(checkout_url):
            raise Exception("Gagal menangkap URL Cashier Checkout Pipopay.")

        # Tutup tab checkout cashier yang terbuka di context utama agar halaman CapCut tetap bersih
        for p in ctx.pages:
            if p != page and not p.is_closed():
                try:
                    await p.close()
                except Exception:
                    pass

        return checkout_url

    async def _change_capcut_email(
        self,
        page,
        ctx,
        imap_cfg: dict | None,
        notify_cb: Callable,
        custom_alias: str | None = None,
        custom_user_email: str | None = None,
        otp_prompt_cb: Callable[[str, str], Awaitable[str]] | None = None,
    ) -> str | None:
        """
        Ganti / tautkan email akun CapCut ke email acak/kustom baru via:
        account-center/login -> Masuk dan manajemen -> Tautkan Email
        -> isi email baru -> konfirmasi -> baca kode OTP via Mailback API atau input manual Telegram -> konfirmasi kode.
        """
        mailbox = None
        if custom_user_email and custom_user_email.strip():
            new_email = custom_user_email.strip()
            log(f"Menggunakan email pribadi user untuk tautkan CapCut: {new_email}", "INFO")
        else:
            domain = (imap_cfg.get("NEW_EMAIL_DOMAIN") or "").strip().lstrip("@") if imap_cfg else ""
            if not domain:
                domain = "ryudev.site"

            custom_local_part = None
            if custom_alias:
                alias_str = custom_alias.strip()
                if "@" in alias_str:
                    custom_local_part = alias_str.split("@")[0].strip()
                    domain = alias_str.split("@")[1].strip() or domain
                else:
                    custom_local_part = alias_str

            # Cek apakah menggunakan Mailback Temp-Mail API (Default)
            from utils.mailback import MailbackClient
            mb_client = MailbackClient()
            try:
                mailbox = mb_client.create_mailbox(domain_name=domain, custom_local_part=custom_local_part)
                new_email = mailbox["address"]
                log(f"Mailbox Temp-Mail berhasil dibuat: {new_email}", "OK")
            except Exception as e:
                log(f"Gagal membuat Mailback mailbox ({e}), fallback ke generator lokal...", "WARN")
                new_email = f"{custom_local_part}@{domain}" if custom_local_part else _generate_email(domain)

        await notify_cb(f"📧 Mengubah / menautkan email CapCut ke: {new_email}...")

        try:
            # 1. Ke halaman account center
            try:
                await page.goto("https://www.capcut.com/account-center/login", wait_until="domcontentloaded", timeout=TIMEOUT)
            except Exception:
                await page.goto("https://www.capcut.com/account-center/login", wait_until="commit", timeout=TIMEOUT)

            await asyncio.sleep(2)
            await self._dismiss_blocking_popups(page)

            # 2. Klik menu 'Sign-in and management'
            _menu_found = False
            for _ms in [
                '.lv-menu-item:has-text("Sign-in and management")',
                '.lv-menu-item:has-text("management")',
                '.lv-menu-item:has-text("Masuk dan manajemen")',
                '.lv-menu-item:has-text("manajemen")',
                'text="Sign-in and management"',
                'text="Masuk dan manajemen"',
            ]:
                try:
                    _mi = page.locator(_ms).first
                    if await _mi.is_visible(timeout=3000):
                        await _mi.click()
                        await asyncio.sleep(2)
                        _menu_found = True
                        break
                except Exception:
                    pass

            if not _menu_found:
                try:
                    _all_menu = page.locator('.lv-menu-item, [class*="lv-menu-item"]')
                    _cnt = await _all_menu.count()
                    if _cnt >= 2:
                        await _all_menu.nth(1).click()
                        await asyncio.sleep(2)
                        _menu_found = True
                except Exception as _me:
                    log(f"Menu fallback error: {_me}", "WARN")

            # 3. Klik 'Tautkan' / 'Link' / 'Add' di baris Email via JS
            await asyncio.sleep(1)
            _clicked_email_btn = await page.evaluate("""
                () => {
                    const labels = Array.from(document.querySelectorAll('div, span, td, label'));
                    for (const lbl of labels) {
                        if (lbl.textContent.trim() === 'Email') {
                            let row = lbl.parentElement;
                            for (let i = 0; i < 5 && row; i++) {
                                const btns = Array.from(row.querySelectorAll('span, button'));
                                for (const b of btns) {
                                    const t = b.textContent.trim();
                                    if (t === 'Tautkan' || t === 'Link' || t === 'Add' || t === 'Ubah' || t === 'Change') {
                                        b.click();
                                        return t;
                                    }
                                }
                                row = row.parentElement;
                            }
                        }
                    }
                    return null;
                }
            """)
            if _clicked_email_btn:
                await asyncio.sleep(1.5)
            else:
                try:
                    _tautkan = page.locator('span:has-text("Tautkan"), span:has-text("Link"), span:has-text("Ubah"), span:has-text("Change")').first
                    if await _tautkan.is_visible(timeout=3000):
                        await _tautkan.click()
                        await asyncio.sleep(1.5)
                except Exception:
                    pass

            # 4. Isi email baru
            _einp = page.locator('#email_input').first
            if not await _einp.is_visible(timeout=3000):
                _einp = page.locator('input[placeholder*="email" i], input[type="email"]').first
            await human_type(_einp, new_email)
            await asyncio.sleep(0.5)

            # 5. Klik Konfirmasi pertama (kirim kode)
            _conf1 = page.locator('span:has-text("Konfirmasi"), button:has-text("Konfirmasi"), span:has-text("Confirm"), button:has-text("Confirm"), button:has-text("Send"), span:has-text("Kirim")').first
            await human_click(_conf1, force=True)
            await asyncio.sleep(3)

            # 6. Baca kode OTP (Utamakan Mailback API jika mailbox aktif, fallback ke user Telegram / CLI)
            code = None
            if mailbox and mailbox.get("id"):
                await notify_cb(f"📬 Membaca OTP untuk {new_email} dari Mailback Temp-Mail API...")
                try:
                    code = await asyncio.get_event_loop().run_in_executor(
                        None,
                        lambda: mb_client.wait_for_otp(mailbox["id"], timeout_sec=60)
                    )
                except Exception as e:
                    log(f"Gagal membaca OTP via Mailback API: {e}", "WARN")

            if not code and otp_prompt_cb:
                await notify_cb(f"📬 Menunggu input kode OTP verifikasi untuk {new_email} dari Telegram...")
                prompt_msg = (
                    f"📬 *KODE VERIFIKASI EMAIL CAPCUT*\n"
                    f"━━━━━━━━━━━━━━━━━━━━\n"
                    f"CapCut telah mengirimkan 6-digit kode verifikasi ke email:\n`{new_email}`\n\n"
                    f"👉 *Silakan cek inbox / spam email Anda, lalu ketik 6-digit kode OTP di sini:*\n"
                    f"_(Batas waktu respon: 3 menit)_"
                )
                try:
                    user_ans = await otp_prompt_cb("OTP_EMAIL", prompt_msg)
                    m_dig = re.search(r'\b\d{6}\b', user_ans) or re.search(r'\b\d{4,8}\b', user_ans)
                    code = m_dig.group(0) if m_dig else user_ans.strip()
                except Exception as err_prompt:
                    log(f"Error prompt OTP user: {err_prompt}", "WARN")

            if not code and not mailbox and not otp_prompt_cb:
                # Terminal CLI fallback
                await notify_cb(f"📬 Menunggu input kode verifikasi untuk {new_email} di terminal...")
                print(f"\n{Fore.YELLOW}[»] Masukkan kode verifikasi 6 digit yang masuk ke {new_email}: {Style.RESET_ALL}", end="", flush=True)
                raw_code = await asyncio.to_thread(input)
                m_dig = re.search(r'\b\d{6}\b', raw_code) or re.search(r'\b\d{4,8}\b', raw_code)
                code = m_dig.group(0) if m_dig else raw_code.strip()

            if not code and imap_cfg and imap_cfg.get("IMAP_USER") and imap_cfg.get("IMAP_PASS"):
                await notify_cb(f"📬 Membaca kode verifikasi CapCut untuk {new_email} dari IMAP...")
                _imap_server = imap_cfg.get("IMAP_SERVER") or imap_cfg.get("server") or "imap.gmail.com"
                _imap_user = imap_cfg.get("IMAP_USER") or imap_cfg.get("user")
                _imap_pass = imap_cfg.get("IMAP_PASS") or imap_cfg.get("pass")
                _imap_port = int(imap_cfg.get("IMAP_PORT") or imap_cfg.get("port") or 993)

                code = await asyncio.get_event_loop().run_in_executor(
                    None,
                    lambda: _read_capcut_code_imap(
                        _imap_user,
                        _imap_pass,
                        new_email,
                        _imap_server,
                        _imap_port,
                        timeout=120,
                    )
                )
            if not code:
                log(f"Kode verifikasi untuk {new_email} tidak ditemukan!", "WARN")
                return None

            await notify_cb(f"🔑 Kode OTP didapatkan: {code}. Memasukkan kode...")

            # 7. Isi kode verifikasi
            _cinp = page.locator('#code_input').first
            if not await _cinp.is_visible(timeout=3000):
                _cinp = page.locator('input[placeholder*="Kode" i], input[placeholder*="verifikasi" i], input[placeholder*="code" i]').first
            await human_type(_cinp, code)
            await asyncio.sleep(0.5)

            # 8. Klik Konfirmasi kedua
            _conf_all = page.locator('span:has-text("Konfirmasi"), button:has-text("Konfirmasi"), span:has-text("Confirm"), button:has-text("Confirm")')
            _conf_cnt = await _conf_all.count()
            if _conf_cnt > 1:
                await human_click(_conf_all.nth(1), force=True)
            else:
                await human_click(_conf_all.first, force=True)
            await asyncio.sleep(2)

            # 9. Cek sukses
            _suc = page.locator(':text("Selamat"), :text("berhasil"), :text("successfully")').first
            if await _suc.is_visible(timeout=6000):
                log(f"Email akun CapCut berhasil ditautkan -> {new_email}", "OK")
            return new_email

        except Exception as ce:
            log(f"Ganti email error: {ce}", "WARN")
            return None

    async def _reset_capcut_password(
        self,
        page: Page,
        new_email: str,
        notify_cb: Callable[[str], Awaitable[None]],
        custom_new_password: str | None = None,
        mailbox_id: str | None = None,
        otp_prompt_cb: Callable[[str, str], Awaitable[str]] | None = None,
    ) -> str | None:
        """Membuka forget-password CapCut di context bersih tanpa login, membaca link reset, dan mengatur password baru."""
        new_password = (custom_new_password or "").strip() or "masuk123"

        await notify_cb(f"🚀 Membuka forget-password untuk mengatur password baru CapCut...")
        forget_ctx = None
        try:
            # Gunakan context baru tanpa cookie login agar tidak ter-redirect saat buka forget-password
            forget_ctx = await page.context.browser.new_context(
                locale="en-US",
                timezone_id="Asia/Jakarta",
                user_agent=get_random_user_agent(),
                service_workers="block",
            )
            await apply_browser_stealth(forget_ctx)
            await apply_media_blocking(forget_ctx, config.settings.BLOCK_MEDIA, config.settings.BLOCK_FONTS)
            forget_page = await forget_ctx.new_page()

            await forget_page.goto("https://www.capcut.com/forget-password", wait_until="domcontentloaded", timeout=TIMEOUT)
            await human_mouse_move(forget_page)
            await asyncio.sleep(1.5)

            email_input = forget_page.locator('input[type="email"], input[name="email"], input[placeholder*="email" i]').first
            await email_input.wait_for(state="visible", timeout=10000)
            await human_type(email_input, new_email)
            await asyncio.sleep(0.5)

            # Klik tombol Confirm: <button class="... lv_forget_pwd_panel-btn-reset ..."><span>Confirm</span></button>
            send_btn = forget_page.locator(
                'button.lv_forget_pwd_panel-btn-reset, '
                'button.lv_forget_pwd_panel-btn, '
                'button:has-text("Confirm"), '
                'button:has-text("Konfirmasi"), '
                'button[type="submit"], '
                'button:has-text("Continue"), '
                'button:has-text("Send")'
            ).first
            await send_btn.wait_for(state="visible", timeout=10000)
            await human_click(send_btn)
            await asyncio.sleep(3)

            reset_link = None
            # Jika domain @ryudev.site atau mailbox_id disediakan, ambil dari Mailback API
            if mailbox_id or "@ryudev.site" in new_email:
                await notify_cb(f"📬 Membaca link reset password dari Mailback API untuk {new_email}...")
                try:
                    from utils.mailback import MailbackClient
                    mb_client = MailbackClient()
                    reset_link = await asyncio.get_event_loop().run_in_executor(
                        None,
                        lambda: mb_client.wait_for_reset_link(target_email=new_email, mailbox_id=mailbox_id, timeout_sec=90)
                    )
                except Exception as ex_mb:
                    log(f"Catatan polling Mailback reset link: {ex_mb}", "WARN")

            # Jika belum ada reset_link dan ada callback prompt Telegram (misal email user sendiri)
            if not reset_link and otp_prompt_cb:
                await notify_cb(f"📬 Menunggu link reset password untuk {new_email} dari Telegram...")
                prompt_text = (
                    f"🔐 *LINK RESET PASSWORD CAPCUT*\n"
                    f"━━━━━━━━━━━━━━━━━━━━\n"
                    f"CapCut telah mengirimkan email instruksi reset password ke:\n`{new_email}`\n\n"
                    f"👉 *Silakan buka email Anda, copy link tombol reset password (atau URL `https://...capcut.com/forget-password?...`), lalu kirimkan di sini:*\n"
                    f"_(Batas waktu respon: 3 menit)_"
                )
                try:
                    user_link_input = await otp_prompt_cb("RESET_LINK", prompt_text)
                    m_url = re.search(r'https?://[^\s"\'<>]+', user_link_input)
                    if m_url:
                        reset_link = m_url.group(0).replace("&amp;", "&").rstrip(".,;)>\"'")
                    else:
                        # Cek apakah user malah mengirim kode OTP verifikasi
                        m_digits = re.search(r'\b\d{4,8}\b', user_link_input)
                        if m_digits:
                            user_code = m_digits.group(0)
                            code_inp = forget_page.locator('input[placeholder*="code" i], input[placeholder*="kode" i], #code_input').first
                            if await code_inp.is_visible(timeout=3000):
                                await human_type(code_inp, user_code)
                                await asyncio.sleep(1)
                                submit_code_btn = forget_page.locator('button[type="submit"], button:has-text("Confirm"), button:has-text("Continue"), button:has-text("Konfirmasi")').first
                                await human_click(submit_code_btn)
                                await asyncio.sleep(2)
                        else:
                            reset_link = user_link_input.strip()
                except Exception as err_pr:
                    log(f"Error prompt reset link user: {err_pr}", "WARN")

            elif not reset_link and not mailbox_id and "@ryudev.site" not in new_email:
                # CLI Terminal fallback
                await notify_cb(f"📬 Menunggu link reset password untuk {new_email} di terminal...")
                print(f"\n{Fore.YELLOW}[»] Masukkan link reset password dari email {new_email}: {Style.RESET_ALL}", end="", flush=True)
                raw_in = await asyncio.to_thread(input)
                m_url = re.search(r'https?://[^\s"\'<>]+', raw_in)
                reset_link = m_url.group(0) if m_url else raw_in.strip()

            if reset_link:
                await notify_cb("🔗 Membuka link reset password CapCut...")
                await forget_page.goto(reset_link, wait_until="domcontentloaded", timeout=TIMEOUT)
                await human_mouse_move(forget_page)
                await asyncio.sleep(1.5)

                await notify_cb(f"🔐 Memasukkan password baru: {new_password}...")
                pwd_inputs = forget_page.locator('input[type="password"]')
                cnt = await pwd_inputs.count()
                if cnt >= 2:
                    await human_type(pwd_inputs.nth(0), new_password)
                    await asyncio.sleep(0.3)
                    await human_type(pwd_inputs.nth(1), new_password)
                elif cnt == 1:
                    await human_type(pwd_inputs.first, new_password)

                await asyncio.sleep(0.5)
                conf_btn = forget_page.locator(
                    'button[type="submit"], '
                    'button:has-text("Save"), '
                    'button:has-text("Confirm"), '
                    'button:has-text("Konfirmasi"), '
                    'button:has-text("Simpan")'
                ).first
                await human_click(conf_btn)
                await asyncio.sleep(3)

                await notify_cb(f"🎉 Password baru berhasil diatur: {new_password}")
                return new_password
            else:
                await notify_cb(f"⚠️ Link reset password tidak didapatkan untuk {new_email}.")
                return None
        except Exception as ex_pwd:
            log(f"Warning saat reset password: {ex_pwd}", "WARN")
            return None
        finally:
            if forget_ctx:
                try:
                    await forget_ctx.close()
                except Exception:
                    pass

    async def generate(
        self,
        email: str,
        password: str,
        plan: str = PLAN_TRIAL_7D,
        seats: int = 1,
        progress_cb: Callable[[str], Awaitable[None]] | None = None,
        imap_cfg: dict | None = None,
        headless: bool = False,
        custom_alias: str | None = None,
        custom_user_email: str | None = None,
        custom_new_password: str | None = None,
        otp_prompt_cb: Callable[[str, str], Awaitable[str]] | None = None,
    ) -> tuple[bool, str | dict]:
        """Menjalankan alur login Google & checkout CapCut menggunakan Google Chrome asli."""
        if plan in (PLAN_TEAMS_7SEAT, PLAN_TEAMS, "teams_7seat", "teams") and seats == 1:
            seats = 7

        async def notify(step_text: str):
            log(f"[{email}] {step_text}", "STEP")
            if progress_cb:
                try:
                    await progress_cb(step_text)
                except Exception:
                    pass

        browser = None
        ctx = None
        page = None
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
            await notify(f"🌐 Menginisialisasi Google Chrome (Headless={headless}, Proxy={proxy_cfg.get('server')})...")
        else:
            await notify(f"🌐 Menginisialisasi Google Chrome (Headless={headless})...")

        async with async_playwright() as pw:
            try:
                chrome_exe = get_chrome_executable()
                chrome_args = [
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--log-level=3",
                    "--silent-debugger-extension-api",
                    "--disable-logging",
                    "--disable-extensions",
                ]
                launch_kwargs = {
                    "headless": headless,
                    "slow_mo": SLOW_MO,
                    "args": chrome_args,
                    "ignore_default_args": ["--enable-automation"],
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
                page.set_default_navigation_timeout(effective_timeout)

                # ── STEP 1: Buka capcut.com/account-center/login ───────────────
                await notify(f"🚀 Membuka capcut.com/account-center/login (Timeout={effective_timeout // 1000}s)...")
                await page.goto("https://www.capcut.com/account-center/login", wait_until="domcontentloaded", timeout=effective_timeout)
                await human_mouse_move(page)
                await asyncio.sleep(1.5)

                # ── STEP 2: Klik Sign in ───────────────────────────────────────
                await notify("🔘 Klik Sign in...")
                sign_in = page.locator('button.lv-btn-primary:has-text("Sign in")').first
                await sign_in.wait_for(state="visible", timeout=effective_timeout)
                await human_click(sign_in)
                await asyncio.sleep(1.5)

                # ── STEP 3: Klik Google & Login (ATOMIC) ────────────────────────
                await notify("🔑 Membuka Google popup login...")
                async with ctx.expect_page() as popup_info:
                    google_btn = page.locator(
                        'span.lv_new_third_part_sign_in_expand-label:has-text("Continue with Google")'
                    ).first
                    await google_btn.wait_for(state="visible", timeout=effective_timeout)
                    await human_click(google_btn)

                google_page = await popup_info.value
                await self._handle_google_login(google_page, email, password, notify)

                # ── STEP 4: Cek status redirect setelah login ──────────────────
                await notify("🔄 Memeriksa status login CapCut...")
                if "account-center/login" in page.url:
                    try:
                        await page.wait_for_url(
                            lambda url: "account-center/login" not in url,
                            timeout=15000
                        )
                    except Exception:
                        pass

                # ── STEP 5: Birthday form ───────────────────────────────────────
                await self._handle_birthday(page, ctx, notify, email=email)

                # ── STEP 6: Ke capcut.com/ ──────────────────────────────────────
                await notify("🏠 Menuju dashboard utama CapCut...")
                if "capcut.com" not in page.url or "account-center" in page.url:
                    try:
                        await page.goto("https://www.capcut.com/", wait_until="domcontentloaded", timeout=effective_timeout)
                    except Exception as ex_dash:
                        if "capcut.com" in page.url and "account-center" not in page.url:
                            log(f"Info: Goto CapCut dashboard dialihkan otomatis: {ex_dash}", "INFO")
                        else:
                            raise
                await human_mouse_move(page)
                await asyncio.sleep(2)

                # ── STEP 7: Upgrade & Checkout ──────────────────────────────────
                checkout_url = await self._handle_upgrade_and_checkout(page, ctx, plan, seats, notify)

                # ── STEP 8: Ganti / Tautkan Email & Reset Password ───────────────
                active_imap_cfg = imap_cfg
                new_email = None
                new_password = None
                if active_imap_cfg is not None or (custom_user_email and custom_user_email.strip()):
                    try:
                        await notify("📧 Memulai proses ganti / tautkan email CapCut...")
                        new_email = await self._change_capcut_email(
                            page,
                            ctx,
                            active_imap_cfg,
                            notify,
                            custom_alias=custom_alias,
                            custom_user_email=custom_user_email,
                            otp_prompt_cb=otp_prompt_cb,
                        )
                        if new_email:
                            await notify(f"✅ Email baru berhasil ditautkan: {new_email}")
                            await notify("🔐 Memulai proses set / reset password baru CapCut...")
                            new_password = await self._reset_capcut_password(
                                page,
                                new_email,
                                notify,
                                custom_new_password=custom_new_password,
                                otp_prompt_cb=otp_prompt_cb,
                            )
                            if new_password:
                                await notify(f"✅ Password baru berhasil diatur: {new_password}")
                            else:
                                await notify("⚠️ Password belum berhasil direset, namun email sudah ditautkan.")
                        else:
                            await notify("⚠️ Ganti email tidak selesai, namun URL checkout tetap aman.")
                    except Exception as ex_ce:
                        log(f"Warning saat ganti email / reset password: {ex_ce}", "WARN")

                await notify("🎉 URL Checkout Cashier Pipopay & Akun Berhasil!")
                ret_ok = True
                if new_email:
                    ret_result = {
                        "checkout_url": checkout_url,
                        "new_email": new_email,
                        "new_password": new_password or "(tidak diubah/hanya email ditautkan)",
                    }
                else:
                    ret_result = checkout_url

            except Exception as e:
                err_msg = str(e)
                log(f"Checkout error [{email}]: {err_msg}", "ERROR")
                try:
                    await capture_error_artifacts(ctx or page, prefix=f"capcut_checkout_{email.split('@')[0]}")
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

    async def link_email_only(
        self,
        email: str,
        password: str,
        custom_alias: str | None = None,
        custom_new_password: str | None = None,
        progress_cb: Callable[[str], Awaitable[None]] | None = None,
        imap_cfg: dict | None = None,
        headless: bool = False,
        custom_user_email: str | None = None,
        otp_prompt_cb: Callable[[str, str], Awaitable[str]] | None = None,
    ) -> tuple[bool, str | dict]:
        """Menjalankan alur login Google CapCut & tautkan email ke Mailback API tanpa checkout."""
        async def notify(step_text: str):
            log(f"[{email}] {step_text}", "STEP")
            if progress_cb:
                try:
                    await progress_cb(step_text)
                except Exception:
                    pass

        browser = None
        ctx = None
        page = None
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
            await notify(f"🌐 Menginisialisasi Google Chrome (Headless={headless}, Proxy={proxy_cfg.get('server')})...")
        else:
            await notify(f"🌐 Menginisialisasi Google Chrome (Headless={headless})...")

        async with async_playwright() as pw:
            try:
                chrome_exe = get_chrome_executable()
                chrome_args = [
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--log-level=3",
                    "--silent-debugger-extension-api",
                    "--disable-logging",
                    "--disable-extensions",
                ]
                launch_kwargs = {
                    "headless": headless,
                    "slow_mo": SLOW_MO,
                    "args": chrome_args,
                    "ignore_default_args": ["--enable-automation"],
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
                page.set_default_navigation_timeout(effective_timeout)

                # ── STEP 1: Buka capcut.com/account-center/login ───────────────
                await notify(f"🚀 Membuka capcut.com/account-center/login (Timeout={effective_timeout // 1000}s)...")
                await page.goto("https://www.capcut.com/account-center/login", wait_until="domcontentloaded", timeout=effective_timeout)
                await human_mouse_move(page)
                await asyncio.sleep(1.5)

                # ── STEP 2: Klik Sign in ───────────────────────────────────────
                await notify("🔘 Klik Sign in...")
                sign_in = page.locator('button.lv-btn-primary:has-text("Sign in")').first
                await sign_in.wait_for(state="visible", timeout=effective_timeout)
                await human_click(sign_in)
                await asyncio.sleep(1.5)

                # ── STEP 3: Klik Google & Login (ATOMIC) ────────────────────────
                await notify("🔑 Membuka Google popup login...")
                async with ctx.expect_page() as popup_info:
                    google_btn = page.locator(
                        'span.lv_new_third_part_sign_in_expand-label:has-text("Continue with Google")'
                    ).first
                    await google_btn.wait_for(state="visible", timeout=effective_timeout)
                    await human_click(google_btn)

                google_page = await popup_info.value
                await self._handle_google_login(google_page, email, password, notify)

                # ── STEP 4: Cek status redirect setelah login ──────────────────
                await notify("🔄 Memeriksa status login CapCut...")
                if "account-center/login" in page.url:
                    try:
                        await page.wait_for_url(
                            lambda url: "account-center/login" not in url,
                            timeout=15000
                        )
                    except Exception:
                        pass

                # ── STEP 5: Birthday form ───────────────────────────────────────
                await self._handle_birthday(page, ctx, notify, email=email)

                # ── STEP 6: Ke capcut.com/ ──────────────────────────────────────
                await notify("🏠 Menuju dashboard utama CapCut...")
                if "capcut.com" not in page.url or "account-center" in page.url:
                    try:
                        await page.goto("https://www.capcut.com/", wait_until="domcontentloaded", timeout=effective_timeout)
                    except Exception as ex_dash:
                        if "capcut.com" in page.url and "account-center" not in page.url:
                            log(f"Info: Goto CapCut dashboard dialihkan otomatis: {ex_dash}", "INFO")
                        else:
                            raise
                await human_mouse_move(page)
                await asyncio.sleep(2)

                # ── STEP 7: Ganti / Tautkan Email baru (Mailback API / Custom Alias) ─
                active_cfg = imap_cfg or {"NEW_EMAIL_DOMAIN": "ryudev.site"}
                await notify("📧 Memulai proses ganti / tautkan email CapCut...")
                new_email = await self._change_capcut_email(
                    page,
                    ctx,
                    active_cfg,
                    notify,
                    custom_alias=custom_alias,
                    custom_user_email=custom_user_email,
                    otp_prompt_cb=otp_prompt_cb,
                )

                if not new_email:
                    try:
                        await capture_error_artifacts(ctx or page, prefix=f"capcut_link_{email.split('@')[0]}")
                    except Exception:
                        pass
                    ret_ok = False
                    ret_result = "Gagal menautkan email baru pada akun CapCut."
                else:
                    await notify(f"✅ Email baru berhasil ditautkan: {new_email}")
                    # ── STEP 8: Reset / Set Password Baru CapCut ─────────────────────
                    new_password = await self._reset_capcut_password(
                        page,
                        new_email,
                        notify,
                        custom_new_password=custom_new_password,
                        otp_prompt_cb=otp_prompt_cb,
                    )
                    ret_ok = True
                    ret_result = {"new_email": new_email, "new_password": new_password or "(tidak diubah/hanya email ditautkan)"}

            except Exception as e:
                err_msg = str(e)
                log(f"Link email error [{email}]: {err_msg}", "ERROR")
                try:
                    await capture_error_artifacts(ctx or page, prefix=f"capcut_link_{email.split('@')[0]}")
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


    async def _execute_dana_steps(self, page: Page, notify_cb: Callable[[str], Awaitable[None]]) -> bool:
        """Langkah-langkah pengisian Nokos, Captcha, OTP (cooldown WA -> RESEND SMS), dan PIN di Portal DANA (100% persis bot.js)."""
        otp_verified = False
        kk_retry_count = 1
        max_nokos_retries = int(os.getenv("MAX_NOKOS_RETRIES", "6"))
        current_dana_phone = None
        order_id = None

        while not otp_verified:
            # 1. Check CONNECT WITH DANA button
            try:
                connect_btn = page.locator('#desktop-button, #mobile-button, button:has-text("CONNECT WITH DANA")').first
                if await connect_btn.is_visible(timeout=5000):
                    await human_click(connect_btn)
                    await asyncio.sleep(2)
            except Exception:
                pass

            # 2. Wait dynamically for DANA portal page state to resolve
            phone_input_selector = 'input.txt-input-phone-number-field, input[type="tel"][placeholder*="123"]'
            unregistered_selector = '.unregistered-number, .unregistered-number__title, button.btn-register-pop-up'
            pin_input_selector = '.txt-input-pin, input.txt-input-pin, input[type="password"]'
            phone_btn_selector = 'button.btn-input-phone-number, button:has-text("PHONE NUMBER")'

            try:
                tasks_portal = [
                    asyncio.create_task(page.locator(phone_input_selector).first.wait_for(state="visible", timeout=15000)),
                    asyncio.create_task(page.locator(unregistered_selector).first.wait_for(state="visible", timeout=15000)),
                    asyncio.create_task(page.locator(pin_input_selector).first.wait_for(state="visible", timeout=15000)),
                    asyncio.create_task(page.locator(phone_btn_selector).first.wait_for(state="visible", timeout=15000)),
                ]
                done_portal, pending_portal = await asyncio.wait(tasks_portal, return_when=asyncio.FIRST_COMPLETED)
                for p in pending_portal:
                    p.cancel()
                if pending_portal:
                    await asyncio.gather(*pending_portal, return_exceptions=True)
                for d in done_portal:
                    try:
                        d.exception()
                    except (asyncio.CancelledError, Exception):
                        pass
            except Exception:
                pass

            # 3. Check Phone Input Gate Button
            try:
                phone_btn = page.locator('button.btn-input-phone-number, button:has-text("PHONE NUMBER")').first
                if await phone_btn.is_visible(timeout=3000):
                    await notify_cb("🔘 Klik tombol gate DANA phone input...")
                    await human_click(phone_btn)
                    await solve_dana_captcha(page, notify_cb)
                    await asyncio.sleep(1.5)
            except Exception:
                pass

            # 4. Memesan Nomor Nokos jika belum ada
            if not current_dana_phone:
                await notify_cb(f"🛒 [Percobaan {kk_retry_count}/{max_nokos_retries}] Memesan nomor Nokos DANA...")
                try:
                    order_id, current_dana_phone = await order_smscode_number()
                    await notify_cb(f"📞 Nomor Nokos didapatkan: +62{current_dana_phone} (Order ID: {order_id})")
                except Exception as err_nokos:
                    await notify_cb(f"⚠️ Gagal pesan Nokos otomatis: {err_nokos}. Silakan masukkan nomor DANA manual.")
                    current_dana_phone = await asyncio.to_thread(input, f"\n{Fore.YELLOW}[»] Masukkan nomor DANA (tanpa 62, contoh 81234567890): {Style.RESET_ALL}").strip()
                    if current_dana_phone.startswith("0"):
                        current_dana_phone = current_dana_phone[1:]
                    elif current_dana_phone.startswith("62"):
                        current_dana_phone = current_dana_phone[2:]

            # 5. Mengisi Nomor DANA (persis bot.js: Ctrl+A -> Backspace -> Type 50ms)
            try:
                dana_phone_input = page.locator('input.txt-input-phone-number-field, input[type="tel"][placeholder*="123"]').first
                if await dana_phone_input.is_visible(timeout=15000):
                    await notify_cb(f"📱 Mengisi nomor DANA: +62{current_dana_phone}...")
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
                await notify_cb(f"Note type phone: {ex_type}")

            # Wait to process response (Checking register pop-up or captcha)
            try:
                tasks_resp = [
                    asyncio.create_task(page.locator('.unregistered-number, .unregistered-number__title, button.btn-register-pop-up').first.wait_for(state="visible", timeout=10000)),
                    asyncio.create_task(page.locator('.rds-drag-ball').first.wait_for(state="visible", timeout=10000)),
                ]
                done_resp, pending_resp = await asyncio.wait(tasks_resp, return_when=asyncio.FIRST_COMPLETED)
                for p in pending_resp:
                    p.cancel()
                if pending_resp:
                    await asyncio.gather(*pending_resp, return_exceptions=True)
                for d in done_resp:
                    try:
                        d.exception()
                    except (asyncio.CancelledError, Exception):
                        pass
            except Exception:
                pass

            # Solve Basketball Captcha
            await solve_dana_captcha(page, notify_cb)
            await asyncio.sleep(2)

            # 6. Check Register Pop-up / Unregistered Card
            unregistered_card = page.locator('.unregistered-number, .unregistered-number__title, button.btn-register-pop-up').first
            is_unregistered = False
            try:
                if await unregistered_card.is_visible(timeout=6000):
                    is_unregistered = True
            except Exception:
                pass

            if is_unregistered:
                await notify_cb("🆕 Pop-up 'isn't registered' terdeteksi -> Konfirmasi nomor FRESH!")
                register_btn = page.locator('button.btn-register-pop-up, button:has-text("REGISTER"), button:has-text("DAFTAR")').first
                try:
                    await register_btn.wait_for(state="visible", timeout=5000)
                    await human_click(register_btn)
                except Exception:
                    pass

                await solve_dana_captcha(page, notify_cb)
                await asyncio.sleep(3)
                await solve_dana_captcha(page, notify_cb)

                # Handle OTP Screen
                otp_input_locator = page.locator('input.txt-input-otp, .txt-input-otp, input[type="tel"].password-focus, .digital-password').first

                otp_loaded = False
                try:
                    if await otp_input_locator.is_visible(timeout=30000):
                        otp_loaded = True
                except Exception:
                    pass

                if otp_loaded:
                    await notify_cb("📩 Halaman OTP DANA berhasil dimuat.")

                    # ── TAHAP 1: Tunggu Cooldown 60 Detik hingga RESEND VIA SMS aktif ──
                    await notify_cb("⏳ Menunggu cooldown OTP WA (60 detik) hingga tombol 'RESEND VIA SMS' muncul...")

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
                        # Cek jika muncul popup konfirmasi 'RESEND CODE'
                        btn_resend_code_t1 = page.locator('.resend-otp__footer button.resend-otp__btn-send, button.resend-otp__btn-send, .resend-otp__footer button, button:has-text("RESEND CODE"), button:has-text("KIRIM ULANG KODE")').first
                        try:
                            if await btn_resend_code_t1.is_visible(timeout=3000):
                                await notify_cb("🔘 Mengonfirmasi klik tombol popup 'RESEND CODE'...")
                                await btn_resend_code_t1.click(force=True)
                                await asyncio.sleep(1)
                        except Exception:
                            pass

                        # Cek apakah muncul bottom sheet: <div class="f-sheet__revamp scroll-lock-body resend-otp-sheet">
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
                            await notify_cb("⏳ Polling kode OTP SMS (tahap 1: 75 detik)...")
                            otp_code = await get_smscode_otp(order_id, timeout_sec=75)
                        except Exception as ex_otp1:
                            await notify_cb(f"⚠️ SMS OTP belum masuk pada tahap 1 (75s): {ex_otp1}")

                    # ── TAHAP 3: Klik tombol RESEND kedua (beralih fungsi jadi resend SMS) & Polling 60s ──
                    if not otp_code and order_id:
                        await notify_cb("🔄 Mengklik tombol 'RESEND' kedua untuk memicu ulang SMS OTP...")
                        start_wait2 = time.time()
                        clicked_second_resend = False
                        while time.time() - start_wait2 < 70:
                            btn_r2 = page.locator('.risk-otp-footer button.btn-resend, button.btn-resend').nth(1)
                            try:
                                if await btn_r2.is_visible(timeout=500):
                                    txt2 = (await btn_r2.text_content() or "").strip()
                                    is_counting2 = bool(re.search(r'\(\d+\)', txt2))
                                    if not is_counting2:
                                        await notify_cb(f"🔘 Mengklik tombol RESEND kedua ('{txt2}')...")
                                        await btn_r2.click(force=True, timeout=3000)
                                        clicked_second_resend = True
                                        await asyncio.sleep(2)

                                        # Cek jika muncul popup konfirmasi 'RESEND CODE' (<div class="resend-otp__footer"><button class="btn-resend resend-otp__btn-send">RESEND CODE</button></div>)
                                        btn_resend_code = page.locator('.resend-otp__footer button.resend-otp__btn-send, button.resend-otp__btn-send, .resend-otp__footer button, button:has-text("RESEND CODE"), button:has-text("KIRIM ULANG KODE")').first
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
                            await notify_cb("⏳ Polling kode OTP SMS (tahap 2: 60 detik)...")
                            otp_code = await get_smscode_otp(order_id, timeout_sec=60)
                        except Exception as ex_otp2:
                            await notify_cb(f"⚠️ Gagal menerima SMS OTP setelah 2 tahap resend: {ex_otp2}")

                    # Jika tetap tidak ada OTP setelah 2 tahap resend:
                    if not otp_code and order_id:
                        await cancel_smscode_order(order_id)
                        order_id = None

                        if kk_retry_count >= max_nokos_retries:
                            raise Exception(f"Gagal mendapatkan nomor DANA yang bisa menerima OTP setelah {max_nokos_retries} kali mencoba.")

                        kk_retry_count += 1
                        current_dana_phone = None
                        await notify_cb(f"🔄 [Retry OTP {kk_retry_count}/{max_nokos_retries}] Memesan kembali nomor baru...")

                        # Kembali ke halaman input phone number dengan bersih
                        for _ in range(5):
                            phone_inp = page.locator('input.txt-input-phone-number-field, input[type="tel"][placeholder*="123"]').first
                            if await phone_inp.is_visible(timeout=1000):
                                break
                            await page.keyboard.press("Escape")
                            back_btn = page.locator('button.btn-back, .btn-back, button:has-text("BACK"), button:has-text("KEMBALI")').first
                            if await back_btn.is_visible(timeout=1000):
                                await human_click(back_btn)
                            else:
                                await page.go_back()
                            await asyncio.sleep(2)
                        continue

                    if order_id and otp_code:
                        try:
                            await finish_smscode_order(order_id)
                        except Exception:
                            pass
                        order_id = None

                    if not otp_code:
                        otp_code = await asyncio.to_thread(input, f"\n{Fore.YELLOW}[»] Masukkan kode OTP DANA yang diterima: {Style.RESET_ALL}").strip()

                    if otp_code:
                        clean_otp = str(otp_code).strip()
                        await notify_cb(f"🔑 Mengisi kode OTP DANA: {clean_otp}...")

                        # 1. Pastikan input terfokus via JS tanpa trigger scroll jitter Playwright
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

                        # 2. Force click Playwright locator (tanpa scrollIntoViewIfNeeded)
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
                    await notify_cb("⚠️ Halaman OTP tidak termuat.")
                    if order_id:
                        await cancel_smscode_order(order_id)
                        order_id = None
                    if kk_retry_count >= max_nokos_retries:
                        raise Exception(f"Gagal memuat halaman OTP DANA setelah {max_nokos_retries} kali mencoba.")
                    kk_retry_count += 1
                    current_dana_phone = None
                    try:
                        await page.go_back()
                    except Exception:
                        pass
                    await asyncio.sleep(3)
                    continue
            else:
                await notify_cb("⚠️ Alamat nomor DANA tidak fresh (sudah terdaftar).")
                if order_id:
                    await cancel_smscode_order(order_id)
                    order_id = None

                await solve_dana_captcha(page, notify_cb)
                await asyncio.sleep(2)

                try:
                    back_btn_pin = page.locator('button:has-text("BACK"), button:has-text("KEMBALI"), button.btn-back').first
                    if await back_btn_pin.is_visible(timeout=3000):
                        await human_click(back_btn_pin)
                    else:
                        await page.go_back()
                except Exception:
                    pass
                await asyncio.sleep(2)

                if kk_retry_count >= max_nokos_retries:
                    raise Exception(f"Gagal mendapatkan nomor DANA yang fresh setelah {max_nokos_retries} kali mencoba.")

                kk_retry_count += 1
                current_dana_phone = None
                await notify_cb(f"🔄 [Retry {kk_retry_count}/{max_nokos_retries}] Memesan kembali nomor baru...")
                continue

        await solve_dana_captcha(page, notify_cb)

        # 7. Create DANA PIN Setup (951236) persis bot.js
        await notify_cb("🔒 Memeriksa halaman set PIN DANA...")
        pin_digits = "951236"
        setup_pin_input = page.locator('.txt-input-pin, input.txt-input-pin, input[type="password"]').first
        confirm_pin_input = page.locator('.txt-confirm-pin, input.txt-confirm-pin, input[type="password"]').first

        try:
            if await setup_pin_input.is_visible(timeout=10000):
                await notify_cb(f"🔒 Mengisi PIN DANA baru: {pin_digits}...")
                await page.evaluate("""() => {
                    const pinInp = document.querySelector('.txt-input-pin, input.txt-input-pin, input[type="password"]');
                    if (pinInp) {
                        pinInp.focus({ preventScroll: true });
                        pinInp.click();
                    } else {
                        const wrap = document.querySelector('.digital-password, .input-wrapper, .password-item');
                        if (wrap) wrap.click();
                    }
                }""")
                try:
                    await setup_pin_input.click(force=True, timeout=2000)
                except Exception:
                    pass
                for ch in pin_digits:
                    await page.keyboard.press(ch)
                    await asyncio.sleep(0.15)
                await asyncio.sleep(3)

                if await confirm_pin_input.is_visible(timeout=5000):
                    await notify_cb("🔒 Konfirmasi PIN DANA baru...")
                    await page.evaluate("""() => {
                        const confirmInp = document.querySelector('.txt-confirm-pin, input.txt-confirm-pin, input[type="password"]');
                        if (confirmInp) {
                            confirmInp.focus({ preventScroll: true });
                            confirmInp.click();
                        } else {
                            const wrap = document.querySelector('.digital-password, .input-wrapper, .password-item');
                            if (wrap) wrap.click();
                        }
                    }""")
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

    async def _process_dana_in_standalone_browser(
        self,
        checkout_url: str,
        notify_cb: Callable[[str], Awaitable[None]],
        headless: bool = False,
        pause_on_finish: bool = False,
        use_proxy: bool = False,
    ) -> bool:
        """Membuka REAL GOOGLE CHROME via CDP terpisah khusus untuk checkout DANA (100% persis bot.js).
        PENTING: DANA WAF mendeteksi dan memblokir proxy. Browser DANA WAJIB menggunakan koneksi langsung (DIRECT).
        """
        await notify_cb("🌐 Membuka Real Google Chrome via CDP khusus DANA (Direct / Tanpa Proxy)...")
        proxy_cfg = get_proxy_config() if use_proxy else None
        effective_timeout = get_effective_timeout(proxy_cfg)

        debug_port = random.randint(9222, 10222)
        temp_dir = tempfile.gettempdir()
        temp_user_data = os.path.join(
            temp_dir,
            f"chrome-dev-dana-{int(time.time() * 1000)}"
        )
        os.makedirs(temp_user_data, exist_ok=True)

        chrome_path = get_chrome_executable()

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

        if not headless and os.name != "nt":
            try:
                from utils.helpers import ensure_xvfb
                ensure_xvfb(":99")
            except Exception:
                pass
            os.environ["DISPLAY"] = os.environ.get("DISPLAY", ":99")

        effective_headless = bool(headless)
        if effective_headless:
            chrome_args.append("--headless=new")

        await notify_cb(f"🚀 Spawning Real Chrome process di port {debug_port} (Headless={effective_headless})...")
        proc = None
        if chrome_path:
            proc = subprocess.Popen([chrome_path] + chrome_args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=os.environ.copy())
        else:
            await notify_cb("⚠️ Chrome executable tidak ditemukan di path standar, mencoba Playwright launch fallback...")

        await asyncio.sleep(3.5)

        async with async_playwright() as pw:
            browser2 = None
            try:
                if proc:
                    await notify_cb(f"🔌 Menghubungkan Playwright CDP ke port {debug_port}...")
                    browser2 = await pw.chromium.connect_over_cdp(f"http://127.0.0.1:{debug_port}")
                    ctx2 = browser2.contexts[0]
                else:
                    launch_kwargs = {
                        "headless": effective_headless,
                        "slow_mo": SLOW_MO,
                        "args": chrome_args,
                        "ignore_default_args": ["--enable-automation"],
                    }
                    if chrome_path:
                        launch_kwargs["executable_path"] = chrome_path
                    if proxy_cfg:
                        launch_kwargs["proxy"] = proxy_cfg
                    try:
                        browser2 = await pw.chromium.launch(channel="chrome", **launch_kwargs)
                    except Exception:
                        browser2 = await pw.chromium.launch(**launch_kwargs)
                    ctx2 = await browser2.new_context(
                        viewport={"width": 1280, "height": 800},
                        user_agent=get_random_user_agent(),
                        locale="id-ID",
                        timezone_id="Asia/Jakarta",
                    )

                # Inject navigator platform & languages spoofing (100% persis bot.js)
                await ctx2.add_init_script("""() => {
                    Object.defineProperty(navigator, 'platform', { get: () => 'Win32' });
                    Object.defineProperty(navigator, 'languages', { get: () => ['id-ID', 'id', 'en-US', 'en'] });
                }""")
                await apply_media_blocking(ctx2, config.settings.BLOCK_MEDIA, config.settings.BLOCK_FONTS)

                page2 = ctx2.pages[0] if ctx2.pages else await ctx2.new_page()
                page2.set_default_timeout(effective_timeout)
                res = False
                redirected_to_dana = False

                # 1. Buka checkout_url di standalone browser
                await notify_cb(f"🚀 [Browser DANA] Membuka Cashier Pipopay: {checkout_url}...")
                try:
                    await page2.goto(checkout_url, wait_until="domcontentloaded", timeout=60000)
                except Exception:
                    pass
                await human_mouse_move(page2)

                # 2. Tunggu Kasir Pipopay selesai memuat & render metode pembayaran (Cold Start tolerance)
                await notify_cb("⏳ [Browser DANA] Menunggu halaman kasir Pipopay selesai dimuat...")
                dana_loc = None
                start_wait_pipo = time.time()
                while time.time() - start_wait_pipo < 25:
                    for sel in [
                        'div[role="button"].pipo-card:has(img[src*="ewallet_dana"])',
                        'div[role="button"].pipo-card:has-text("DANA")',
                        'div.ds-common-elements-payment-method-list:has-text("DANA")',
                        'div.pipo-list-item-selection-meta-headline:has-text("DANA")',
                        'img[src*="ewallet_dana"]',
                        'p:has-text("DANA")',
                        'span:text-is("DANA")',
                    ]:
                        try:
                            el = page2.locator(sel).first
                            if await el.is_visible(timeout=800):
                                dana_loc = el
                                break
                        except Exception:
                            pass
                    if dana_loc:
                        break
                    await asyncio.sleep(1.0)

                # 3. Pilih DANA
                await notify_cb("🎯 [Browser DANA] Memilih metode pembayaran DANA...")
                dana_selected = False
                if dana_loc:
                    try:
                        if await human_click(dana_loc, force=True):
                            dana_selected = True
                            await notify_cb("✅ [Browser DANA] Metode pembayaran DANA berhasil dipilih!")
                            await asyncio.sleep(1.5)
                    except Exception:
                        pass

                if not dana_selected:
                    try:
                        js_selected = await page2.evaluate('''() => {
                            const cards = Array.from(document.querySelectorAll('div[role="button"], .pipo-card, .ds-common-elements-payment-method-list, .pipo-list-item-selection-meta, [data-qa-id*="dana"], label'));
                            for (const c of cards) {
                                const txt = (c.innerText || '').toUpperCase();
                                const html = (c.innerHTML || '').toLowerCase();
                                if (txt.includes('DANA') || html.includes('ewallet_dana')) {
                                    const btn = c.closest('[role="button"]') || c;
                                    btn.click();
                                    return true;
                                }
                            }
                            return false;
                        }''')
                        if js_selected:
                            dana_selected = True
                            await notify_cb("✅ [Browser DANA] Metode DANA dipilih via JS fallback!")
                            await asyncio.sleep(1.5)
                    except Exception:
                        pass

                # 4. Klik Bayar / Pay / Start Free Trial (Tunggu tombol aktif / tidak disabled)
                await notify_cb("💳 [Browser DANA] Menunggu dan mengklik tombol Bayar / Start Free Trial...")
                pay_clicked = False
                start_wait_pay = time.time()
                while time.time() - start_wait_pay < 15:
                    for p_sel in [
                        'button:has-text("Start free trial")',
                        'button:has-text("Start Free Trial")',
                        'button:has-text("Mulai uji coba gratis")',
                        'button.pay-button',
                        '.element-pay-button-wrapper button',
                        'button:has-text("Pay")',
                        'button:has-text("Bayar")',
                        'button:has-text("Lanjutkan")',
                        'button:has-text("Confirm")',
                        'button:has-text("Continue")',
                        'button[type="submit"]',
                    ]:
                        try:
                            p_btn = page2.locator(p_sel).first
                            if await p_btn.is_visible(timeout=800):
                                is_dis = await p_btn.is_disabled()
                                if not is_dis:
                                    if await human_click(p_btn, force=True):
                                        pay_clicked = True
                                        await notify_cb("🔘 [Browser DANA] Tombol Bayar / Start Free Trial berhasil diklik!")
                                        await asyncio.sleep(2)
                                        break
                                else:
                                    # Jika masih disabled, coba klik ulang opsi DANA
                                    if dana_loc:
                                        try:
                                            await dana_loc.click(force=True)
                                            await asyncio.sleep(0.5)
                                        except Exception:
                                            pass
                        except Exception:
                            pass
                    if pay_clicked:
                        break
                    await asyncio.sleep(1.0)

                if not pay_clicked:
                    try:
                        js_paid = await page2.evaluate('''() => {
                            const btn = document.querySelector('button.pay-button, .element-pay-button-wrapper button, button[type="submit"]') ||
                                Array.from(document.querySelectorAll('button')).find(b => {
                                    const t = (b.innerText || '').toLowerCase();
                                    return t.includes('start free trial') || t.includes('bayar') || t.includes('pay') || t.includes('lanjutkan');
                                });
                            if (btn) {
                                btn.removeAttribute('disabled');
                                btn.classList.remove('pipo-button-disabled');
                                btn.click();
                                return true;
                            }
                            return false;
                        }''')
                        if js_paid:
                            pay_clicked = True
                            await notify_cb("🔘 [Browser DANA] Tombol Bayar diklik via JS!")
                            await asyncio.sleep(2)
                    except Exception:
                        pass

                # 4. Tunggu Redirect ke dana.id atau deteksi Pipopay Risk Control Error
                await notify_cb("⏳ [Browser DANA] Menunggu redirect ke Portal DANA...")
                redirected_to_dana = False
                for _wait_pipo in range(30):
                    if "dana.id" in page2.url.lower():
                        redirected_to_dana = True
                        break
                    try:
                        err_elem = page2.locator('text="Couldn\'t process payment", text="For your safety", text="unavailable right now", .pipo-toast, .pipo-dialog, .pipo-tips').first
                        if await err_elem.is_visible(timeout=300):
                            err_txt = await err_elem.inner_text()
                            if any(k in err_txt.lower() for k in ["couldn't process", "for your safety", "unavailable", "tidak dapat memproses"]):
                                await notify_cb(f"🚨 [Pipopay Risk Block] Gagal: '{err_txt.strip()}'. IP terdeteksi rate-limit / fraud risk oleh Pipopay. Silakan ganti jaringan (hotspot HP/airplane mode)!")
                                return False
                    except Exception:
                        pass
                    await asyncio.sleep(1)

                if not redirected_to_dana:
                    try:
                        await page2.wait_for_url(lambda u: "dana.id" in u.lower(), timeout=15000)
                        redirected_to_dana = True
                    except Exception:
                        pass

                if redirected_to_dana:
                    await notify_cb(f"✅ [Browser DANA] Masuk ke Portal DANA: {page2.url}")
                else:
                    await notify_cb("⚠️ [Browser DANA] Tidak terjadi redirect ke dana.id (kemungkinan terhalang WAF/Risk Kasir).")
                    return False

                # 5. Eksekusi alur DANA 100% persis bot.js
                res = await self._execute_dana_steps(page2, notify_cb)
                return res
            finally:
                if (not res or not redirected_to_dana) and page2:
                    try:
                        await capture_error_artifacts(page2 or browser2, prefix="capcut_dana")
                    except Exception:
                        pass
                if pause_on_finish and not headless and (browser2 or proc):
                    if os.environ.get("BOT_AUTO_CLOSE") == "1":
                        log("[⏸️] Browser DANA terbuka untuk inspeksi. Menutup otomatis dalam 15 detik...", "INFO")
                        await asyncio.sleep(15)
                    else:
                        try:
                            await asyncio.to_thread(
                                input,
                                f"\n{Fore.YELLOW}======================================================================{Style.RESET_ALL}\n"
                                f"{Fore.YELLOW}[⏸️] Browser DANA tetap terbuka untuk Anda inspeksi.{Style.RESET_ALL}\n"
                                f"{Fore.CYAN}[»] Tekan ENTER di terminal ini untuk menutup browser dan melanjutkan...{Style.RESET_ALL} "
                            )
                        except Exception:
                            pass
                if browser2:
                    try:
                        await browser2.close()
                    except Exception:
                        pass
                if proc:
                    try:
                        proc.terminate()
                        if os.name == "nt":
                            subprocess.run(f"taskkill /pid {proc.pid} /f /t", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    except Exception:
                        pass
                try:
                    shutil.rmtree(temp_user_data, ignore_errors=True)
                except Exception:
                    pass

    async def autopay_from_cashier_link(
        self,
        cashier_url: str,
        progress_cb: Callable[[str], Awaitable[None]] | None = None,
        headless: bool = False,
    ) -> tuple[bool, str]:
        """Menjalankan alur pembayaran DANA langsung dari link cashier Pipopay (Mode AUTOPAY ONLY)."""
        async def notify(step_text: str):
            if progress_cb:
                try:
                    await progress_cb(step_text)
                except Exception:
                    pass

        try:
            ok = await self._process_dana_in_standalone_browser(
                checkout_url=cashier_url,
                notify_cb=notify,
                headless=headless,
                pause_on_finish=True,
                use_proxy=False,
            )
            if ok:
                return True, "Autopay DANA Berhasil"
            else:
                return False, "Autopay DANA Gagal (terhalang risk kasir atau OTP/Nokos tidak selesai)"
        except Exception as e:
            return False, f"Autopay Error: {e}"

    async def generate_with_autopay(
        self,
        email: str,
        password: str,
        plan: str = PLAN_TRIAL_7D,
        seats: int = 1,
        progress_cb: Callable[[str], Awaitable[None]] | None = None,
        imap_cfg: dict | None = None,
        headless: bool = False,
        custom_alias: str | None = None,
        custom_user_email: str | None = None,
        custom_new_password: str | None = None,
        otp_prompt_cb: Callable[[str, str], Awaitable[str]] | None = None,
    ) -> tuple[bool, str | dict]:
        """Menjalankan alur login Google, checkout CapCut, dan dilanjutkan otomasi pembayaran DANA via SMSCODE/Nokos."""
        async def notify(step_text: str):
            log(f"[{email}] {step_text}", "STEP")
            if progress_cb:
                try:
                    await progress_cb(step_text)
                except Exception:
                    pass

        browser = None
        ctx = None
        page = None
        checkout_url = ""
        new_email = None
        new_password = None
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
            await notify(f"🌐 Menginisialisasi Google Chrome (Headless={headless}, Proxy={proxy_cfg.get('server')})...")
        else:
            await notify(f"🌐 Menginisialisasi Google Chrome (Headless={headless})...")

        async with async_playwright() as pw:
            try:
                chrome_args = [
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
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
                    "ignore_default_args": ["--enable-automation"],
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
                page.set_default_navigation_timeout(effective_timeout)

                # ── STEP 1: Buka capcut.com/account-center/login ───────────────
                await notify(f"🚀 Membuka capcut.com/account-center/login (Timeout={effective_timeout // 1000}s)...")
                await page.goto("https://www.capcut.com/account-center/login", wait_until="domcontentloaded", timeout=effective_timeout)
                await human_mouse_move(page)
                await asyncio.sleep(1.5)

                # ── STEP 2: Klik Sign in ───────────────────────────────────────
                await notify("🔘 Klik Sign in...")
                sign_in = page.locator('button.lv-btn-primary:has-text("Sign in")').first
                await sign_in.wait_for(state="visible", timeout=effective_timeout)
                await human_click(sign_in)
                await asyncio.sleep(1.5)

                # ── STEP 3: Klik Google & Login (ATOMIC) ────────────────────────
                await notify("🔑 Membuka Google popup login...")
                async with ctx.expect_page() as popup_info:
                    google_btn = page.locator(
                        'span.lv_new_third_part_sign_in_expand-label:has-text("Continue with Google")'
                    ).first
                    await google_btn.wait_for(state="visible", timeout=effective_timeout)
                    await human_click(google_btn)

                google_page = await popup_info.value
                await self._handle_google_login(google_page, email, password, notify)

                # ── STEP 4: Cek status redirect setelah login ──────────────────
                await notify("🔄 Memeriksa status login CapCut...")
                if "account-center/login" in page.url:
                    await notify("🎂 Memeriksa form tanggal lahir...")
                    await self._handle_birthday(page, ctx, notify, email)

                if "capcut.com" not in page.url or "account-center" in page.url:
                    try:
                        await page.goto("https://www.capcut.com/", wait_until="domcontentloaded", timeout=effective_timeout)
                    except Exception as ex_dash:
                        if "capcut.com" in page.url and "account-center" not in page.url:
                            log(f"Info: Goto CapCut dashboard dialihkan otomatis: {ex_dash}", "INFO")
                        else:
                            raise
                await human_mouse_move(page)
                await asyncio.sleep(2)

                # ── STEP 5: Upgrade & Get Cashier URL ──────────────────────────
                checkout_url = await self._handle_upgrade_and_checkout(page, ctx, plan, seats, notify)

                # ── STEP 6: Jalankan Standalone Browser DANA di Background Task ──
                autopay_success = False

                async def _run_standalone_dana():
                    nonlocal autopay_success
                    try:
                        autopay_success = await self._process_dana_in_standalone_browser(
                            checkout_url=checkout_url,
                            notify_cb=notify,
                            headless=False,
                            pause_on_finish=False,
                            use_proxy=False,
                        )
                    except Exception as err_bg:
                        await notify(f"⚠️ Note standalone DANA browser: {err_bg}")
                        autopay_success = False

                autopay_task = asyncio.create_task(_run_standalone_dana())

                # ── STEP 7: Ganti / Tautkan Email & Reset Password di Main Browser (Paralel) ──
                active_imap_cfg = imap_cfg
                new_email = None
                new_password = None
                if active_imap_cfg is not None or (custom_user_email and custom_user_email.strip()):
                    try:
                        await notify("📧 Memulai proses ganti / tautkan email CapCut di main browser...")
                        new_email = await self._change_capcut_email(
                            page,
                            ctx,
                            active_imap_cfg,
                            notify,
                            custom_alias=custom_alias,
                            custom_user_email=custom_user_email,
                            otp_prompt_cb=otp_prompt_cb,
                        )
                        if new_email:
                            await notify(f"✅ Email baru berhasil ditautkan: {new_email}")
                            new_password = await self._reset_capcut_password(
                                page,
                                new_email,
                                notify,
                                custom_new_password=custom_new_password,
                                otp_prompt_cb=otp_prompt_cb,
                            )
                    except Exception as ex_ce:
                        log(f"Warning saat ganti email / reset password: {ex_ce}", "WARN")

                # Tunggu browser DANA terpisah selesai
                await notify("⏳ Menunggu alur browser DANA terpisah selesai...")
                await autopay_task

                if not autopay_success:
                    await notify(
                        f"\n{Fore.RED}======================================================================{Style.RESET_ALL}\n"
                        f"{Fore.YELLOW}⚠️ Otomasi Pembayaran DANA gagal/terkendala!{Style.RESET_ALL}\n"
                        f"{Fore.CYAN}👉 Silakan lakukan pembayaran sendiri secara manual melalui link Cashier berikut:{Style.RESET_ALL}\n"
                        f"{Fore.GREEN}🔗 {checkout_url}{Style.RESET_ALL}\n"
                        f"{Fore.RED}======================================================================{Style.RESET_ALL}"
                    )
                else:
                    await notify("🎉 Get Link + Autopay DANA & Change Email berhasil diselesaikan!")

                ret_ok = True
                ret_result = {"checkout_url": checkout_url, "new_email": new_email, "new_password": new_password, "autopay": autopay_success}

            except Exception as e:
                err_msg = str(e)
                log(f"Autopay error [{email}]: {err_msg}", "ERROR")
                if checkout_url:
                    ret_ok = True
                    ret_result = {"checkout_url": checkout_url, "new_email": new_email, "new_password": new_password, "autopay": False}
                else:
                    try:
                        await capture_error_artifacts(ctx or page, prefix=f"capcut_autopay_{email.split('@')[0]}")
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

    # Alias agar kompatibel dengan pemanggilan generate() maupun generate_checkout()
    generate_checkout = generate


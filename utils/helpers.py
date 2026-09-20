import asyncio
import os
import random
import re
import shutil
from pathlib import Path

def get_chrome_executable() -> str | None:
    """Mendeteksi browser Google Chrome asli yang terinstal di sistem."""
    env_path = os.environ.get("CHROME_PATH") or os.environ.get("CHROMIUM_PATH")
    if env_path and Path(env_path).exists():
        return env_path

    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%PROGRAMFILES%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%PROGRAMFILES(X86)%\Google\Chrome\Application\chrome.exe"),
        "/usr/bin/google-chrome-stable",
        "/usr/bin/google-chrome",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        shutil.which("google-chrome-stable"),
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
        shutil.which("chrome"),
    ]
    for p in candidates:
        if p and Path(p).exists():
            return str(p)
    return None

get_chromium_executable = get_chrome_executable

def parse_proxy(proxy_str: str) -> dict | None:
    """Mem-parsing string proxy dalam format:
    1) socks5://127.0.0.1:1080 atau http://host:port
    2) host:port:username:password
    3) host:port (jika port 1080 -> otomatis socks5, selain itu http)
    4) http(s)/socks5://username:password@host:port
    """
    if not proxy_str or not isinstance(proxy_str, str):
        return None

    proxy_str = proxy_str.strip()
    if not proxy_str:
        return None

    from urllib.parse import urlparse

    if proxy_str.startswith(("http://", "https://", "socks5://", "socks4://")):
        parsed = urlparse(proxy_str)
        port_part = f":{parsed.port}" if parsed.port else ""
        res = {"server": f"{parsed.scheme}://{parsed.hostname}{port_part}"}
        if parsed.username:
            res["username"] = parsed.username
        if parsed.password:
            res["password"] = parsed.password
        return res

    parts = proxy_str.split(":")
    if len(parts) == 4:
        host, port, user, pwd = parts
        scheme = "socks5" if port == "1080" else "http"
        return {
            "server": f"{scheme}://{host}:{port}",
            "username": user,
            "password": pwd
        }
    elif len(parts) == 2:
        host, port = parts
        scheme = "socks5" if port == "1080" else "http"
        return {
            "server": f"{scheme}://{host}:{port}"
        }
    elif "@" in proxy_str:
        parsed = urlparse(f"http://{proxy_str}")
        port_part = f":{parsed.port}" if parsed.port else ""
        res = {"server": f"http://{parsed.hostname}{port_part}"}
        if parsed.username:
            res["username"] = parsed.username
        if parsed.password:
            res["password"] = parsed.password
        return res
    return None

# Stealth JS aman tanpa merusak prototype native WebGL / plugins
# Dilengkapi WebRTC Leak Protection agar IP asli tidak bocor saat menggunakan Proxy
STEALTH_JS = """
try {
    if (!window.chrome) {
        window.chrome = {
            runtime: {},
            loadTimes: function() {},
            csi: function() {},
            app: {}
        };
    }

    // WebRTC Leak Protection
    if (window.RTCPeerConnection) {
        const origRTC = window.RTCPeerConnection;
        window.RTCPeerConnection = function (...args) {
            if (args[0] && args[0].iceServers) {
                args[0].iceServers = [];
            }
            return new origRTC(...args);
        };
    }
} catch (e) {}
"""

async def apply_browser_stealth(context_or_page):
    """Menyuntikkan teknik anti-deteksi bot aman & WebRTC leak protection ke context atau page."""
    try:
        await context_or_page.add_init_script(STEALTH_JS)
    except Exception:
        pass


async def apply_media_blocking(context_or_page, enabled: bool = True, block_fonts: bool = False):
    """Memblokir semua resource media (gambar, video, streaming) untuk menghemat kuota & mempercepat loading.
    Domain DANA & Payment Gateway (termasuk captcha DANA & QRIS) SELALU dibiarkan tanpa blokir.
    Font & elemen HTML di DOM tetap dibiarkan normal (kecuali jika block_fonts=True).
    """
    if not enabled:
        return

    # Whitelist keyword khusus DANA dan Payment Gateway (TIDAK PERNAH DIBLOKIR)
    DANA_WHITELIST_KEYWORDS = (
        "dana.id", "danacdn.com", "alipay.com", "alipayobjects.com", "linkcashier",
        "pipopay.com", "pipopayment.com", "rds-drag", "qris", "recaptcha", "hcaptcha"
    )

    IMAGE_EXTS = (
        ".png", ".jpg", ".jpeg", ".webp", ".avif", ".gif",
        ".svg", ".ico", ".bmp", ".heic", ".tiff", ".image"
    )
    VIDEO_EXTS = (
        ".mp4", ".webm", ".m3u8", ".ts", ".m4s", ".ogg",
        ".mov", ".avi", ".flv", ".wmv", ".m4v",
        ".mp3", ".wav", ".aac", ".m4a", ".opus"
    )
    BYTEDANCE_MEDIA_PATTERNS = (
        "ibyteimg.com",
        "byteimg.com",
        "tos-alisg-i-",
        "tos-alisg-v-",
        "tos-maliva-i-",
        "tos-maliva-v-",
        "tos-maliva-avt",
        "tos-useast-i-",
        "tos-useast-v-",
        "tos-mys-i-",
        "tos-mys-v-",
        "~tplv-",
        "compress:q",
        "image.imag",
        "template-video",
        "template_video",
        "web_tools/",
    )

    async def _handle_route(route):
        try:
            req = route.request
            url = req.url.lower()
            res_type = req.resource_type

            # 1. DANA & Payment Gateway selalu lolos (aset, captcha bola basket, QRIS, dll)
            if any(kw in url for kw in DANA_WHITELIST_KEYWORDS):
                await route.continue_()
                return

            # 2. Font
            if res_type == "font" or any(url.endswith(fe) for fe in (".woff", ".woff2", ".ttf", ".otf", ".eot")):
                if block_fonts:
                    await route.abort()
                else:
                    await route.continue_()
                return

            # 3. Blokir semua tipe resource gambar, media, imageset
            if res_type in ("image", "media", "imageset"):
                await route.abort()
                return

            # 4. Pastikan HTML document, script JS, dan stylesheet CSS tidak terblokir
            if res_type in ("document", "script", "stylesheet") and not any(ext in url for ext in IMAGE_EXTS):
                await route.continue_()
                return

            # 5. Blokir jika URL mengandung ekstensi gambar / video / audio
            if any(ext in url for ext in IMAGE_EXTS) or any(ext in url for ext in VIDEO_EXTS):
                await route.abort()
                return

            # 6. Blokir request CDN media ByteDance / CapCut (regional cluster: SG, US, Maliva, dll)
            if any(pat in url for pat in BYTEDANCE_MEDIA_PATTERNS):
                await route.abort()
                return

            await route.continue_()
        except Exception:
            try:
                await route.continue_()
            except Exception:
                pass

    try:
        await context_or_page.route("**/*", _handle_route)
    except Exception:
        pass

async def solve_dana_captcha(page, notify_cb=None) -> bool:
    """Memecahkan Captcha DANA (game basket drag-and-drop) jika terdeteksi di halaman."""
    ball_sel = '.rds-drag-ball'
    basket_sel = '.rds-drag-basket'
    try:
        ball_loc = page.locator(ball_sel).first
        if await ball_loc.is_visible(timeout=4000):
            if notify_cb:
                await notify_cb("⚠️ Terdeteksi Captcha DANA (Basketball)... Memecahkan captcha...")
            for attempt in range(1, 4):
                ball = page.locator(ball_sel).first
                basket = page.locator(basket_sel).first
                ball_box = await ball.bounding_box()
                basket_box = await basket.bounding_box()
                if not ball_box or not basket_box:
                    break
                
                start_x = ball_box["x"] + ball_box["width"] / 2
                start_y = ball_box["y"] + ball_box["height"] / 2
                end_x = basket_box["x"] + basket_box["width"] / 2
                end_y = basket_box["y"] + basket_box["height"] / 2

                await page.mouse.move(start_x, start_y)
                await page.mouse.down()
                await asyncio.sleep(0.2)

                steps = 15
                for i in range(1, steps + 1):
                    cur_x = start_x + (end_x - start_x) * (i / steps) + random.uniform(-1, 1)
                    cur_y = start_y + (end_y - start_y) * (i / steps) + random.uniform(-1, 1)
                    await page.mouse.move(cur_x, cur_y)
                    await asyncio.sleep(random.uniform(0.03, 0.05))

                await page.mouse.move(end_x, end_y)
                await asyncio.sleep(0.1)
                await page.mouse.up()
                await asyncio.sleep(3.0)

                if not await page.locator(ball_sel).first.is_visible(timeout=1000):
                    if notify_cb:
                        await notify_cb("✅ Captcha DANA berhasil dilewati!")
                    return True
    except Exception:
        pass
    return False








async def human_type(page_or_locator, text: str, clear: bool = True, delay_range: tuple[float, float] = (0.04, 0.09)):
    """Mengetik teks secara natural seperti manusia dengan jeda acak per karakter."""
    if hasattr(page_or_locator, "click"):
        loc = page_or_locator
        try:
            await loc.wait_for(state="visible", timeout=10000)
            await loc.hover()
            await asyncio.sleep(random.uniform(0.08, 0.20))
            await loc.click()
            await asyncio.sleep(random.uniform(0.12, 0.25))
        except Exception:
            pass
        page = loc.page
    else:
        page = page_or_locator

    if clear:
        try:
            await page.keyboard.press("Control+a")
            await asyncio.sleep(random.uniform(0.05, 0.10))
            await page.keyboard.press("Backspace")
            await asyncio.sleep(random.uniform(0.08, 0.18))
        except Exception:
            pass

    for ch in text:
        await page.keyboard.type(ch)
        if ch in ("@", ".", "-", "_", "+", " "):
            await asyncio.sleep(random.uniform(0.10, 0.22))
        elif random.random() < 0.06:
            await asyncio.sleep(random.uniform(0.12, 0.25))
        else:
            await asyncio.sleep(random.uniform(delay_range[0], delay_range[1]))

    await asyncio.sleep(random.uniform(0.15, 0.35))


async def human_click(locator, timeout: float = 5000, force: bool = False) -> bool:
    """Mengklik elemen secara natural dengan hover dan jeda waktu manusiawi."""
    try:
        await locator.wait_for(state="visible", timeout=timeout)
        try:
            await locator.hover(timeout=2000)
            await asyncio.sleep(random.uniform(0.08, 0.22))
        except Exception:
            pass
        await locator.click(timeout=timeout, force=force)
        await asyncio.sleep(random.uniform(0.15, 0.35))
        return True
    except Exception:
        try:
            await locator.click(timeout=1000, force=force or True)
            return True
        except Exception:
            return False


async def human_mouse_move(page, steps: int = 5):
    """Menggerakkan mouse secara halus untuk memicu event mousemove natural."""
    try:
        current_x = random.randint(200, 500)
        current_y = random.randint(150, 400)
        await page.mouse.move(current_x, current_y)
        for _ in range(steps):
            current_x += random.randint(-40, 60)
            current_y += random.randint(-30, 50)
            await page.mouse.move(max(10, current_x), max(10, current_y))
            await asyncio.sleep(random.uniform(0.04, 0.10))
    except Exception:
        pass


def is_checkout_success(url: str) -> bool:
    """Cek apakah URL adalah halaman pembayaran Cashier Pipopay / CapCut Checkout."""
    if not url or url == "about:blank":
        return False
    u = url.lower()
    return any(p in u for p in [
        "pipopay",
        "cashier",
        "order_id",
        "checkout",
        "trade_no",
        "payment",
        "pay_in",
        "cashier-va",
        "pay.",
        "byteoversea",
    ])

def is_price_zero(price_str: str) -> bool:
    """Memeriksa apakah nominal harga bernilai 0 (Free / Trial Rp 0 / $0)."""
    if not price_str:
        return False

    raw = price_str.strip().lower()

    if raw in ("free", "gratis", "free trial", "uji coba gratis", "uji coba"):
        return True

    cleaned = re.sub(r'(?:rp|idr|us\$|s\$|\$|€|£|¥)\s*', '', raw, flags=re.IGNORECASE).strip()
    main_part = cleaned.split('/')[0].strip()

    if main_part in ("0", "0.0", "0.00", "0,00", "00"):
        return True

    num_part = re.sub(r'[^0-9.,]', '', main_part).strip()
    if not num_part:
        return False

    if num_part in ("0", "0.0", "0.00", "0,00"):
        return True

    try:
        norm = re.sub(r'[.,](\d{3})', r'\1', num_part)
        val = float(norm.replace(',', '.'))
        return val == 0.0
    except Exception:
        return False

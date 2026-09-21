import asyncio
import os
import random
import re
import shutil
import subprocess
import time
from pathlib import Path
from urllib.parse import urlparse

def ensure_xvfb(display: str = ":99"):
    """Memastikan virtual framebuffer Xvfb aktif di Linux untuk mode GUI."""
    if os.name == "nt":
        return
    os.environ["DISPLAY"] = display

    disp_num = display.lstrip(":")
    lock_file = f"/tmp/.X{disp_num}-lock"
    sock_path = f"/tmp/.X11-unix/X{disp_num}"

    # 1. Cek apakah proses Xvfb benar-benar hidup
    try:
        r = subprocess.run(["pgrep", "-f", f"Xvfb.*{display}"], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            return
    except Exception:
        pass

    # 2. Jika proses tidak hidup tetapi file lock / socket masih ada (stale), hapus file stale tersebut!
    for stale_path in [lock_file, sock_path]:
        try:
            if os.path.exists(stale_path):
                os.remove(stale_path)
        except Exception:
            pass

    # 3. Jalankan Xvfb baru
    xvfb_bin = shutil.which("Xvfb") or "/usr/bin/Xvfb"
    if os.path.exists(xvfb_bin):
        try:
            subprocess.Popen(
                [xvfb_bin, display, "-screen", "0", "1280x800x24", "-nolisten", "tcp", "-ac"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                preexec_fn=os.setpgrp if hasattr(os, "setpgrp") else None,
            )
            time.sleep(1.0)
        except Exception:
            pass

def get_chrome_executable() -> str | None:
    """Mendeteksi browser Google Chrome asli yang terinstal di sistem Windows/Linux/Mac."""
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
    """Mem-parsing string proxy."""
    if not proxy_str or not isinstance(proxy_str, str):
        return None

    proxy_str = proxy_str.strip()
    if not proxy_str:
        return None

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
    """Menyuntikkan teknik anti-deteksi bot aman ke context atau page."""
    try:
        await context_or_page.add_init_script(STEALTH_JS)
    except Exception:
        pass

async def human_type(page_or_locator, text: str, clear: bool = True, delay_range: tuple[float, float] = (0.04, 0.09)):
    """Mengetik teks secara natural seperti manusia."""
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
    """Mengklik elemen secara natural dengan hover dan jeda manusiawi."""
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
            await locator.click(timeout=1000, force=True)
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

def is_dana_url(url: str) -> bool:
    """Cek apakah URL adalah gateway pembayaran DANA atau Cashier Boku."""
    if not url or url == "about:blank":
        return False
    u = url.lower()
    return any(p in u for p in [
        "dana.id",
        "m.dana.id",
        "link.dana.id",
        "boku.com",
        "boku_dana",
        "checkout",
        "cashier",
        "gateway",
        "payment"
    ])

async def solve_dana_captcha(page, notify_cb=None) -> bool:
    """Memecahkan Captcha DANA (game basket drag-and-drop) jika terdeteksi di halaman."""
    ball_sel = '.rds-drag-ball'
    basket_sel = '.rds-drag-basket'
    try:
        ball_loc = page.locator(ball_sel).first
        if await ball_loc.is_visible(timeout=3000):
            if notify_cb:
                await notify_cb("Terdeteksi Captcha DANA (Basketball)... Memecahkan...")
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
                        await notify_cb("Captcha DANA berhasil dilewati!")
                    return True
    except Exception:
        pass
    return False

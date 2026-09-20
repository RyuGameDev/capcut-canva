import logging
from typing import Callable, Awaitable
from bot_config.settings import (
    PLAN_CANVA_BUSINESS,
    PLAN_CANVA_PRO,
    MAILBACK_API_KEY,
)
from canva.services.checkout import CanvaCheckoutService
from utils.mailback import MailbackClient

logger = logging.getLogger(__name__)

class CanvaBridge:
    @staticmethod
    def auto_create_mailbox(domain: str) -> str:
        """Membuat email baru secara instan via Mailback Temp-Mail API."""
        mb = MailbackClient(api_key=MAILBACK_API_KEY)
        info = mb.create_mailbox(domain_name=domain.strip().lstrip("@"))
        addr = info.get("address")
        if not addr:
            raise Exception("Gagal mendapatkan alamat email baru dari Mailback API.")
        return addr

    @staticmethod
    def _sync_browser_settings(user_settings: dict):
        try:
            import canva.config.settings
            import os
            canva.config.settings.BLOCK_MEDIA = user_settings.get("block_media", True)
            user_proxy = user_settings.get("proxy", "").strip()
            if user_proxy:
                canva.config.settings.PROXY = user_proxy
            else:
                canva.config.settings.PROXY = os.getenv("PROXY", "").strip() or os.getenv("HTTP_PROXY", "").strip()
            user_timeout = user_settings.get("browser_timeout")
            if user_timeout:
                tout_ms = int(user_timeout) * 1000
                canva.config.settings.TIMEOUT = tout_ms
                try:
                    import canva.services.checkout
                    canva.services.checkout.TIMEOUT = tout_ms
                except Exception:
                    pass
        except Exception as e:
            logger.warning(f"Error syncing canva settings: {e}")

    @staticmethod
    def _resolve_headless(user_settings: dict) -> bool:
        hl = bool(user_settings.get("headless", True))
        if not hl:
            import os
            if os.name != "nt":
                try:
                    from utils.helpers import ensure_xvfb
                    ensure_xvfb(":99")
                except Exception:
                    pass
                os.environ["DISPLAY"] = ":99"
            return False
        return True

    @classmethod
    async def get_link(
        cls,
        email: str,
        password: str,
        user_settings: dict,
        notify_cb: Callable[[str], Awaitable[None]] | None = None,
    ) -> tuple[bool, dict, str]:
        """
        Alur [1]: GET LINK CHECKOUT ONLY Canva (Trial 30D Rp 0 / DANA)
        """
        cls._sync_browser_settings(user_settings)
        headless = cls._resolve_headless(user_settings)
        svc = CanvaCheckoutService(headless=headless)

        res = await svc.run(
            target_email=email,
            target_password=password,
            worker_id=1,
            notify_cb=notify_cb,
            autopay_dana=False,
        )

        if res.get("status") == "SUCCESS":
            return True, res.get("data", {}), ""
        return False, {}, res.get("reason", "Proses Canva Checkout Gagal")

    @classmethod
    async def get_link_and_autopay(
        cls,
        email: str,
        password: str,
        user_settings: dict,
        notify_cb: Callable[[str], Awaitable[None]] | None = None,
    ) -> tuple[bool, dict, str]:
        """
        Alur [2]: GET LINK + AUTOPAY DANA Canva (Reg -> Cashier -> DANA Nokos)
        - Jika Proxy aktif: Registrasi Canva via Proxy, namun pembayaran DANA WAJIB DIRECT (tanpa proxy) agar tidak diblokir WAF DANA.
        - Jika Proxy nonaktif: Alur biasa.
        """
        cls._sync_browser_settings(user_settings)
        headless = cls._resolve_headless(user_settings)
        svc = CanvaCheckoutService(headless=headless)

        import os
        has_proxy = bool(user_settings.get("proxy", "").strip() or os.getenv("PROXY", "").strip())

        if has_proxy:
            # Tahap 1: Dapatkan link DANA Kasir via Canva (menggunakan Proxy)
            if notify_cb:
                await notify_cb("🌐 Menjalankan registrasi Canva via Proxy...")
            res = await svc.run(
                target_email=email,
                target_password=password,
                worker_id=1,
                notify_cb=notify_cb,
                autopay_dana=False,
            )
            if res.get("status") != "SUCCESS":
                return False, {}, res.get("reason", "Proses Canva Checkout Gagal")

            cashier_url = res.get("data", {}).get("cashier_url", "")
            if not cashier_url:
                return False, {}, "Link kasir DANA tidak ditemukan dari Canva."

            # Tahap 2: Beralih ke browser DIRECT tanpa proxy khusus untuk DANA
            if notify_cb:
                await notify_cb("🇮🇩 Beralih ke koneksi DIRECT (Tanpa Proxy) khusus untuk portal pembayaran DANA...")

            dana_ok = await svc.run_autopay_only(
                cashier_url=cashier_url,
                label=f"Canva_{email}",
                worker_id=1,
                notify_cb=notify_cb,
                use_proxy=False,
            )
            if dana_ok:
                return True, res.get("data", {}), ""
            return False, {}, "Autopay DANA gagal atau timeout OTP Nokos (Koneksi Direct)"
        else:
            res = await svc.run(
                target_email=email,
                target_password=password,
                worker_id=1,
                notify_cb=notify_cb,
                autopay_dana=True,
            )
            if res.get("status") == "SUCCESS":
                return True, res.get("data", {}), ""
            return False, {}, res.get("reason", "Proses Canva Autopay Gagal")

    @classmethod
    async def autopay_only(
        cls,
        cashier_url: str,
        label: str,
        user_settings: dict,
        notify_cb: Callable[[str], Awaitable[None]] | None = None,
    ) -> tuple[bool, dict, str]:
        """
        Alur [3]: AUTOPAY DANA ONLY Canva (Lanjutkan dari Link Cashier)
        """
        cls._sync_browser_settings(user_settings)
        headless = cls._resolve_headless(user_settings)
        svc = CanvaCheckoutService(headless=headless)

        ok = await svc.run_autopay_only(
            cashier_url=cashier_url,
            label=label,
            worker_id=1,
            notify_cb=notify_cb,
        )

        if ok:
            return True, {"cashier_url": cashier_url, "label": label, "autopay": "SUCCESS"}, ""
        return False, {}, "Autopay DANA gagal atau timeout OTP Nokos"

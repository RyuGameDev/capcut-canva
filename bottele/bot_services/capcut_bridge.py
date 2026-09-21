import os
import logging
from typing import Callable, Awaitable
from bot_config.settings import (
    PLAN_TRIAL_7D,
    PLAN_TEAMS_7SEAT,
    IMAP_USER,
    IMAP_PASS,
    IMAP_SERVER,
    IMAP_PORT,
)
from services.checkout import CheckoutService

logger = logging.getLogger(__name__)

class CapcutBridge:
    @staticmethod
    def _build_imap_cfg(user_settings: dict) -> dict:
        domain = user_settings.get("mailback_domain", "ryudev.site").strip().lstrip("@")
        return {
            "IMAP_USER": IMAP_USER,
            "IMAP_PASS": IMAP_PASS,
            "IMAP_SERVER": IMAP_SERVER,
            "IMAP_PORT": IMAP_PORT,
            "NEW_EMAIL_DOMAIN": domain,
        }

    @staticmethod
    def _sync_media_settings(user_settings: dict):
        import config.settings
        config.settings.BLOCK_MEDIA = user_settings.get("block_media", True)
        config.settings.BLOCK_FONTS = user_settings.get("block_fonts", False)

        # Sinkronkan Proxy User (atau fallback ke .env)
        user_proxy = user_settings.get("proxy", "").strip()
        if user_proxy:
            config.settings.PROXY_ENV = user_proxy
        else:
            config.settings.PROXY_ENV = os.getenv("PROXY", "").strip() or os.getenv("HTTP_PROXY", "").strip()

        # Sinkronkan Timeout User jika disesuaikan
        user_timeout = user_settings.get("browser_timeout")
        if user_timeout:
            tout_ms = int(user_timeout) * 1000
            config.settings.TIMEOUT = tout_ms
            try:
                import services.checkout
                services.checkout.TIMEOUT = tout_ms
            except Exception:
                pass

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
        plan: str,
        user_settings: dict,
        notify_cb: Callable[[str], Awaitable[None]] | None = None,
        custom_alias: str | None = None,
        custom_user_email: str | None = None,
        custom_new_password: str | None = None,
        otp_prompt_cb: Callable[[str, str], Awaitable[str]] | None = None,
        skip_email_change: bool = False,
    ) -> tuple[bool, dict | str, str]:
        """
        Alur [1]: GET LINK CHECKOUT ONLY CapCut
        """
        cls._sync_media_settings(user_settings)
        headless = cls._resolve_headless(user_settings)
        seats = 7 if plan == PLAN_TEAMS_7SEAT else 1
        if skip_email_change:
            imap_cfg = None
            custom_user_email = None
        else:
            imap_cfg = None if custom_user_email else cls._build_imap_cfg(user_settings)
        custom_pwd = custom_new_password or user_settings.get("default_password", "masuk123")

        svc = CheckoutService()
        ok, res = await svc.generate(
            email=email,
            password=password,
            plan=plan,
            seats=seats,
            progress_cb=notify_cb,
            imap_cfg=imap_cfg,
            headless=headless,
            custom_alias=custom_alias,
            custom_user_email=custom_user_email,
            custom_new_password=custom_pwd,
            otp_prompt_cb=otp_prompt_cb,
        )

        if ok:
            return True, res, ""
        return False, None, str(res)

    @classmethod
    async def get_link_and_autopay(
        cls,
        email: str,
        password: str,
        plan: str,
        user_settings: dict,
        notify_cb: Callable[[str], Awaitable[None]] | None = None,
        custom_alias: str | None = None,
        custom_user_email: str | None = None,
        custom_new_password: str | None = None,
        otp_prompt_cb: Callable[[str, str], Awaitable[str]] | None = None,
        skip_email_change: bool = False,
    ) -> tuple[bool, dict | str, str]:
        """
        Alur [2]: GET LINK + AUTOPAY DANA CapCut
        """
        cls._sync_media_settings(user_settings)
        headless = cls._resolve_headless(user_settings)
        seats = 7 if plan == PLAN_TEAMS_7SEAT else 1
        if skip_email_change:
            imap_cfg = None
            custom_user_email = None
        else:
            imap_cfg = None if custom_user_email else cls._build_imap_cfg(user_settings)
        custom_pwd = custom_new_password or user_settings.get("default_password", "masuk123")

        svc = CheckoutService()
        ok, res = await svc.generate_with_autopay(
            email=email,
            password=password,
            plan=plan,
            seats=seats,
            progress_cb=notify_cb,
            imap_cfg=imap_cfg,
            headless=headless,
            custom_alias=custom_alias,
            custom_user_email=custom_user_email,
            custom_new_password=custom_pwd,
            otp_prompt_cb=otp_prompt_cb,
        )

        if ok:
            return True, res, ""
        return False, None, str(res)

    @classmethod
    async def autopay_only(
        cls,
        cashier_url: str,
        user_settings: dict,
        notify_cb: Callable[[str], Awaitable[None]] | None = None,
    ) -> tuple[bool, str, str]:
        """
        Alur [3]: AUTOPAY DANA ONLY dari Link Cashier Pipopay CapCut
        """
        cls._sync_media_settings(user_settings)
        headless = cls._resolve_headless(user_settings)
        svc = CheckoutService()

        ok, res_msg = await svc.autopay_from_cashier_link(
            cashier_url=cashier_url,
            progress_cb=notify_cb,
            headless=headless,
        )

        if ok:
            return True, res_msg, ""
        return False, "", str(res_msg)

    @classmethod
    async def link_email(
        cls,
        email: str,
        password: str,
        custom_alias: str = "",
        user_settings: dict | None = None,
        notify_cb: Callable[[str], Awaitable[None]] | None = None,
        custom_user_email: str | None = None,
        custom_new_password: str | None = None,
        otp_prompt_cb: Callable[[str, str], Awaitable[str]] | None = None,
    ) -> tuple[bool, dict | str, str]:
        """
        Alur [4]: Tautkan / Ganti Email & Reset Password CapCut
        """
        user_settings = user_settings or {}
        cls._sync_media_settings(user_settings)
        headless = cls._resolve_headless(user_settings)
        custom_pwd = custom_new_password or user_settings.get("default_password", "masuk123")
        imap_cfg = cls._build_imap_cfg(user_settings)

        svc = CheckoutService()
        ok, res = await svc.link_email_only(
            email=email,
            password=password,
            custom_alias=custom_alias,
            custom_new_password=custom_pwd,
            progress_cb=notify_cb,
            imap_cfg=imap_cfg,
            headless=headless,
            custom_user_email=custom_user_email,
            otp_prompt_cb=otp_prompt_cb,
        )

        if ok:
            return True, res, ""
        return False, None, str(res)

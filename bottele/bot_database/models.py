from datetime import datetime
from bot_config.settings import (
    DEFAULT_USER_CREDITS,
    DEFAULT_HEADLESS,
    DEFAULT_MAILBACK_DOMAIN,
    SMSCODE_API_KEY,
)

def default_user_settings() -> dict:
    return {
        "headless": DEFAULT_HEADLESS,
        "mailback_domain": DEFAULT_MAILBACK_DOMAIN,
        "default_password": "masuk123",
        "browser_timeout": 60,
        "block_media": True,
        "block_fonts": False,
        "proxy": "",
    }

def create_user_document(user_id: int, username: str | None, first_name: str | None) -> dict:
    return {
        "user_id": user_id,
        "username": username or "",
        "first_name": first_name or "",
        "credits": DEFAULT_USER_CREDITS,
        "engine": "capcut", # default engine: "capcut" atau "canva"
        "is_banned": False,
        "settings": default_user_settings(),
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
    }

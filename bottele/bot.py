import sys
import os
import asyncio
import logging
from pathlib import Path

# Setup paths (Standalone)
CURRENT_DIR = Path(__file__).parent.resolve()
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Khusus bot: browser otomatis tertutup tanpa menunggu input ENTER di terminal
os.environ["BOT_AUTO_CLOSE"] = "1"

try:
    from colorama import init as colorama_init, Fore, Style
    colorama_init(autoreset=True)
except ImportError:
    class DummyColor:
        def __getattr__(self, name):
            return ""
    Fore = Style = DummyColor()

import warnings
from telegram.warnings import PTBUserWarning
warnings.filterwarnings("ignore", category=PTBUserWarning)

from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    filters,
    ApplicationHandlerStop,
    ContextTypes,
)
from telegram.error import BadRequest, NetworkError, TimedOut, RetryAfter
from telegram.request import HTTPXRequest

from bot_config.settings import BOT_TOKEN, MONGO_URI, MONGO_DB_NAME
from bot_database.connection import ping_database
from bot_services.prompt_manager import prompt_manager
from bot_handlers import (
    start_command,
    switch_engine_callback,
    profile_callback,
    about_callback,
    nav_home_callback,
    nav_current_engine_callback,
    settings_menu_callback,
    toggle_headless_callback,
    redeem_command,
    redeem_callback,
    get_capcut_conversation_handler,
    get_canva_conversation_handler,
    get_alightmotion_conversation_handler,
    get_settings_conversation_handler,
    add_credit_command,
    set_credit_command,
    userinfo_command,
    stats_command,
    set_price_command,
    prices_command,
    create_redeem_command,
    create_redeem_callback,
    quick_redeem_callback,
    list_redeem_command,
    del_redeem_command,
    admin_panel_callback,
    lastlog_command,
)

# Logging Setup
logging.basicConfig(
    format="%(asctime)s - [%(levelname)s] - %(message)s",
    level=logging.INFO
)
# Redam spam polling httpx, httpcore, dan apscheduler
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("apscheduler").setLevel(logging.WARNING)
logging.getLogger("telegram").setLevel(logging.WARNING)

logger = logging.getLogger("BotTele")

async def global_error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Global error handler untuk menangkap exception tak terduga."""
    err = context.error
    if isinstance(err, BadRequest) and "Message is not modified" in str(err):
        return
    if isinstance(err, (NetworkError, TimedOut, RetryAfter)):
        logger.warning(f"Koneksi Telegram transient glitch ({err.__class__.__name__}): {err}. Polling akan berlanjut otomatis.")
        return
    logger.error("Exception saat memproses update:", exc_info=err)

async def prompt_response_interceptor(update, context: ContextTypes.DEFAULT_TYPE):
    """
    Interceptor di handler priority group=-1.
    Menangkap balasan teks user jika user sedang ditunggu input manualnya (OTP atau link reset)
    oleh proses browser yang sedang aktif.
    """
    if not update.effective_user or not update.message or not update.message.text:
        return
    user_id = update.effective_user.id
    if prompt_manager.has_pending(user_id):
        text = update.message.text.strip()
        handled = prompt_manager.resolve_prompt(user_id, text)
        if handled:
            await update.message.reply_text(
                "📥 *Input berhasil diterima!* Melanjutkan otomatisasi di browser...",
                parse_mode="Markdown"
            )
            raise ApplicationHandlerStop()

def print_banner():
    print(f"\n{Fore.CYAN}{Style.BRIGHT}" + "═" * 70)
    print("  CAPCUT, CANVA & ALIGHT MOTION SUITE • TELEGRAM BOT EDITION")
    print("  Developer: ryudev (ryujin) | Multi-Engine Stealth & Pure REST API")
    print("═" * 70 + Style.RESET_ALL)
    print(f"{Fore.GREEN}[✓] Engine Ready: CapCut, Canva & Alight Motion Pro (Pure REST API){Style.RESET_ALL}")
    print(f"{Fore.GREEN}[✓] Credit System: Dynamic Pricing & Redeem Codes{Style.RESET_ALL}")
    print(f"{Fore.GREEN}[✓] Auto-Refund: Aktif 100% jika eksekusi gagal{Style.RESET_ALL}")
    print(f"{Fore.CYAN}[i] MongoDB URI: {MONGO_URI} (DB: {MONGO_DB_NAME}){Style.RESET_ALL}\n")

def main():
    print_banner()

    if not BOT_TOKEN or "YOUR_TELEGRAM_BOT_TOKEN" in BOT_TOKEN:
        print(f"{Fore.RED}[!] ERROR: BOT_TOKEN belum diisi di bottele/.env!{Style.RESET_ALL}")
        print(f"{Fore.YELLOW}[i] Silakan buka file bottele/.env lalu masukkan token bot dari @BotFather.{Style.RESET_ALL}\n")
        sys.exit(1)

    # Test MongoDB Connection
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    db_ok = loop.run_until_complete(ping_database())
    if not db_ok:
        print(f"{Fore.YELLOW}[!] PERINGATAN: Tidak dapat terhubung ke MongoDB ({MONGO_URI}).{Style.RESET_ALL}")
        print(f"{Fore.YELLOW}[i] Pastikan MongoDB lokal sudah berjalan atau periksa MONGO_URI di .env.{Style.RESET_ALL}\n")
    else:
        print(f"{Fore.GREEN}[✓] Database MongoDB terhubung dengan sukses!{Style.RESET_ALL}\n")

    # Inisialisasi Bot Application dengan timeout koneksi yang tahan banting & concurrent updates
    request_cfg = HTTPXRequest(
        connection_pool_size=20,
        connect_timeout=30.0,
        read_timeout=30.0,
        write_timeout=30.0,
        pool_timeout=30.0,
    )
    app = (
        ApplicationBuilder()
        .token(BOT_TOKEN)
        .request(request_cfg)
        .concurrent_updates(True)
        .build()
    )

    # 0. Prompt Interceptor (Priority group=-1 agar dieksekusi sebelum handler percakapan lainnya)
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, prompt_response_interceptor),
        group=-1
    )

    # 1. Conversation Handlers (Harus didaftarkan sebelum command umum)
    app.add_handler(get_capcut_conversation_handler())
    app.add_handler(get_canva_conversation_handler())
    app.add_handler(get_alightmotion_conversation_handler())
    app.add_handler(get_settings_conversation_handler())


    # 2. Command Handlers Pengguna
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("profile", profile_callback))
    app.add_handler(CommandHandler("settings", settings_menu_callback))
    app.add_handler(CommandHandler("about", about_callback))
    app.add_handler(CommandHandler("redeem", redeem_command))
    app.add_handler(CommandHandler("prices", prices_command))

    # 3. Admin Command Handlers (Khusus Chat ID Admin)
    app.add_handler(CommandHandler("admin", admin_panel_callback))
    app.add_handler(CommandHandler("setprice", set_price_command))
    app.add_handler(CommandHandler("createredeem", create_redeem_command))
    app.add_handler(CommandHandler("listredeem", list_redeem_command))
    app.add_handler(CommandHandler("delredeem", del_redeem_command))
    app.add_handler(CommandHandler("addcredit", add_credit_command))
    app.add_handler(CommandHandler("setcredit", set_credit_command))
    app.add_handler(CommandHandler("userinfo", userinfo_command))
    app.add_handler(CommandHandler("stats", stats_command))
    app.add_handler(CommandHandler("lastlog", lastlog_command))

    # 4. Callback Query Handlers
    app.add_handler(CallbackQueryHandler(switch_engine_callback, pattern=r"^engine:"))
    app.add_handler(CallbackQueryHandler(profile_callback, pattern=r"^user:profile$"))
    app.add_handler(CallbackQueryHandler(settings_menu_callback, pattern=r"^user:settings$"))
    app.add_handler(CallbackQueryHandler(redeem_callback, pattern=r"^user:redeem$"))
    app.add_handler(CallbackQueryHandler(about_callback, pattern=r"^common:about$"))
    app.add_handler(CallbackQueryHandler(nav_home_callback, pattern=r"^nav:home$"))
    app.add_handler(CallbackQueryHandler(nav_current_engine_callback, pattern=r"^nav:current_engine$"))
    app.add_handler(CallbackQueryHandler(toggle_headless_callback, pattern=r"^set_toggle:headless$"))

    # Admin Callback Handlers
    app.add_handler(CallbackQueryHandler(admin_panel_callback, pattern=r"^admin:panel$"))
    app.add_handler(CallbackQueryHandler(prices_command, pattern=r"^admin:prices$"))
    app.add_handler(CallbackQueryHandler(create_redeem_callback, pattern=r"^admin:createredeem$"))
    app.add_handler(CallbackQueryHandler(quick_redeem_callback, pattern=r"^admin:quickredeem:"))
    app.add_handler(CallbackQueryHandler(list_redeem_command, pattern=r"^admin:listredeem$"))
    app.add_handler(CallbackQueryHandler(stats_command, pattern=r"^admin:stats$"))

    # Global Error Handler
    app.add_error_handler(global_error_handler)

    print(f"{Fore.GREEN}{Style.BRIGHT}[✓] Bot Telegram sedang berjalan (Polling Mode)...{Style.RESET_ALL}")
    print(f"{Fore.LIGHTBLACK_EX}Tekan Ctrl+C untuk menghentikan bot.\n{Style.RESET_ALL}")

    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()

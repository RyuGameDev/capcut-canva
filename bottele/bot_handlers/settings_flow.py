import logging
from telegram import Update
from telegram.ext import (
    ContextTypes,
    ConversationHandler,
    CallbackQueryHandler,
    MessageHandler,
    filters,
)
from bot_database import repo
from bot_utils.keyboards import get_settings_keyboard, get_cancel_keyboard

logger = logging.getLogger(__name__)

WAITING_SETTING_VALUE = 1

async def settings_menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Menampilkan dashboard Pengaturan Mandiri Pengguna."""
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    settings = await repo.get_user_settings(user_id)

    text = (
        "⚙️ *PENGATURAN ENGINE & PREFERENSI SAYA*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "Anda dapat menyesuaikan preferensi eksekusi browser dan layanan OTP/Nokos sesuai kebutuhan Anda sendiri:\n\n"
        "• *Headless Mode:* Sembunyikan atau tampilkan jendela Chrome.\n"
        "• *Proxy Browser:* Rute browser via HTTP/SOCKS5 kustom.\n"
        "• *Domain Catch-All:* Domain email Mailback Temp-Mail (@ryudev.site).\n"
        "• *Password Default:* Password yang diatur saat akun Canva/CapCut dibuat.\n"
        "• *Browser Timeout:* Waktu tunggu maksimal Playwright."
    )
    await query.edit_message_text(text=text, reply_markup=get_settings_keyboard(settings), parse_mode="Markdown")

async def toggle_headless_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    settings = await repo.get_user_settings(user_id)
    new_val = not settings.get("headless", True)
    await repo.update_user_setting(user_id, "headless", new_val)

    settings["headless"] = new_val
    status_text = "ON (Tersembunyi)" if new_val else "OFF (Tampil GUI)"
    await query.answer(f"🖥️ Headless Mode diubah: {status_text}")
    await query.edit_message_reply_markup(reply_markup=get_settings_keyboard(settings))

async def prompt_setting_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Memicu prompt input untuk setting tertentu."""
    query = update.callback_query
    await query.answer()

    target = query.data.split(":")[1] # proxy / domain / pwd / timeout
    context.user_data["setting_target"] = target

    prompts = {
        "proxy": (
            "🌐 *Masukkan Proxy Browser Anda:*\n\n"
            "Format yang didukung:\n"
            "• `host:port:username:password`\n"
            "• `http://username:password@host:port`\n"
            "• `socks5://127.0.0.1:1080`\n"
            "• `host:port`\n\n"
            "*(Kirim `clear` jika ingin menonaktifkan proxy dan menggunakan koneksi langsung/default sistem)*"
        ),
        "domain": "📧 *Masukkan Domain Catch-All Mailback Baru:*\n(Contoh: `ryudev.site` atau domain kustom Anda)",
        "pwd": "🔒 *Masukkan Password Default Baru:*",
        "timeout": "⏱️ *Masukkan Browser Timeout (dalam Detik):*\n(Contoh: `60`, `90`, atau `120`)",
    }

    msg = prompts.get(target, "Silakan kirimkan nilai baru:")
    await query.edit_message_text(msg, reply_markup=get_cancel_keyboard(), parse_mode="Markdown")
    return WAITING_SETTING_VALUE

async def receive_setting_value(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Menerima dan menyimpan nilai setting baru ke MongoDB."""
    user_id = update.effective_user.id
    text = update.message.text.strip()
    target = context.user_data.get("setting_target")

    if target == "proxy":
        if text.lower() == "clear":
            await repo.update_user_setting(user_id, "proxy", "")
            confirm = "✅ Proxy browser dinonaktifkan (Direct Connection)."
        else:
            from utils.helpers import parse_proxy
            parsed = parse_proxy(text)
            if parsed and parsed.get("server"):
                await repo.update_user_setting(user_id, "proxy", text)
                confirm = f"✅ Proxy browser berhasil disimpan: `{parsed.get('server')}`"
            else:
                confirm = "⚠️ Format proxy tidak valid! Contoh format: `host:port:user:pass` atau `http://user:pass@host:port`"
    elif target == "domain":
        clean_domain = text.lstrip("@").strip()
        await repo.update_user_setting(user_id, "mailback_domain", clean_domain)
        confirm = f"✅ Domain Catch-All diubah menjadi `@{clean_domain}`."
    elif target == "pwd":
        await repo.update_user_setting(user_id, "default_password", text)
        confirm = f"✅ Password default diubah menjadi `{text}`."
    elif target == "timeout":
        try:
            val_sec = max(10, min(300, int(text)))
            await repo.update_user_setting(user_id, "browser_timeout", val_sec)
            confirm = f"✅ Timeout browser diubah menjadi `{val_sec}` detik."
        except ValueError:
            confirm = "⚠️ Nilai timeout harus berupa angka (detik)!"
    else:
        confirm = "Pengaturan diperbarui."

    settings = await repo.get_user_settings(user_id)
    await update.message.reply_text(
        f"{confirm}\n\n⚙️ *Pengaturan Terbaru:*",
        reply_markup=get_settings_keyboard(settings),
        parse_mode="Markdown"
    )
    return ConversationHandler.END

async def cancel_setting_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    settings = await repo.get_user_settings(user_id)
    await query.edit_message_text(
        "⚙️ *Pengaturan Saya:*",
        reply_markup=get_settings_keyboard(settings),
        parse_mode="Markdown"
    )
    return ConversationHandler.END

def get_settings_conversation_handler() -> ConversationHandler:
    return ConversationHandler(
        entry_points=[
            CallbackQueryHandler(prompt_setting_callback, pattern=r"^set_prompt:"),
        ],
        states={
            WAITING_SETTING_VALUE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receive_setting_value),
            ],
        },
        fallbacks=[
            CallbackQueryHandler(cancel_setting_callback, pattern=r"^nav:cancel$"),
        ],
        per_chat=True,
    )

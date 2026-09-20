import logging
from telegram import Update
from telegram.error import BadRequest
from telegram.ext import ContextTypes
from bot_database import repo
from bot_utils.keyboards import (
    get_engine_keyboard,
    get_capcut_menu_keyboard,
    get_canva_menu_keyboard,
    get_alightmotion_menu_keyboard,
)
from bot_utils.formatters import (
    format_banner_text,
    format_capcut_header,
    format_canva_header,
    format_alightmotion_header,
    format_profile_card,
)

from bot_config.settings import ADMIN_IDS

logger = logging.getLogger(__name__)

def is_admin(user_id: int) -> bool:
    return (not ADMIN_IDS) or (user_id in ADMIN_IDS)

async def safe_edit_message(query, text: str, reply_markup=None, parse_mode: str = "Markdown"):
    """Helper untuk edit pesan dengan proteksi BadRequest 'Message is not modified'."""
    try:
        await query.edit_message_text(text=text, reply_markup=reply_markup, parse_mode=parse_mode)
    except BadRequest as e:
        if "Message is not modified" in str(e):
            pass
        else:
            raise

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler /start: Registrasi user & tampilkan pilihan engine awal."""
    user = update.effective_user
    db_user = await repo.get_or_create_user(
        user_id=user.id,
        username=user.username,
        first_name=user.first_name,
    )

    admin_status = is_admin(user.id)
    text = format_banner_text()
    if update.callback_query:
        await update.callback_query.answer()
        await safe_edit_message(
            update.callback_query,
            text=text,
            reply_markup=get_engine_keyboard(is_admin=admin_status),
            parse_mode="Markdown",
        )
    else:
        await update.message.reply_text(
            text=text,
            reply_markup=get_engine_keyboard(is_admin=admin_status),
            parse_mode="Markdown",
        )

async def switch_engine_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler pemilihan engine: CapCut vs Canva vs Alight Motion."""
    query = update.callback_query
    await query.answer()

    data = query.data
    user_id = query.from_user.id
    if data == "engine:capcut":
        target_engine = "capcut"
    elif data == "engine:canva":
        target_engine = "canva"
    elif data == "engine:alightmotion":
        target_engine = "alightmotion"
    else:
        target_engine = "capcut"

    await repo.set_user_engine(user_id, target_engine)
    credits = await repo.get_user_credits(user_id)
    settings = await repo.get_user_settings(user_id)
    pricing = await repo.get_pricing_config()

    if target_engine == "capcut":
        text = format_capcut_header(credits, settings)
        keyboard = get_capcut_menu_keyboard(pricing=pricing)
    elif target_engine == "canva":
        text = format_canva_header(credits, settings)
        keyboard = get_canva_menu_keyboard(pricing=pricing)
    else:
        text = format_alightmotion_header(credits, settings)
        keyboard = get_alightmotion_menu_keyboard(pricing=pricing)

    await safe_edit_message(query, text=text, reply_markup=keyboard, parse_mode="Markdown")

async def profile_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Menampilkan profil dan saldo token pengguna."""
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    user = await repo.get_user(user_id)
    if not user:
        user = await repo.get_or_create_user(user_id, query.from_user.username, query.from_user.first_name)

    text = format_profile_card(user)
    keyboard = get_engine_keyboard()
    await safe_edit_message(query, text=text, reply_markup=keyboard, parse_mode="Markdown")

async def about_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Menampilkan informasi script dan spesifikasi developer ryudev."""
    query = update.callback_query
    await query.answer()

    about_text = (
        "👑 *INFORMASI DEVELOPER & ENGINE SPESIFIKASI*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📛 *Nama Proyek:* `CapCut, Canva & Alight Motion Suite (Telegram Edition)`\n"
        "👨‍💻 *Developer:* `ryudev (ryujin)`\n"
        "🛡️ *Ownership:* `ryudev`\n"
        "⚡ *Versi Rilis:* `3.3.0 (Multi-Engine Bot Edition)`\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🚀 *Fitur Unggulan Engine:*\n"
        "• Google Chrome Native Stealth Automation (CapCut & Canva)\n"
        "• 100% Pure REST API Multi-Threaded Engine (Alight Motion Pro)\n"
        "• Anti-Detection Bypass Cloudflare & Zero-Captcha DANA\n"
        "• Integrasi Mailback Temp-Mail API (@ryudev.site)\n"
        "• Sistem Proteksi Token: Auto-Refund Seketika Jika Gagal!\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
    )
    keyboard = get_engine_keyboard()
    await safe_edit_message(query, text=about_text, reply_markup=keyboard, parse_mode="Markdown")

async def nav_home_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Kembali ke menu pemilihan engine utama."""
    query = update.callback_query
    await query.answer()
    text = format_banner_text()
    await safe_edit_message(query, text=text, reply_markup=get_engine_keyboard(), parse_mode="Markdown")

async def nav_current_engine_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Kembali ke engine yang sedang aktif."""
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    engine = await repo.get_user_engine(user_id)
    credits = await repo.get_user_credits(user_id)
    settings = await repo.get_user_settings(user_id)

    pricing = await repo.get_pricing_config()
    if engine == "capcut":
        text = format_capcut_header(credits, settings)
        kb = get_capcut_menu_keyboard(pricing=pricing)
    elif engine == "canva":
        text = format_canva_header(credits, settings)
        kb = get_canva_menu_keyboard(pricing=pricing)
    else:
        text = format_alightmotion_header(credits, settings)
        kb = get_alightmotion_menu_keyboard(pricing=pricing)

    await safe_edit_message(query, text=text, reply_markup=kb, parse_mode="Markdown")


async def redeem_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """User command: /redeem <code>"""
    user = update.effective_user
    args = context.args
    if not args:
        await update.message.reply_text(
            "📌 *Penggunaan:* `/redeem <kode_voucher>`\n"
            "Contoh: `/redeem RYU-A1B2-C3D4`",
            parse_mode="Markdown"
        )
        return

    code = args[0].strip()
    ok, gained, msg = await repo.redeem_voucher(user.id, code)
    if ok:
        cur_bal = await repo.get_user_credits(user.id)
        card = (
            "🎉 *KLAIM VOUCHER BERHASIL!* 🎁\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"🔑 *Kode:* `{code.upper()}`\n"
            f"💰 *Tambahan Token:* `+{gained} Token`\n"
            f"💳 *Saldo Anda Sekarang:* `{cur_bal} Token`\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "✨ _Token sudah masuk dan siap digunakan._"
        )
        await update.message.reply_text(card, parse_mode="Markdown")
    else:
        await update.message.reply_text(f"❌ *GAGAL KLAIM:*\n{msg}", parse_mode="Markdown")

async def redeem_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Callback saat tombol Redeem Voucher ditekan."""
    query = update.callback_query
    await query.answer()
    msg = (
        "🎁 *KLAIM KODE VOUCHER / REDEEM TOKEN*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "Silakan ketik perintah berikut langsung di chat bot ini:\n\n"
        "📌 *Format:* `/redeem <KODE>`\n"
        "💡 *Contoh:* `/redeem RYU-ABCD-1234`\n\n"
        "Token akan langsung masuk seketika ke saldo Anda!"
    )
    from bot_utils.keyboards import get_cancel_keyboard
    await query.message.reply_text(msg, parse_mode="Markdown")


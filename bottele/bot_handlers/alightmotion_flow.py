import io
import math
import logging
import re
from telegram import Update, InputFile
from telegram.ext import (
    ContextTypes,
    ConversationHandler,
    CallbackQueryHandler,
    MessageHandler,
    filters,
)

from bot_config.settings import (
    RATE_AM_PER_TOKEN,
    COST_AM_MANUAL,
    DEFAULT_MAILBACK_DOMAIN,
)
from bot_database import repo
from bot_services.runner_bridge import RunnerBridge
from bot_services.alightmotion_bridge import AlightMotionBridge
from bot_utils.keyboards import (
    get_alightmotion_menu_keyboard,
    get_alightmotion_mass_presets_keyboard,
    get_cancel_keyboard,
)
from bot_utils.formatters import (
    format_alightmotion_header,
    format_am_success_card,
    format_am_mass_card,
)

logger = logging.getLogger(__name__)

MASS_INPUT_COUNT, MANUAL_INPUT_EMAIL, MANUAL_INPUT_LINK = range(3)

# -----------------------------------------------------------------------------
# ALUR 1: AUTO MASS GENERATE
# -----------------------------------------------------------------------------
async def am_mass_start_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Entry point saat user memilih menu Auto Mass Generate."""
    query = update.callback_query
    await query.answer()

    pricing = await repo.get_pricing_config()
    rate = pricing.get("alightmotion", {}).get("rate_per_token", RATE_AM_PER_TOKEN)
    context.user_data["rate_per_token"] = rate

    text = (
        "⚡ *ALIGHT MOTION PRO: AUTO MASS GENERATE*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"💎 *Rasio Tarif:* `1 Token = {rate} Akun Pro 1 Tahun`\n"
        "⚡ *Engine:* `100% Pure REST API (Super Fast & Light)`\n\n"
        "Pilih preset jumlah akun di bawah ini atau ketik jumlah custom:"
    )
    await query.edit_message_text(text, reply_markup=get_alightmotion_mass_presets_keyboard(), parse_mode="Markdown")
    return MASS_INPUT_COUNT

async def am_mass_preset_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler saat user memilih salah satu tombol preset (10, 20, 30, 50) atau Custom."""
    query = update.callback_query
    await query.answer()

    data = query.data
    val = data.split(":")[-1]

    if val == "custom":
        await query.edit_message_text(
            "✍️ *INPUT JUMLAH KUSTOM AKUN AM PRO*\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "Ketik angka jumlah akun yang ingin Anda buat (contoh: `10`, `25`, `50`, `100`):\n\n"
            "💡 _Tagihan token akan dihitung otomatis sesuai jumlah akun._",
            reply_markup=get_cancel_keyboard(),
            parse_mode="Markdown"
        )
        return MASS_INPUT_COUNT

    try:
        count = int(val)
    except ValueError:
        count = 10

    return await execute_mass_am(update, context, count, is_callback=True)

async def am_mass_input_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler input teks manual untuk jumlah akun mass generate."""
    text = update.message.text.strip()
    if not text.isdigit():
        await update.message.reply_text(
            "⚠️ Harap masukkan angka yang valid (contoh: `10`, `20`, `50`):",
            reply_markup=get_cancel_keyboard(),
            parse_mode="Markdown"
        )
        return MASS_INPUT_COUNT

    count = int(text)
    if count <= 0:
        await update.message.reply_text("⚠️ Jumlah akun minimal 1:", reply_markup=get_cancel_keyboard())
        return MASS_INPUT_COUNT

    if count > 200:
        await update.message.reply_text("⚠️ Maksimal 200 akun per satu kali permintaan:", reply_markup=get_cancel_keyboard())
        return MASS_INPUT_COUNT

    return await execute_mass_am(update, context, count, is_callback=False)

async def execute_mass_am(update: Update, context: ContextTypes.DEFAULT_TYPE, count: int, is_callback: bool):
    """Melakukan kalkulasi token, pre-check saldo, dan eksekusi mass generate."""
    user = update.effective_user
    user_id = user.id

    pricing = await repo.get_pricing_config()
    rate = pricing.get("alightmotion", {}).get("rate_per_token", RATE_AM_PER_TOKEN)
    if rate <= 0:
        rate = 10

    # Perhitungan tagihan token: ceil(count / rate)
    cost = max(1, math.ceil(count / rate))

    credits = await repo.get_user_credits(user_id)
    if credits < cost:
        err_msg = (
            "❌ *SALDO TOKEN TIDAK CUKUP!*\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📦 *Permintaan:* `{count} Akun AM Pro`\n"
            f"💎 *Biaya Token:* `{cost} Token` (Rasio: 1 Token = {rate} Akun)\n"
            f"💳 *Saldo Anda Saat Ini:* `{credits} Token`\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "ℹ️ _Silakan klaim kode voucher (/redeem) atau hubungi admin untuk isi ulang saldo._"
        )
        if is_callback:
            await update.callback_query.edit_message_text(err_msg, reply_markup=get_alightmotion_menu_keyboard(pricing), parse_mode="Markdown")
        else:
            await update.message.reply_text(err_msg, reply_markup=get_alightmotion_menu_keyboard(pricing), parse_mode="Markdown")
        return ConversationHandler.END

    user_settings = await repo.get_user_settings(user_id)
    domain = user_settings.get("mailback_domain", DEFAULT_MAILBACK_DOMAIN)

    start_text = (
        f"⏳ *MEMULAI MASS GENERATE {count} AKUN AM PRO...*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"💎 *Hold Token:* `{cost} Token`\n"
        f"📧 *Domain:* `@{domain}`\n"
        f"🚀 *Engine:* `Pure REST API (Parallel Workers)`\n\n"
        "_Sedang membuat mailbox & aktivasi magic link Alight Creative..._"
    )
    if is_callback:
        status_msg = await update.callback_query.edit_message_text(start_text, parse_mode="Markdown")
    else:
        status_msg = await update.message.reply_text(start_text, parse_mode="Markdown")

    async def executor(notify_cb):
        # Concurrency disesuaikan dengan skala batch
        concurrency = 5 if count <= 20 else 8
        ok, res_data, err = await AlightMotionBridge.generate_mass_accounts(
            count=count,
            concurrency=concurrency,
            domain=domain,
            notify_cb=notify_cb
        )
        return ok, res_data, err

    task_name = f"AM Pro Mass ({count} Akun)"
    ok, res_data, err = await RunnerBridge.execute_task_with_refund(
        user_id=user_id,
        engine="alightmotion",
        task_name=task_name,
        task_type="MASS_AUTO",
        cost=cost,
        status_message=status_msg,
        executor_fn=executor,
        details={"count": count, "domain": domain}
    )

    if ok and isinstance(res_data, dict):
        succ_list = res_data.get("success_list", [])
        fail_list = res_data.get("failed_list", [])
        succ_cnt = len(succ_list)
        fail_cnt = len(fail_list)

        card = format_am_mass_card(
            total_requested=count,
            success_count=succ_cnt,
            failed_count=fail_cnt,
            cost_charged=cost,
            success_list=succ_list,
        )
        await status_msg.edit_text(card, reply_markup=get_alightmotion_menu_keyboard(pricing), parse_mode="Markdown")

        # Jika akun banyak (> 5), kirimkan juga file .txt lampiran agar praktis di-download
        if succ_cnt > 5:
            try:
                lines = [item.get("quick_format", "") for item in succ_list if item.get("quick_format")]
                file_content = "\n".join(lines).encode("utf-8")
                bio = io.BytesIO(file_content)
                bio.name = f"alightmotion_{succ_cnt}_accounts.txt"
                await status_msg.reply_document(
                    document=InputFile(bio, filename=bio.name),
                    caption=f"📁 *Lampiran File:* `{succ_cnt} Akun Alight Motion Pro (Format: email|tempmail)`",
                    parse_mode="Markdown"
                )
            except Exception as e:
                logger.warning(f"Gagal mengirim lampiran file txt: {e}")

    return ConversationHandler.END

# -----------------------------------------------------------------------------
# ALUR 2: MANUAL VERIFIKASI EMAIL
# -----------------------------------------------------------------------------
async def am_manual_start_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Entry point saat user memilih menu Verifikasi Manual."""
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    pricing = await repo.get_pricing_config()
    cost = pricing.get("alightmotion", {}).get("manual", COST_AM_MANUAL)
    context.user_data["cost"] = cost

    credits = await repo.get_user_credits(user_id)
    if credits < cost:
        await query.edit_message_text(
            f"❌ *SALDO TOKEN TIDAK CUKUP!*\n\n"
            f"Biaya verifikasi manual: `{cost} Token`\n"
            f"Saldo Anda: `{credits} Token`",
            reply_markup=get_alightmotion_menu_keyboard(pricing),
            parse_mode="Markdown"
        )
        return ConversationHandler.END

    text = (
        f"✍️ *ALIGHT MOTION: VERIFIKASI MANUAL (Biaya: {cost} Token)*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "Gunakan fitur ini untuk mengaktifkan Pro 1 Tahun pada **email Anda sendiri** (Gmail, Yahoo, TempMail, dll).\n\n"
        "Kirimkan alamat email target Anda sekarang:"
    )
    await query.edit_message_text(text, reply_markup=get_cancel_keyboard(), parse_mode="Markdown")
    return MANUAL_INPUT_EMAIL

async def am_manual_email_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Menerima input email pribadi user, lalu mengirimkan Magic Link."""
    email = update.message.text.strip()
    if "@" not in email or "." not in email:
        await update.message.reply_text(
            "⚠️ Format email tidak valid! Harap masukkan email yang benar (contoh: `nama@gmail.com`):",
            reply_markup=get_cancel_keyboard(),
            parse_mode="Markdown"
        )
        return MANUAL_INPUT_EMAIL

    context.user_data["target_email"] = email
    status_msg = await update.message.reply_text(f"⏳ *Mengirim Magic Link aktivasi ke `{email}`...*", parse_mode="Markdown")

    ok, msg = await AlightMotionBridge.send_manual_magic_link(email)
    if not ok:
        await status_msg.edit_text(f"❌ *GAGAL MENGIRIM LINK:*\n{msg}", reply_markup=get_cancel_keyboard(), parse_mode="Markdown")
        return MANUAL_INPUT_EMAIL

    reply_text = (
        f"✉️ *MAGIC LINK BERHASIL DIKIRIM KE `{email}`!*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "1. Buka kotak masuk (Inbox atau Spam) email Anda.\n"
        "2. Cari email dari **Alight Creative**.\n"
        "3. Salin/Copy link aktivasi di dalam email (format: `https://alightcreative.com/...` atau `https://alight-creative.firebaseapp.com/...`).\n\n"
        "👉 *Kirimkan / Paste link tersebut ke chat ini sekarang:*"
    )
    await status_msg.edit_text(reply_text, reply_markup=get_cancel_keyboard(), parse_mode="Markdown")
    return MANUAL_INPUT_LINK

async def am_manual_link_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Menerima input Magic Link, lalu memverifikasi Pro."""
    text = update.message.text.strip()
    match = re.search(r'https?://[^\s"\'<>]+', text)
    if not match:
        await update.message.reply_text(
            "⚠️ Link aktivasi tidak valid! Harap kirimkan URL lengkap dari email Alight Creative:",
            reply_markup=get_cancel_keyboard()
        )
        return MANUAL_INPUT_LINK

    magic_link = match.group(0)
    email = context.user_data.get("target_email", "")
    cost = context.user_data.get("cost", COST_AM_MANUAL)
    user_id = update.effective_user.id

    status_msg = await update.message.reply_text("⏳ *Memverifikasi Magic Link Alight Motion Pro...*", parse_mode="Markdown")

    async def executor(notify_cb):
        ok, res_data, err = await AlightMotionBridge.verify_manual_magic_link(
            email=email,
            magic_link=magic_link,
            notify_cb=notify_cb
        )
        return ok, res_data, err

    pricing = await repo.get_pricing_config()
    ok, res_data, err = await RunnerBridge.execute_task_with_refund(
        user_id=user_id,
        engine="alightmotion",
        task_name="AM Pro Manual Verif",
        task_type="MANUAL_VERIF",
        cost=cost,
        status_message=status_msg,
        executor_fn=executor,
        details={"email": email}
    )

    if ok:
        card = format_am_success_card(
            email=email,
            tempmail_url="",
            verif_data=res_data,
            is_manual=True
        )
        await status_msg.edit_text(card, reply_markup=get_alightmotion_menu_keyboard(pricing), parse_mode="Markdown")

    return ConversationHandler.END

# -----------------------------------------------------------------------------
# CANCEL HANDLER
# -----------------------------------------------------------------------------
async def am_cancel_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer("Operasi dibatalkan.")
    user_id = query.from_user.id
    credits = await repo.get_user_credits(user_id)
    settings = await repo.get_user_settings(user_id)
    pricing = await repo.get_pricing_config()

    await query.edit_message_text(
        format_alightmotion_header(credits, settings),
        reply_markup=get_alightmotion_menu_keyboard(pricing),
        parse_mode="Markdown"
    )
    return ConversationHandler.END

def get_alightmotion_conversation_handler() -> ConversationHandler:
    return ConversationHandler(
        entry_points=[
            CallbackQueryHandler(am_mass_start_callback, pattern=r"^alightmotion:mass_start$"),
            CallbackQueryHandler(am_manual_start_callback, pattern=r"^alightmotion:manual_start$"),
        ],
        states={
            MASS_INPUT_COUNT: [
                CallbackQueryHandler(am_mass_preset_callback, pattern=r"^am_preset:"),
                MessageHandler(filters.TEXT & ~filters.COMMAND, am_mass_input_message),
            ],
            MANUAL_INPUT_EMAIL: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, am_manual_email_input),
            ],
            MANUAL_INPUT_LINK: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, am_manual_link_input),
            ],
        },
        fallbacks=[
            CallbackQueryHandler(am_cancel_callback, pattern=r"^nav:cancel$"),
        ],
        per_chat=True,
    )

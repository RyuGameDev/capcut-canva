import logging
import re
from telegram import Update
from telegram.ext import (
    ContextTypes,
    ConversationHandler,
    CallbackQueryHandler,
    MessageHandler,
    filters,
)

from bot_config.settings import (
    COST_GETLINK,
    COST_PAY,
    COST_GETLINK_PAY,
    PLAN_TRIAL_7D,
    PLAN_TEAMS_7SEAT,
)
from bot_database import repo
from bot_services.runner_bridge import RunnerBridge
from bot_services.capcut_bridge import CapcutBridge
from bot_services.prompt_manager import prompt_manager
from bot_utils.keyboards import (
    get_capcut_plan_keyboard,
    get_capcut_menu_keyboard,
    get_cancel_keyboard,
    get_capcut_email_choice_keyboard,
    get_capcut_link_confirm_keyboard,
)
from bot_utils.formatters import (
    format_success_card,
    format_capcut_header,
)

logger = logging.getLogger(__name__)

# Conversation States
PLAN_SELECT, INPUT_ACCOUNT, CONFIRM_LINK, EMAIL_CHOICE, INPUT_CUSTOM_EMAIL, INPUT_CASHIER, INPUT_LINK_EMAIL = range(7)

async def capcut_getlink_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Mulai alur [1] GET LINK CHECKOUT ONLY CapCut."""
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    pricing = await repo.get_pricing_config()
    cost = pricing.get("capcut", {}).get("getlink", COST_GETLINK)

    credits = await repo.get_user_credits(user_id)
    if credits < cost:
        await query.edit_message_text(
            f"❌ *SALDO TOKEN TIDAK CUKUP!*\n\n"
            f"Biaya alur ini: `{cost} Token`\n"
            f"Saldo Anda: `{credits} Token`\n\n"
            f"_Silakan hubungi Admin untuk top up saldo._",
            reply_markup=get_capcut_menu_keyboard(pricing),
            parse_mode="Markdown"
        )
        return ConversationHandler.END

    context.user_data["action"] = "getlink"
    context.user_data["cost"] = cost

    await query.edit_message_text(
        f"🎬 *CAPCUT: [1] GET LINK CHECKOUT ONLY (Biaya: {cost} Token)*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "Silakan pilih jenis Plan CapCut yang ingin Anda proses:\n\n"
        "1️⃣ *Trial 7D:* CapCut Pro Uji Coba 7 Hari (Wajib Rp 0 / Elig)\n"
        "2️⃣ *Teams 7 Seat:* CapCut Tim Pro (7 Anggota)",
        reply_markup=get_capcut_plan_keyboard(),
        parse_mode="Markdown"
    )
    return PLAN_SELECT

async def capcut_getlink_pay_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Mulai alur [2] GET LINK + AUTOPAY DANA CapCut."""
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    pricing = await repo.get_pricing_config()
    cost = pricing.get("capcut", {}).get("getlink_pay", COST_GETLINK_PAY)

    credits = await repo.get_user_credits(user_id)
    if credits < cost:
        await query.edit_message_text(
            f"❌ *SALDO TOKEN TIDAK CUKUP!*\n\n"
            f"Biaya alur ini: `{cost} Token`\n"
            f"Saldo Anda: `{credits} Token`\n\n"
            f"_Silakan hubungi Admin untuk top up saldo._",
            reply_markup=get_capcut_menu_keyboard(pricing),
            parse_mode="Markdown"
        )
        return ConversationHandler.END

    context.user_data["action"] = "getlink_pay"
    context.user_data["cost"] = cost

    await query.edit_message_text(
        f"🚀 *CAPCUT: [2] GET LINK + AUTOPAY DANA (Biaya: {cost} Token)*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "Alur: Google Login ➔ Checkout ➔ Autopay DANA Nokos Virtual Number.\n\n"
        "Silakan pilih jenis Plan CapCut:",
        reply_markup=get_capcut_plan_keyboard(),
        parse_mode="Markdown"
    )
    return PLAN_SELECT

async def capcut_pay_only_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Mulai alur [3] AUTOPAY DANA ONLY CapCut."""
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    pricing = await repo.get_pricing_config()
    cost = pricing.get("capcut", {}).get("pay", COST_PAY)

    credits = await repo.get_user_credits(user_id)
    if credits < cost:
        await query.edit_message_text(
            f"❌ *SALDO TOKEN TIDAK CUKUP!*\n\n"
            f"Biaya alur ini: `{cost} Token`\n"
            f"Saldo Anda: `{credits} Token`\n\n"
            f"_Silakan hubungi Admin untuk top up saldo._",
            reply_markup=get_capcut_menu_keyboard(pricing),
            parse_mode="Markdown"
        )
        return ConversationHandler.END

    context.user_data["action"] = "pay_only"
    context.user_data["cost"] = cost

    await query.edit_message_text(
        f"💳 *CAPCUT: [3] AUTOPAY DANA ONLY (Biaya: {cost} Token)*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "Silakan kirimkan link kasir Pipopay pembayaran CapCut Anda:\n\n"
        "📌 *Contoh format:* `https://cashier-my4a.pipopay.com/...`",
        reply_markup=get_cancel_keyboard(),
        parse_mode="Markdown"
    )
    return INPUT_CASHIER

async def capcut_link_email_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Mulai alur [4] TAUTKAN / GANTI EMAIL AKUN PRO CapCut."""
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    pricing = await repo.get_pricing_config()
    cost = pricing.get("capcut", {}).get("link_email", 1)

    credits = await repo.get_user_credits(user_id)
    if credits < cost:
        await query.edit_message_text(
            f"❌ *SALDO TOKEN TIDAK CUKUP!*\n\n"
            f"Biaya alur ini: `{cost} Token`\n"
            f"Saldo Anda: `{credits} Token`",
            reply_markup=get_capcut_menu_keyboard(pricing),
            parse_mode="Markdown"
        )
        return ConversationHandler.END

    context.user_data["action"] = "link_email"
    context.user_data["cost"] = cost
    context.user_data["plan_label"] = "Tautkan Email"

    await query.edit_message_text(
        f"🔄 *CAPCUT: [4] TAUTKAN / GANTI EMAIL PRO (Biaya: {cost} Token)*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "Silakan kirimkan akun Google CapCut Anda:\n\n"
        "📌 *Format:* `email@gmail.com:Password123`",
        reply_markup=get_cancel_keyboard(),
        parse_mode="Markdown"
    )
    return INPUT_LINK_EMAIL

async def plan_selected_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Menerima pilihan Plan."""
    query = update.callback_query
    await query.answer()

    plan_type = query.data.split(":")[1] # trial_7d / teams_7seat
    plan_const = PLAN_TEAMS_7SEAT if plan_type == "teams_7seat" else PLAN_TRIAL_7D
    plan_label = "Teams 7 Seat" if plan_type == "teams_7seat" else "Trial 7D"

    context.user_data["plan"] = plan_const
    context.user_data["plan_label"] = plan_label

    action = context.user_data.get("action", "getlink")
    cost = context.user_data.get("cost", 1)

    await query.edit_message_text(
        f"✅ *Plan Terpilih:* `{plan_label}` (Biaya: {cost} Token)\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "Sekarang, silakan ketik / kirim akun Google/Gsuite Anda:\n\n"
        "📌 *Format:* `email@gmail.com:Password123`",
        reply_markup=get_cancel_keyboard(),
        parse_mode="Markdown"
    )
    return INPUT_ACCOUNT

async def account_input_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Menerima input akun Google dan menampilkan konfirmasi apakah mau tautkan email & ganti password."""
    text = update.message.text.strip()
    if ":" not in text:
        await update.message.reply_text(
            "⚠️ Format tidak valid! Harap kirim dengan format:\n`email@gmail.com:Password123`",
            reply_markup=get_cancel_keyboard(),
            parse_mode="Markdown"
        )
        return INPUT_ACCOUNT

    parts = text.split(":", 1)
    email = parts[0].strip()
    password = parts[1].strip()

    context.user_data["google_email"] = email
    context.user_data["google_password"] = password

    action = context.user_data.get("action", "getlink")
    is_pay = (action == "getlink_pay")

    await update.message.reply_text(
        f"🔗 *TAUTKAN EMAIL & GANTI PASSWORD?*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"Akun Google: `{email}`\n\n"
        "Apakah Anda ingin sekaligus menautkan email baru dan mengatur password permanen akun CapCut ini?\n\n"
        "✅ *Ya, Tautkan Email & Password*:\n"
        "Akun CapCut akan dikaitkan dengan email baru dan password baru (bisa pakai email @ryudev.site atau email pribadi).\n\n"
        "⏩ *Tidak*:\n"
        "Hanya memproses login & link kasir tanpa mengubah email atau password sama sekali.",
        reply_markup=get_capcut_link_confirm_keyboard(is_pay=is_pay),
        parse_mode="Markdown"
    )
    return CONFIRM_LINK

async def link_confirm_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Menerima konfirmasi apakah ingin menautkan email & ganti password."""
    query = update.callback_query
    await query.answer()

    choice = query.data.split(":")[1] # yes / no
    action = context.user_data.get("action", "getlink")

    if choice == "no":
        if action == "link_email":
            await query.edit_message_text(
                "❌ *Dibatalkan.* Menu ini khusus untuk tautkan email. Karena Anda memilih Tidak, proses dihentikan.",
                reply_markup=get_capcut_menu_keyboard(),
                parse_mode="Markdown"
            )
            return ConversationHandler.END

        # User memilih TIDAK -> Hanya ambil link checkout / autopay tanpa sentuh email/pw
        context.user_data["skip_email_change"] = True
        context.user_data["custom_user_email"] = None
        await query.edit_message_text(
            "⏩ *Melanjutkan tanpa tautkan email & ganti password...*\n"
            "Bot hanya akan memproses akun & mengambil link checkout.",
            parse_mode="Markdown"
        )
        return await _start_capcut_execution(query.message, context)
    else:
        # User memilih YA -> Lanjut ke pilihan metode email
        context.user_data["skip_email_change"] = False
        email = context.user_data.get("google_email", "")
        await query.edit_message_text(
            f"📧 *PILIHAN EMAIL TAUTAN CAPCUT*\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"Akun Google: `{email}`\n\n"
            "Pilih metode email yang ingin ditautkan ke akun CapCut:\n\n"
            "🎲 *Email Default (@ryudev.site)*:\n"
            "Dibuat otomatis via temp-mail Mailback API. Pembacaan OTP & link reset password berlangsung otomatis tanpa perlu repot input manual.\n\n"
            "✏️ *Gunakan Email Sendiri*:\n"
            "Gunakan email pribadi Anda (Gmail, Yahoo, dll). Bot akan meminta input kode OTP verifikasi & link reset password dari Anda saat proses berlangsung.",
            reply_markup=get_capcut_email_choice_keyboard(),
            parse_mode="Markdown"
        )
        return EMAIL_CHOICE


async def email_choice_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Menerima pilihan email default (@ryudev.site) atau custom email pribadi."""
    query = update.callback_query
    await query.answer()

    choice = query.data.split(":")[1] # default / custom
    if choice == "default":
        context.user_data["custom_user_email"] = None
        await query.edit_message_text(
            "⏳ *Memulai proses dengan Email Otomatis (@ryudev.site)...*",
            parse_mode="Markdown"
        )
        return await _start_capcut_execution(query.message, context)
    else:
        await query.edit_message_text(
            "✏️ *MASUKKAN EMAIL PRIBADI ANDA*\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "Silakan ketik alamat email aktif Anda yang ingin ditautkan ke CapCut:\n\n"
            "📌 *Contoh:* `namaanda@gmail.com`\n\n"
            "_Pastikan Anda dapat mengakses inbox email tersebut untuk membaca kode OTP dan link reset password._",
            reply_markup=get_cancel_keyboard(),
            parse_mode="Markdown"
        )
        return INPUT_CUSTOM_EMAIL

async def custom_email_input_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Menerima input alamat email pribadi user dan memulai otomasi."""
    text = update.message.text.strip()
    if not re.match(r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$', text):
        await update.message.reply_text(
            "⚠️ Format email tidak valid! Harap kirimkan alamat email yang benar:\n_Contoh: `namaanda@gmail.com`_",
            reply_markup=get_cancel_keyboard(),
            parse_mode="Markdown"
        )
        return INPUT_CUSTOM_EMAIL

    context.user_data["custom_user_email"] = text
    return await _start_capcut_execution(update.message, context)

async def _start_capcut_execution(message, context: ContextTypes.DEFAULT_TYPE):
    """Menjalankan eksekusi otomasi CapCut via RunnerBridge."""
    user_id = message.chat_id
    email = context.user_data.get("google_email", "")
    password = context.user_data.get("google_password", "")
    action = context.user_data.get("action", "getlink")
    cost = context.user_data.get("cost", 1)
    plan = context.user_data.get("plan", PLAN_TRIAL_7D)
    plan_label = context.user_data.get("plan_label", "Trial 7D")
    custom_alias = context.user_data.get("custom_alias", "")
    custom_user_email = context.user_data.get("custom_user_email", None)
    skip_email_change = context.user_data.get("skip_email_change", False)

    user_settings = await repo.get_user_settings(user_id)
    custom_pwd = user_settings.get("default_password", "masuk123")

    status_msg = await message.reply_text("⏳ *Mempersiapkan browser engine...*", parse_mode="Markdown")

    async def otp_prompt_cb(prompt_type: str, prompt_text: str) -> str:
        return await prompt_manager.ask_user(
            bot=context.bot,
            chat_id=user_id,
            prompt_type=prompt_type,
            prompt_text=prompt_text,
            timeout_sec=180,
        )

    async def executor(notify_cb):
        if action == "getlink":
            ok, res, err = await CapcutBridge.get_link(
                email=email,
                password=password,
                plan=plan,
                user_settings=user_settings,
                notify_cb=notify_cb,
                custom_alias=custom_alias,
                custom_user_email=custom_user_email,
                custom_new_password=custom_pwd,
                otp_prompt_cb=otp_prompt_cb,
                skip_email_change=skip_email_change,
            )
            return ok, res, err
        elif action == "getlink_pay":
            ok, res, err = await CapcutBridge.get_link_and_autopay(
                email=email,
                password=password,
                plan=plan,
                user_settings=user_settings,
                notify_cb=notify_cb,
                custom_alias=custom_alias,
                custom_user_email=custom_user_email,
                custom_new_password=custom_pwd,
                otp_prompt_cb=otp_prompt_cb,
                skip_email_change=skip_email_change,
            )
            return ok, res, err
        else: # link_email
            ok, res, err = await CapcutBridge.link_email(
                email=email,
                password=password,
                custom_alias=custom_alias,
                user_settings=user_settings,
                notify_cb=notify_cb,
                custom_user_email=custom_user_email,
                custom_new_password=custom_pwd,
                otp_prompt_cb=otp_prompt_cb,
            )
            return ok, res, err

    if action == "link_email":
        task_title = "CapCut Tautkan Email & Reset Password"
        task_type_str = "LINK_EMAIL"
    elif action == "getlink_pay":
        task_title = f"CapCut {plan_label} (Get Link + Pay)"
        task_type_str = "GETLINK_PAY"
    else:
        task_title = f"CapCut {plan_label} (Get Link Only)"
        task_type_str = "GETLINK"

    ok, data, err = await RunnerBridge.execute_task_with_refund(
        user_id=user_id,
        engine="capcut",
        task_name=task_title,
        task_type=task_type_str,
        cost=cost,
        status_message=status_msg,
        executor_fn=executor,
        details={"email": email, "plan": plan_label, "target_email": custom_user_email or "default"},
    )

    if ok:
        cashier_url = ""
        new_email = ""
        new_password = ""
        if isinstance(data, dict):
            cashier_url = data.get("checkout_url", "")
            new_email = data.get("new_email", "")
            new_password = data.get("new_password", "") or ""
        else:
            cashier_url = str(data)

        card = format_success_card(
            engine="capcut",
            plan_name=plan_label if action != "link_email" else "Tautkan Email Baru",
            account_input=f"{email}:{password}",
            cashier_url=cashier_url,
            new_email=new_email,
            new_password=new_password,
            is_autopay=(action == "getlink_pay"),
            notes="Email berhasil ditautkan dan password baru telah diatur." if new_password else "",
        )
        await status_msg.edit_text(card, reply_markup=get_capcut_menu_keyboard(), parse_mode="Markdown")

    return ConversationHandler.END

async def cashier_input_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Menerima link cashier untuk Autopay DANA Only CapCut."""
    text = update.message.text.strip()
    match = re.search(r'https?://[^\s"\'<>]+', text)
    if not match:
        await update.message.reply_text(
            "⚠️ Link kasir tidak valid! Kirimkan URL lengkap Pipopay `https://...`",
            reply_markup=get_cancel_keyboard()
        )
        return INPUT_CASHIER

    cashier_url = match.group(0)
    user_id = update.effective_user.id
    cost = context.user_data.get("cost", COST_PAY)
    user_settings = await repo.get_user_settings(user_id)

    status_msg = await update.message.reply_text("⏳ *Mempersiapkan Autopay DANA...*", parse_mode="Markdown")

    async def executor(notify_cb):
        ok, res_msg, err = await CapcutBridge.autopay_only(
            cashier_url=cashier_url,
            user_settings=user_settings,
            notify_cb=notify_cb,
        )
        return ok, {"result": res_msg}, err

    ok, data, err = await RunnerBridge.execute_task_with_refund(
        user_id=user_id,
        engine="capcut",
        task_name="CapCut Autopay DANA Only",
        task_type="PAY_ONLY",
        cost=cost,
        status_message=status_msg,
        executor_fn=executor,
        details={"cashier_url": cashier_url},
    )

    if ok:
        card = format_success_card(
            engine="capcut",
            plan_name="Autopay DANA Only",
            account_input="",
            cashier_url=cashier_url,
            is_autopay=True,
            notes="Pembayaran DANA Nokos telah berhasil diselesaikan.",
        )
        await status_msg.edit_text(card, reply_markup=get_capcut_menu_keyboard(), parse_mode="Markdown")

    return ConversationHandler.END

async def link_email_input_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Menerima akun untuk proses Ganti Email & Reset Password CapCut."""
    text = update.message.text.strip()
    if ":" not in text:
        await update.message.reply_text(
            "⚠️ Format tidak valid! Kirimkan `email:password` atau `email:password:alias_kustom@domain`",
            reply_markup=get_cancel_keyboard()
        )
        return INPUT_LINK_EMAIL

    parts = text.split(":")
    email = parts[0].strip()
    password = parts[1].strip()
    custom_alias = parts[2].strip() if len(parts) >= 3 else ""

    context.user_data["google_email"] = email
    context.user_data["google_password"] = password
    context.user_data["custom_alias"] = custom_alias
    context.user_data["action"] = "link_email"
    context.user_data["cost"] = 1
    context.user_data["plan_label"] = "Tautkan Email"

    if custom_alias:
        # Jika user sudah menentukan alias kustom @ryudev.site
        context.user_data["custom_user_email"] = None
        return await _start_capcut_execution(update.message, context)

    await update.message.reply_text(
        f"📧 *PILIHAN EMAIL TAUTAN CAPCUT*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"Akun Google: `{email}`\n\n"
        "Pilih metode email yang ingin ditautkan ke akun CapCut:\n\n"
        "🎲 *Email Default (@ryudev.site)*:\n"
        "Dibuat otomatis via temp-mail Mailback API. Pembacaan OTP & link reset password berlangsung otomatis tanpa perlu repot input manual.\n\n"
        "✏️ *Gunakan Email Sendiri*:\n"
        "Gunakan email pribadi Anda (Gmail, Yahoo, dll). Bot akan meminta input kode OTP verifikasi & link reset password dari Anda saat proses berlangsung.",
        reply_markup=get_capcut_email_choice_keyboard(),
        parse_mode="Markdown"
    )
    return EMAIL_CHOICE

async def cancel_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Membatalkan alur yang sedang berjalan."""
    query = update.callback_query
    await query.answer("Operasi dibatalkan.")
    user_id = query.from_user.id
    credits = await repo.get_user_credits(user_id)
    settings = await repo.get_user_settings(user_id)
    await query.edit_message_text(
        format_capcut_header(credits, settings),
        reply_markup=get_capcut_menu_keyboard(),
        parse_mode="Markdown"
    )
    return ConversationHandler.END

def get_capcut_conversation_handler() -> ConversationHandler:
    return ConversationHandler(
        entry_points=[
            CallbackQueryHandler(capcut_getlink_start, pattern=r"^capcut:getlink$"),
            CallbackQueryHandler(capcut_getlink_pay_start, pattern=r"^capcut:getlink_pay$"),
            CallbackQueryHandler(capcut_pay_only_start, pattern=r"^capcut:pay_only$"),
            CallbackQueryHandler(capcut_link_email_start, pattern=r"^capcut:link_email$"),
        ],
        states={
            PLAN_SELECT: [
                CallbackQueryHandler(plan_selected_callback, pattern=r"^capcut_plan:"),
            ],
            INPUT_ACCOUNT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, account_input_message),
            ],
            CONFIRM_LINK: [
                CallbackQueryHandler(link_confirm_callback, pattern=r"^cc_link_confirm:"),
            ],
            EMAIL_CHOICE: [
                CallbackQueryHandler(email_choice_callback, pattern=r"^cc_email_choice:"),
            ],
            INPUT_CUSTOM_EMAIL: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, custom_email_input_message),
            ],
            INPUT_CASHIER: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, cashier_input_message),
            ],
            INPUT_LINK_EMAIL: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, link_email_input_message),
            ],
        },
        fallbacks=[
            CallbackQueryHandler(cancel_callback, pattern=r"^nav:cancel$"),
        ],
        per_chat=True,
    )

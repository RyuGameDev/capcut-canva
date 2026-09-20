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
from bot_utils.keyboards import (
    get_capcut_plan_keyboard,
    get_capcut_menu_keyboard,
    get_cancel_keyboard,
)
from bot_utils.formatters import (
    format_success_card,
    format_capcut_header,
)

logger = logging.getLogger(__name__)

# Conversation States
PLAN_SELECT, INPUT_ACCOUNT, INPUT_CASHIER, INPUT_LINK_EMAIL = range(4)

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

    await query.edit_message_text(
        f"🔄 *CAPCUT: [4] TAUTKAN / GANTI EMAIL PRO (Biaya: {cost} Token)*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "Silakan kirimkan akun Google CapCut Anda:\n\n"
        "📌 *Format 1:* `email:password` (Email otomatis acak @domain)\n"
        "📌 *Format 2:* `email:password:alias_kustom@domain.com`",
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
    """Menerima input akun Google dan menjalankan eksekusi via RunnerBridge."""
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

    action = context.user_data.get("action", "getlink")
    cost = context.user_data.get("cost", 1)
    plan = context.user_data.get("plan", PLAN_TRIAL_7D)
    plan_label = context.user_data.get("plan_label", "Trial 7D")
    user_id = update.effective_user.id

    user_settings = await repo.get_user_settings(user_id)
    status_msg = await update.message.reply_text("⏳ *Mempersiapkan browser engine...*", parse_mode="Markdown")

    async def executor(notify_cb):
        if action == "getlink":
            ok, res, err = await CapcutBridge.get_link(
                email=email,
                password=password,
                plan=plan,
                user_settings=user_settings,
                notify_cb=notify_cb,
            )
            return ok, res, err
        else: # getlink_pay
            ok, res, err = await CapcutBridge.get_link_and_autopay(
                email=email,
                password=password,
                plan=plan,
                user_settings=user_settings,
                notify_cb=notify_cb,
            )
            return ok, res, err

    task_title = f"CapCut {plan_label} ({'Get Link + Pay' if action == 'getlink_pay' else 'Get Link'})"
    ok, data, err = await RunnerBridge.execute_task_with_refund(
        user_id=user_id,
        engine="capcut",
        task_name=task_title,
        task_type=action.upper(),
        cost=cost,
        status_message=status_msg,
        executor_fn=executor,
        details={"email": email, "plan": plan_label},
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
            plan_name=plan_label,
            account_input=f"{email}:{password}",
            cashier_url=cashier_url,
            new_email=new_email,
            new_password=new_password,
            is_autopay=(action == "getlink_pay"),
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

    user_id = update.effective_user.id
    user_settings = await repo.get_user_settings(user_id)
    status_msg = await update.message.reply_text("⏳ *Mempersiapkan penautan email baru...*", parse_mode="Markdown")

    async def executor(notify_cb):
        ok, res, err = await CapcutBridge.link_email(
            email=email,
            password=password,
            custom_alias=custom_alias,
            user_settings=user_settings,
            notify_cb=notify_cb,
        )
        return ok, res, err

    ok, data, err = await RunnerBridge.execute_task_with_refund(
        user_id=user_id,
        engine="capcut",
        task_name="CapCut Tautkan Email & Reset Password",
        task_type="LINK_EMAIL",
        cost=1,
        status_message=status_msg,
        executor_fn=executor,
        details={"email": email},
    )

    if ok:
        new_em = data.get("new_email", "") if isinstance(data, dict) else str(data)
        new_pw = data.get("new_password", "") if isinstance(data, dict) else ""
        card = format_success_card(
            engine="capcut",
            plan_name="Tautkan Email Baru",
            account_input=f"{email}:{password}",
            new_email=new_em,
            new_password=new_pw,
            notes="Akun berhasil ditautkan ke email baru dan password berhasil diperbarui.",
        )
        await status_msg.edit_text(card, reply_markup=get_capcut_menu_keyboard(), parse_mode="Markdown")

    return ConversationHandler.END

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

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
    PLAN_CANVA_BUSINESS,
    PLAN_CANVA_PRO,
)
from bot_database import repo
from bot_services.runner_bridge import RunnerBridge
from bot_services.canva_bridge import CanvaBridge
from bot_utils.keyboards import (
    get_canva_plan_keyboard,
    get_canva_account_choice_keyboard,
    get_canva_menu_keyboard,
    get_canva_success_keyboard,
    get_cancel_keyboard,
)
from bot_utils.formatters import (
    format_success_card,
    format_canva_success_card,
    format_canva_header,
)

logger = logging.getLogger(__name__)

PLAN_SELECT, ACC_CHOICE, INPUT_ACCOUNT, INPUT_CASHIER = range(4)

async def canva_getlink_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Mulai alur [1] GET LINK CHECKOUT ONLY Canva."""
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    pricing = await repo.get_pricing_config()
    cost = pricing.get("canva", {}).get("getlink", COST_GETLINK)

    credits = await repo.get_user_credits(user_id)
    if credits < cost:
        await query.edit_message_text(
            f"❌ *SALDO TOKEN TIDAK CUKUP!*\n\n"
            f"Biaya alur ini: `{cost} Token`\n"
            f"Saldo Anda: `{credits} Token`",
            reply_markup=get_canva_menu_keyboard(pricing),
            parse_mode="Markdown"
        )
        return ConversationHandler.END

    context.user_data["action"] = "getlink"
    context.user_data["cost"] = cost

    await query.edit_message_text(
        f"🎨 *CANVA: [1] GET LINK CHECKOUT ONLY (Biaya: {cost} Token)*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "Silakan pilih jenis Plan Canva yang ingin Anda klaim:\n\n"
        "1️⃣ *Canva Business 30D:* (Untuk individu & tim)\n"
        "2️⃣ *Canva Pro 30D:* (Canva Pro 30 Hari Rp 0 / DANA)",
        reply_markup=get_canva_plan_keyboard(),
        parse_mode="Markdown"
    )
    return PLAN_SELECT

async def canva_getlink_pay_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Mulai alur [2] GET LINK + AUTOPAY DANA Canva."""
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    pricing = await repo.get_pricing_config()
    cost = pricing.get("canva", {}).get("getlink_pay", COST_GETLINK_PAY)

    credits = await repo.get_user_credits(user_id)
    if credits < cost:
        await query.edit_message_text(
            f"❌ *SALDO TOKEN TIDAK CUKUP!*\n\n"
            f"Biaya alur ini: `{cost} Token`\n"
            f"Saldo Anda: `{credits} Token`",
            reply_markup=get_canva_menu_keyboard(pricing),
            parse_mode="Markdown"
        )
        return ConversationHandler.END

    context.user_data["action"] = "getlink_pay"
    context.user_data["cost"] = cost

    await query.edit_message_text(
        f"🚀 *CANVA: [2] GET LINK + AUTOPAY DANA (Biaya: {cost} Token)*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "Alur: Registrasi Akun ➔ Cashier DANA ➔ Nokos Virtual Number ➔ Selesai Pro Aktif!\n\n"
        "Silakan pilih jenis Plan Canva:",
        reply_markup=get_canva_plan_keyboard(),
        parse_mode="Markdown"
    )
    return PLAN_SELECT

async def canva_pay_only_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Mulai alur [3] AUTOPAY DANA ONLY Canva."""
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    pricing = await repo.get_pricing_config()
    cost = pricing.get("canva", {}).get("pay", COST_PAY)

    credits = await repo.get_user_credits(user_id)
    if credits < cost:
        await query.edit_message_text(
            f"❌ *SALDO TOKEN TIDAK CUKUP!*\n\n"
            f"Biaya alur ini: `{cost} Token`\n"
            f"Saldo Anda: `{credits} Token`",
            reply_markup=get_canva_menu_keyboard(pricing),
            parse_mode="Markdown"
        )
        return ConversationHandler.END

    context.user_data["action"] = "pay_only"
    context.user_data["cost"] = cost

    await query.edit_message_text(
        f"💳 *CANVA: [3] AUTOPAY DANA ONLY (Biaya: {cost} Token)*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "Silakan kirimkan link kasir DANA pembayaran Canva Anda:\n\n"
        "📌 *Contoh format:* `https://m.dana.id/...` atau `email::https://m.dana.id/...`",
        reply_markup=get_cancel_keyboard(),
        parse_mode="Markdown"
    )
    return INPUT_CASHIER

async def plan_selected_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    plan_type = query.data.split(":")[1]
    plan_const = PLAN_CANVA_PRO if plan_type == "pro" else PLAN_CANVA_BUSINESS
    plan_label = "Canva Pro 30D Trial" if plan_type == "pro" else "Canva Business 30D Trial"

    context.user_data["plan"] = plan_const
    context.user_data["plan_label"] = plan_label

    await query.edit_message_text(
        f"✅ *Plan Terpilih:* `{plan_label}`\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "Bagaimana Anda ingin menyiapkan akun email target?",
        reply_markup=get_canva_account_choice_keyboard(),
        parse_mode="Markdown"
    )
    return ACC_CHOICE

async def acc_choice_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    choice = query.data.split(":")[1] # auto / manual
    user_id = query.from_user.id
    user_settings = await repo.get_user_settings(user_id)

    if choice == "auto":
        # Generate mailbox via Mailback API
        domain = user_settings.get("mailback_domain", "ryudev.site")
        try:
            email = CanvaBridge.auto_create_mailbox(domain)
        except Exception as e:
            await query.edit_message_text(
                f"❌ Gagal membuat email Mailback: {e}\nSilakan gunakan input manual.",
                reply_markup=get_canva_menu_keyboard()
            )
            return ConversationHandler.END

        pwd = user_settings.get("default_password", "RyudevPass123!")
        return await execute_canva_flow(
            update=update,
            context=context,
            email=email,
            password=pwd,
            is_callback=True
        )
    else:
        await query.edit_message_text(
            "✍️ *INPUT AKUN TARGET CANVA*\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "Silakan ketik email (atau format `email:password`):\n\n"
            "📌 *Contoh:* `user123@ryudev.site:RyudevPass123!`",
            reply_markup=get_cancel_keyboard(),
            parse_mode="Markdown"
        )
        return INPUT_ACCOUNT

async def account_input_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    if ":" in text:
        parts = text.split(":", 1)
        email = parts[0].strip()
        pwd = parts[1].strip()
    else:
        email = text
        user_id = update.effective_user.id
        user_settings = await repo.get_user_settings(user_id)
        pwd = user_settings.get("default_password", "RyudevPass123!")

    return await execute_canva_flow(
        update=update,
        context=context,
        email=email,
        password=pwd,
        is_callback=False
    )

async def execute_canva_flow(update: Update, context: ContextTypes.DEFAULT_TYPE, email: str, password: str, is_callback: bool):
    user_id = update.effective_user.id
    action = context.user_data.get("action", "getlink")
    cost = context.user_data.get("cost", 1)
    plan_label = context.user_data.get("plan_label", "Canva Business 30D")
    user_settings = await repo.get_user_settings(user_id)

    if is_callback:
        status_msg = await update.callback_query.edit_message_text("⏳ *Mempersiapkan Chrome Stealth & Mailbox...*", parse_mode="Markdown")
    else:
        status_msg = await update.message.reply_text("⏳ *Mempersiapkan Chrome Stealth & Mailbox...*", parse_mode="Markdown")

    async def executor(notify_cb):
        if action == "getlink":
            ok, data, err = await CanvaBridge.get_link(
                email=email,
                password=password,
                user_settings=user_settings,
                notify_cb=notify_cb,
            )
            return ok, data, err
        else: # getlink_pay
            ok, data, err = await CanvaBridge.get_link_and_autopay(
                email=email,
                password=password,
                user_settings=user_settings,
                notify_cb=notify_cb,
            )
            return ok, data, err

    task_title = f"Canva {plan_label} ({'Get Link + Pay' if action == 'getlink_pay' else 'Get Link'})"
    ok, data, err = await RunnerBridge.execute_task_with_refund(
        user_id=user_id,
        engine="canva",
        task_name=task_title,
        task_type=action.upper(),
        cost=cost,
        status_message=status_msg,
        executor_fn=executor,
        details={"email": email, "plan": plan_label},
    )

    if ok:
        cashier_url = data.get("cashier_url", "") if isinstance(data, dict) else ""
        tempmail_url = f"https://tempmail.ryudev.id/{email}" if email and "@" in email else ""
        card = format_canva_success_card(
            email=email,
            plan_name=plan_label,
            cashier_url=cashier_url,
            is_autopay=(action == "getlink_pay"),
            notes="Akun Canva Pro / Business siap digunakan!"
        )
        reply_markup = get_canva_success_keyboard(
            cashier_url=cashier_url if action == "getlink" else "",
            tempmail_url=tempmail_url
        )
        await status_msg.edit_text(card, reply_markup=reply_markup, parse_mode="Markdown")

    return ConversationHandler.END

async def cashier_input_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    match = re.search(r'https?://[^\s"\'<>]+', text)
    if not match:
        await update.message.reply_text(
            "⚠️ Link kasir tidak valid! Kirimkan URL lengkap DANA `https://...`",
            reply_markup=get_cancel_keyboard()
        )
        return INPUT_CASHIER

    cashier_url = match.group(0)
    label = text.replace(cashier_url, "").strip(" :|,\t-") or "DANA_LINK"
    user_id = update.effective_user.id
    cost = context.user_data.get("cost", COST_PAY)
    user_settings = await repo.get_user_settings(user_id)

    status_msg = await update.message.reply_text("⏳ *Mempersiapkan Autopay DANA Nokos...*", parse_mode="Markdown")

    async def executor(notify_cb):
        ok, res_data, err = await CanvaBridge.autopay_only(
            cashier_url=cashier_url,
            label=label,
            user_settings=user_settings,
            notify_cb=notify_cb,
        )
        return ok, res_data, err

    ok, data, err = await RunnerBridge.execute_task_with_refund(
        user_id=user_id,
        engine="canva",
        task_name="Canva Autopay DANA Only",
        task_type="PAY_ONLY",
        cost=cost,
        status_message=status_msg,
        executor_fn=executor,
        details={"cashier_url": cashier_url},
    )

    if ok:
        extracted_email = label if "@" in label else ""
        tempmail_url = f"https://tempmail.ryudev.id/{extracted_email}" if extracted_email else ""
        card = format_canva_success_card(
            email=extracted_email or label,
            plan_name="Autopay DANA Only",
            cashier_url=cashier_url,
            is_autopay=True,
            notes="Pembayaran DANA Kasir Canva berhasil diselesaikan via Nokos Virtual Number.",
        )
        reply_markup = get_canva_success_keyboard(tempmail_url=tempmail_url)
        await status_msg.edit_text(card, reply_markup=reply_markup, parse_mode="Markdown")

    return ConversationHandler.END

async def cancel_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer("Operasi dibatalkan.")
    user_id = query.from_user.id
    credits = await repo.get_user_credits(user_id)
    settings = await repo.get_user_settings(user_id)
    await query.edit_message_text(
        format_canva_header(credits, settings),
        reply_markup=get_canva_menu_keyboard(),
        parse_mode="Markdown"
    )
    return ConversationHandler.END

def get_canva_conversation_handler() -> ConversationHandler:
    return ConversationHandler(
        entry_points=[
            CallbackQueryHandler(canva_getlink_start, pattern=r"^canva:getlink$"),
            CallbackQueryHandler(canva_getlink_pay_start, pattern=r"^canva:getlink_pay$"),
            CallbackQueryHandler(canva_pay_only_start, pattern=r"^canva:pay_only$"),
        ],
        states={
            PLAN_SELECT: [
                CallbackQueryHandler(plan_selected_callback, pattern=r"^canva_plan:"),
            ],
            ACC_CHOICE: [
                CallbackQueryHandler(acc_choice_callback, pattern=r"^canva_acc:"),
            ],
            INPUT_ACCOUNT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, account_input_message),
            ],
            INPUT_CASHIER: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, cashier_input_message),
            ],
        },
        fallbacks=[
            CallbackQueryHandler(cancel_callback, pattern=r"^nav:cancel$"),
        ],
        per_chat=True,
    )

import logging
from telegram import Update
from telegram.error import BadRequest
from telegram.ext import ContextTypes
from bot_config.settings import ADMIN_IDS
from bot_database import repo
from bot_utils.keyboards import (
    get_admin_panel_keyboard,
    get_admin_redeem_keyboard,
    get_admin_redeem_result_keyboard,
)

logger = logging.getLogger(__name__)

def is_admin(user_id: int) -> bool:
    return (not ADMIN_IDS) or (user_id in ADMIN_IDS)

async def send_or_edit(update: Update, text: str, reply_markup=None, parse_mode="Markdown"):
    """Helper untuk mengirim / mengedit pesan baik via callback query atau command."""
    if update.callback_query:
        query = update.callback_query
        try:
            await query.answer()
        except Exception:
            pass
        try:
            await query.edit_message_text(text=text, reply_markup=reply_markup, parse_mode=parse_mode)
            return
        except BadRequest as e:
            if "Message is not modified" in str(e):
                return
        except Exception:
            pass
        if query.message:
            await query.message.reply_text(text=text, reply_markup=reply_markup, parse_mode=parse_mode)
    elif update.effective_message:
        await update.effective_message.reply_text(text=text, reply_markup=reply_markup, parse_mode=parse_mode)

async def add_credit_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin command: /addcredit <user_id> <amount>"""
    sender_id = update.effective_user.id
    if not is_admin(sender_id):
        await send_or_edit(update, "⛔ Anda bukan admin.")
        return

    args = context.args
    if len(args) < 2 or not args[0].isdigit() or not args[1].lstrip("-").isdigit():
        await send_or_edit(update, "📌 Penggunaan: `/addcredit <user_id> <jumlah>`\nContoh: `/addcredit 12345678 10`")
        return

    target_id = int(args[0])
    amount = int(args[1])

    new_bal = await repo.admin_add_credits(target_id, amount, sender_id)
    if new_bal >= 0:
        await send_or_edit(
            update,
            f"✅ *BERHASIL TAMBAH CREDIT!*\n"
            f"• Target User ID: `{target_id}`\n"
            f"• Penambahan: `+{amount} Token`\n"
            f"• Saldo Baru: `{new_bal} Token`"
        )
        try:
            await context.bot.send_message(
                chat_id=target_id,
                text=f"🎉 *SELAMAT!* Saldo token Anda telah ditambah oleh Admin sebesar `+{amount} Token`.\n"
                     f"💳 Saldo Anda saat ini: `{new_bal} Token`.",
                parse_mode="Markdown"
            )
        except Exception:
            pass
    else:
        await send_or_edit(update, "❌ User ID tersebut belum pernah mendaftar / memulai bot.")

async def set_credit_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin command: /setcredit <user_id> <amount>"""
    sender_id = update.effective_user.id
    if not is_admin(sender_id):
        await send_or_edit(update, "⛔ Anda bukan admin.")
        return

    args = context.args
    if len(args) < 2 or not args[0].isdigit() or not args[1].isdigit():
        await send_or_edit(update, "📌 Penggunaan: `/setcredit <user_id> <jumlah>`\nContoh: `/setcredit 12345678 50`")
        return

    target_id = int(args[0])
    amount = int(args[1])

    new_bal = await repo.admin_set_credits(target_id, amount, sender_id)
    if new_bal >= 0:
        await send_or_edit(
            update,
            f"✅ *BERHASIL MENGATUR CREDIT!*\n"
            f"• Target User ID: `{target_id}`\n"
            f"• Saldo Diatur Menjadi: `{new_bal} Token`"
        )
    else:
        await send_or_edit(update, "❌ User ID tersebut belum terdaftar.")

async def userinfo_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin command: /userinfo <user_id>"""
    sender_id = update.effective_user.id
    if not is_admin(sender_id):
        await send_or_edit(update, "⛔ Anda bukan admin.")
        return

    args = context.args
    if not args or not args[0].isdigit():
        await send_or_edit(update, "📌 Penggunaan: `/userinfo <user_id>`")
        return

    target_id = int(args[0])
    user = await repo.get_user(target_id)
    if not user:
        await send_or_edit(update, "❌ User tidak ditemukan di database.")
        return

    uname = f"@{user.get('username')}" if user.get("username") else "None"
    credits = user.get("credits", 0)
    engine = user.get("engine", "capcut")
    created = user.get("created_at", "N/A")

    await send_or_edit(
        update,
        f"📋 *INFO PENGGUNA:*\n"
        f"• User ID: `{target_id}`\n"
        f"• Username: {uname}\n"
        f"• Nama: `{user.get('first_name')}`\n"
        f"• Saldo Token: `{credits} Token`\n"
        f"• Engine Pilihan: `{engine}`\n"
        f"• Terdaftar: `{created}`"
    )

async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin command /stats atau callback admin:stats."""
    sender_id = update.effective_user.id
    if not is_admin(sender_id):
        await send_or_edit(update, "⛔ Anda bukan admin.")
        return

    total_users = await repo.get_total_users()
    text = (
        f"📊 *STATISTIK BOT RYUDEV*\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"• Total Pengguna Terdaftar: `{total_users} User`\n"
        f"• Engine: CapCut & Canva Unified Handler\n"
        f"• Database: MongoDB Atlas Active"
    )
    await send_or_edit(update, text, reply_markup=get_admin_panel_keyboard())

async def set_price_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin command: /setprice <engine> <layanan> <harga>"""
    sender_id = update.effective_user.id
    if not is_admin(sender_id):
        await send_or_edit(update, "⛔ Anda bukan admin.")
        return

    args = context.args
    if len(args) < 3 or not args[2].isdigit():
        usage = (
            "📌 *Penggunaan:* `/setprice <engine> <layanan> <harga>`\n\n"
            "• *Pilihan Engine:* `capcut` / `canva` / `alightmotion`\n"
            "• *Layanan CapCut:* `getlink`, `pay`, `getlink_pay`, `link_email`\n"
            "• *Layanan Canva:* `getlink`, `pay`, `getlink_pay`\n"
            "• *Layanan Alight Motion:* `rate_per_token` (jml akun/token), `manual`\n\n"
            "💡 *Contoh:*\n"
            "`/setprice capcut getlink 2`\n"
            "`/setprice alightmotion rate_per_token 10`"
        )
        await send_or_edit(update, usage)
        return

    engine = args[0].lower()
    action = args[1].lower()
    price = int(args[2])

    ok, msg = await repo.set_service_price(engine, action, price, sender_id)
    if ok:
        await send_or_edit(update, f"✅ {msg}", reply_markup=get_admin_panel_keyboard())
    else:
        await send_or_edit(update, f"❌ {msg}", reply_markup=get_admin_panel_keyboard())

async def prices_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Menampilkan daftar tarif harga token aktif."""
    pricing = await repo.get_pricing_config()
    cc = pricing.get("capcut", {})
    cn = pricing.get("canva", {})
    am = pricing.get("alightmotion", {})

    msg = (
        "💲 *DAFTAR TARIF HARGA TOKEN AKTIF*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🎬 *CapCut Engine:*\n"
        f"• Get Link Only: `{cc.get('getlink', 1)} Token`\n"
        f"• Autopay DANA Only: `{cc.get('pay', 2)} Token`\n"
        f"• Get Link + Autopay: `{cc.get('getlink_pay', 3)} Token`\n"
        f"• Ganti Email & Reset: `{cc.get('link_email', 1)} Token`\n\n"
        "🎨 *Canva Engine:*\n"
        f"• Get Link Only: `{cn.get('getlink', 1)} Token`\n"
        f"• Autopay DANA Only: `{cn.get('pay', 2)} Token`\n"
        f"• Get Link + Autopay: `{cn.get('getlink_pay', 3)} Token`\n\n"
        "⚡ *Alight Motion Engine:*\n"
        f"• Mass Generate Rate: `1 Token = {am.get('rate_per_token', 10)} Akun`\n"
        f"• Verifikasi Manual: `{am.get('manual', 1)} Token`\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "👑 _Admin dapat mengubah tarif via `/setprice <engine> <layanan> <harga>`_"
    )
    await send_or_edit(update, msg, reply_markup=get_admin_panel_keyboard())


async def create_redeem_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Callback saat admin klik tombol '🎁 Buat Kode Redeem'."""
    sender_id = update.effective_user.id
    if not is_admin(sender_id):
        if update.callback_query:
            await update.callback_query.answer("⛔ Anda bukan admin.", show_alert=True)
        return

    text = (
        "🎁 *PEMBUATAN KODE REDEEM / VOUCHER KREDIT*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "Pilih preset cepat di bawah ini untuk membuat kode redeem instan:\n\n"
        "✍️ *Atau buat format custom manual via chat:*\n"
        "Ketik: `/createredeem <jumlah_token> [kuota_user] [kode_kustom]`\n\n"
        "💡 *Contoh:*\n"
        "• `/createredeem 10` ➔ 10 token, 1x pakai\n"
        "• `/createredeem 25 5` ➔ 25 token, 5x pakai\n"
        "• `/createredeem 50 10 DISKON50` ➔ 50 token, 10x pakai, kode DISKON50\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    )
    await send_or_edit(update, text, reply_markup=get_admin_redeem_keyboard())

async def quick_redeem_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Callback tombol preset 1-klik buat kode redeem: admin:quickredeem:<credits>:<max_uses>"""
    query = update.callback_query
    if query:
        await query.answer()
    sender_id = update.effective_user.id
    if not is_admin(sender_id):
        if query:
            await query.answer("⛔ Anda bukan admin.", show_alert=True)
        return

    data = query.data if query else ""
    parts = data.split(":")
    try:
        credits = int(parts[2])
        max_uses = int(parts[3])
    except Exception:
        credits = 10
        max_uses = 1

    code = await repo.create_redeem_code(
        credits=credits,
        max_uses=max_uses,
        custom_code=None,
        admin_id=sender_id,
    )

    card = (
        "🎉 *KODE REDEEM BERHASIL DIBUAT!*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🔑 *Kode:* `{code}`\n"
        f"💎 *Isi Token:* `+{credits} Token`\n"
        f"👥 *Kuota Penggunaan:* `{max_uses} User`\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📋 *Format Klaim Pengguna:*\n"
        f"`/redeem {code}`\n\n"
        "✨ _Salin kode di atas dan bagikan kepada pengguna!_"
    )
    await send_or_edit(update, card, reply_markup=get_admin_redeem_result_keyboard())

async def create_redeem_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin command: /createredeem <jumlah_token> [kuota_pakai] [kode_kustom]"""
    sender_id = update.effective_user.id
    if not is_admin(sender_id):
        await send_or_edit(update, "⛔ Anda bukan admin.")
        return

    args = context.args
    if not args or not args[0].isdigit():
        text = (
            "🎁 *PEMBUATAN KODE REDEEM / VOUCHER KREDIT*\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "Pilih preset cepat di bawah atau gunakan format manual via chat:\n\n"
            "📌 *Format Command:* `/createredeem <jumlah_token> [kuota_pakai] [kode_kustom]`\n\n"
            "💡 *Contoh:*\n"
            "`/createredeem 10` ➔ 1x pakai, 10 Token, kode acak.\n"
            "`/createredeem 25 5` ➔ 5x pakai, 25 Token, kode acak.\n"
            "`/createredeem 50 10 DISKON50` ➔ 10x pakai, 50 Token, kode DISKON50."
        )
        await send_or_edit(update, text, reply_markup=get_admin_redeem_keyboard())
        return

    credits = int(args[0])
    max_uses = int(args[1]) if len(args) >= 2 and args[1].isdigit() else 1
    custom_code = args[2] if len(args) >= 3 else None

    code = await repo.create_redeem_code(
        credits=credits,
        max_uses=max_uses,
        custom_code=custom_code,
        admin_id=sender_id,
    )

    card = (
        "🎉 *KODE REDEEM BERHASIL DIBUAT!*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🔑 *Kode:* `{code}`\n"
        f"💎 *Isi Token:* `+{credits} Token`\n"
        f"👥 *Kuota Penggunaan:* `{max_uses} User`\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "📋 *Format Klaim Pengguna:*\n"
        f"`/redeem {code}`\n\n"
        "✨ _Salin kode di atas dan bagikan kepada pengguna!_"
    )
    await send_or_edit(update, card, reply_markup=get_admin_redeem_result_keyboard())

async def list_redeem_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin command /listredeem atau callback admin:listredeem."""
    sender_id = update.effective_user.id
    if not is_admin(sender_id):
        await send_or_edit(update, "⛔ Anda bukan admin.")
        return

    codes = await repo.list_active_redeem_codes()
    if not codes:
        msg = "📭 *Belum ada kode redeem aktif.*\n\nKlik tombol di bawah untuk membuat kode baru:"
        await send_or_edit(update, msg, reply_markup=get_admin_redeem_keyboard())
        return

    lines = [
        "📋 *DAFTAR KODE REDEEM AKTIF*",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    ]
    for c in codes:
        code_str = c.get("code")
        creds = c.get("credits", 0)
        used = c.get("used_count", 0)
        max_u = c.get("max_uses", 1)
        lines.append(f"• `{code_str}`: `+{creds} Token` | Kuota: `{used}/{max_u}`")

    lines.append("━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    lines.append("💡 _Hapus kode dengan `/delredeem <kode>`_")
    text = "\n".join(lines)
    await send_or_edit(update, text, reply_markup=get_admin_redeem_result_keyboard())

async def del_redeem_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin command: /delredeem <code>"""
    sender_id = update.effective_user.id
    if not is_admin(sender_id):
        await send_or_edit(update, "⛔ Anda bukan admin.")
        return

    args = context.args
    if not args:
        await send_or_edit(update, "📌 Penggunaan: `/delredeem <kode>`")
        return

    code = args[0].strip()
    ok = await repo.delete_redeem_code(code)
    if ok:
        await send_or_edit(update, f"✅ Kode redeem `{code}` berhasil dinonaktifkan.", reply_markup=get_admin_panel_keyboard())
    else:
        await send_or_edit(update, f"❌ Kode redeem `{code}` tidak ditemukan.", reply_markup=get_admin_panel_keyboard())

async def admin_panel_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Menampilkan panel dashboard admin (Command /admin atau Callback admin:panel)."""
    sender_id = update.effective_user.id
    if not is_admin(sender_id):
        if update.callback_query:
            await update.callback_query.answer("⛔ Akses ditolak. Anda bukan admin.", show_alert=True)
        elif update.effective_message:
            await update.effective_message.reply_text("⛔ Akses ditolak. Anda bukan admin.")
        return

    text = (
        "👑 *PANEL PENGATURAN ADMIN RYUDEV*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "Kelola harga layanan dan voucher redeem secara langsung:\n\n"
        "• *Ubah Tarif Harga:* `/setprice <engine> <layanan> <harga>`\n"
        "• *Buat Voucher:* Klik tombol di bawah atau ketik `/createredeem`\n"
        "• *Tambah Saldo Pengguna:* `/addcredit <user_id> <jumlah>`\n"
        "• *Atur Saldo Pengguna:* `/setcredit <user_id> <jumlah>`\n"
        "• *Cek Voucher Aktif:* `/listredeem`\n"
        "• *Cek Info Pengguna:* `/userinfo <user_id>`\n"
        "• *Cek Log Error Terakhir:* `/lastlog` (atau `/lastlog file`)"
    )
    await send_or_edit(update, text, reply_markup=get_admin_panel_keyboard())

async def lastlog_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin command: /lastlog [n / file] - Menampilkan atau mengunduh log kegagalan bot terbaru."""
    sender_id = update.effective_user.id
    if not is_admin(sender_id):
        await send_or_edit(update, "⛔ Anda bukan admin.")
        return

    from pathlib import Path
    try:
        from config.settings import RESULTS_DIR
        debug_dir = Path(RESULTS_DIR) / "debug"
    except Exception:
        debug_dir = Path("results") / "debug"

    master_log = debug_dir / "failures.log"
    if not master_log.exists() or master_log.stat().st_size == 0:
        await send_or_edit(update, "ℹ️ *Belum ada catatan log kegagalan (`failures.log`) yang tersimpan di bot.*")
        return

    args = context.args or []
    if args and args[0].lower() in ("file", "all", "full", "doc"):
        try:
            with open(master_log, "rb") as f:
                await update.effective_message.reply_document(
                    document=f,
                    filename="failures.log",
                    caption="📂 *Master Log Kegagalan Bot (`failures.log`)*\n━━━━━━━━━━━━━━━━━━━━\nBerisi seluruh rekaman insiden error CapCut & Canva.",
                    parse_mode="Markdown"
                )
            return
        except Exception as e:
            await send_or_edit(update, f"⚠️ Gagal mengirim file log: {e}")
            return

    try:
        lines_to_show = 35
        if args and args[0].isdigit():
            lines_to_show = min(int(args[0]), 80)

        with open(master_log, "r", encoding="utf-8", errors="replace") as f:
            all_lines = f.readlines()

        tail_lines = all_lines[-lines_to_show:] if len(all_lines) > lines_to_show else all_lines
        content = "".join(tail_lines)

        msg = (
            f"📋 *LOG KEGAGALAN TERAKHIR ({len(tail_lines)} baris)*\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"```text\n{content[-3500:]}\n```\n"
            f"💡 _Ketik `/lastlog file` untuk mengunduh seluruh file log lengkap._"
        )
        await send_or_edit(update, msg)
    except Exception as e:
        await send_or_edit(update, f"⚠️ Gagal membaca log: {e}")

last_log_command = lastlog_command


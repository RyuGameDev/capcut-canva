from datetime import datetime

def format_banner_text() -> str:
    return (
        "🤖 *AUTOMATION SUITE ENGINE • TELEGRAM BOT*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "👑 *Developer:* `ryudev (ryujin)`\n"
        "🛡️ *Engine:* Google Chrome Native Stealth Automation\n"
        "🌐 *Anti-Detection:* 100% Bebas Blokir IP & Cloudflare\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "Silakan pilih engine yang ingin Anda gunakan:"
    )

def format_capcut_header(credits: int, user_settings: dict) -> str:
    hl = "Headless" if user_settings.get("headless", True) else "GUI Visible"
    domain = user_settings.get("mailback_domain", "ryudev.site")
    return (
        "🎬 *CAPCUT AUTOMATION ENGINE (PRO EDITION)*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"💳 *Saldo Token Anda:* `{credits} Token`\n"
        f"⚙️ *Konfigurasi:* `{hl}` | `@{domain}`\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "Silakan pilih menu CapCut di bawah ini:"
    )

def format_canva_header(credits: int, user_settings: dict) -> str:
    hl = "Headless" if user_settings.get("headless", True) else "GUI Visible"
    domain = user_settings.get("mailback_domain", "ryudev.site")
    return (
        "🎨 *CANVA AUTOMATION ENGINE (PRO EDITION)*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"💳 *Saldo Token Anda:* `{credits} Token`\n"
        f"⚙️ *Konfigurasi:* `{hl}` | `@{domain}`\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "Silakan pilih menu Canva di bawah ini:"
    )

def format_alightmotion_header(credits: int, user_settings: dict) -> str:
    domain = user_settings.get("mailback_domain", "ryudev.site")
    return (
        "⚡ *ALIGHT MOTION PRO ENGINE (PURE REST API)*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"💳 *Saldo Token Anda:* `{credits} Token`\n"
        f"⚙️ *Engine Mode:* `100% REST API (Super Fast & Light)`\n"
        f"📧 *Domain Temp-Mail:* `@{domain}`\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "Silakan pilih menu Alight Motion di bawah ini:"
    )


def format_progress_text(title: str, step: str, tx_id: str, cost: int) -> str:
    return (
        f"⚡ *{title}*\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🆔 *ID Transaksi:* `{tx_id}`\n"
        f"💎 *Hold Token:* `{cost} Token`\n"
        f"🔄 *Status:* `{step}`\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"_Mohon tunggu, browser otomatis sedang berjalan..._"
    )

def format_canva_success_card(
    email: str,
    plan_name: str = "Canva Pro 30D Trial",
    cashier_url: str = "",
    is_autopay: bool = False,
    notes: str = ""
) -> str:
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    clean_email = email.split(":", 1)[0].strip() if ":" in email else email.strip()
    tempmail_url = f"https://tempmail.ryudev.id/{clean_email}" if clean_email and "@" in clean_email else ""
    title = "🎉 *CANVA PRO BERHASIL DIAKTIFKAN!*" if is_autopay else "🎉 *CANVA CHECKOUT BERHASIL!*"

    lines = [
        title,
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        f"⏰ *Waktu:* `{now_str}`",
        f"🛠️ *Engine:* `CANVA AUTOMATION`",
        f"📦 *Plan:* `{plan_name}`",
        f"📧 *Email:* `{clean_email}`",
    ]

    if tempmail_url:
        lines.append(f"📬 *Akses Email (OTP Login):*\n`{tempmail_url}`")
        lines.append(f"📋 *Format Cepat:*\n`{clean_email}|{tempmail_url}`")
    else:
        lines.append(f"📋 *Format Cepat:* `{clean_email}`")

    if is_autopay:
        lines.append("💳 *Status Pembayaran:* `AUTOPAY DANA SUCCESS (PRO AKTIF)`")

    if cashier_url and not is_autopay:
        lines.append(f"\n🔗 *Link Kasir Pembayaran:*\n`{cashier_url}`")

    if notes:
        lines.append(f"\n📌 *Catatan:* {notes}")

    lines.append("━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    lines.append("💡 *Panduan Login Canva:*")
    lines.append("1. Buka Canva -> *Lanjutkan dengan email*")
    lines.append(f"2. Masukkan `{clean_email}` -> Minta kode OTP")
    if tempmail_url:
        lines.append(f"3. Buka tautan akses email di atas untuk mengambil OTP")
    lines.append("━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    lines.append("👑 *Developer:* `ryudev (ryujin)`")
    return "\n".join(lines)

def format_success_card(
    engine: str,
    plan_name: str,
    account_input: str,
    cashier_url: str = "",
    new_email: str = "",
    new_password: str = "",
    is_autopay: bool = False,
    notes: str = ""
) -> str:
    if engine.lower() == "canva":
        target_email = new_email
        if not target_email and account_input:
            target_email = account_input.split(":", 1)[0].strip()
        return format_canva_success_card(
            email=target_email or account_input,
            plan_name=plan_name,
            cashier_url=cashier_url,
            is_autopay=is_autopay,
            notes=notes,
        )

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    header = "🎉 *PROSES BERHASIL DISELESAIKAN!*"
    
    lines = [
        header,
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        f"⏰ *Waktu:* `{now_str}`",
        f"🛠️ *Engine:* `{engine.upper()}`",
        f"📦 *Plan:* `{plan_name}`",
    ]

    if account_input:
        lines.append(f"📧 *Akun Asal:* `{account_input}`")

    # Ambil password original dari account_input jika berformat email:password
    orig_pwd = ""
    if account_input and ":" in account_input:
        parts = account_input.split(":", 1)
        if len(parts) > 1 and parts[1].strip():
            orig_pwd = parts[1].strip()

    # Password efektif: jika new_password ada gunakan itu, jika tidak ada gunakan password asal, fallback 'masuk123'
    effective_pwd = (new_password or "").strip() or orig_pwd or "masuk123"

    if new_email:
        lines.append(f"📬 *Email Tertaut:* `{new_email}`")
        if new_password:
            lines.append(f"🔑 *Password Baru:* `{new_password}`")
        lines.append(f"📋 *Format Cepat:* `{new_email}:{effective_pwd}`")
    elif account_input and ":" in account_input:
        lines.append(f"📋 *Format Cepat:* `{account_input}`")

    if is_autopay:
        lines.append("💳 *Status Pembayaran:* `AUTOPAY DANA SUCCESS (AKTIF)`")

    if cashier_url:
        lines.append(f"\n🔗 *Link Kasir Pembayaran:*\n`{cashier_url}`")

    if notes:
        lines.append(f"\n📌 *Catatan:* {notes}")

    lines.append("━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    lines.append("✨ _Credit Anda telah dipotong sesuai tarif._")
    lines.append("👑 *Developer:* `ryudev (ryujin)`")
    return "\n".join(lines)

def format_refund_card(
    engine: str,
    action: str,
    cost: int,
    balance: int,
    reason: str,
    tx_id: str
) -> str:
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return (
        "❌ *PROSES GAGAL - TOKEN TELAH DI-REFUND!* 🔄\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"⏰ *Waktu:* `{now_str}`\n"
        f"🛠️ *Engine:* `{engine.upper()}` | `{action}`\n"
        f"🆔 *ID Transaksi:* `{tx_id}`\n"
        f"⚠️ *Alasan:* `{reason}`\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"💰 *Status Refund:* `+ {cost} Token Dikembalikan ke Saldo`\n"
        f"💳 *Saldo Anda Sekarang:* `{balance} Token`\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "_Jangan khawatir, token Anda aman dan tidak terpotong saat eksekusi gagal._"
    )

def format_profile_card(user: dict) -> str:
    user_id = user.get("user_id")
    username = f"@{user.get('username')}" if user.get("username") else "None"
    credits = user.get("credits", 0)
    engine = user.get("engine", "capcut").upper()
    settings = user.get("settings", {})
    hl = "Headless" if settings.get("headless", True) else "GUI Visible"
    domain = settings.get("mailback_domain", "ryudev.site")

    return (
        "👤 *PROFIL PENGGUNA & SALDO TOKEN*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🆔 *Telegram ID:* `{user_id}`\n"
        f"👤 *Username:* {username}\n"
        f"💎 *Saldo Token:* `{credits} Token`\n"
        f"🎯 *Engine Aktif:* `{engine}`\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "⚙️ *Preferensi Anda:*\n"
        f"• Mode Browser: `{hl}`\n"
        f"• Domain Catch-All: `@{domain}`\n"
        f"• Default Password: `{settings.get('default_password', 'masuk123')}`\n"
        f"• Timeout Browser: `{settings.get('browser_timeout', 60)} Detik`\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "💡 *Sistem Biaya Token:*\n"
        "• Get Link Only: `1 Token`\n"
        "• Autopay DANA Only: `2 Token`\n"
        "• Get Link + Autopay: `3 Token`\n"
        "• Ganti Email CapCut: `1 Token`\n"
        "• Alight Motion Pro Mass: `1 Token = 10 Akun`\n"
        "• Alight Motion Manual: `1 Token`\n"
        "🔄 _Auto-Refund aktif jika proses gagal!_"
    )

def format_am_success_card(
    email: str,
    tempmail_url: str = "",
    verif_data: dict | None = None,
    is_manual: bool = False
) -> str:
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    expiry_str = "1 Tahun (Active Auto-Renew)"
    if verif_data and isinstance(verif_data, dict):
        result = verif_data.get("result", {})
        expiry_ms = result.get("expiryTimeMillis")
        if expiry_ms:
            try:
                expiry_str = datetime.fromtimestamp(int(expiry_ms) / 1000.0).strftime("%Y-%m-%d %H:%M:%S")
            except Exception:
                pass

    lines = [
        "🎉 *ALIGHT MOTION PRO BERHASIL DIAKTIFKAN!*",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        f"⏰ *Waktu:* `{now_str}`",
        f"🛠️ *Engine:* `ALIGHT MOTION PRO (PURE REST API)`",
        f"📧 *Email Target:* `{email}`",
        f"✨ *Status:* `SUKSES (PRO AKTIF)`",
        f"⏳ *Masa Berlaku:* `{expiry_str}`",
    ]
    if tempmail_url:
        lines.append(f"📬 *TempMail Inbox:* `{tempmail_url}`")
        lines.append(f"📋 *Format Cepat:* `{email}|{tempmail_url}`")
    else:
        lines.append(f"📋 *Format Cepat:* `{email}`")

    lines.append("━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    lines.append("👑 *Developer:* `ryudev (ryujin)`")
    return "\n".join(lines)

def format_am_mass_card(
    total_requested: int,
    success_count: int,
    failed_count: int,
    cost_charged: int,
    success_list: list,
) -> str:
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines = [
        "🎉 *ALIGHT MOTION PRO MASS GENERATE SELESAI!*",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        f"⏰ *Waktu:* `{now_str}`",
        f"📦 *Total Permintaan:* `{total_requested} Akun`",
        f"✅ *Sukses Dibuat:* `{success_count} Akun`",
        f"❌ *Gagal:* `{failed_count} Akun`",
        f"💳 *Token Terpakai:* `{cost_charged} Token`",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        "📋 *DAFTAR AKUN JADI (Format Cepat):*",
    ]
    # Tampilkan hingga 15 akun langsung di pesan
    preview_list = success_list[:15]
    for item in preview_list:
        lines.append(f"`{item.get('quick_format', item.get('email', ''))}`")

    if len(success_list) > 15:
        remaining = len(success_list) - 15
        lines.append(f"\n_...dan {remaining} akun lainnya disertakan dalam lampiran file._")

    lines.append("━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    lines.append("✨ _Akun aktif 1 Tahun Pro siap digunakan/dijual._")
    lines.append("👑 *Developer:* `ryudev (ryujin)`")
    return "\n".join(lines)


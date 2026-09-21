from telegram import InlineKeyboardButton, InlineKeyboardMarkup

def get_engine_keyboard(is_admin: bool = False) -> InlineKeyboardMarkup:
    """Keyboard utama pemilihan engine: CapCut vs Canva vs Alight Motion."""
    keyboard = [
        [
            InlineKeyboardButton("🎬 CapCut Pro Engine", callback_data="engine:capcut"),
            InlineKeyboardButton("🎨 Canva Pro Engine", callback_data="engine:canva"),
        ],
        [
            InlineKeyboardButton("⚡ Alight Motion Pro Engine (Pure REST API)", callback_data="engine:alightmotion"),
        ],
        [
            InlineKeyboardButton("💳 Saldo Token & Profil", callback_data="user:profile"),
            InlineKeyboardButton("⚙️ Pengaturan Saya", callback_data="user:settings"),
        ],
        [
            InlineKeyboardButton("🎁 Redeem Kode Voucher", callback_data="user:redeem"),
            InlineKeyboardButton("📖 Panduan & Developer", callback_data="common:about"),
        ]
    ]
    if is_admin:
        keyboard.append([
            InlineKeyboardButton("👑 Panel Admin (Atur Harga & Voucher)", callback_data="admin:panel")
        ])
    return InlineKeyboardMarkup(keyboard)

def get_capcut_menu_keyboard(pricing: dict | None = None) -> InlineKeyboardMarkup:
    """Menu CapCut Engine dengan harga token dinamis."""
    cc_pricing = (pricing or {}).get("capcut", {})
    c_gl = cc_pricing.get("getlink", 1)
    c_glp = cc_pricing.get("getlink_pay", 3)
    c_p = cc_pricing.get("pay", 2)
    c_le = cc_pricing.get("link_email", 1)

    keyboard = [
        [
            InlineKeyboardButton(f"⚡ [1] GET LINK CHECKOUT ONLY ({c_gl} Token)", callback_data="capcut:getlink"),
        ],
        [
            InlineKeyboardButton(f"🚀 [2] GET LINK + AUTOPAY DANA ({c_glp} Token)", callback_data="capcut:getlink_pay"),
        ],
        [
            InlineKeyboardButton(f"💳 [3] AUTOPAY DANA ONLY ({c_p} Token)", callback_data="capcut:pay_only"),
        ],
        [
            InlineKeyboardButton(f"🔄 [4] TAUTKAN / GANTI EMAIL AKUN PRO ({c_le} Token)", callback_data="capcut:link_email"),
        ],
        [
            InlineKeyboardButton("⚙️ [5] PENGATURAN MEDIA & DOMAIN", callback_data="user:settings"),
            InlineKeyboardButton("ℹ️ [6] INFO DEV", callback_data="common:about"),
        ],
        [
            InlineKeyboardButton("🔄 Ganti Engine", callback_data="nav:home"),
            InlineKeyboardButton("🏠 Menu Utama", callback_data="nav:home"),
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_canva_menu_keyboard(pricing: dict | None = None) -> InlineKeyboardMarkup:
    """Menu Canva Engine dengan harga token dinamis."""
    cn_pricing = (pricing or {}).get("canva", {})
    c_gl = cn_pricing.get("getlink", 1)
    c_glp = cn_pricing.get("getlink_pay", 3)
    c_p = cn_pricing.get("pay", 2)

    keyboard = [
        [
            InlineKeyboardButton(f"⚡ [1] GET LINK CHECKOUT ONLY ({c_gl} Token)", callback_data="canva:getlink"),
        ],
        [
            InlineKeyboardButton(f"🚀 [2] GET LINK + AUTOPAY DANA ({c_glp} Token)", callback_data="canva:getlink_pay"),
        ],
        [
            InlineKeyboardButton(f"💳 [3] AUTOPAY DANA ONLY ({c_p} Token)", callback_data="canva:pay_only"),
        ],
        [
            InlineKeyboardButton("⚙️ [4] PENGATURAN ENGINE & NOKOS", callback_data="user:settings"),
            InlineKeyboardButton("ℹ️ [5] INFO DEV", callback_data="common:about"),
        ],
        [
            InlineKeyboardButton("🔄 Ganti Engine", callback_data="nav:home"),
            InlineKeyboardButton("🏠 Menu Utama", callback_data="nav:home"),
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_canva_success_keyboard(cashier_url: str = "", tempmail_url: str = "") -> InlineKeyboardMarkup:
    """Keyboard aksi setelah pembuatan akun Canva sukses."""
    keyboard = []
    top_row = []
    if cashier_url:
        top_row.append(InlineKeyboardButton("💳 Link Kasir DANA", url=cashier_url))
    if tempmail_url:
        top_row.append(InlineKeyboardButton("📬 Buka TempMail (OTP)", url=tempmail_url))
    if top_row:
        keyboard.append(top_row)

    keyboard.append([
        InlineKeyboardButton("🎨 Menu Canva", callback_data="engine:canva"),
        InlineKeyboardButton("🏠 Menu Utama", callback_data="nav:home"),
    ])
    return InlineKeyboardMarkup(keyboard)

def get_alightmotion_menu_keyboard(pricing: dict | None = None) -> InlineKeyboardMarkup:
    """Menu Alight Motion Engine dengan harga token dinamis."""
    am_pricing = (pricing or {}).get("alightmotion", {})
    rate = am_pricing.get("rate_per_token", 10)
    c_manual = am_pricing.get("manual", 1)

    keyboard = [
        [
            InlineKeyboardButton(f"⚡ [1] AUTO MASS GENERATE (1 Token = {rate} Akun)", callback_data="alightmotion:mass_start"),
        ],
        [
            InlineKeyboardButton(f"✍️ [2] MANUAL VERIFIKASI EMAIL ({c_manual} Token)", callback_data="alightmotion:manual_start"),
        ],
        [
            InlineKeyboardButton("⚙️ [3] PENGATURAN DOMAIN", callback_data="user:settings"),
            InlineKeyboardButton("ℹ️ [4] INFO DEV", callback_data="common:about"),
        ],
        [
            InlineKeyboardButton("🔄 Ganti Engine", callback_data="nav:home"),
            InlineKeyboardButton("🏠 Menu Utama", callback_data="nav:home"),
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_alightmotion_mass_presets_keyboard() -> InlineKeyboardMarkup:
    """Keyboard Pilihan Preset Jumlah Akun Alight Motion Mass Generate."""
    keyboard = [
        [
            InlineKeyboardButton("📦 10 Akun (1 Token)", callback_data="am_preset:10"),
            InlineKeyboardButton("📦 20 Akun (2 Token)", callback_data="am_preset:20"),
        ],
        [
            InlineKeyboardButton("📦 30 Akun (3 Token)", callback_data="am_preset:30"),
            InlineKeyboardButton("📦 50 Akun (5 Token)", callback_data="am_preset:50"),
        ],
        [
            InlineKeyboardButton("✍️ Ketik Jumlah Kustom", callback_data="am_preset:custom"),
            InlineKeyboardButton("❌ Batal", callback_data="nav:cancel"),
        ]
    ]
    return InlineKeyboardMarkup(keyboard)


def get_admin_panel_keyboard() -> InlineKeyboardMarkup:
    """Keyboard Panel Admin untuk kelola harga & voucher."""
    keyboard = [
        [
            InlineKeyboardButton("💲 Cek & Atur Tarif Harga", callback_data="admin:prices"),
            InlineKeyboardButton("🎁 Buat Kode Redeem", callback_data="admin:createredeem"),
        ],
        [
            InlineKeyboardButton("📋 List Voucher Aktif", callback_data="admin:listredeem"),
            InlineKeyboardButton("📊 Statistik Pengguna", callback_data="admin:stats"),
        ],
        [
            InlineKeyboardButton("🏠 Kembali ke Menu Utama", callback_data="nav:home"),
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_admin_redeem_keyboard() -> InlineKeyboardMarkup:
    """Keyboard Pilihan Preset Buat Kode Redeem."""
    keyboard = [
        [
            InlineKeyboardButton("💎 +5 Token (1x)", callback_data="admin:quickredeem:5:1"),
            InlineKeyboardButton("💎 +10 Token (1x)", callback_data="admin:quickredeem:10:1"),
        ],
        [
            InlineKeyboardButton("💎 +25 Token (1x)", callback_data="admin:quickredeem:25:1"),
            InlineKeyboardButton("💎 +50 Token (1x)", callback_data="admin:quickredeem:50:1"),
        ],
        [
            InlineKeyboardButton("👥 +10 Token (5x Pakai)", callback_data="admin:quickredeem:10:5"),
            InlineKeyboardButton("👥 +25 Token (10x Pakai)", callback_data="admin:quickredeem:25:10"),
        ],
        [
            InlineKeyboardButton("📋 List Voucher", callback_data="admin:listredeem"),
            InlineKeyboardButton("🔙 Kembali ke Panel Admin", callback_data="admin:panel"),
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_admin_redeem_result_keyboard() -> InlineKeyboardMarkup:
    """Keyboard setelah kode redeem berhasil dibuat."""
    keyboard = [
        [
            InlineKeyboardButton("🎁 Buat Kode Lagi", callback_data="admin:createredeem"),
            InlineKeyboardButton("📋 List Voucher", callback_data="admin:listredeem"),
        ],
        [
            InlineKeyboardButton("👑 Panel Admin", callback_data="admin:panel"),
            InlineKeyboardButton("🏠 Menu Utama", callback_data="nav:home"),
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_capcut_plan_keyboard() -> InlineKeyboardMarkup:
    """Pilihan Plan CapCut."""
    keyboard = [
        [
            InlineKeyboardButton("💎 [1] Trial 7D (Wajib Rp 0 / Elig)", callback_data="capcut_plan:trial_7d"),
        ],
        [
            InlineKeyboardButton("👥 [2] Teams 7 Seat", callback_data="capcut_plan:teams_7seat"),
        ],
        [
            InlineKeyboardButton("❌ Batal", callback_data="nav:cancel"),
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_canva_plan_keyboard() -> InlineKeyboardMarkup:
    """Pilihan Plan Canva."""
    keyboard = [
        [
            InlineKeyboardButton("🏢 [1] Trial 30D (Canva Business)", callback_data="canva_plan:business"),
        ],
        [
            InlineKeyboardButton("👑 [2] Trial 30D (Canva Pro)", callback_data="canva_plan:pro"),
        ],
        [
            InlineKeyboardButton("❌ Batal", callback_data="nav:cancel"),
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_canva_account_choice_keyboard() -> InlineKeyboardMarkup:
    """Pilihan akun Canva: Auto-generate via Mailback atau Manual."""
    keyboard = [
        [
            InlineKeyboardButton("⚡ Auto-Generate via Mailback (@domain)", callback_data="canva_acc:auto"),
        ],
        [
            InlineKeyboardButton("✍️ Input Akun Manual (email:password)", callback_data="canva_acc:manual"),
        ],
        [
            InlineKeyboardButton("❌ Batal", callback_data="nav:cancel"),
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_settings_keyboard(settings: dict) -> InlineKeyboardMarkup:
    """Menu Pengaturan Mandiri User."""
    hl_status = "ON (Tersembunyi)" if settings.get("headless", True) else "OFF (Tampil GUI)"
    domain = settings.get("mailback_domain", "ryudev.site")
    pwd = settings.get("default_password", "masuk123")
    tout = settings.get("browser_timeout", 60)
    proxy_val = settings.get("proxy", "").strip()
    proxy_label = "Aktif (Tersimpan)" if proxy_val else "Nonaktif (Direct)"

    keyboard = [
        [
            InlineKeyboardButton(f"🖥️ Headless Mode: {hl_status}", callback_data="set_toggle:headless"),
        ],
        [
            InlineKeyboardButton(f"🌐 Proxy Browser: {proxy_label}", callback_data="set_prompt:proxy"),
        ],
        [
            InlineKeyboardButton(f"📧 Domain Catch-All: @{domain}", callback_data="set_prompt:domain"),
        ],
        [
            InlineKeyboardButton(f"🔒 Password Default: {pwd}", callback_data="set_prompt:pwd"),
        ],
        [
            InlineKeyboardButton(f"⏱️ Browser Timeout: {tout}s", callback_data="set_prompt:timeout"),
        ],
        [
            InlineKeyboardButton("🔙 Kembali ke Menu Engine", callback_data="nav:current_engine"),
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_cancel_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton("❌ Batal", callback_data="nav:cancel")]])

def get_capcut_email_choice_keyboard() -> InlineKeyboardMarkup:
    """Keyboard pilihan metode email untuk tautkan email & reset password CapCut."""
    keyboard = [
        [
            InlineKeyboardButton("🎲 Default (@ryudev.site)", callback_data="cc_email_choice:default"),
        ],
        [
            InlineKeyboardButton("✏️ Pakai Email Sendiri", callback_data="cc_email_choice:custom"),
        ],
        [
            InlineKeyboardButton("❌ Batalkan", callback_data="nav:cancel"),
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_capcut_link_confirm_keyboard(is_pay: bool = False) -> InlineKeyboardMarkup:
    """Keyboard konfirmasi apakah mau tautkan email & ganti password CapCut."""
    no_label = "⏩ Tidak (Hanya Ambil Link & Bayar)" if is_pay else "⏩ Tidak (Hanya Ambil Link Checkout)"
    keyboard = [
        [
            InlineKeyboardButton("✅ Ya, Tautkan Email & Password", callback_data="cc_link_confirm:yes"),
        ],
        [
            InlineKeyboardButton(no_label, callback_data="cc_link_confirm:no"),
        ],
        [
            InlineKeyboardButton("❌ Batalkan", callback_data="nav:cancel"),
        ]
    ]
    return InlineKeyboardMarkup(keyboard)


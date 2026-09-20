# CAPCUT & CANVA AUTOMATION SUITE (TELEGRAM BOT EDITION)
> **Developer:** ryujin (`ryudev`)  
> **Script Ownership:** `ryudev`  
> **Engine:** Google Chrome Native Stealth Automation & Playwright Async  
> **Database:** MongoDB (Motor Async Client)  
> **Platform:** Telegram Bot (`python-telegram-bot` v20+)  

Sistem Bot Telegram resmi yang mengintegrasikan seluruh fitur otomasi **CapCut Pro** dan **Canva Pro / Business** dari versi CLI ke dalam bot interaktif dengan alur yang 100% sama persis, didukung sistem **Credit Token**, **Per-User Configuration**, dan fitur **Auto-Refund Otomatis 100% jika eksekusi gagal**.

---

## 🚀 Fitur Utama

1. **Pemilihan Engine di Awal (Switchable Engine)**:
   - Pengguna dapat memilih antara:
     - 🎬 **CapCut Pro Engine**
     - 🎨 **Canva Pro Engine**
   - Bebas beralih engine kapan saja melalui menu navigasi.

2. **Alur & Menu 100% Sama Persis dengan Versi CLI**:
   - **🎬 CapCut Engine**:
     - `[1]` **GET LINK CHECKOUT ONLY** (1 Token) – Pilihan Plan (Trial 7D Rp 0 / Teams 7 Seat).
     - `[2]` **GET LINK + AUTOPAY DANA** (3 Token) – Google Login ➔ Checkout ➔ Autopay DANA Nokos.
     - `[3]` **AUTOPAY DANA ONLY** (2 Token) – Pembayaran langsung dari link kasir Pipopay.
     - `[4]` **TAUTKAN / GANTI EMAIL AKUN PRO** (1 Token) – Tautkan email Mailback & reset password.
   - **🎨 Canva Engine**:
     - `[1]` **GET LINK CHECKOUT ONLY** (1 Token) – Pilihan Plan (Canva Business 30D / Canva Pro 30D).
     - `[2]` **GET LINK + AUTOPAY DANA** (3 Token) – Registrasi Canva ➔ Cashier DANA ➔ Nokos SMSCode ➔ Basketball Captcha Solver.
     - `[3]` **AUTOPAY DANA ONLY** (2 Token) – Pembayaran langsung dari link kasir DANA Canva.

3. **Sistem Credit & Auto-Refund Otomatis**:
   - Tarif Transaksi:
     - `getlink` = **1 Token**
     - `pay` (Autopay Only) = **2 Token**
     - `getlink + pay` = **3 Token**
   - **Jaminan Auto-Refund**:
     - Saldo di-hold saat task dimulai.
     - Bot mengirimkan status langsung secara live di chat Telegram.
     - **Jika gagal (akun tidak elig, nomor nokos habis, harga bukan Rp 0, atau timeout), token otomatis dikembalikan (refund 100%) ke saldo MongoDB pengguna seketika!**

4. **Pengaturan Mandiri Pengguna (Per-User Preferences)**:
   - Setiap pengguna dapat mengatur preferensinya masing-masing yang tersimpan di MongoDB:
     - Mode Browser: `Headless (Tersembunyi)` atau `GUI Visible (Muncul Jendela)`.
     - Domain Catch-All Mailback: misal `@ryudev.site` atau domain kustom.
     - API Key SMSCODE.GG pribadi (opsional).
     - Password Default Baru.
     - Browser Timeout.

5. **Perintah Khusus Admin**:
   - `/addcredit <user_id> <jumlah>` – Tambah token ke saldo pengguna.
   - `/setcredit <user_id> <jumlah>` – Atur jumlah pasti token pengguna.
   - `/userinfo <user_id>` – Cek info pengguna, saldo token, dan tanggal pendaftaran.
   - `/stats` – Cek jumlah total pengguna terdaftar.

---

## 📁 Struktur Folder `./bottele`

```
bottele/
├── bot.py                  # Entrypoint Bot Telegram (Runner)
├── run_bot.bat             # Shortcut Windows klik 2x (Menu Install & Run)
├── requirements.txt        # Library Python (python-telegram-bot, motor, pymongo, dll)
├── .env.example            # Template konfigurasi bot & database
├── .env                    # Konfigurasi aktif (Token Bot, Mongo URI, Admin ID)
├── README.md               # Dokumentasi lengkap
├── config/
│   ├── __init__.py
│   └── settings.py         # Pengaturan pricing token, path, dan env
├── database/
│   ├── __init__.py
│   ├── connection.py       # Koneksi async MongoDB (Motor)
│   ├── models.py           # Skema User, Settings, dan Transaksi
│   └── repository.py       # Operasi database CRUD, Deduct & Auto-Refund
├── handlers/
│   ├── __init__.py
│   ├── common.py           # Start, Switch Engine, Profile, About
│   ├── capcut_flow.py      # Alur interaktif CapCut persis CLI
│   ├── canva_flow.py       # Alur interaktif Canva persis CLI
│   ├── settings_flow.py    # Pengaturan mandiri preferensi user
│   └── admin_flow.py       # Command admin kelola credit & user
├── services/
│   ├── __init__.py
│   ├── runner_bridge.py    # Bridge proteksi token, live progress & auto-refund
│   ├── capcut_bridge.py    # Jembatan ke engine otomasi CapCut
│   └── canva_bridge.py     # Jembatan ke engine otomasi Canva
└── utils/
    ├── __init__.py
    ├── keyboards.py        # Keyboard inline menu & tombol navigasi
    └── formatters.py       # Format card hasil ala CLI ryudev
```

---

## ⚙️ Cara Setup & Menjalankan Bot

### 1. Dapatkan Token Bot Telegram
1. Buka Telegram dan cari [@BotFather](https://t.me/BotFather).
2. Ketik `/newbot` dan ikuti instruksi hingga mendapatkan **Bot Token**.

### 2. Konfigurasi File `.env`
Buka file `bottele/.env` lalu isi:
```env
BOT_TOKEN=123456789:ABCdefGhIJKlmNoPQRsTUVwxyZ
MONGO_URI=mongodb://localhost:27017
MONGO_DB_NAME=capcut_canva_bot
ADMIN_IDS=123456789
DEFAULT_USER_CREDITS=10
```
> **Catatan MongoDB:** Anda bisa menggunakan MongoDB lokal (`mongodb://localhost:27017`) atau MongoDB Atlas cloud gratis (`mongodb+srv://...`).

### 3. Menjalankan via Windows (`run_bot.bat`)
1. Cukup klik 2x file **`run_bot.bat`**.
2. Pilih menu:
   - `[1]` **Install Dependencies** (jika pertama kali setup).
   - `[2]` **Jalankan Bot Telegram** (`bot.py`).

### 4. Menjalankan via Terminal / CMD
```bash
cd bottele
python bot.py
```

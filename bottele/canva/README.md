# CANVA AUTOMATION ENGINE (CLI PROFESSIONAL EDITION)
> **Developer:** ryujin (`ryudev`)  
> **Script Ownership:** `ryudev`  
> **Engine:** Google Chrome Native Stealth Automation  

Versi Standalone CLI berkinerja tinggi untuk klaim **Canva Pro / Business Trial 30 Hari (Rp 0 / DANA)** dengan **Fitur Lengkap Autopay DANA via SMSCODE.GG (Nokos Virtual Number)** persis seperti `capcut2`.

---

## 📁 Struktur Folder
```
canva/
├── main.py                # File utama aplikasi CLI (Entrypoint)
├── main.bat               # Shortcut all-in-one klik 2x untuk Windows
├── config/                # Paket konfigurasi aplikasi
│   ├── __init__.py
│   └── settings.py        # Pengaturan path, timeout, .env, Mailback & SMSCode
├── services/
│   ├── __init__.py
│   └── checkout.py        # Engine Playwright: Canva Register + DANA Cashier + Full Autopay Nokos
├── utils/
│   ├── __init__.py
│   ├── helpers.py         # Deteksi Chrome, stealth script, human click/type, solver captcha basket DANA
│   ├── logger.py          # Log terminal berwarna
│   ├── mailback.py        # Client Temp-Mail API (Mailback @ryudev.site)
│   ├── smscode.py         # Client SMSCODE.GG (Order nomor virtual DANA + auto-read OTP)
│   └── user_agent.py      # Random Windows Chrome User Agent & Sec-CH-UA
├── data/
│   ├── emails.txt         # Daftar target email (1 per baris)
│   └── linkcashier.txt    # Daftar link DANA Cashier untuk mode Autopay Only
├── results/
│   ├── trial_30d.txt      # Hasil link checkout DANA Cashier
│   ├── autopay_success.txt# Hasil Autopay DANA yang berhasil diselesaikan
│   └── failed.txt         # Log akun yang gagal beserta alasannya
├── .env                   # Konfigurasi Mailback, SMSCode & environment
├── .env.example           # Template environment
└── click.txt              # Catatan panduan klik elemen DOM Canva
```

---

## 🚀 Fitur & Pilihan Menu CLI (100% Persis `capcut2`)

1. **`[1]` GET LINK CHECKOUT ONLY (Trial 30D Rp 0 / Canva Business)**
   - Mendaftarkan akun Canva via email OTP.
   - Melewati onboarding dan memilih paket Canva Business / Pro Trial 30 Hari.
   - Memilih pembayaran DANA (`BOKU_DANA`) dan memicu popup cashier.
   - Menyimpan link kasir DANA ke `results/trial_30d.txt` dan `data/linkcashier.txt`.

2. **`[2]` GET LINK + AUTOPAY DANA (Reg Canva -> Cashier -> DANA Nokos Autopay)**
   - Menjalankan seluruh alur registrasi Canva hingga mendapatkan link kasir DANA.
   - **Langsung mengeksekusi Autopay DANA:**
     - Memesan nomor virtual DANA otomatis dari **SMSCODE.GG**.
     - Memasukkan nomor ke halaman DANA.
     - Menyelesaikan Captcha Basket DANA (`Basketball Solver`).
     - Konfirmasi nomor baru / unregistered -> klik REGISTER.
     - Menunggu cooldown 60 detik & klik `RESEND VIA SMS`.
     - Polling SMS OTP dari SMSCODE.GG dan mengisikannya ke DANA.
     - Mengatur PIN DANA baru (`951236`).
     - Menyelesaikan aktivasi Canva Trial 30 Hari secara otomatis!
   - Hasil sukses tersimpan di `results/autopay_success.txt`.

3. **`[3]` AUTOPAY DANA ONLY (Lanjutkan dari `data/linkcashier.txt`)**
   - Membaca daftar link kasir DANA yang sudah ada di `data/linkcashier.txt`.
   - Menjalankan otomasi pengisian nomor Nokos, OTP & PIN DANA langsung tanpa registrasi Canva ulang.
   - Link yang berhasil otomatis dipotong dari `data/linkcashier.txt`.

4. **`[4]` PENGATURAN CONFIG ENGINE & NOKOS**
   - Toggle Headless Browser (On / Off).
   - Ubah domain default Mailback Temp-Mail (`@ryudev.site`).
   - Ubah API Key SMSCODE.GG (untuk saldo / akun Nokos virtual DANA).
   - Ubah timeout browser.

5. **`[5]` INFORMASI DEVELOPER & SPESIFIKASI SCRIPT (ryudev)**

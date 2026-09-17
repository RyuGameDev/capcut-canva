# CAPCUT AUTOMATION ENGINE (CLI PROFESSIONAL EDITION)
> **Developer:** ryujin (`ryudev`)  
> **Script Ownership:** `ryudev`  
> **Engine:** Google Chrome Native Stealth Automation  

Versi Standalone CLI berkinerja tinggi tanpa Bot Telegram, tanpa MongoDB, dan tanpa Proxy.
Didesain khusus untuk dijalankan langsung di PC / Laptop (Windows) menggunakan Google Chrome asli dan koneksi internet lokal sehingga **100% bebas dari blokir IP Datacenter dan CAPTCHA Cloudflare**.

---

## 📁 Struktur Folder
```
CAPCUT_CLI/
├── main.py                # File utama aplikasi CLI (Entrypoint)
├── config/                # Paket konfigurasi aplikasi
│   ├── __init__.py        # Re-export modul konfigurasi
│   └── settings.py        # Pengaturan path, timeout, plan, dan .env
├── requirements.txt       # Library Python
├── .env                   # Variabel lingkungan & kredensial IMAP
├── .env.example           # Contoh template variabel lingkungan
├── .gitignore             # Pengabaian file sensitif untuk Git
├── main.bat               # Shortcut all-in-one klik 2x (Menu Install & Run Tools)
├── services/
│   ├── checkout.py        # Alur Playwright Google Login & Upgrade CapCut
│   └── reset.py           # Alur Reset Password via IMAP
├── utils/
│   ├── helpers.py         # Deteksi Chrome & injeksi stealth
│   ├── logger.py          # Log terminal berwarna
│   └── user_agent.py      # User Agent acak Windows Chrome
├── data/
│   ├── google.txt         # Daftar akun Google (email:password)
│   ├── linkcashier.txt    # Daftar link Cashier Pipopay untuk mode Autopay Only
│   └── reset.txt          # Daftar akun yang mau di-reset
└── results/
    ├── trial_7d.txt       # Hasil link checkout Trial 7D (Rp 0)
    ├── teams_7seat.txt    # Hasil link checkout Teams (7 Seat)
    ├── autopay_success.txt# Hasil Autopay DANA Only yang berhasil
    ├── reset_success.txt  # Hasil akun yang berhasil di-reset
    └── failed.txt         # Log akun yang gagal beserta alasannya
```

---

## 🚀 Cara Penggunaan di Windows

1. **Jalankan `main.bat`:**
   * Cukup klik 2x file **`main.bat`**.
   * Menu utama akan menampilkan pilihan:
     * `[1]` **Install Dependencies** (Pilih ini jika pertama kali setup atau ingin mengupdate library & Playwright).
     * `[2]` **Jalankan Tools** (Langsung menjalankan CapCut Automation Engine).
     * `[0]` **Keluar**

2. **Konfigurasi Akun & IMAP:**
   * Masukkan akun Google di `data/google.txt` dengan format `email:password` (1 baris per akun).
   * **Domain Ganti Email (Opsional):** Jika ingin CapCut otomatis menautkan email baru (catch-all) setelah checkout, isi `NEW_EMAIL_DOMAIN=domainkamu.com` di `.env` (atau masukkan saat prompt CLI).
   * **IMAP (Untuk OTP Ganti Email & Reset Password):** Buka file **`.env`** lalu isi `IMAP_USER` dan `IMAP_PASS` (menggunakan 16-digit Google App Password). Konfigurasi ini juga dapat diinput langsung secara otomatis via CLI.

3. **Menjalankan Otomasi:**
   * Di dalam menu tools (`main.py`), pilih mode:
     * `[1]` **Checkout (Trial 7D / Teams 7 Seat)**
       * Pilihan 1: **Trial 7D** (CapCut Pro 7-Day Free Trial - Wajib harga Rp 0 / Elig, jika bukan Rp 0 maka otomatis gagal/tidak elig)
       * Pilihan 2: **Teams 7 Seat** (CapCut Teams - 7 Seats)
     * `[2]` **Reset Password**
     * `[0]` **Keluar**
   * Masukkan jumlah akun yang ingin diproses dan **jumlah tab/proses bersamaan** yang diinginkan (Multi-Tab Concurrency).
   * Otomasi berjalan menggunakan **Google Chrome Asli** yang terinstal di sistem secara terisolasi per proses.

4. **Hasil:**
   * Akun yang berhasil akan otomatis dipotong/dihapus dari `google.txt` atau `reset.txt` sehingga tidak akan terproses ganda jika aplikasi dijalankan ulang.
   * Link pembayaran Cashier akan otomatis tersimpan di folder `results/trial_7d.txt` atau `results/teams_7seat.txt`.

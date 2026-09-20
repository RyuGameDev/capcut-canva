# Alight Motion Pro Generator (Standalone CLI Edition)

> **Developer & Author**: ryudev (ryujin)  
> **Architecture**: 100% Pure REST API (Super Fast, Tanpa Browser / No Playwright)  
> **Temp-Mail Provider**: Railway Mailback API (`@ryudev.site`)

---

## ⚡ Fitur Utama
1. **100% Pure REST API**: Sangat ringan dan cepat, tidak memerlukan download Chromium/Playwright atau proxy.
2. **Auto Mass Generator**:
   - Pembuatan email acak nama Indonesia (`budi`, `joko`, dll) di domain `@ryudev.site`.
   - Mengirim request Magic Link aktivasi otomatis.
   - Polling kotak masuk via Mailback API & ekstrak Firebase Magic Link.
   - Verifikasi instan Alight Motion Pro 1 Tahun (`valid: true`).
   - Concurrency multi-worker (1-20 proses asinkron bersamaan).
3. **Manual Generator**:
   - Input email sendiri (Gmail, Yahoo, TempMail, dll).
   - Opsi kirim magic link atau langsung paste URL Magic Link aktivasi.
   - Verifikasi instan dan cetak kartu detail masa aktif.
4. **Hasil Terstruktur & Cepat**:
   - Format kartu rapi di `results/am_success.txt`.
   - Format satu baris (`email|tempmailUrl`) di `results/am_success_lines.txt` untuk langsung disalin/dijual.
   - Log error di `results/am_failed.txt`.

---

## 🚀 Cara Menjalankan

### Cara 1: Menggunakan File Batch (Windows)
Cukup double-click file:
```cmd
main.bat
```

### Cara 2: Menjalankan via Terminal / CMD / PowerShell
```bash
cd alightmotion
python main.py
```

---

## 📂 Struktur File
```
alightmotion/
├── .env                  # Pengaturan API Key & URL
├── .env.example          # Contoh file environment
├── main.bat              # Launcher batch untuk Windows
├── main.py               # Script Standalone Utama
├── README.md             # Dokumentasi
├── data/
│   └── emails.txt        # Tempat list email manual
└── results/
    ├── am_success.txt    # Hasil kartu detail akun pro
    ├── am_success_lines.txt # Hasil format cepat: email|tempmail_url
    └── am_failed.txt     # Log akun yang gagal
```

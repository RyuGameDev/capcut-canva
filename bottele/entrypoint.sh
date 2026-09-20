#!/bin/bash
set -e

echo "======================================================================"
echo "   CAPCUT & CANVA BOT DOCKER CONTAINER (LINUX X86_64)"
echo "   Engine: Official Google Chrome + GOST + Xvfb Virtual Display"
echo "   Author: ryudev (ryujin)"
echo "======================================================================"

# 0. Bersihkan lock file X11 lama jika container direstart
rm -f /tmp/.X99-lock /tmp/.X11-unix/X99 2>/dev/null || true
pkill -9 Xvfb 2>/dev/null || true
mkdir -p /tmp/.X11-unix 2>/dev/null || true

# 1. Jalankan Xvfb Virtual Display
echo "[1/3] Menjalankan Xvfb di DISPLAY :99..."
Xvfb :99 -screen 0 1280x800x24 -nolisten tcp &
export DISPLAY=:99

# 2. Jalankan GOST Tunnel jika variabel disediakan
# Mendukung format GOST_ARGS atau GOST_FORWARD
if [ -n "$GOST_ARGS" ]; then
    echo "[2/3] Menjalankan GOST dengan argumen kustom:"
    echo "      gost $GOST_ARGS"
    gost $GOST_ARGS &
elif [ -n "$GOST_FORWARD" ]; then
    echo "[2/3] Menjalankan GOST lokal di port 1091 forwarding ke:"
    echo "      $GOST_FORWARD"
    gost -L "socks5://127.0.0.1:1091?udp=true" -F "$GOST_FORWARD" &
else
    echo "[2/3] GOST_ARGS / GOST_FORWARD kosong, melewati peluncuran GOST otomatis."
    echo "      (Pastikan proxy sudah aktif atau berjalan secara eksternal jika diperlukan)."
fi

# Beri jeda 2 detik agar Xvfb & GOST listening sempurna
sleep 2

# Verifikasi binary Google Chrome resmi
CHROME_BIN=$(which google-chrome-stable || which google-chrome || true)
if [ -n "$CHROME_BIN" ]; then
    CHROME_VER=$($CHROME_BIN --version || true)
    echo "[INFO] Terdeteksi Browser: $CHROME_VER ($CHROME_BIN)"
else
    echo "[WARN] Google Chrome tidak ditemukan di PATH, fallback ke default Playwright."
fi

# 3. Jalankan Bot Telegram
echo "[3/3] Menjalankan Telegram Bot (bot.py)..."
echo "======================================================================"
exec python bot.py

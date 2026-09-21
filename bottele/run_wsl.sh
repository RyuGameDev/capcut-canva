#!/bin/bash
set -e

DIR="/opt/bottele"
cd "$DIR"

echo "======================================================================"
echo "   CAPCUT & CANVA BOT - WSL TEST CONTROLLER (UBUNTU X86_64)"
echo "   Developer: ryudev (ryujin)"
echo "======================================================================"

# 1. Pastikan Xvfb aktif di :99
rm -f /tmp/.X99-lock /tmp/.X11-unix/X99 || true
if ! pgrep -f "Xvfb.*:99" > /dev/null; then
    echo "[*] Menjalankan Xvfb Virtual Display (:99)..."
    Xvfb :99 -screen 0 1280x800x24 -nolisten tcp -ac &
    sleep 1
fi
export DISPLAY=:99

echo ""
echo "Pilih mode pengujian di WSL:"
echo "1) Jalankan Bot Telegram (bot.py) - Perhatian: Matikan bot VPS dulu agar token tidak konflik"
echo "2) Pengujian Canva CLI Langsung (canva/main.py)"
echo "3) Test Peluncuran Google Chrome Headless/GUI"
echo "4) Jalankan via Docker Compose di WSL"
echo "5) Keluar"
echo ""
read -p "Masukkan pilihan [1-5]: " opt

case "$opt" in
    1)
        echo "[!] Memulai bot.py di WSL..."
        python3 bot.py
        ;;
    2)
        echo "[*] Memulai Canva CLI test di WSL..."
        python3 canva/main.py
        ;;
    3)
        echo "[*] Menguji Google Chrome di WSL..."
        python3 test_wsl_chrome.py
        ;;
    4)
        echo "[*] Membangun & menjalankan via Docker Compose di WSL..."
        docker compose up -d --build
        docker compose logs -f
        ;;
    *)
        echo "Selesai."
        ;;
esac

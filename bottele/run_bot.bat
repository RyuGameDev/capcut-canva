@echo off
chcp 65001 >nul
title CAPCUT AND CANVA AUTOMATION BOT - RYUDEV
color 0b
cd /d "%~dp0"

:menu
cls
echo ======================================================================
echo    CAPCUT AND CANVA AUTOMATION SUITE - TELEGRAM BOT EDITION
echo    Developer: ryudev (ryujin) - Native Stealth Engine
echo ======================================================================
echo.
echo   [1] Install / Update Dependencies (Requirements and Playwright)
echo   [2] Jalankan Bot Telegram (bot.py)
echo   [3] Cek Konfigurasi .env
echo   [0] Keluar
echo.
echo ======================================================================
set /p choice="  Pilih menu [1/2/3/0]: "

if "%choice%"=="1" goto install_deps
if "%choice%"=="2" goto run_bot
if "%choice%"=="3" goto check_env
if "%choice%"=="0" goto exit_app

echo.
echo   [!] Pilihan tidak valid, silakan coba lagi...
timeout /t 2 >nul
goto menu

:install_deps
cls
echo ======================================================================
echo   [*] Menginstall dependencies requirements.txt...
echo ======================================================================
echo.
python -m pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo.
    echo   [!] Gagal menginstall requirements. Pastikan Python sudah terinstall.
    pause
    goto menu
)
echo.
echo   [*] Memastikan browser Playwright Chromium terinstall...
python -m playwright install chromium
echo.
echo ======================================================================
echo   [OK] Instalasi selesai dengan sukses!
echo   Silakan pilih menu [2] untuk menjalankan bot.
echo ======================================================================
echo.
pause
goto menu

:run_bot
cls
echo ======================================================================
echo   [*] Menjalankan Bot Telegram (bot.py)...
echo ======================================================================
echo.
python bot.py
echo.
echo ======================================================================
echo   [*] Bot berhenti. Tekan tombol apa saja untuk kembali ke menu...
echo ======================================================================
pause >nul
goto menu

:check_env
cls
echo ======================================================================
echo   [*] Memeriksa file konfigurasi .env...
echo ======================================================================
echo.
if not exist ".env" (
    echo   [!] File .env belum ditemukan! Menyalin dari .env.example...
    copy .env.example .env
    echo   [OK] File .env berhasil dibuat. Silakan edit dan masukkan BOT_TOKEN Anda.
) else (
    echo   [OK] File .env sudah ada.
    echo.
    type .env
)
echo.
pause
goto menu

:exit_app
exit /b

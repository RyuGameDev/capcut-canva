@echo off
chcp 65001 >nul
title CAPCUT AUTOMATION ENGINE • BY RYUDEV
color 0b
cd /d "%~dp0"

:menu
cls
echo ======================================================================
echo    CAPCUT AUTOMATION ENGINE (CLI PROFESSIONAL EDITION)
echo    Author / Developer : ryudev (ryujin)
echo ======================================================================
echo.
echo   [1] Install Dependencies (Setup Pertama Kali / Requirements)
echo   [2] Jalankan Tools (Run CapCut Automation Engine)
echo   [0] Keluar (Exit)
echo.
echo ======================================================================
set /p choice="  Pilih menu [1/2/0]: "

if "%choice%"=="1" goto install_deps
if /i "%choice%"=="install" goto install_deps
if "%choice%"=="2" goto run_tools
if /i "%choice%"=="run" goto run_tools
if "%choice%"=="0" goto exit_app
if /i "%choice%"=="exit" goto exit_app

echo.
echo   [!] Pilihan tidak valid, silakan coba lagi...
timeout /t 2 >nul
goto menu

:install_deps
cls
echo ======================================================================
echo    INSTALLASI DEPENDENSI ^& BROWSER ENGINE • BY RYUDEV
echo ======================================================================
echo.
echo   [*] Memeriksa dan menginstall library requirements.txt...
pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo.
    echo   [!] Terjadi kesalahan saat instalasi pip.
    echo   Pastikan Python sudah terinstall dan opsi "Add Python to PATH" dicentang.
    pause
    goto menu
)
echo.
echo   [*] Memeriksa browser Playwright...
playwright install chromium
echo.
echo ======================================================================
echo   [OK] Instalasi selesai dengan sukses!
echo   Silakan pilih menu [2] untuk menjalankan tools.
echo ======================================================================
echo.
pause
goto menu

:run_tools
cls
if exist venv\Scripts\python.exe (
    venv\Scripts\python.exe main.py
) else (
    python main.py
)
echo.
echo ======================================================================
echo   Eksekusi selesai. Kembali ke menu utama.
echo ======================================================================
echo.
pause
goto menu

:exit_app
exit

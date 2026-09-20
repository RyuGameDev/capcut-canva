@echo off
chcp 65001 >nul
title ALIGHT MOTION PRO ENGINE • BY RYUDEV
color 0a
cd /d "%~dp0"

:menu
cls
echo ======================================================================
echo    ALIGHT MOTION PRO ENGINE (PURE REST API STANDALONE)
echo    Author / Developer : ryudev (ryujin)
echo ======================================================================
echo.
echo   [1] Install Dependencies (Setup Requirements: httpx, colorama)
echo   [2] Jalankan Tools (Run Alight Motion Generator)
echo   [0] Keluar (Exit)
echo.
echo ======================================================================
set "choice="
set /p choice="  Pilih menu [1/2/0]: "

if "%choice%"=="1" goto install_deps
if /i "%choice%"=="install" goto install_deps
if "%choice%"=="2" goto run_tools
if /i "%choice%"=="run" goto run_tools
if "%choice%"=="0" goto exit_app
if /i "%choice%"=="exit" goto exit_app

echo.
echo   [!] Pilihan tidak valid, silakan coba lagi...
ping 127.0.0.1 -n 3 >nul
goto menu

:install_deps
cls
echo ======================================================================
echo    INSTALLASI DEPENDENSI ALIGHT MOTION PRO • BY RYUDEV
echo ======================================================================
echo.
echo   [*] Memeriksa dan menginstall library (httpx, colorama, python-dotenv)...
python -m pip install httpx colorama python-dotenv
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
if exist ..\venv\Scripts\python.exe (
    ..\venv\Scripts\python.exe main.py
) else if exist venv\Scripts\python.exe (
    venv\Scripts\python.exe main.py
) else (
    python main.py
)
echo.
echo ======================================================================
echo   Eksekusi selesai. Kembali ke menu launcher.
echo ======================================================================
echo.
pause
goto menu

:exit_app
exit /b 0

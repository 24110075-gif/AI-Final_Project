@echo off
chcp 65001 >nul
title Secret Warehouse Auction (Python Flask) - Launcher
cd /d "%~dp0"

set "PY_EXE=python"

:MENU
cls
echo ==================================================
echo    SECRET WAREHOUSE AUCTION (PYTHON FLASK)
echo ==================================================
echo.

set "PID="
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":5000 " ^| findstr "LISTENING"') do (
    set "PID=%%a"
)

if defined PID (
    echo  Trang thai: [DANG CHAY] - http://localhost:5000 (PID: %PID%)
) else (
    echo  Trang thai: [DA TAT]
)

echo.
echo  [1] Bat Flask Server ^& Mo Game tren trinh duyet
echo  [2] Tat Server (Port 5000)
echo  [3] Chay Test ^& Benchmark (Python CLI)
echo  [0] Thoat
echo.
set /p choice="Chon chuc nang (0-3): "

if "%choice%"=="1" goto START_SERVER
if "%choice%"=="2" goto STOP_SERVER
if "%choice%"=="3" goto RUN_TESTS
if "%choice%"=="0" exit /b 0
goto MENU

:START_SERVER
if defined PID (
    echo Server dang chay san roi! Dang mo trinh duyet...
) else (
    echo Dang khoi dong Flask server tai http://localhost:5000 ...
    start "SecretWarehouseFlask" /min "%PY_EXE%" app.py
    timeout /t 2 /nobreak >nul
)
start "" "http://localhost:5000"
goto MENU

:STOP_SERVER
if not defined PID (
    echo Server hien khong chay.
) else (
    echo Dang tat server (PID: %PID%)...
    taskkill /PID %PID% /F >nul 2>&1
    echo Da tat server thanh cong!
)
timeout /t 2 /nobreak >nul
goto MENU

:RUN_TESTS
cls
"%PY_EXE%" test_and_benchmark.py
echo.
pause
goto MENU

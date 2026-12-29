@echo off
chcp 65001 >nul
title Secret Warehouse Auction - Launcher
cd /d "%~dp0"

set "PY_EXE=C:\Users\PHUOC ANH\AppData\Local\Programs\Python\Python314\python.exe"
if not exist "%PY_EXE%" set "PY_EXE=python"

:MENU
cls
echo ==================================================
echo    SECRET WAREHOUSE AUCTION - BAT / TAT SERVER
echo ==================================================
echo.

set "PID="
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8080 " ^| findstr "LISTENING"') do (
    set "PID=%%a"
)

if defined PID (
    echo  Trang thai: [DANG CHAY] - Port 8080 (PID: %PID%)
) else (
    echo  Trang thai: [DA TAT]
)

echo.
echo  [1] Bat Server & Mo Game tren trinh duyet
echo  [2] Tat Server (Port 8080)
echo  [3] Mo trang Kiem thu (test_runner.html)
echo  [0] Thoat
echo.
set /p choice="Chon chuc nang (0-3): "

if "%choice%"=="1" goto START_SERVER
if "%choice%"=="2" goto STOP_SERVER
if "%choice%"=="3" goto OPEN_TESTS
if "%choice%"=="0" exit /b 0
goto MENU

:START_SERVER
if defined PID (
    echo Server dang chay san roi! Dang mo trinh duyet...
) else (
    echo Dang khoi dong server tai http://localhost:8080 ...
    start "SecretWarehouseServer" /min "%PY_EXE%" -m http.server 8080
    timeout /t 2 /nobreak >nul
)
start "" "http://localhost:8080/index.html"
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

:OPEN_TESTS
if not defined PID (
    start "SecretWarehouseServer" /min "%PY_EXE%" -m http.server 8080
    timeout /t 2 /nobreak >nul
)
start "" "http://localhost:8080/tests/test_runner.html"
goto MENU

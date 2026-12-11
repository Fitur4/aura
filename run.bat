@echo off
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Virtual environment not found. Run setup.bat first.
    pause
    exit /b 1
)

if not exist ".env" (
    echo .env not found. Copy .env.example to .env and add BOT_TOKEN.
    pause
    exit /b 1
)

".venv\Scripts\python.exe" bot.py
echo.
echo Bot stopped.
pause

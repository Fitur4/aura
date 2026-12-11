@echo off
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Creating virtual environment...
    py -m venv .venv
    if errorlevel 1 goto :error
)

echo Installing dependencies...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :error

if not exist ".env" (
    copy ".env.example" ".env" >nul
    echo.
    echo Created .env - open it and paste your BOT_TOKEN.
    echo Then run run.bat again.
    pause
    exit /b 0
)

echo.
echo Setup complete. Edit .env with your BOT_TOKEN, then run run.bat.
pause
exit /b 0

:error
echo.
echo Setup failed. Check that Python is installed and available as "py".
pause
exit /b 1

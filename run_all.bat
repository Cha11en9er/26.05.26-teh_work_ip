@echo off
setlocal

set PROJECT_DIR=%~dp0
cd /d "%PROJECT_DIR%"

echo [1/4] Checking Python...
python --version >nul 2>&1
if errorlevel 1 (
  echo Python not found in PATH. Install Python 3.10+ and run again.
  exit /b 1
)

echo [2/4] Preparing venv...
if not exist venv (
  python -m venv venv
)

call venv\Scripts\activate.bat

echo [3/4] Installing dependencies...
python -m pip install --upgrade pip >nul
pip install -r requirements.txt

echo [4/4] Running report generation...
python generate_report.py

echo.
echo Done. Output file is in the output folder.
pause

@echo off
rem One-time setup: makes a .venv folder here and installs the libraries.
cd /d "%~dp0"
py -3 -m venv .venv || (echo Python 3 was not found. Install Python 3.12 64-bit from python.org first. & (if not "%~1"=="nopause" pause) & exit /b 1)
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -r requirements-dev.txt
echo.
echo Done. Start the viewer with run_viewer.bat
if not "%~1"=="nopause" pause

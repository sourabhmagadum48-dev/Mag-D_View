@echo off
rem One-time setup: makes a .venv folder here and installs the libraries.
cd /d "%~dp0"
py -3 -m venv .venv || (echo Python 3 was not found. Install Python 3.12 64-bit from python.org first. & (if not "%~1"=="nopause" pause) & exit /b 1)
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -r requirements-dev.txt
echo.
rem Optional: the free ODA File Converter lets the CAD section open DWG files.
rem It is not bundled (ODA doesn't allow that). Setup only offers to start ODA's own installer,
rem so you read and accept ODA's terms yourself. Nothing is installed without your Y.
if "%~1"=="nopause" goto :done
if exist "%ProgramFiles%\ODA\ODAFileConverter*" goto :oda_have
echo DWG drawings need the free ODA File Converter from opendesign.com.
echo ODA's terms: free to use; if your company is not an ODA member, only for non-commercial use.
echo Check with your CAD or IT team before using it for work drawings.
choice /c YN /n /m "Start ODA's installer now? [Y/N] "
if errorlevel 2 goto :done
where winget >nul 2>nul && (
  winget install --id OpenDesignAlliance.ODAFileConverter -e --source winget --interactive
  goto :done
)
echo Opening ODA's download page. Download the Windows installer there and run it.
start "" "https://www.opendesign.com/guestfiles/oda_file_converter"
goto :done
:oda_have
echo ODA File Converter found: DWG files will open in the CAD section.
:done
echo.
echo Done. Start the viewer with run_viewer.bat
if not "%~1"=="nopause" pause

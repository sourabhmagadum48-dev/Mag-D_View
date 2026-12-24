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
rem 0.6.1 relied on winget, which on some PCs has no ODA package ("No package found"). Try it, and if it
rem doesn't install anything, open ODA's own download page instead of saying Done.
where winget >nul 2>nul || goto :oda_page
winget install --id OpenDesignAlliance.ODAFileConverter -e --source winget --interactive
if errorlevel 1 goto :oda_page
if exist "%ProgramFiles%\ODA\ODAFileConverter*" goto :oda_have
:oda_page
echo.
echo Opening ODA's download page in your browser. Download "ODA File Converter" for Windows 64-bit,
echo run the installer, and accept ODA's terms there. Mag-D View finds it by itself afterwards.
start "" "https://www.opendesign.com/guestfiles/oda_file_converter"
goto :done
:oda_have
echo ODA File Converter found: DWG files will open in the CAD section.
:done
echo.
echo Done. Start the viewer with run_viewer.bat
if not "%~1"=="nopause" pause

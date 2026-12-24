@echo off
rem Builds dist\MagD-View-v<version>.exe, e.g. MagD-View-v0.6.0.exe: one file, no console window, Mag-D View icon built in.
rem Run setup_windows.bat first, or let this script run it for you.
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo No .venv yet, running setup_windows.bat first...
  call setup_windows.bat nopause || goto :fail
)
for /f "usebackq delims=" %%v in (`.venv\Scripts\python -c "import magd_view; print(magd_view.__version__)"`) do set "VER=%%v"
if "%VER%"=="" goto :fail
set "EXE=MagD-View-v%VER%"
echo Installing or updating the build tools...
.venv\Scripts\python -m pip install -r requirements-dev.txt || goto :fail
echo Building %EXE%.exe, this takes a few minutes...
.venv\Scripts\python -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name "%EXE%" --icon "%~dp0assets\magd-view.ico" --paths "%~dp0." ^
  --distpath dist --workpath build ^
  --add-data "%~dp0magd_view\calc\examples;magd_view\calc\examples" ^
  --add-data "%~dp0magd_view\ui\res;magd_view\ui\res" ^
  --collect-all vtkmodules --collect-all pyvista --collect-submodules pyvistaqt ^
  --collect-all OCP --collect-data gerbonara --collect-data ezdxf --collect-data trimesh ^
  --hidden-import magd_view.cad.ui.section ^
  magd_view\__main__.py || goto :fail
echo.
echo Done: %CD%\dist\%EXE%.exe
echo Copy that one file anywhere and double-click it. Python is not needed to run it.
pause
exit /b 0
:fail
echo.
echo The build stopped with an error. The messages above say why.
pause
exit /b 1

@echo off
setlocal EnableExtensions
cd /d "%~dp0"

if not exist "assets\logo.ico" (
  echo [ERROR] Missing assets\logo.ico
  pause
  exit /b 1
)

python -c "import webview" 2>nul
if errorlevel 1 (
  echo [ERROR] pywebview is not installed. Run: python -m pip install -r requirements-gui.txt
  pause
  exit /b 1
)

python -m unittest discover -s tests -q
if errorlevel 1 (
  echo.
  echo [ERROR] Tests failed, not building.
  pause
  exit /b 1
)

for /f %%V in ('python -c "from kiratally import APP_VERSION; print(APP_VERSION)"') do set "APPVER=%%V"
for /f %%V in ('python -c "import sys; print(str(sys.version_info.major) + str(sys.version_info.minor))"') do set "PYVER=%%V"
set "PYI_EXE=%APPDATA%\Python\Python%PYVER%\Scripts\pyinstaller.exe"

set "PYI_ARGS=--noconfirm --clean --onefile --windowed --name KiraTally --icon assets\logo.ico --add-data assets;assets main.py"
if exist "%PYI_EXE%" (
  call "%PYI_EXE%" %PYI_ARGS%
) else (
  python -m PyInstaller %PYI_ARGS%
)

if errorlevel 1 (
  echo.
  echo [ERROR] Build failed.
  pause
  exit /b 1
)

if not exist "releases" mkdir "releases"
copy /y "dist\KiraTally.exe" "releases\KiraTally-%APPVER%.exe" >nul
set "COPYERR=%ERRORLEVEL%"

echo.
echo [OK] Standalone built: dist\KiraTally.exe
if "%COPYERR%"=="0" (
  echo [OK] Archived copy:    releases\KiraTally-%APPVER%.exe
) else (
  echo [WARN] Could not update releases\KiraTally-%APPVER%.exe ^(is it running?^). Close it and build again.
)
pause
exit /b 0

@echo off
setlocal EnableExtensions
cd /d "%~dp0"

rem Builds releases\<version>\KiraTally.exe, ready to attach to the GitHub release.
rem PyInstaller's working files go to a temp folder, so nothing else is left in the project.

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

set "ROOT=%CD%"
set "OUT=%ROOT%\releases\%APPVER%"
set "WORK=%TEMP%\kiratally-build"

if exist "%OUT%\KiraTally.exe" (
  del /q "%OUT%\KiraTally.exe" 2>nul
  if exist "%OUT%\KiraTally.exe" (
    echo [ERROR] releases\%APPVER%\KiraTally.exe is in use. Close KiraTally and build again.
    pause
    exit /b 1
  )
)

set "PYI_ARGS=--noconfirm --clean --onefile --windowed --name KiraTally --icon "%ROOT%\assets\logo.ico" --add-data "%ROOT%\assets;assets" --distpath "%OUT%" --workpath "%WORK%" --specpath "%WORK%" "%ROOT%\main.py""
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

if exist "%WORK%" rmdir /s /q "%WORK%"
for /d /r "%ROOT%" %%D in (__pycache__) do if exist "%%D" rmdir /s /q "%%D"

echo.
echo [OK] Built: releases\%APPVER%\KiraTally.exe
pause
exit /b 0

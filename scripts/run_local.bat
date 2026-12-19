@echo off
REM VisionGuard AI — Windows 11 CPU-only local launcher (Backend + Frontend).
REM Double-click this file or run it from cmd.exe in the repository root.
REM LAN / phone access:  scripts\run_local.bat Lan
REM                      scripts\run_phone_and_pc.bat

setlocal EnableExtensions
cd /d "%~dp0\.."

set "LAN_MODE=0"
if /I "%~1"=="Lan" set "LAN_MODE=1"
if /I "%~1"=="-Lan" set "LAN_MODE=1"
if /I "%~1"=="/Lan" set "LAN_MODE=1"

set "BIND_HOST=127.0.0.1"
if "%LAN_MODE%"=="1" set "BIND_HOST=0.0.0.0"

echo VisionGuard AI local start (Windows 11, CPU-only, SQLite MVP)
echo Repository: %CD%
if "%LAN_MODE%"=="1" echo LAN mode: listening on 0.0.0.0 for phones on the same Wi-Fi.

where py >nul 2>&1
if %ERRORLEVEL%==0 (
  set "PYLAUNCH=py -3.12"
) else (
  where python >nul 2>&1
  if errorlevel 1 (
    echo Python 3.11 or 3.12 was not found. Install from https://www.python.org/downloads/windows/
    exit /b 1
  )
  set "PYLAUNCH=python"
)

where npm >nul 2>&1
if errorlevel 1 (
  echo npm was not found. Install Node.js LTS from https://nodejs.org/ and reopen the terminal.
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo Creating virtual environment .venv
  %PYLAUNCH% -m venv .venv
  if errorlevel 1 (
    echo Failed to create .venv. If "py -3.12" failed, install Python 3.12 64-bit.
    exit /b 1
  )
)

set "VENV_PY=%CD%\.venv\Scripts\python.exe"
set "VENV_ALEMBIC=%CD%\.venv\Scripts\alembic.exe"

echo Installing Python package
"%VENV_PY%" -m pip install -U pip
"%VENV_PY%" -m pip install -e ".[dev]"
if errorlevel 1 exit /b 1

if not exist ".env" (
  echo Copying .env.example to .env
  copy /Y ".env.example" ".env" >nul
)

echo Applying SQLite migrations
"%VENV_ALEMBIC%" -c backend\alembic.ini upgrade head
if errorlevel 1 exit /b 1

if not exist "frontend\.env" copy /Y "frontend\.env.example" "frontend\.env" >nul
if not exist "frontend\node_modules" (
  echo Installing frontend dependencies
  pushd frontend
  call npm ci
  if errorlevel 1 (
    popd
    exit /b 1
  )
  popd
)

if "%LAN_MODE%"=="1" (
  echo Building frontend for single-port phone access on port 8000
  pushd frontend
  call npm run build
  if errorlevel 1 (
    popd
    exit /b 1
  )
  popd
)

echo Starting Backend on http://%BIND_HOST%:8000
start "VisionGuard Backend" /MIN "%VENV_PY%" -m uvicorn backend.app.main:app --host %BIND_HOST% --port 8000

timeout /t 3 /nobreak >nul

echo Starting Frontend on http://%BIND_HOST%:5173
start "VisionGuard Frontend" /D "%CD%\frontend" cmd /k npm run dev -- --host %BIND_HOST% --port 5173

set "LAN_IP="
for /f "tokens=2 delims=:" %%A in ('ipconfig ^| findstr /R /C:"IPv4"') do (
  if not defined LAN_IP (
    for /f "tokens=* delims= " %%B in ("%%A") do set "LAN_IP=%%B"
  )
)

echo.
echo VisionGuard AI is starting.
echo   Dashboard:  http://127.0.0.1:5173
echo   Built UI:   http://127.0.0.1:8000
echo   API health: http://127.0.0.1:8000/api/v1/health
echo   OpenAPI:    http://127.0.0.1:8000/docs
if "%LAN_MODE%"=="1" (
  echo.
  echo Phone / tablet on the same Wi-Fi:
  if defined LAN_IP (
    echo   http://%LAN_IP%:8000
    echo   http://%LAN_IP%:5173
  ) else (
    echo   Run ipconfig and open http://^<IPv4^>:8000 from the phone.
  )
  echo Allow inbound TCP 8000 and 5173 in Windows Firewall if the phone cannot connect.
)
echo   Login:      admin@example.kg / ChangeMeNow!123
echo.
echo VS Code: File - Open Folder, select .venv as the Python interpreter, then run scripts\run_local.bat
echo Optional CV weights: .venv\Scripts\python.exe scripts\download_yolox_nano.py
echo Optional Telegram: set VG_TELEGRAM_BOT_TOKEN and run .venv\Scripts\python.exe -m services.telegram
echo Close the "VisionGuard Backend" and "VisionGuard Frontend" windows to stop.
endlocal

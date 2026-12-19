# VisionGuard AI — Windows 11 CPU-only local launcher (Backend + Frontend).
# Usage (PowerShell, from the repository root):
#   Set-ExecutionPolicy -Scope Process Bypass
#   .\scripts\run_local.ps1

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

function Write-Step([string]$Message) {
    Write-Host ""
    Write-Host "==> $Message" -ForegroundColor Cyan
}

Write-Host "VisionGuard AI local start (Windows 11, CPU-only, SQLite MVP)" -ForegroundColor Green
Write-Host "Repository: $Root"

$Python = $null
foreach ($candidate in @("py -3.12", "py -3.11", "python")) {
    try {
        $version = Invoke-Expression "$candidate -c `"import sys; print(sys.version.split()[0])`""
        if ($version) {
            $Python = $candidate
            Write-Host "Python: $version ($candidate)"
            break
        }
    } catch {
        continue
    }
}
if (-not $Python) {
    throw "Python 3.11 or 3.12 was not found. Install from https://www.python.org/downloads/windows/ and enable Add python.exe to PATH."
}

if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    throw "npm was not found. Install Node.js LTS from https://nodejs.org/ and reopen the terminal."
}

if (-not (Test-Path ".venv")) {
    Write-Step "Creating virtual environment .venv"
    Invoke-Expression "$Python -m venv .venv"
}

$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
$VenvAlembic = Join-Path $Root ".venv\Scripts\alembic.exe"
if (-not (Test-Path $VenvPython)) {
    throw "Virtual environment is incomplete: $VenvPython is missing."
}

Write-Step "Installing Python package (editable) and dev extras if needed"
& $VenvPython -m pip install -U pip
& $VenvPython -m pip install -e ".[dev]"

if (-not (Test-Path ".env")) {
    Write-Step "Copying .env.example to .env — edit secrets before production use"
    Copy-Item ".env.example" ".env"
}

Write-Step "Applying SQLite migrations"
& $VenvAlembic -c backend\alembic.ini upgrade head

$FrontendDir = Join-Path $Root "frontend"
if (-not (Test-Path (Join-Path $FrontendDir ".env"))) {
    Copy-Item (Join-Path $FrontendDir ".env.example") (Join-Path $FrontendDir ".env")
}
if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
    Write-Step "Installing frontend dependencies (npm ci)"
    Push-Location $FrontendDir
    npm ci
    Pop-Location
}

Write-Step "Starting Backend on http://127.0.0.1:8000"
$Backend = Start-Process -FilePath $VenvPython -ArgumentList @(
    "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8000"
) -WorkingDirectory $Root -PassThru -WindowStyle Minimized

Start-Sleep -Seconds 2
try {
    $health = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/health" -TimeoutSec 10
    Write-Host "Backend health: $($health.status) db=$($health.db)"
} catch {
    Write-Warning "Backend did not answer /api/v1/health yet. Check the backend window and .env."
}

Write-Step "Starting Frontend dev server on http://127.0.0.1:5173"
$Frontend = Start-Process -FilePath "npm" -ArgumentList @("run", "dev", "--", "--host", "127.0.0.1", "--port", "5173") `
    -WorkingDirectory $FrontendDir -PassThru

Write-Host ""
Write-Host "VisionGuard AI is starting." -ForegroundColor Green
Write-Host "  Dashboard:  http://127.0.0.1:5173"
Write-Host "  API health: http://127.0.0.1:8000/api/v1/health"
Write-Host "  OpenAPI:    http://127.0.0.1:8000/docs"
Write-Host "  Login:      admin@example.kg / ChangeMeNow!123  (from .env bootstrap values)"
Write-Host ""
Write-Host "VS Code: open this folder, select the .venv interpreter, then run this script in the terminal."
Write-Host "Optional CV weights:  .\.venv\Scripts\python.exe scripts\download_yolox_nano.py"
Write-Host "Optional Telegram:    set VG_TELEGRAM_BOT_TOKEN and run  .\.venv\Scripts\python.exe -m services.telegram"
Write-Host "Stop: close this window is not enough — stop PIDs $($Backend.Id) (backend) and $($Frontend.Id) (frontend)."
Write-Host "Press Ctrl+C to leave the processes running, or close the spawned windows."

Wait-Process -Id $Frontend.Id

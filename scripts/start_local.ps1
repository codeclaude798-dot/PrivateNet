# PrivateNet local demo launcher
# Run from the repository root in a normal (non-Administrator) PowerShell window:
#   Set-ExecutionPolicy -Scope Process RemoteSigned
#   .\scripts\start_local.ps1

[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Backend = Join-Path $Root "backend"
$Dashboard = Join-Path $Root "dashboard"
$VenvPython = Join-Path $Backend ".venv\Scripts\python.exe"

function Require-Command([string]$Name, [string]$Help) {
    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        throw "$Name is required. $Help"
    }
}

Require-Command "py" "Install Python 3.12+ from https://www.python.org/downloads/."
Require-Command "node" "Install Node.js 20+ from https://nodejs.org/."
Require-Command "npm.cmd" "Install Node.js 20+ (npm is included)."

py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3,12) else 1)"
if ($LASTEXITCODE -ne 0) { throw "Python 3.12 or newer is required." }

Write-Host "PrivateNet local demo setup" -ForegroundColor Cyan
Write-Host "This starts the dashboard and API on this computer only."
Write-Host "VPN status and traffic are simulated in DEV_MODE; this does not create a VPN tunnel."
Write-Host ""

if (-not (Test-Path $VenvPython)) {
    Push-Location $Backend
    try {
        py -3 -m venv .venv
    } finally {
        Pop-Location
    }
}
if (-not (Test-Path $VenvPython)) {
    throw "Could not create the backend virtual environment. Confirm Python 3.12+ is installed."
}

Write-Host "Installing/checking backend dependencies..."
& $VenvPython -m pip install --disable-pip-version-check -r (Join-Path $Backend "requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "Backend dependency installation failed." }

if (-not (Test-Path (Join-Path $Dashboard "node_modules"))) {
    Write-Host "Installing dashboard dependencies..."
    Push-Location $Dashboard
    try { npm.cmd ci } finally { Pop-Location }
    if ($LASTEXITCODE -ne 0) { throw "Dashboard dependency installation failed." }
}

$securePassword = Read-Host "Choose a local PrivateNet admin password" -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassword)
try {
    $env:ADMIN_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
}
if ([string]::IsNullOrWhiteSpace($env:ADMIN_PASSWORD)) {
    Remove-Item Env:ADMIN_PASSWORD -ErrorAction SilentlyContinue
    throw "A non-empty local admin password is required."
}

$env:DEV_MODE = "true"
$env:SECRET_KEY = & $VenvPython -c "import secrets; print(secrets.token_hex(32))"
$env:DATABASE_URL = "sqlite+aiosqlite:///./privatenet.db"

Write-Host "Applying local database migrations..."
Push-Location $Backend
try {
    & $VenvPython -m alembic upgrade head
    if ($LASTEXITCODE -ne 0) { throw "Database migration failed." }
} finally {
    Pop-Location
}

$backendCommand = "Set-Location -LiteralPath '$Backend'; & '.\.venv\Scripts\Activate.ps1'; uvicorn app.main:app --host 127.0.0.1 --port 8000"
$dashboardCommand = "Set-Location -LiteralPath '$Dashboard'; npm.cmd run dev -- --host 127.0.0.1"

Start-Process -FilePath "powershell.exe" -ArgumentList @("-NoExit", "-Command", $backendCommand) -WorkingDirectory $Backend
Start-Process -FilePath "powershell.exe" -ArgumentList @("-NoExit", "-Command", $dashboardCommand) -WorkingDirectory $Dashboard

# Do not retain credentials in the launcher process after child processes inherit them.
Remove-Item Env:ADMIN_PASSWORD -ErrorAction SilentlyContinue
Remove-Item Env:SECRET_KEY -ErrorAction SilentlyContinue
Remove-Item Env:DEV_MODE -ErrorAction SilentlyContinue
Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue

Write-Host ""
Write-Host "PrivateNet local demo started." -ForegroundColor Green
Write-Host "Dashboard: http://127.0.0.1:5173"
Write-Host "API docs:  http://127.0.0.1:8000/api/docs"
Write-Host "Keep both terminal windows open. Close them to stop the local services."
Write-Host "This is a local demo, not a public or production VPN gateway."



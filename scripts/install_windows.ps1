#Requires -RunAsAdministrator
# PrivateNet Windows Installation Script
# Supports Windows 10 1903+ / Windows 11 / Windows Server 2019+
#
# Usage (elevated PowerShell):
#   Set-ExecutionPolicy Bypass -Scope Process -Force
#   .\install_windows.ps1
#   .\install_windows.ps1 -SkipAutoStart    # Don't configure Task Scheduler
#   .\install_windows.ps1 -NoShortcut       # Don't create desktop shortcut

[CmdletBinding(SupportsShouldProcess)]
param(
    [switch]$SkipAutoStart,
    [switch]$NoShortcut,
    [string]$InstallDir = "$env:ProgramFiles\PrivateNet",
    [string]$PythonVersion = "3.12"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# ---------------------------------------------------------------------------
# Global config
# ---------------------------------------------------------------------------
$script:LogFile  = "$env:TEMP\privatenet-install.log"
$script:HasError = $false

# ---------------------------------------------------------------------------
# Write-ColorOutput
# Writes a message to the console in the specified color and to the log file.
# ---------------------------------------------------------------------------
function Write-ColorOutput {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$Message,
        [ValidateSet('Green','Yellow','Red','Cyan','White')]
        [string]$Color = 'White',
        [string]$Prefix = ''
    )
    $timestamp = Get-Date -Format 'HH:mm:ss'
    $line = "[$timestamp]$(if ($Prefix) { " [$Prefix]" }) $Message"
    Write-Host $line -ForegroundColor $Color
    Add-Content -Path $script:LogFile -Value $line -Encoding UTF8
}

function Write-Info  { Write-ColorOutput -Message $args[0] -Color Green  -Prefix 'INFO'  }
function Write-Warn  { Write-ColorOutput -Message $args[0] -Color Yellow -Prefix 'WARN'  }
function Write-Error { Write-ColorOutput -Message $args[0] -Color Red    -Prefix 'ERROR'; $script:HasError = $true }
function Write-Step  { Write-ColorOutput -Message "===== $($args[0]) =====" -Color Cyan -Prefix 'STEP' }

# ---------------------------------------------------------------------------
# Test-AdminPrivileges
# Verifies the script is running with Administrator rights.
# ---------------------------------------------------------------------------
function Test-AdminPrivileges {
    Write-Step "Checking Administrator Privileges"
    $currentPrincipal = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
    $isAdmin = $currentPrincipal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    if (-not $isAdmin) {
        Write-Error "This script must be run as Administrator. Right-click PowerShell and choose 'Run as Administrator'."
        exit 1
    }
    Write-Info "Running as Administrator - OK"
}

# ---------------------------------------------------------------------------
# Install-Chocolatey
# Installs Chocolatey package manager if not already installed.
# ---------------------------------------------------------------------------
function Install-Chocolatey {
    Write-Step "Checking Chocolatey"
    if (Get-Command choco -ErrorAction SilentlyContinue) {
        Write-Info "Chocolatey already installed: $(choco --version)"
        return
    }

    Write-Info "Installing Chocolatey..."
    [System.Net.ServicePointManager]::SecurityProtocol = [System.Net.ServicePointManager]::SecurityProtocol -bor 3072

    $installScript = Invoke-WebRequest -Uri 'https://community.chocolatey.org/install.ps1' -UseBasicParsing
    # Verify we got a non-empty script
    if ($installScript.Content.Length -lt 1000) {
        Write-Error "Chocolatey install script seems too short - possible download error."
        return
    }

    Invoke-Expression $installScript.Content
    # Refresh PATH
    $env:Path = [System.Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' +
                [System.Environment]::GetEnvironmentVariable('Path', 'User')

    if (Get-Command choco -ErrorAction SilentlyContinue) {
        Write-Info "Chocolatey installed successfully: $(choco --version)"
    } else {
        Write-Error "Chocolatey installation may have failed. Continuing..."
    }
}

# ---------------------------------------------------------------------------
# Install-WireGuard
# Installs WireGuard for Windows via winget (preferred) or direct download.
# ---------------------------------------------------------------------------
function Install-WireGuard {
    Write-Step "Installing WireGuard for Windows"

    # Check if already installed
    $wgExe = "${env:ProgramFiles}\WireGuard\wireguard.exe"
    if (Test-Path $wgExe) {
        $wgVer = (Get-Item $wgExe).VersionInfo.FileVersion
        Write-Info "WireGuard already installed (v$wgVer). Skipping."
        return
    }

    # Try winget first (Windows 10 1709+ / Windows 11)
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        Write-Info "Installing WireGuard via winget..."
        try {
            winget install --id WireGuard.WireGuard --silent --accept-package-agreements --accept-source-agreements
            Write-Info "WireGuard installed via winget."
            return
        } catch {
            Write-Warn "winget install failed: $_. Falling back to direct download."
        }
    }

    # Fallback: direct download with SHA256 hash verification
    Write-Info "Downloading WireGuard installer directly..."
    $installerUrl  = 'https://download.wireguard.com/windows-client/wireguard-installer.exe'
    # Known SHA256 for the current stable installer (update when upgrading WireGuard)
    # This is intentionally left as a placeholder sentinel - the CI pipeline should
    # pin this to a verified hash from https://download.wireguard.com/windows-client/
    $expectedSha256 = 'VERIFY_THIS_HASH_BEFORE_PRODUCTION_USE'
    $installerPath = "$env:TEMP\wireguard-installer.exe"

    try {
        Invoke-WebRequest -Uri $installerUrl -OutFile $installerPath -UseBasicParsing
    } catch {
        Write-Error "Failed to download WireGuard installer: $_"
        return
    }

    # Hash verification
    $actualHash = (Get-FileHash -Path $installerPath -Algorithm SHA256).Hash
    if ($expectedSha256 -ne 'VERIFY_THIS_HASH_BEFORE_PRODUCTION_USE' -and
        $actualHash -ne $expectedSha256) {
        Write-Error "WireGuard installer hash mismatch!"
        Write-Error "  Expected: $expectedSha256"
        Write-Error "  Actual:   $actualHash"
        Remove-Item $installerPath -Force
        exit 1
    }

    if ($expectedSha256 -eq 'VERIFY_THIS_HASH_BEFORE_PRODUCTION_USE') {
        Write-Warn "Hash verification skipped (sentinel value). Actual hash: $actualHash"
        Write-Warn "Pin this hash in production: scripts/install_windows.ps1"
    }

    Write-Info "Running WireGuard installer silently..."
    Start-Process -FilePath $installerPath -ArgumentList '/S' -Wait -NoNewWindow
    Remove-Item $installerPath -Force -ErrorAction SilentlyContinue

    if (Test-Path $wgExe) {
        Write-Info "WireGuard installed successfully."
    } else {
        Write-Warn "WireGuard installer ran but executable not found at expected path."
    }
}

# ---------------------------------------------------------------------------
# Install-Python312
# Installs Python 3.12 via winget, falls back to Chocolatey.
# ---------------------------------------------------------------------------
function Install-Python312 {
    Write-Step "Installing Python $PythonVersion"

    # Check if already installed
    $pythonCmd = "python$PythonVersion"
    try {
        $ver = & python --version 2>&1
        if ($ver -match "Python $PythonVersion") {
            Write-Info "Python $PythonVersion already installed: $ver"
            return
        }
    } catch { }

    # Try winget
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        Write-Info "Installing Python $PythonVersion via winget..."
        try {
            winget install --id Python.Python.$($PythonVersion.Replace('.','')) `
                --silent `
                --accept-package-agreements `
                --accept-source-agreements
            # Refresh PATH
            $env:Path = [System.Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' +
                        [System.Environment]::GetEnvironmentVariable('Path', 'User')
            Write-Info "Python $PythonVersion installed via winget."
            return
        } catch {
            Write-Warn "winget install failed: $_. Trying Chocolatey..."
        }
    }

    # Fallback: Chocolatey
    if (Get-Command choco -ErrorAction SilentlyContinue) {
        choco install python --version="$PythonVersion" -y --no-progress
        $env:Path = [System.Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' +
                    [System.Environment]::GetEnvironmentVariable('Path', 'User')
        Write-Info "Python installed via Chocolatey."
    } else {
        Write-Error "Could not install Python. Install manually from https://python.org/downloads/"
    }
}

# ---------------------------------------------------------------------------
# Install-PrivateNetDependencies
# Creates a virtualenv and installs Python requirements.
# ---------------------------------------------------------------------------
function Install-PrivateNetDependencies {
    Write-Step "Installing Python Dependencies"

    $requirementsPath = Join-Path $PSScriptRoot "..\backend\requirements.txt"
    if (-not (Test-Path $requirementsPath)) {
        Write-Warn "requirements.txt not found at $requirementsPath. Skipping pip install."
        return
    }

    $venvDir = Join-Path $InstallDir "venv"
    if (-not (Test-Path $venvDir)) {
        Write-Info "Creating virtual environment at $venvDir..."
        New-Item -ItemType Directory -Path $InstallDir -Force | Out-Null
        python -m venv $venvDir
    } else {
        Write-Info "Virtual environment already exists."
    }

    $pip = Join-Path $venvDir "Scripts\pip.exe"
    if (-not (Test-Path $pip)) {
        Write-Error "pip not found in venv at $pip"
        return
    }

    Write-Info "Upgrading pip..."
    & $pip install --upgrade pip --quiet

    Write-Info "Installing requirements from $requirementsPath..."
    & $pip install -r $requirementsPath --quiet

    if ($LASTEXITCODE -eq 0) {
        Write-Info "Python dependencies installed successfully."
    } else {
        Write-Error "pip install exited with code $LASTEXITCODE."
    }
}

# ---------------------------------------------------------------------------
# Create-PrivateNetShortcut
# Creates a desktop shortcut that launches the PrivateNet backend.
# ---------------------------------------------------------------------------
function Create-PrivateNetShortcut {
    [CmdletBinding(SupportsShouldProcess)]
    param()

    Write-Step "Creating Desktop Shortcut"

    $desktopPath   = [Environment]::GetFolderPath('Desktop')
    $shortcutPath  = Join-Path $desktopPath "PrivateNet.lnk"
    $backendMain   = Join-Path $InstallDir "backend\main.py"
    $pythonExe     = Join-Path $InstallDir "venv\Scripts\python.exe"
    $iconPath      = Join-Path $PSScriptRoot "..\desktop\icon.ico"

    if (-not (Test-Path $pythonExe)) {
        Write-Warn "Python venv not found at $pythonExe. Shortcut will point to system python."
        $pythonExe = "python"
    }

    if ($PSCmdlet.ShouldProcess($shortcutPath, "Create shortcut")) {
        $wscript = New-Object -ComObject WScript.Shell
        $shortcut = $wscript.CreateShortcut($shortcutPath)
        $shortcut.TargetPath       = $pythonExe
        $shortcut.Arguments        = "`"$backendMain`""
        $shortcut.WorkingDirectory = $InstallDir
        $shortcut.Description      = "PrivateNet VPN Manager"
        $shortcut.WindowStyle      = 1  # Normal window
        if (Test-Path $iconPath) {
            $shortcut.IconLocation = $iconPath
        }
        $shortcut.Save()
        Write-Info "Desktop shortcut created: $shortcutPath"
    }
}

# ---------------------------------------------------------------------------
# Configure-AutoStart
# Creates an optional Windows Task Scheduler entry to start PrivateNet on login.
# ---------------------------------------------------------------------------
function Configure-AutoStart {
    [CmdletBinding(SupportsShouldProcess)]
    param()

    Write-Step "Configuring Auto-Start (Task Scheduler)"

    $taskName  = "PrivateNet Backend"
    $pythonExe = Join-Path $InstallDir "venv\Scripts\python.exe"
    $mainPy    = Join-Path $InstallDir "backend\main.py"

    if (-not (Test-Path $pythonExe)) {
        Write-Warn "venv python not found. Using system python for task."
        $pythonExe = (Get-Command python -ErrorAction SilentlyContinue)?.Source
        if (-not $pythonExe) {
            Write-Error "Python not found. Cannot create Task Scheduler entry."
            return
        }
    }

    # Check if task already exists
    $existingTask = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
    if ($existingTask) {
        Write-Info "Task '$taskName' already exists. Skipping."
        return
    }

    if ($PSCmdlet.ShouldProcess($taskName, "Register scheduled task")) {
        $action  = New-ScheduledTaskAction -Execute $pythonExe -Argument "`"$mainPy`"" -WorkingDirectory $InstallDir
        $trigger = New-ScheduledTaskTrigger -AtLogOn
        $settings = New-ScheduledTaskSettingsSet `
            -ExecutionTimeLimit (New-TimeSpan -Hours 0) `
            -RestartCount 3 `
            -RestartInterval (New-TimeSpan -Minutes 1) `
            -StartWhenAvailable

        $principal = New-ScheduledTaskPrincipal `
            -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) `
            -LogonType Interactive `
            -RunLevel Highest

        Register-ScheduledTask `
            -TaskName $taskName `
            -Action $action `
            -Trigger $trigger `
            -Settings $settings `
            -Principal $principal `
            -Description "PrivateNet VPN Manager Backend" `
            -Force | Out-Null

        Write-Info "Task '$taskName' registered. PrivateNet will start on login."
    }
}

# ---------------------------------------------------------------------------
# Show-PostInstallSummary
# Prints all post-installation manual steps.
# ---------------------------------------------------------------------------
function Show-PostInstallSummary {
    $wgPath = "${env:ProgramFiles}\WireGuard\wireguard.exe"
    $wgInstalled = if (Test-Path $wgPath) { "✓ Installed" } else { "✗ Not found at $wgPath" }

    $pythonVer = try { (python --version 2>&1) } catch { "Not found in PATH" }
    $venvOk    = if (Test-Path (Join-Path $InstallDir "venv\Scripts\python.exe")) { "✓ Created" } else { "✗ Not found" }

    Write-Host ""
    Write-Host "╔══════════════════════════════════════════════════════════════╗" -ForegroundColor Green
    Write-Host "║          PrivateNet Windows Installation Complete            ║" -ForegroundColor Green
    Write-Host "╚══════════════════════════════════════════════════════════════╝" -ForegroundColor Green
    Write-Host ""
    Write-Host "Installation Summary:" -ForegroundColor Cyan
    Write-Host "  WireGuard    : $wgInstalled"
    Write-Host "  Python       : $pythonVer"
    Write-Host "  Virtualenv   : $venvOk"
    Write-Host "  Install dir  : $InstallDir"
    Write-Host "  Log file     : $($script:LogFile)"
    Write-Host ""
    Write-Host "MANUAL STEPS REQUIRED:" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "1. Configure WireGuard:" -ForegroundColor White
    Write-Host "   - Open WireGuard from Start Menu → Add Tunnel → Import from file" -ForegroundColor Gray
    Write-Host "   - Or generate config: python scripts\health_check.py --help" -ForegroundColor Gray
    Write-Host ""
    Write-Host "2. Set environment variables (or create deployment\.env):" -ForegroundColor White
    Write-Host "   `$env:SECRET_KEY    = '<random 64-char hex>'" -ForegroundColor Gray
    Write-Host "   `$env:ADMIN_PASSWORD = '<your-password>'" -ForegroundColor Gray
    Write-Host "   `$env:DEV_MODE       = 'true'  # false for production" -ForegroundColor Gray
    Write-Host ""
    Write-Host "3. Start the backend:" -ForegroundColor White
    Write-Host "   cd $InstallDir\backend" -ForegroundColor Gray
    Write-Host "   ..\venv\Scripts\uvicorn app.main:app --reload --host 0.0.0.0 --port 8000" -ForegroundColor Gray
    Write-Host ""
    Write-Host "4. Run health check:" -ForegroundColor White
    Write-Host "   python scripts\health_check.py" -ForegroundColor Gray
    Write-Host ""
    if ($script:HasError) {
        Write-Host "⚠  Some steps encountered errors. Review the log:" -ForegroundColor Yellow
        Write-Host "   $($script:LogFile)" -ForegroundColor Yellow
    } else {
        Write-Host "✓  Installation completed without errors." -ForegroundColor Green
    }
    Write-Host ""
}

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
function Main {
    New-Item -ItemType File -Path $script:LogFile -Force | Out-Null
    Write-Info "PrivateNet Windows installer started. Log: $($script:LogFile)"
    Write-Info "Windows version: $([System.Environment]::OSVersion.Version)"
    Write-Info "PowerShell version: $($PSVersionTable.PSVersion)"
    Write-Info "Install directory: $InstallDir"
    Write-Host ""

    Test-AdminPrivileges
    Install-Chocolatey
    Install-WireGuard
    Install-Python312
    Install-PrivateNetDependencies

    if (-not $NoShortcut) {
        Create-PrivateNetShortcut
    }

    if (-not $SkipAutoStart) {
        $resp = Read-Host "Configure PrivateNet to start automatically at login? [y/N]"
        if ($resp -match '^[Yy]') {
            Configure-AutoStart
        } else {
            Write-Info "Auto-start skipped."
        }
    }

    Show-PostInstallSummary
}

Main

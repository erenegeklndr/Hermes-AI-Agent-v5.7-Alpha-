# Hermes Installer & Startup Setup
# Run this script as Administrator to configure Hermes virtual environment and startup tasks.

$ErrorActionPreference = "Stop"

Write-Host "=============================================" -ForegroundColor Cyan
Write-Host "           HERMES AGENT INSTALLER            " -ForegroundColor Cyan
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host ""

# 1. Check Administrator Privileges
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Write-Error "This script MUST be run as Administrator to register startup tasks with highest privileges."
    Exit 1
}
Write-Host "[+] Administrator privileges confirmed." -ForegroundColor Green

# 2. Check if Python is installed
try {
    $pythonVersion = & python --version 2>&1
    Write-Host "[+] Python detected: $pythonVersion" -ForegroundColor Green
} catch {
    Write-Error "Python was not found on your system. Please install Python 3.10+ and add it to your PATH."
    Exit 1
}

# Set directories
$ProjectDir = $PSScriptRoot
if (-not $ProjectDir) {
    $ProjectDir = Get-Location
}
Write-Host "[*] Project Directory: $ProjectDir"

# 3. Create Virtual Environment
$VenvDir = Join-Path $ProjectDir ".venv"
if (-not (Test-Path $VenvDir)) {
    Write-Host "[*] Creating Python Virtual Environment (.venv)..." -ForegroundColor Yellow
    & python -m venv "$VenvDir"
    Write-Host "[+] Virtual environment created successfully." -ForegroundColor Green
} else {
    Write-Host "[+] Existing virtual environment detected." -ForegroundColor Green
}

# 4. Install Dependencies
Write-Host "[*] Upgrading pip and installing requirements..." -ForegroundColor Yellow
$PipPath = Join-Path $VenvDir "Scripts\pip.exe"
& "$PipPath" install --upgrade pip
& "$PipPath" install -r (Join-Path $ProjectDir "requirements.txt")
Write-Host "[+] Dependencies installed successfully." -ForegroundColor Green

# 5. Create Task Scheduler Task
Write-Host "[*] Configuring Windows Task Scheduler task..." -ForegroundColor Yellow
$BatchPath = Join-Path $ProjectDir "run_hermes.bat"
$TaskName = "HermesAgent"

# Create action to run the batch file
$Action = New-ScheduledTaskAction -Execute "$BatchPath" -WorkingDirectory "$ProjectDir"

# Create trigger (At User Logon)
$Trigger = New-ScheduledTaskTrigger -AtLogOn

# Create principal running as Administrators group with Highest Privileges
$Principal = New-ScheduledTaskPrincipal -GroupId "BUILTIN\Administrators" -RunLevel Highest

# Create settings (allow run on battery, no time limit)
$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([System.TimeSpan]::Zero)

# Register scheduled task
try {
    # Unregister existing task if it exists to avoid conflicts
    if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    }
    
    Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Principal $Principal -Settings $Settings -Force
    Write-Host "[+] Startup task '$TaskName' registered successfully in Task Scheduler." -ForegroundColor Green
    Write-Host "[+] Hermes will run automatically as Administrator every time you log on." -ForegroundColor Green
} catch {
    Write-Error "Failed to register scheduled task. Error details: $_"
    Exit 1
}

Write-Host ""
Write-Host "=============================================" -ForegroundColor Green
Write-Host "        HERMES INSTALLATION COMPLETE!        " -ForegroundColor Green
Write-Host "=============================================" -ForegroundColor Green
Write-Host "You can start the agent manually by running:"
Write-Host "  $BatchPath" -ForegroundColor Cyan
Write-Host "Or by starting the 'HermesAgent' task in Windows Task Scheduler."
Write-Host ""

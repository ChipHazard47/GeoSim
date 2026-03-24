# Fix npm not found in PowerShell
# Run this once as Administrator, then restart PowerShell

$nodePath = "C:\Program Files\nodejs"

# Add to current session immediately
$env:PATH = "$nodePath;" + $env:PATH

# Test it works now
Write-Host "Testing npm..." -ForegroundColor Cyan
$ver = & npm --version 2>&1
if ($LASTEXITCODE -eq 0) {
    Write-Host "npm $ver is working!" -ForegroundColor Green
} else {
    Write-Host "Still not found in session. Trying direct call..." -ForegroundColor Yellow
    & "$nodePath\npm.cmd" --version
}

# Permanently add to user PATH if not already there
$userPath = [System.Environment]::GetEnvironmentVariable("PATH", "User")
if ($userPath -notlike "*$nodePath*") {
    [System.Environment]::SetEnvironmentVariable(
        "PATH",
        "$nodePath;$userPath",
        "User"
    )
    Write-Host "Added $nodePath to User PATH permanently." -ForegroundColor Green
    Write-Host "Restart PowerShell for permanent change to take effect." -ForegroundColor Yellow
} else {
    Write-Host "$nodePath already in User PATH." -ForegroundColor Green
}

Write-Host ""
Write-Host "To start GeoSim, run:" -ForegroundColor Cyan
Write-Host "  cd G:\Mirofish" -ForegroundColor White
Write-Host "  npm run dev" -ForegroundColor White
Write-Host ""
Write-Host "Or just double-click: G:\Mirofish\start.bat" -ForegroundColor Cyan

$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot

python -m PyInstaller `
    --noconfirm `
    --clean `
    --onefile `
    --windowed `
    --name HealthReminder `
    --version-file version_info.txt `
    run.py

Write-Host 'Build complete: dist\HealthReminder.exe'
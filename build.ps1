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

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller 构建失败（退出码 $LASTEXITCODE）。请确认当前 python 已安装 requirements.txt 中的依赖。"
}

Write-Host 'Build complete: dist\HealthReminder.exe'
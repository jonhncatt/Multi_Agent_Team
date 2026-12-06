param(
    [string]$Python = ".venv\Scripts\python.exe"
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $RepoRoot

if (-not (Test-Path $Python)) {
    if (Get-Command python -ErrorAction SilentlyContinue) {
        $Python = "python"
    }
    elseif (Get-Command py -ErrorAction SilentlyContinue) {
        $Python = "py"
    }
    else {
        throw "Python was not found. Create .venv with Python 3.14.10 or pass -Python."
    }
}

function Invoke-BuildPython {
    & $Python @args
    if ($LASTEXITCODE -ne 0) {
        throw "Python command failed with exit code $LASTEXITCODE ($args)."
    }
}

Invoke-BuildPython -m pip install -r desktop\windows\requirements-build.txt
Invoke-BuildPython -m pytest -q tests\test_desktop_assets.py tests\test_desktop_launcher.py
Invoke-BuildPython -m PyInstaller `
    --noconfirm `
    --clean `
    --onefile `
    --noconsole `
    --icon desktop\windows\assets\vintage_programmer_shell.ico `
    --add-data "desktop\windows\assets\vintage_programmer.ico;desktop\windows\assets" `
    --name VintageProgrammer `
    desktop\launcher.py

Invoke-BuildPython desktop\windows\verify_executable_icon.py dist\VintageProgrammer.exe

Write-Host "Built: $RepoRoot\dist\VintageProgrammer.exe"
Write-Host "Copy VintageProgrammer.exe into $RepoRoot before double-clicking it."

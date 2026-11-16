$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RepoRoot
Write-Host "Repository: $RepoRoot"

$VenvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    $Created = $false
    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3.12 --version 2>$null
        if ($LASTEXITCODE -eq 0) {
            & py -3.12 -m venv .venv
            if ($LASTEXITCODE -ne 0) { throw "Python 3.12 venv creation failed" }
            $Created = $true
        }
    }
    if (-not $Created) {
        if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
            throw "Install Python 3.11-3.14 (prefer 3.12), then rerun."
        }
        & python -m venv .venv
        if ($LASTEXITCODE -ne 0) { throw "Python venv creation failed" }
    }
}
& $VenvPython -c 'import sys; assert (3,11) <= sys.version_info[:2] < (3,15), "Python 3.11-3.14 required"'
if ($LASTEXITCODE -ne 0) { throw "Unsupported Python version; recreate local venv with supported interpreter." }

& $VenvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed" }
& $VenvPython -m pip install -e ".[dev,ui]"
if ($LASTEXITCODE -ne 0) { throw "Editable package installation failed" }
& $VenvPython scripts/doctor.py
if ($LASTEXITCODE -ne 0) { throw "Doctor reported a failure" }
Write-Host "Setup complete. Run: .\.venv\Scripts\python.exe -m pytest -q"
Write-Host "NOTE: Native LabVIEW generation still requires separate 2019 32-bit scripting proof."

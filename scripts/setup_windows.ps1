# Portable Windows bootstrap. Creates a device-local .venv; never installs NI LabVIEW.
$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RepoRoot
Write-Host "Repository: $RepoRoot"

$VenvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$PythonCheck = 'import sys; raise SystemExit(0 if (3, 11) <= sys.version_info[:2] < (3, 15) else 1)'
$HasUv = $null -ne (Get-Command uv -ErrorAction SilentlyContinue)

if (-not (Test-Path $VenvPython)) {
    if ($HasUv) {
        Write-Host "Creating .venv with uv-managed Python 3.12..."
        & uv venv --python 3.12 .venv
        if ($LASTEXITCODE -ne 0) {
            throw "uv could not create the Python 3.12 virtual environment. Try: uv python install 3.12"
        }
    } elseif (Get-Command py -ErrorAction SilentlyContinue) {
        $Created = $false
        foreach ($Version in @("3.12", "3.11", "3.13", "3.14")) {
            try {
                & py "-$Version" -c $PythonCheck 2>$null
                if ($LASTEXITCODE -eq 0) {
                    Write-Host "Creating .venv with Python $Version..."
                    & py "-$Version" -m venv .venv
                    if ($LASTEXITCODE -ne 0) { throw "Python $Version venv creation failed" }
                    $Created = $true
                    break
                }
            } catch {
                # Try the next supported Python launcher version.
            }
        }
        if (-not $Created) {
            throw "Python 3.11-3.14 was not found by the Windows py launcher. Install Python 3.12 or uv."
        }
    } else {
        if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
            throw "Install uv or Python 3.11-3.14 (prefer 3.12), then rerun."
        }
        & python -c $PythonCheck
        if ($LASTEXITCODE -ne 0) {
            throw "System Python is not supported. Install uv and Python 3.12 instead."
        }
        & python -m venv .venv
        if ($LASTEXITCODE -ne 0) { throw "Python venv creation failed" }
    }
} else {
    Write-Host "Reusing existing .venv..."
}

& $VenvPython -c $PythonCheck
if ($LASTEXITCODE -ne 0) {
    throw "Existing .venv is unsupported or corrupt. Rename only .venv and rerun; do not delete the repository."
}

& $VenvPython --version

if ($HasUv) {
    & uv pip install --python $VenvPython -e ".[dev,ui]"
    if ($LASTEXITCODE -ne 0) { throw "uv dependency installation failed" }
} else {
    & $VenvPython -m pip install -e ".[dev,ui]"
    if ($LASTEXITCODE -ne 0) { throw "pip dependency installation failed" }
}

& $VenvPython scripts/doctor.py
if ($LASTEXITCODE -ne 0) { throw "Doctor reported a failure" }
Write-Host "Setup complete. Test: .\.venv\Scripts\python.exe -m pytest -q"
Write-Host "UI (when present on your branch): .\.venv\Scripts\python.exe -m labview_ai.ui --skip-probe"
Write-Host "NOTE: Windows setup does not implement or verify LabVIEW 2019 native VI generation."

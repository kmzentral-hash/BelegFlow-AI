param([switch]$NoBrowser)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$python = Join-Path $root ".venv\Scripts\python.exe"

Write-Host ""
Write-Host "=====================================" -ForegroundColor Yellow
Write-Host "  BELEGFLOW AI | STUDIO M360" -ForegroundColor Yellow
Write-Host "=====================================" -ForegroundColor Yellow
Write-Host ""

if (!(Test-Path $python)) {
    Write-Host "Creating Python environment..."

    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3.13 -m venv .venv
    }
    else {
        & python -m venv .venv
    }

    if ($LASTEXITCODE -ne 0 -or !(Test-Path $python)) {
        throw "Python environment creation failed."
    }
}

Write-Host "Python environment: PASS" -ForegroundColor Green

$requirements = Join-Path $root "requirements.txt"

if (!(Test-Path $requirements)) {
    throw "Runtime requirements file missing."
}

function Test-Runtime {
    & $python -c "import uvicorn; import belegflow.main; import sqlcipher3; import reportlab; import openpyxl; import pypdfium2; import docx; import PIL; import defusedxml"

    if ($LASTEXITCODE -ne 0) {
        return $false
    }

    & $python -m pip check | Out-Host

    return ($LASTEXITCODE -eq 0)
}

if (!(Test-Runtime)) {
    Write-Host "Runtime repair required." -ForegroundColor Yellow
    Write-Host "Internet access is required for this operation."

    & $python -m pip install `
        --disable-pip-version-check `
        --index-url https://pypi.org/simple `
        --only-binary=:all: `
        --retries 2 `
        --timeout 30 `
        -r $requirements

    if ($LASTEXITCODE -ne 0) {
        throw "Dependency installation failed."
    }

    if (!(Test-Runtime)) {
        throw "Runtime verification failed after repair."
    }

    Write-Host "Runtime repair: PASS" -ForegroundColor Green
}

Write-Host "Dependencies: PASS" -ForegroundColor Green

if (Get-Command ollama -ErrorAction SilentlyContinue) {
    Write-Host "Ollama executable: AVAILABLE" -ForegroundColor Green
}
else {
    Write-Warning "Ollama executable not found in PATH. AI functions may be unavailable."
}

Write-Host "Starting local application..."
$serverArgs = @("-B", "-m", "belegflow.server_entry")
if (!$NoBrowser) {
    $serverArgs += "--open-browser"
}
& $python @serverArgs
exit $LASTEXITCODE

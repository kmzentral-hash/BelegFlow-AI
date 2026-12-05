$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$url = "http://127.0.0.1:8765/ui/"
$python = Join-Path $root ".venv\Scripts\python.exe"

function Test-BelegFlow {
    try {
        $response = Invoke-WebRequest `
            -Uri $url `
            -UseBasicParsing `
            -TimeoutSec 2

        return (
            $response.StatusCode -eq 200 -and
            $response.Content -match "BelegFlow"
        )
    }
    catch {
        return $false
    }
}

Write-Host ""
Write-Host "=====================================" -ForegroundColor Yellow
Write-Host "  BELEGFLOW AI | STUDIO M360" -ForegroundColor Yellow
Write-Host "=====================================" -ForegroundColor Yellow
Write-Host ""

if (Test-BelegFlow) {
    Write-Host "Existing application available." -ForegroundColor Green
    Start-Process $url
    exit 0
}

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

$port = Get-NetTCPConnection `
    -LocalPort 8765 `
    -State Listen `
    -ErrorAction SilentlyContinue

if ($port) {
    throw "Port 8765 is already occupied by another service."
}

Write-Host "Starting local application..."

$server = Start-Process `
    -FilePath $python `
    -ArgumentList @(
        "-m", "belegflow.server_entry"
    ) `
    -WorkingDirectory $root `
    -NoNewWindow `
    -PassThru

try {
    $ready = $false

    for ($i = 0; $i -lt 30; $i++) {
        $server.Refresh()

        if ($server.HasExited) {
            throw "Application server terminated unexpectedly."
        }

        if (Test-BelegFlow) {
            $ready = $true
            break
        }

        Start-Sleep -Seconds 1
    }

    if (!$ready) {
        throw "Application readiness check failed."
    }

    Write-Host ""
    Write-Host "BELEGFLOW AI READY" -ForegroundColor Green
    Write-Host $url
    Write-Host ""
    Write-Host "Keep this window open while using BelegFlow."
    Write-Host "Use Ctrl+C to stop the server."

    Start-Process $url

    $server.WaitForExit()
}
finally {
    $server.Refresh()

    if (!$server.HasExited) {
        Stop-Process -Id $server.Id -ErrorAction SilentlyContinue
    }
}

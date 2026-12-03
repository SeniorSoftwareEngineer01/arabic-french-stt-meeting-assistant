<#
.SYNOPSIS
    Starts the Arabic-French STT + Local LLM Meeting Assistant backend.

.DESCRIPTION
    Creates the Python virtual environment at backend/.venv (if missing),
    installs dependencies from backend/requirements.txt, then launches
    uvicorn serving app.main:app on port 8000 from the backend/ directory.

    No Ollama, no cloud - everything runs locally on CPU.
#>
[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$repoRoot = Resolve-Path (Join-Path $scriptDir '..')
$backendDir = Join-Path $repoRoot 'backend'
$venvDir = Join-Path $backendDir '.venv'
$requirementsFile = Join-Path $backendDir 'requirements.txt'

Write-Host "==> Arabic-French STT + Local LLM Meeting Assistant - Backend" -ForegroundColor Cyan
Write-Host "    Repo root: $repoRoot" -ForegroundColor Gray
Write-Host "    Backend dir: $backendDir" -ForegroundColor Gray

# 1. Create Python venv at backend/.venv if missing
if (-not (Test-Path $venvDir)) {
    Write-Host "==> Creating Python venv at $venvDir ..." -ForegroundColor Yellow
    python -m venv $venvDir
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Failed to create Python venv at '$venvDir'. Ensure Python 3.10+ is installed."
    }
    Write-Host "    venv created." -ForegroundColor Green
} else {
    Write-Host "==> Python venv already exists at $venvDir." -ForegroundColor Gray
}

# Determine the venv python/pip executables
$venvPython = Join-Path $venvDir 'Scripts\python.exe'
$venvPip = Join-Path $venvDir 'Scripts\pip.exe'

# 2. Install pip install -r backend/requirements.txt
Write-Host "==> Installing backend dependencies from $requirementsFile ..." -ForegroundColor Yellow
& $venvPip install -r $requirementsFile
if ($LASTEXITCODE -ne 0) {
    Write-Error "Failed to install backend dependencies."
}
Write-Host "    Dependencies installed." -ForegroundColor Green

# 3. Start uvicorn app.main:app --reload --port 8000 from backend/
$backendUrl = 'http://127.0.0.1:8000'
Write-Host "==> Starting uvicorn (app.main:app) on $backendUrl ..." -ForegroundColor Yellow
Write-Host "    Press Ctrl+C to stop the backend." -ForegroundColor Gray
Write-Host ""

# 4. Print backend URL and instructions (visible while the server runs)
Write-Host ""
Write-Host "==> Backend running at $backendUrl" -ForegroundColor Green
Write-Host "    API docs: $backendUrl/docs" -ForegroundColor Gray
Write-Host "    Set LLAMA_MODEL_PATH in backend/.env to point at your local GGUF model." -ForegroundColor Gray
Write-Host ""

Set-Location $backendDir
& $venvPython -m uvicorn app.main:app --reload --port 8000

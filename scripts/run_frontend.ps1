<#
.SYNOPSIS
    Starts the Arabic-French STT + Local LLM Meeting Assistant frontend.

.DESCRIPTION
    Ensures frontend/node_modules exists (running npm install if missing),
    then launches the Vite dev server on port 5173 from the frontend/
    directory.

    Connects to the backend at http://127.0.0.1:8000. No Ollama, no cloud.
#>
[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$repoRoot = Resolve-Path (Join-Path $scriptDir '..')
$frontendDir = Join-Path $repoRoot 'frontend'
$nodeModulesDir = Join-Path $frontendDir 'node_modules'

Write-Host "==> Arabic-French STT + Local LLM Meeting Assistant - Frontend" -ForegroundColor Cyan
Write-Host "    Repo root: $repoRoot" -ForegroundColor Gray
Write-Host "    Frontend dir: $frontendDir" -ForegroundColor Gray

# 1. Check node_modules exists in frontend/; run npm install if missing
if (-not (Test-Path $nodeModulesDir)) {
    Write-Host "==> node_modules missing. Running npm install in $frontendDir ..." -ForegroundColor Yellow
    Set-Location $frontendDir
    npm install
    if ($LASTEXITCODE -ne 0) {
        Write-Error "npm install failed. Ensure Node.js 18+ is installed."
    }
    Write-Host "    node_modules installed." -ForegroundColor Green
} else {
    Write-Host "==> node_modules already exists in $frontendDir." -ForegroundColor Gray
}

# 2. Start npm run dev -- --port 5173 from frontend/
$frontendUrl = 'http://localhost:5173'
Write-Host "==> Starting Vite dev server on $frontendUrl ..." -ForegroundColor Yellow
Write-Host "    Press Ctrl+C to stop the frontend." -ForegroundColor Gray
Write-Host ""

# 3. Print frontend URL (visible while the server runs)
Write-Host ""
Write-Host "==> Frontend running at $frontendUrl" -ForegroundColor Green
Write-Host "    Open this URL in your browser to transcribe and summarize meetings." -ForegroundColor Gray
Write-Host "    Make sure the backend is running (scripts/run_backend.ps1) on http://127.0.0.1:8000." -ForegroundColor Gray
Write-Host ""

Set-Location $frontendDir
npm run dev -- --port 5173

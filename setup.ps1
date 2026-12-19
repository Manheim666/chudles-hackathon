# One-time setup: Python venv + packages, frontend packages.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$py = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $py) { $py = "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" }
if (-not (Test-Path $py)) { throw "Python 3.12+ not found. Install it: winget install Python.Python.3.12" }

if (-not (Test-Path backend\.venv)) { & $py -m venv backend\.venv }
& backend\.venv\Scripts\python.exe -m pip install --upgrade pip
& backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
if (-not (Test-Path backend\.env)) { Copy-Item backend\.env.example backend\.env }

Push-Location frontend
npm install
Pop-Location

Write-Host "Setup done. Start with .\dev.ps1"

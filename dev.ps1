# Windows version of dev.sh: starts the ML service, the API and the web app, each in its own window.
# Optional: $env:API_PORT, $env:ML_PORT, $env:WEB_PORT, $env:ROUTER_BUNDLE, $env:CHAT_DOCS (folders separated by ';').
Set-Location $PSScriptRoot
$api = if ($env:API_PORT) { $env:API_PORT } else { "8000" }
$ml = if ($env:ML_PORT) { $env:ML_PORT } else { "8001" }
$web = if ($env:WEB_PORT) { $env:WEB_PORT } else { "3000" }
$bundle = if ($env:ROUTER_BUNDLE) { $env:ROUTER_BUNDLE } else { "$PSScriptRoot\ml\models\router.joblib" }
$mlPython = if (Test-Path "$PSScriptRoot\ml\.venv\Scripts\python.exe") { "..\ml\.venv\Scripts\python.exe" } else { "..\backend\.venv\Scripts\python.exe" }

if (Test-Path $bundle) {
  Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$PSScriptRoot\ml'; `$env:ROUTER_BUNDLE='$bundle'; `$env:CHAT_DOCS='$env:CHAT_DOCS'; $mlPython -m uvicorn --app-dir . service:app --port $ml"
} else {
  Write-Warning "ML service not started: $bundle is missing. Letters will go to the review queue."
}
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$PSScriptRoot\backend'; `$env:ML_URL='http://localhost:$ml'; .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port $api"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$PSScriptRoot\frontend'; `$env:NEXT_PUBLIC_API_URL='http://localhost:$api'; npx next dev -p $web"
Write-Host "API: http://localhost:$api/docs   ML: http://localhost:${ml}/health   App: http://localhost:$web   Student form: http://localhost:$web/send"

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
$srv = Join-Path $PSScriptRoot "app\server.py"

if (-not (Test-Path $py)) {
    Write-Error "Virtual environment not found at $py"
    exit 1
}

Write-Host "Launching Presentation Studio at http://127.0.0.1:5055"
Start-Job -ScriptBlock {
    Start-Sleep -Seconds 2
    Start-Process "http://127.0.0.1:5055"
} | Out-Null

& $py $srv

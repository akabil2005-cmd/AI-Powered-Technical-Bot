# Run the Q&A Bot — use this from the project folder D:\mp\mp
$ProjectRoot = $PSScriptRoot
Set-Location $ProjectRoot

if (-not (Test-Path "venv\Scripts\Activate.ps1")) {
    Write-Host "ERROR: venv not found. Run: python -m venv venv" -ForegroundColor Red
    exit 1
}
& "$ProjectRoot\venv\Scripts\Activate.ps1"
Write-Host "Starting server at http://localhost:8000" -ForegroundColor Green
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000

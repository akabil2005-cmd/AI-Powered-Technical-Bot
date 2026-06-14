# Complete setup script for Q&A Bot
# Run this in PowerShell from D:\mp\mp

Write-Host "Step 1: Creating fresh virtual environment..." -ForegroundColor Green
python -m venv venv

Write-Host "Step 2: Activating virtual environment..." -ForegroundColor Green
.\venv\Scripts\Activate.ps1

Write-Host "Step 3: Upgrading pip..." -ForegroundColor Green
python -m pip install --upgrade pip --quiet

Write-Host "Step 4: Installing dependencies (this may take a few minutes)..." -ForegroundColor Green
python -m pip install -r requirements.txt

Write-Host "`n✅ Setup complete! Now run:" -ForegroundColor Green
Write-Host "   uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000" -ForegroundColor Yellow
Write-Host "`nThen open http://localhost:8000 in your browser." -ForegroundColor Cyan

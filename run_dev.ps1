# One-command local dev launcher for Windows PowerShell
$ErrorActionPreference = "Stop"

Write-Host "Starting HydraMind Backend on http://localhost:8000 ..." -ForegroundColor Cyan
$backend = Start-Process -FilePath ".\backend\venv\Scripts\python.exe" `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--reload", "--port", "8000" `
    -WorkingDirectory "backend" -PassThru

Write-Host "Starting HydraMind Frontend on http://localhost:5173 ..." -ForegroundColor Cyan
try {
    Push-Location frontend
    npm run dev
}
finally {
    Pop-Location
    if ($backend -and !$backend.HasExited) {
        Stop-Process -Id $backend.Id -Force
    }
}

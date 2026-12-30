@echo off
title Paddy Backend (FastAPI)
cd /d "%~dp0backend"
set POSTGRES_DB=paddy_farming_staging
set MPLCONFIGDIR=%TEMP%\mpl

:: Automatically free port 8000 if a previous instance is holding it
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue | ForEach-Object { if ($_.OwningProcess -gt 4) { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue } }; Start-Sleep -Milliseconds 600"

echo ========================================================
echo Starting Paddy Backend on http://127.0.0.1:8000 ...
echo Database: paddy_farming_staging
echo AI Models: EfficientNet-B4 + Multimodal Cross-Attention
echo (Please wait ~20-30 seconds for AI model warmup)
echo ========================================================
"%~dp0venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Backend exited with error code %errorlevel%.
    pause
)


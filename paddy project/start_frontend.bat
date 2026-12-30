@echo off
title Paddy Frontend (Vite)
cd /d "%~dp0frotend"

:: Automatically free port 5173 if a previous instance is holding it
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-NetTCPConnection -LocalPort 5173 -ErrorAction SilentlyContinue | ForEach-Object { if ($_.OwningProcess -gt 4) { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue } }; Start-Sleep -Milliseconds 600"

echo ========================================================
echo Starting Paddy Frontend on http://localhost:5173 ...
echo ========================================================
call npm run dev
if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Frontend exited with error code %errorlevel%.
    pause
)


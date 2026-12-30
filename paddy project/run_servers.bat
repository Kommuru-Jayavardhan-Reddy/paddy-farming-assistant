@echo off
title Paddy Farming Assistant Server Launcher
cd /d "%~dp0"

echo ==========================================================
echo Starting Paddy Farming Assistant (Backend + Frontend)
echo ==========================================================

echo [1/3] Launching Backend Server (FastAPI on Port 8000)...
start "Paddy Backend" "%~dp0start_backend.bat"

echo [2/3] Launching Frontend Server (Vite on Port 5173)...
start "Paddy Frontend" "%~dp0start_frontend.bat"

echo.
echo [3/3] Waiting for Backend to warm up AI models and listen on port 8000...
echo (This takes ~20-25 seconds for neural network loading; please wait)

:check_backend
ping 127.0.0.1 -n 3 >nul
curl.exe -s http://127.0.0.1:8000/health >nul 2>&1
if %errorlevel% neq 0 (
    echo   Still initializing AI models... please wait...
    goto check_backend
)

echo.
echo [SUCCESS] Backend is ONLINE and HEALTHY!
echo Opening application in browser at http://localhost:5173/ ...
start http://localhost:5173/

echo.
echo ==========================================================
echo ALL SERVERS ARE READY AND RUNNING!
echo Keep this window and the server windows OPEN while testing.
echo.
echo LOGIN PORTALS ^& CREDENTIALS (STAGING):
echo.
echo   [1] FARMER PORTAL (Default Entry):
echo       URL:         http://localhost:5173/
echo       Mobile:      9876543210 (or username: farmer1)
echo       Password:    password123
echo       Destination: /farmer/dashboard
echo.
echo   [2] ADMINISTRATOR PORTAL (Separate Entry):
echo       URL:         http://localhost:5173/admin/login
echo       Username:    admin
echo       Password:    password123
echo       Destination: /admin/dashboard
echo ==========================================================
pause

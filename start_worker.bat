@echo off
cd /d "%~dp0"

echo ============================================
echo  Launching E.V.E. System
echo ============================================

REM 1. Start Analysis Worker in Docker (with DNS fix for API access)
echo [1/2] Starting Analysis Worker in Docker...
docker compose --env-file backend/.env -f docker-compose.worker.yml up -d
if errorlevel 1 exit /b 1
echo       Analysis Worker running in Docker.

REM Give worker a moment to register with master
timeout /t 4 /nobreak >nul

REM 2. Open master-hosted frontend
echo [2/2] Opening Frontend...
if not defined EVE_FRONTEND_URL set "EVE_FRONTEND_URL=http://localhost"
start "" "%EVE_FRONTEND_URL%"

echo.
echo ============================================
echo  All services launched!
echo  - Analysis Worker: Docker (eve-analysis-worker) on port 5003
echo  - Frontend       : %EVE_FRONTEND_URL%
echo ============================================
timeout /t 5

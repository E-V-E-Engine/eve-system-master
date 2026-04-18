@echo off
title STARTING E.V.E. VIA DOCKER
echo ============================================
echo   E.V.E. System starting via Docker...
echo   Backend starting on port 8000...
echo   Opening browser in 7 seconds...
echo ============================================

:: Move to the directory where docker-compose.yml lives
cd /d C:\Users\parvathy\Desktop\Major_Project\eve-system

:: Start docker compose detached (runs silently in the background)
:: --build ensures it picks up any new dependencies
docker-compose up -d --build

:: Start the browser slightly delayed so the container has time to boot up
start /b cmd /c "timeout /t 7 >nul && start http://localhost"

echo.
echo ============================================
echo ✅ E.V.E. is running in the background!
echo To view logs, open the Docker Desktop app.
echo ============================================

:: Automatically close this window in 3 seconds
timeout /t 3 /nobreak >nul
exit

@echo off
title STOPPING E.V.E. VIA DOCKER
echo ============================================
echo   Shutting down E.V.E. System...
echo ============================================

cd /d C:\Users\parvathy\Desktop\Major_Project\eve-system
docker-compose down

echo.
echo ============================================
echo ✅ System completely stopped!
echo ============================================
pause >nul

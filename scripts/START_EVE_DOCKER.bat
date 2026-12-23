@echo off
setlocal
cd /d "%~dp0.." || exit /b 1
git submodule update --init -- runtime/worker || exit /b 1
docker compose --env-file backend/.env up -d --build || exit /b 1
echo EVE is starting. Open http://localhost when the API is ready.

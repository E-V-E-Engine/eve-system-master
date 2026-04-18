@echo off
color 0b
echo ===========================================
echo       Installing E.V.E. Code CLI
echo ===========================================
echo.

echo Installing requirements and setting up the global command...
pip install -e .

echo.
echo ===========================================
echo   ✅ INSTALLATION COMPLETE!
echo ===========================================
echo.
echo You can now open ANY terminal (PowerShell, CMD, WT) anywhere.
echo.
echo Quick Start Commands:
echo   eve-code chat   (Fast Q&A Mode)
echo   eve-code deep   (Agentic Mode - Can read/write files)
echo.
pause

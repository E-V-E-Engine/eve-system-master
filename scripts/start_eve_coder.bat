@echo off
title E.V.E. Coder
color 0A

echo Starting E.V.E. Coder...
cd /d "%~dp0..\eve-code"
call venv\Scripts\activate.bat
python main.py chat

pause

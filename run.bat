@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Avval install.bat ni ishga tushiring.
  pause
  exit /b 1
)
.venv\Scripts\python.exe backend\app.py
pause

@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
 call INSTALAR_WINDOWS.bat
 exit /b %errorlevel%
)
.venv\Scripts\python.exe app.py
if errorlevel 1 pause

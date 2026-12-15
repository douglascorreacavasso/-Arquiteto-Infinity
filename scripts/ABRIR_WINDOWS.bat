@echo off
cd /d "%~dp0.."
if not exist .venv\Scripts\python.exe (
 call "%~dp0INSTALAR_WINDOWS.bat"
 exit /b %errorlevel%
)
.venv\Scripts\python.exe programa\nucleo\app.py
if errorlevel 1 pause

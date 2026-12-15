@echo off
cd /d "%~dp0.."
where py >nul 2>&1
if errorlevel 1 (
 echo Instale Python 3.11+ em python.org e o Microsoft Edge WebView2 Runtime.
 pause
 exit /b 1
)
py -3 -m venv .venv || goto erro
.venv\Scripts\python.exe -m pip install -r requirements.txt || goto erro
.venv\Scripts\python.exe programa\nucleo\app.py
if errorlevel 1 goto erro
exit /b 0
:erro
echo Falha na instalacao ou inicializacao. Consulte a mensagem acima.
pause
exit /b 1

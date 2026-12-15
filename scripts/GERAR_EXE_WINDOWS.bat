@echo off
cd /d "%~dp0.."
if not exist .venv\Scripts\python.exe py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt pyinstaller || goto erro
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --windowed --onedir --name ArquitetoInfinity --add-data "programa/interface;ui" programa/nucleo/app.py || goto erro
echo Pasta de distribuicao: dist\ArquitetoInfinity
pause
exit /b 0
:erro
pause
exit /b 1

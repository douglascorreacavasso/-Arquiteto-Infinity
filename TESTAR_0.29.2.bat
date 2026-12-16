@echo off
rem Teste local da V0.29.2 (nao versionar): backup do banco e abre a partir do codigo.
cd /d "%~dp0"
tasklist /FI "IMAGENAME eq ArquitetoInfinity.exe" | find /I "ArquitetoInfinity.exe" >nul && (echo Feche o Arquiteto Infinity instalado antes. & pause & exit /b 1)
set "D=%LOCALAPPDATA%\ArquitetoInfinity"
for /f %%t in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd_HHmmss"') do set "TS=%%t"
if not exist "%D%\backups" mkdir "%D%\backups"
copy /y "%D%\infinity.sqlite3" "%D%\backups\bak_%TS%_infinity.sqlite3" >nul || (echo Falha no backup. Nada foi alterado. & pause & exit /b 1)
echo Backup criado: %D%\backups\bak_%TS%_infinity.sqlite3
call ABRIR_WINDOWS.bat

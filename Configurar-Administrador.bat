@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
echo Configura tu cuenta administrativa.
".venv\Scripts\python.exe" -c "from app import app; from iniciar import prepare_mysql; prepare_mysql()"
if errorlevel 1 goto :finished
".venv\Scripts\python.exe" manage.py init-db
if errorlevel 1 goto :finished
".venv\Scripts\python.exe" manage.py admin
:finished
pause
endlocal

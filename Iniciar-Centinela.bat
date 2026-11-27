@echo off
setlocal
chcp 65001 >nul
title Centinela Digital - Flask
cd /d "%~dp0"

rem Usa un entorno virtual si existe; despues busca Python instalado.
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "import sys; assert sys.prefix != sys.base_prefix" >nul 2>nul
    if not errorlevel 1 (
        ".venv\Scripts\python.exe" iniciar.py %*
        goto :finished
    )
)
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" iniciar.py %*
    goto :finished
)
where py >nul 2>nul
if not errorlevel 1 (
    py -3 iniciar.py %*
    goto :finished
)
python --version >nul 2>nul
if not errorlevel 1 (
    python iniciar.py %*
    goto :finished
)
rem Alternativa disponible en esta computadora.
if exist "%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" (
    "%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" iniciar.py %*
    goto :finished
)
echo Instala Python 3.10 o superior y marca Add Python to PATH.
pause
exit /b 1

:finished
if errorlevel 1 pause
endlocal

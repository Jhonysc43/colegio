@echo off
REM ==========================================================================
REM  Receita CNB - criar o primeiro administrador (seguranca A2)
REM  Rode UMA vez, depois de "Instalar neste computador.bat", com o banco vazio.
REM  A senha e digitada sem aparecer na tela.
REM ==========================================================================
setlocal
set "RAIZ=%~dp0"
set "VENV=%LOCALAPPDATA%\ReceitaCNB\venv"
if not exist "%VENV%\Scripts\python.exe" (
    echo Rode primeiro "Instalar neste computador.bat".
    pause
    exit /b 1
)
"%VENV%\Scripts\python.exe" "%RAIZ%app\scripts\criar_admin.py" --banco "%RAIZ%dados\cloud_finance.db"
echo.
pause

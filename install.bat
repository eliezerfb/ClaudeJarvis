@echo off
setlocal

set "PROJECT_DIR=%~dp0"
set "SOURCE=%PROJECT_DIR%Comandos"
set "TARGET=%USERPROFILE%\.claude\commands"

if not exist "%SOURCE%" (
    echo Pasta de comandos nao encontrada: "%SOURCE%"
    exit /b 1
)

if not exist "%TARGET%" (
    mkdir "%TARGET%"
)

copy /Y "%SOURCE%\*.md" "%TARGET%\" >nul

echo Comandos instalados em "%TARGET%":
dir /b "%SOURCE%\*.md"

echo.
echo Configurando ambiente Python (.venv)...

if not exist "%PROJECT_DIR%.venv" (
    python -m venv "%PROJECT_DIR%.venv"
    if errorlevel 1 (
        echo Falha ao criar o venv. Verifique se o Python esta instalado e no PATH.
        exit /b 1
    )
)

"%PROJECT_DIR%.venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
"%PROJECT_DIR%.venv\Scripts\python.exe" -m pip install --quiet -r "%PROJECT_DIR%requirements.txt"
if errorlevel 1 (
    echo Falha ao instalar requirements.txt no venv.
    exit /b 1
)

echo Ambiente Python pronto ^(.venv com dependencias de requirements.txt^).

if not exist "%PROJECT_DIR%.env" (
    echo.
    echo Aviso: "%PROJECT_DIR%.env" nao existe. Copie .env.example para .env e preencha
    echo TOGGL_API_TOKEN, TOGGL_WORKSPACE_ID, GOOGLE_SHEETS_SPREADSHEET_ID e
    echo GOOGLE_SERVICE_ACCOUNT_FILE antes de usar os comandos que dependem da planilha
    echo ^(/sincronizar-horas-jira nao precisa dos dois ultimos^).
)

endlocal

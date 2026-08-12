@echo off
setlocal

set "SOURCE=%~dp0Comandos"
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

endlocal

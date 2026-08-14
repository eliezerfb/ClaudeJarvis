@echo off
setlocal
set LOGDIR=%~dp0logs
if not exist "%LOGDIR%" mkdir "%LOGDIR%"
set OUTFILE=%LOGDIR%\usage.txt
claude -p "/usage" > "%OUTFILE%"
type "%OUTFILE%"
python "%~dp0usage_eta.py" "%OUTFILE%"
if "%~1"=="" start "" "%LOGDIR%\usage.html"
endlocal

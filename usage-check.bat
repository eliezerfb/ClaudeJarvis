@echo off
setlocal
set OUTFILE=%~dp0usage.txt
claude -p "/usage" > "%OUTFILE%"
type "%OUTFILE%"
python "%~dp0usage_eta.py" "%OUTFILE%"
endlocal

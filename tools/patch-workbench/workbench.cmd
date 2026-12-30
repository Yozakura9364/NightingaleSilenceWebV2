@echo off
setlocal
set "WB_CONFIG=%~dp0config.local.json"
set "PYEXE="
if exist "%WB_CONFIG%" for /f "usebackq delims=" %%P in (`powershell.exe -NoProfile -Command "(Get-Content -LiteralPath $env:WB_CONFIG -Raw -Encoding UTF8 | ConvertFrom-Json).python"`) do set "PYEXE=%%P"
if not defined PYEXE set "PYEXE=python"
if "%~1"=="" goto status
"%PYEXE%" -B -X utf8 "%~dp0workbench.py" %*
exit /b %errorlevel%
:status
"%PYEXE%" -B -X utf8 "%~dp0workbench.py" status
set "RC=%errorlevel%"
pause
exit /b %RC%

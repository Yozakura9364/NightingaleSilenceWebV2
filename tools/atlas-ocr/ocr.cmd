@echo off
setlocal
set "PYEXE=%~dp0..\..\local-assets\atlas-ocr\env\Scripts\python.exe"
if /i "%~1"=="prepare" goto prepare
if not exist "%PYEXE%" goto missing
if /i "%~1"=="test" goto test
if "%~1"=="" goto sample
"%PYEXE%" -I -B -X utf8 "%~dp0peak.py" %*
exit /b %errorlevel%
:sample
"%PYEXE%" -I -B -X utf8 "%~dp0peak.py" 8 3
set "RC=%errorlevel%"
pause
exit /b %RC%
:test
"%PYEXE%" -I -B -X utf8 "%~dp0test_batch.py"
exit /b %errorlevel%
:prepare
set "BASEPY=%ATLAS_PYTHON%"
if not defined BASEPY set "BASEPY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if not exist "%BASEPY%" goto pylauncher
"%BASEPY%" -I -B -X utf8 "%~dp0prepare.py" %2
exit /b %errorlevel%
:pylauncher
py.exe -3.12 -I -B -X utf8 "%~dp0prepare.py" %2
exit /b %errorlevel%
:missing
echo Run tools\atlas-ocr\ocr.cmd prepare first. See tools\atlas-ocr\README.md.
if "%~1"=="" pause
exit /b 1

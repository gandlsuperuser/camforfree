@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist uninstall.py if exist Source\uninstall.py cd Source
set "PY=py -3.13"
%PY% -I -c "import sys; assert sys.prefix==sys.base_prefix" >nul 2>&1
if errorlevel 1 set "PY=python"
%PY% -I -c "import sys; assert sys.version_info >= (3,10) and sys.prefix==sys.base_prefix" >nul 2>&1
if errorlevel 1 (
  echo Python 3.10 or newer is required. Use the Python installation used for setup.
  if not defined CI pause
  exit /b 1
)
set "CHECK="
if /i "%~1"=="--preview" set "CHECK=--preview"
%PY% -I -B uninstall.py %CHECK%
set "RESULT=%errorlevel%"
if not defined CI pause
if "%RESULT%"=="10" goto remove
exit /b %RESULT%
:remove
(goto) 2>nul & del /q "%~f0"

@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "PYTHONUTF8=1"
set "VENV=.venv-win\Scripts\python.exe"
if exist "%VENV%" goto install
py -3.13 -c "import sys; assert sys.version_info[:2]==(3,13) and sys.maxsize>2**32" >nul 2>&1
if errorlevel 1 goto fallback
py -3.13 -m venv .venv-win || goto fail
goto install
:fallback
python -c "import sys; assert sys.version_info[:2]==(3,13) and sys.maxsize>2**32" >nul 2>&1 || goto fail
python -m venv .venv-win || goto fail
:install
if exist .venv-win\installed.txt (
  fc /b requirements.txt .venv-win\installed.txt >nul 2>&1
  if not errorlevel 1 goto run
)
"%VENV%" -m pip install --only-binary=:all: -r requirements.txt || goto fail
"%VENV%" -m pip check || goto fail
copy /y requirements.txt .venv-win\installed.txt >nul || goto fail
:run
if /i "%~1"=="--test" goto test
if /i "%~1"=="--demo" (
  "%VENV%" main.py --demo || goto fail
  exit /b 0
)
"%VENV%" -I -B windows_shortcut.py
"%VENV%" main.py || goto fail
exit /b 0
:test
"%VENV%" -m unittest -v || goto fail
"%VENV%" smoke.py || goto fail
exit /b 0
:fail
echo Check Python 3.13 x64, your internet connection and write access to the extracted folder.
if not defined CI pause
exit /b 1

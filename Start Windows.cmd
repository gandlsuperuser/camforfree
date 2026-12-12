@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe py -3.13 -m venv .venv || goto fail
.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt || goto fail
.venv\Scripts\python.exe main.py || goto fail
exit /b
:fail
echo Install Python 3.13 and check your network.
pause

@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if errorlevel 1 goto fail
if exist ".venv\travel-ready" goto startapp
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
echo ok > ".venv\travel-ready"
:startapp
".venv\Scripts\python.exe" desktop.py
if not errorlevel 1 exit /b 0
:fail
pause
exit /b 1

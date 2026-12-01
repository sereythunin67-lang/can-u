@echo off
cd /d "%~dp0"
echo Installing pygame and numpy (first time only)...
py -m pip install -q -r requirements.txt || python -m pip install -q -r requirements.txt
py app.py %* || python app.py %*
if errorlevel 1 pause

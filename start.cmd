@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -m venv .venv || goto failure
)
".venv\Scripts\python.exe" -c "import flask; from zoneinfo import ZoneInfo; ZoneInfo('Europe/Moscow')" >nul 2>nul
if errorlevel 1 (
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto failure
)
".venv\Scripts\python.exe" -m finance
if errorlevel 1 goto failure
exit /b

:failure
echo Could not start the app. Check the message above.
pause
exit /b 1

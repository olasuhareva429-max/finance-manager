@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" install_to_desktop.py
) else (
  py install_to_desktop.py
)
if errorlevel 1 echo Setup could not finish. Check the message above.
pause

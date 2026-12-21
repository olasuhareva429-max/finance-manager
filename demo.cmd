@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0" || goto failure
set "PYTHONUTF8=1"
if not exist ".venv\Scripts\python.exe" (
  echo Сначала запустите start.cmd и дождитесь открытия сайта.
  goto failure
)
".venv\Scripts\python.exe" -m flask --app finance seed-demo || goto failure
echo Обновите страницу приложения клавишей F5.
pause
exit /b 0

:failure
echo Не удалось загрузить примеры. Проверьте сообщение выше.
pause
exit /b 1

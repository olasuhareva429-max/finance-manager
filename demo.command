#!/bin/bash
set -e
cd "$(dirname "$0")"
status=0
if [ ! -x .venv/bin/python ]; then
  echo "Сначала откройте start.command и дождитесь появления сайта."
  status=1
elif .venv/bin/python -m flask --app finance seed-demo; then
  echo "Обновите страницу в браузере клавишами Command + R."
else
  echo "Не удалось загрузить примеры. Проверьте сообщение выше."
  status=1
fi
if [ -t 0 ]; then
  echo "Нажмите Enter, чтобы закрыть окно."
  read -r answer || true
fi
exit "$status"

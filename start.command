#!/bin/bash
set -e

cd "$(dirname "$0")"

fail() {
  printf '\n%s\n' "$1"
  if [ -t 0 ]; then
    printf 'Нажмите Enter, чтобы закрыть окно. '
    read -r answer || true
  fi
  exit 1
}

if [ ! -x .venv/bin/python ]; then
  python_bin=''
  for candidate in python3.14 python3.13 python3.12 /usr/local/bin/python3 /opt/homebrew/bin/python3 python3; do
    candidate_path=$(command -v "$candidate" 2>/dev/null) || continue
    # Системный Python macOS может быть устаревшим или запускать установку Xcode.
    [ "$candidate_path" = /usr/bin/python3 ] && continue
    if "$candidate_path" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)' >/dev/null 2>&1; then
      python_bin="$candidate_path"
      break
    fi
  done
  if [ -z "$python_bin" ]; then
    fail 'Установите Python 3.12 или новее с https://www.python.org/downloads/macos/ и повторите запуск.'
  fi
  "$python_bin" -m venv .venv || fail 'Не удалось создать виртуальное окружение. Проверьте сообщение выше.'
fi

if ! .venv/bin/python -c 'import flask; from zoneinfo import ZoneInfo; ZoneInfo("Europe/Moscow")' >/dev/null 2>&1; then
  .venv/bin/python -m pip install -r requirements.txt || fail 'Не удалось установить зависимости. Проверьте подключение к интернету и сообщение выше.'
fi

printf 'Запускаю приложение. Браузер откроется автоматически.\n'
printf 'Оставьте это окно открытым. Для остановки нажмите Ctrl+C.\n'
exec .venv/bin/python -m finance

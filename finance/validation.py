import re
from datetime import date
from decimal import Decimal


def money_value(values, key, errors, minimum=1):
    raw = values.get(key, "").strip()
    compact = re.sub(r"[ \u00a0\u202f]", "", raw)
    if not re.fullmatch(r"[-+]?\d{1,10}(?:[.,]\d{1,2})?", compact, re.ASCII):
        errors[key] = "Введите сумму до 10 цифр и не более двух знаков после запятой."
        return None
    cents = int(Decimal(compact.replace(",", ".")) * 100)
    if minimum is not None and cents < minimum:
        errors[key] = "В результате должна быть сумма больше нуля." if minimum == 1 else "Введите сумму от нуля."
        return None
    return cents


def date_value(values, key, errors, optional=False):
    raw = values.get(key, "").strip()
    if optional and not raw:
        return None
    try:
        parsed = date.fromisoformat(raw)
        if raw != parsed.isoformat():
            raise ValueError
    except ValueError:
        errors[key] = "Укажите дату в формате ГГГГ-ММ-ДД."
        return None
    return raw


def text_value(values, key, errors, limit, required=True):
    value = values.get(key, "").strip()
    if required and not value:
        errors[key] = "Заполните это поле."
    elif len(value) > limit:
        errors[key] = f"Максимум {limit} символов."
    return value


def option_value(values, key, errors, options, optional=False):
    raw = values.get(key, "")
    if optional and not raw:
        return None
    for option in options:
        if str(option) == raw:
            return option
    errors[key] = "Выберите значение из списка."
    return None

import calendar
from datetime import date

import click

from .db import connection, write_transaction


CATEGORIES = [
    ("Зарплата", "income"),
    ("Подработка", "income"),
    ("Продукты", "expense"),
    ("Транспорт", "expense"),
    ("Дом", "expense"),
    ("Досуг", "expense"),
]

# День, вид, рубли, индекс счёта, индекс категории или счёта-получателя.
MONTHLY_OPERATIONS = [
    (1, "income", 45000, 0, 0),
    (2, "expense", 12000, 0, 4),
    (4, "expense", 2470, 0, 2),
    (6, "expense", 1050, 0, 3),
    (8, "transfer", 7000, 0, 1),
    (12, "expense", 1880, 0, 2),
    (15, "income", 6500, 0, 1),
    (19, "expense", 1350, 0, 5),
    (22, "expense", 2140, 0, 2),
    (26, "expense", 699, 1, 5),
]


def seed_demo(database, month):
    with write_transaction(database):
        if database.execute("SELECT 1 FROM demo_versions WHERE version = 1").fetchone():
            return False

        accounts = []
        for label, amount in [("Основной счёт", 10000), ("Сбережения", 5000)]:
            name = f"Учебный · {label}"
            suffix = 2
            while database.execute("SELECT 1 FROM accounts WHERE name = ?", (name,)).fetchone():
                name = f"Учебный · {label} ({suffix})"
                suffix += 1
            account = database.execute(
                "INSERT INTO accounts(name, opening) VALUES (?, ?)", (name, amount * 100)
            )
            accounts.append(account.lastrowid)

        categories = []
        for label, kind in CATEGORIES:
            name = f"Учебная · {label}"
            database.execute(
                "INSERT INTO categories(name, kind) VALUES (?, ?) ON CONFLICT(name, kind) DO NOTHING",
                (name, kind),
            )
            category = database.execute(
                "SELECT id FROM categories WHERE name = ? AND kind = ?", (name, kind)
            ).fetchone()
            categories.append(category["id"])

        year, month_number = month.year, month.month
        previous_year = year - (month_number == 1)
        previous_month = 12 if month_number == 1 else month_number - 1
        for index, (y, m) in enumerate([(previous_year, previous_month), (year, month_number)]):
            for day, kind, amount, account, related in MONTHLY_OPERATIONS:
                # Для текущего месяца распределяем записи по уже прошедшим дням.
                day = min(day, month.day) if index else day
                category = None if kind == "transfer" else categories[related]
                destination = accounts[related] if kind == "transfer" else None
                database.execute(
                    """INSERT INTO operations(day, kind, amount, account_id, category_id, destination_id, note)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (date(y, m, day).isoformat(), kind, (amount + index * 100) * 100,
                     accounts[account], category, destination, "Учебные данные"),
                )

        target_month = (month_number + 2) % 12 + 1
        target_year = year + (month_number + 2 >= 12)
        deadline = date(target_year, target_month, calendar.monthrange(target_year, target_month)[1]).isoformat()
        database.executemany(
            "INSERT INTO goals(name, target, saved, deadline) VALUES (?, ?, ?, ?)",
            [("Учебная · Поездка", 1000000, 250000, deadline),
             ("Учебная · Резерв", 5000000, 1800000, deadline)],
        )
        database.execute("INSERT INTO demo_versions(version) VALUES (1)")
        return True


def register_demo(app):
    @app.cli.command("seed-demo")
    def command():
        """Добавить учебный набор данных."""
        from .views import today

        if seed_demo(connection(), today()):
            click.echo("Учебный набор добавлен.")
        else:
            click.echo("Учебный набор уже добавлен. Данные не изменены.")

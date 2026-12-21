import calendar
import secrets
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from . import db
from .validation import date_value, money_value, option_value, text_value


ui = Blueprint("ui", __name__)
KINDS = {"income": "Доход", "expense": "Расход", "transfer": "Перевод"}
MONTHS = (
    "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
    "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь",
)


def today():
    return datetime.now(ZoneInfo("Europe/Moscow")).date()


def css_total(amount, maximum):
    return round(Decimal(amount) / maximum * 100, 2) if maximum else 0


@ui.app_template_global()
def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


@ui.before_request
def validate_csrf():
    if request.method == "POST":
        supplied = request.form.get("csrf_token", "").encode()
        expected = session.get("csrf", "").encode()
        if not expected or not secrets.compare_digest(supplied, expected):
            abort(400, description="Форма устарела. Обновите страницу и повторите действие.")


@ui.app_context_processor
def labels():
    return {"kinds": KINDS}


@ui.app_template_filter("rub")
def format_money(cents):
    sign = "−" if cents < 0 else ""
    whole, fraction = divmod(abs(cents), 100)
    grouped = f"{whole:,}".replace(",", " ")
    return f"{sign}{grouped},{fraction:02d}\u00a0₽"


@ui.app_template_filter("amount")
def form_money(cents):
    return f"{Decimal(cents) / 100:.2f}"


@ui.app_template_filter("russian_date")
def russian_date(value):
    return date.fromisoformat(value).strftime("%d.%m.%Y")


@ui.app_errorhandler(400)
@ui.app_errorhandler(404)
def error_page(error):
    message = error.description if error.code == 400 else "Страница или запись не найдена."
    return render_template("error.html", code=error.code, message=message), error.code


@ui.get("/")
def overview():
    current = today()
    default_month = current.strftime("%Y-%m")
    raw_month = request.args.get("month", default_month)
    month_errors = {}
    month = date_value({"month": f"{raw_month}-01"}, "month", month_errors)
    if month is None:
        month = f"{default_month}-01"
    first = date.fromisoformat(month)
    last = first.replace(day=calendar.monthrange(first.year, first.month)[1])

    database = db.connection()
    monthly = database.execute(
        """SELECT kind, SUM(amount) AS total FROM operations
           WHERE day BETWEEN ? AND ? AND kind IN ('income', 'expense') GROUP BY kind""",
        (first.isoformat(), last.isoformat()),
    )
    totals = {"income": 0, "expense": 0}
    totals.update((row["kind"], row["total"]) for row in monthly)
    accounts = db.balances()
    recent = database.execute(db.JOURNAL + " ORDER BY o.day DESC, o.id DESC LIMIT 5").fetchall()
    maximum = max(totals.values())
    return render_template(
        "overview.html", accounts=accounts, combined=sum(row["balance"] for row in accounts),
        totals=totals, bars={key: css_total(value, maximum) for key, value in totals.items()},
        month=first.strftime("%Y-%m"), month_name=f"{MONTHS[first.month - 1]} {first.year}",
        month_error=month_errors.get("month"), recent=recent,
    )


@ui.route("/accounts", methods=["GET", "POST"])
def accounts():
    database = db.connection()
    errors = {}
    values = {}
    action = None
    if request.method == "POST":
        values = request.form
        action = values.get("action")
        name = text_value(values, "name", errors, 80)
        with db.write_transaction(database):
            if action == "account":
                opening = money_value(values, "opening", errors, minimum=None)
                existing = database.execute("SELECT name FROM accounts")
                if any(row["name"].casefold() == name.casefold() for row in existing):
                    errors["name"] = "Счёт с таким названием уже есть."
                if not errors:
                    database.execute("INSERT INTO accounts(name, opening) VALUES (?, ?)", (name, opening))
            elif action == "category":
                kind = option_value(values, "kind", errors, ("income", "expense"))
                existing = database.execute("SELECT name FROM categories WHERE kind = ?", (kind,))
                if any(row["name"].casefold() == name.casefold() for row in existing):
                    errors["name"] = "Категория этого типа с таким названием уже есть."
                if not errors:
                    database.execute("INSERT INTO categories(name, kind) VALUES (?, ?)", (name, kind))
            else:
                abort(400)
        if not errors:
            flash("Счёт добавлен." if action == "account" else "Категория добавлена.")
            return redirect(url_for("ui.accounts"), code=303)

    categories = database.execute("SELECT * FROM categories ORDER BY kind DESC, id").fetchall()
    return render_template(
        "accounts.html", accounts=db.balances(), categories=categories,
        errors=errors, values=values, action=action,
    ), 422 if errors else 200


@ui.post("/accounts/<int:account_id>/archive")
def archive_account(account_id):
    database = db.connection()
    with db.write_transaction(database):
        if not database.execute("UPDATE accounts SET active = 0 WHERE id = ?", (account_id,)).rowcount:
            abort(404)
    flash("Счёт перенесён в архив.")
    return redirect(url_for("ui.accounts"), code=303)


@ui.get("/journal")
def journal():
    database = db.connection()
    accounts = database.execute("SELECT * FROM accounts ORDER BY active DESC, id").fetchall()
    categories = database.execute("SELECT * FROM categories ORDER BY kind DESC, id").fetchall()
    filters = request.args
    errors = {}
    from_day = date_value(filters, "from", errors, optional=True)
    to_day = date_value(filters, "to", errors, optional=True)
    if from_day and to_day and from_day > to_day:
        errors["to"] = "Конечная дата должна быть не раньше начальной."
    account = option_value(filters, "account", errors, (row["id"] for row in accounts), optional=True)
    category = option_value(filters, "category", errors, (row["id"] for row in categories), optional=True)

    operations = []
    if not errors:
        conditions = []
        parameters = []
        for value, condition in [(from_day, "o.day >= ?"), (to_day, "o.day <= ?"), (category, "o.category_id = ?")]:
            if value is not None:
                conditions.append(condition)
                parameters.append(value)
        if account is not None:
            conditions.append("(o.account_id = ? OR o.destination_id = ?)")
            parameters.extend([account, account])
        where = " WHERE " + " AND ".join(conditions) if conditions else ""
        operations = database.execute(
            db.JOURNAL + where + " ORDER BY o.day DESC, o.id DESC", parameters
        ).fetchall()
    return render_template(
        "journal.html", operations=operations, accounts=accounts,
        categories=categories, filters=filters, errors=errors,
    ), 422 if errors else 200


@ui.route("/operations/new", methods=["GET", "POST"])
@ui.route("/operations/<int:operation_id>/edit", methods=["GET", "POST"])
def operation_form(operation_id=None):
    database = db.connection()
    operation = None
    errors = {}
    if request.method == "POST":
        with db.write_transaction(database):
            if operation_id is not None:
                operation = find_operation(database, operation_id)
            accounts, categories = operation_choices(database, operation)
            values = request.form
            fields = operation_fields(values, errors, accounts, categories, operation)
            if not errors:
                if operation is None:
                    database.execute(
                        """INSERT INTO operations(day, kind, amount, account_id, category_id, destination_id, note)
                           VALUES (?, ?, ?, ?, ?, ?, ?)""", fields,
                    )
                else:
                    database.execute(
                        """UPDATE operations SET day = ?, kind = ?, amount = ?, account_id = ?,
                           category_id = ?, destination_id = ?, note = ? WHERE id = ?""",
                        (*fields, operation_id),
                    )
        if not errors:
            flash("Операция сохранена.")
            return redirect(url_for("ui.journal"), code=303)
    else:
        if operation_id is not None:
            operation = find_operation(database, operation_id)
        accounts, categories = operation_choices(database, operation)
        values = dict(operation) if operation is not None else {"day": today().isoformat(), "kind": "expense"}
        if operation is not None:
            values["amount"] = form_money(operation["amount"])
    return render_template(
        "operation_form.html", accounts=accounts, categories=categories, values=values,
        errors=errors, operation=operation,
    ), 422 if errors else 200


def find_operation(database, operation_id):
    operation = database.execute("SELECT * FROM operations WHERE id = ?", (operation_id,)).fetchone()
    if operation is None:
        abort(404)
    return operation


def operation_choices(database, operation):
    retained = (None, None) if operation is None else (operation["account_id"], operation["destination_id"])
    accounts = database.execute(
        "SELECT * FROM accounts WHERE active = 1 OR id IN (?, ?) ORDER BY active DESC, id", retained,
    ).fetchall()
    categories = database.execute("SELECT * FROM categories ORDER BY id").fetchall()
    return accounts, categories


def operation_fields(values, errors, accounts, categories, operation):
    kind = option_value(values, "kind", errors, KINDS)
    amount = money_value(values, "amount", errors)
    day = date_value(values, "day", errors)
    note = text_value(values, "note", errors, 250, required=False)
    account = operation_account(values, "account_id", errors, accounts, operation)
    category = destination = None
    if kind == "transfer":
        destination = operation_account(values, "destination_id", errors, accounts, operation)
        if destination is not None and destination == account:
            errors["destination_id"] = "Для перевода выберите другой счёт."
    elif kind is not None:
        category = option_value(
            values, "category_id", errors, (row["id"] for row in categories if row["kind"] == kind)
        )
    return day, kind, amount, account, category, destination, note


def operation_account(values, key, errors, accounts, operation):
    previous = operation[key] if operation is not None else None
    options = (row["id"] for row in accounts if row["active"] or row["id"] == previous)
    return option_value(values, key, errors, options)


@ui.post("/operations/<int:operation_id>/delete")
def delete_operation(operation_id):
    database = db.connection()
    with db.write_transaction(database):
        if not database.execute("DELETE FROM operations WHERE id = ?", (operation_id,)).rowcount:
            abort(404)
    flash("Операция удалена. Остатки пересчитаны.")
    return redirect(url_for("ui.journal"), code=303)


@ui.get("/goals")
def goals():
    rows = db.connection().execute("SELECT * FROM goals ORDER BY deadline, id")
    goals = []
    for row in rows:
        goal = dict(row)
        progress = css_total(row["saved"], row["target"])
        goal["percent"] = f"{progress:.2f}".replace(".", ",")
        goal["bar"] = min(progress, 100)
        goal["complete"] = row["saved"] >= row["target"]
        goal["overdue"] = not goal["complete"] and row["deadline"] < today().isoformat()
        goals.append(goal)
    return render_template("goals.html", goals=goals)


@ui.route("/goals/new", methods=["GET", "POST"])
@ui.route("/goals/<int:goal_id>/edit", methods=["GET", "POST"])
def goal_form(goal_id=None):
    errors = {}
    database = db.connection()
    goal = None
    if goal_id is not None:
        goal = database.execute("SELECT * FROM goals WHERE id = ?", (goal_id,)).fetchone()
        if goal is None:
            abort(404)
    if request.method == "POST":
        values = request.form
        name = text_value(values, "name", errors, 100)
        target = money_value(values, "target", errors)
        saved = money_value(values, "saved", errors, minimum=0)
        deadline = date_value(values, "deadline", errors)
        if not errors:
            with db.write_transaction(database):
                if goal is None:
                    database.execute(
                        "INSERT INTO goals(name, target, saved, deadline) VALUES (?, ?, ?, ?)",
                        (name, target, saved, deadline),
                    )
                else:
                    database.execute(
                        "UPDATE goals SET name = ?, target = ?, saved = ?, deadline = ? WHERE id = ?",
                        (name, target, saved, deadline, goal_id),
                    )
            flash("Цель сохранена.")
            return redirect(url_for("ui.goals"), code=303)
    else:
        values = {"saved": "0"}
        if goal is not None:
            values = dict(goal)
            values["target"] = form_money(goal["target"])
            values["saved"] = form_money(goal["saved"])
    return render_template("goal_form.html", values=values, errors=errors, goal=goal), 422 if errors else 200

import sqlite3
from contextlib import contextmanager
from pathlib import Path

BALANCES = """
    WITH movements(account_id, amount) AS (
        SELECT account_id, CASE WHEN kind = 'income' THEN amount ELSE -amount END
        FROM operations
        UNION ALL
        SELECT destination_id, amount FROM operations WHERE kind = 'transfer'
    ),
    totals AS (
        SELECT account_id, SUM(amount) AS amount FROM movements GROUP BY account_id
    )
    SELECT a.*, a.opening + COALESCE(t.amount, 0) AS balance
    FROM accounts a LEFT JOIN totals t ON a.id = t.account_id
    ORDER BY a.active DESC, a.id
"""

JOURNAL = """
    SELECT o.*, a.name AS account, d.name AS destination, c.name AS category
    FROM operations o
    JOIN accounts a ON a.id = o.account_id
    LEFT JOIN accounts d ON d.id = o.destination_id
    LEFT JOIN categories c ON c.id = o.category_id
"""


def connection():
    from flask import current_app, g

    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"], isolation_level=None)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close(_error=None):
    from flask import g

    database = g.pop("db", None)
    if database is not None:
        database.close()


def initialize():
    connection().executescript(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))


@contextmanager
def write_transaction(database):
    database.execute("BEGIN IMMEDIATE")
    try:
        yield
    except BaseException:
        database.rollback()
        raise
    else:
        try:
            database.commit()
        except sqlite3.Error:
            database.rollback()
            raise


def balances():
    return connection().execute(BALANCES).fetchall()

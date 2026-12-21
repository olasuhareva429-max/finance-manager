import sqlite3
import tempfile
import unittest
from pathlib import Path

from finance.db import BALANCES, write_transaction
from finance.validation import date_value, money_value


class StorageTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "finance.sqlite3"
        self.database = sqlite3.connect(self.path, isolation_level=None)
        self.addCleanup(self.database.close)
        self.database.row_factory = sqlite3.Row
        self.database.execute("PRAGMA foreign_keys = ON")
        self.database.executescript(
            (Path(__file__).resolve().parents[1] / "finance" / "schema.sql").read_text(encoding="utf-8")
        )
        self.database.executemany("INSERT INTO accounts(name, opening) VALUES (?, ?)", [("Карта", 1000000), ("Копилка", 0)])
        self.database.executemany("INSERT INTO categories(name, kind) VALUES (?, ?)", [("Зарплата", "income"), ("Продукты", "expense")])

    def add(self, kind, amount, category=None, destination=None):
        return self.database.execute(
            """INSERT INTO operations(day, kind, amount, account_id, category_id, destination_id)
               VALUES ('2026-12-01', ?, ?, 1, ?, ?)""",
            (kind, amount, category, destination),
        ).lastrowid

    def balances(self, database=None):
        source = self.database if database is None else database
        return {row["id"]: row["balance"] for row in source.execute(BALANCES)}

    def test_income_expense_transfer_and_delete(self):
        self.add("income", 500000, category=1)
        expense = self.add("expense", 200000, category=2)
        self.assertEqual(self.balances(), {1: 1300000, 2: 0})

        with write_transaction(self.database):
            self.add("transfer", 300000, destination=2)
        self.assertEqual(self.balances(), {1: 1000000, 2: 300000})
        self.database.execute("DELETE FROM operations WHERE id = ?", (expense,))
        self.assertEqual(self.balances(), {1: 1200000, 2: 300000})

    def test_invalid_transfer_rolls_back(self):
        with self.assertRaises(sqlite3.IntegrityError):
            with write_transaction(self.database):
                self.add("transfer", 200000, destination=2)
                self.add("transfer", 300000, destination=1)
        self.assertEqual(self.balances(), {1: 1000000, 2: 0})

    def test_wrong_category_type_is_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.add("expense", 1, category=1)

    def test_archived_balance_and_persistence(self):
        self.add("transfer", 100000, destination=2)
        self.database.execute("UPDATE accounts SET active = 0 WHERE id = 2")
        reopened = sqlite3.connect(self.path)
        self.addCleanup(reopened.close)
        reopened.row_factory = sqlite3.Row
        self.assertEqual(self.balances(reopened), {1: 900000, 2: 100000})

    def test_money_uses_exact_kopecks(self):
        self.assertEqual(money_value({"value": "12 345,67"}, "value", {}), 1234567)
        errors = {}
        self.assertIsNone(money_value({"value": "12,345"}, "value", errors))
        self.assertIn("value", errors)

    def test_checks_calendar_date(self):
        self.assertEqual(date_value({"day": "2026-12-16"}, "day", {}), "2026-12-16")
        errors = {}
        self.assertIsNone(date_value({"day": "2026-02-31"}, "day", errors))
        self.assertIn("day", errors)

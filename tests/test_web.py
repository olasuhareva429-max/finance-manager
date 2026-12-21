import re
import tempfile
import unittest
from pathlib import Path

from finance import create_app
from finance.db import balances, connection
from finance.views import today


class WebTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.config = {"TESTING": True, "DATABASE": Path(directory.name) / "finance.sqlite3"}
        self.app = create_app(self.config)
        self.client = self.app.test_client()
        page = self.client.get("/accounts")
        self.assertEqual(page.status_code, 200)
        self.token = re.search(rb'name="csrf_token" value="([^"]+)"', page.data)[1].decode()
        for name, opening in [("Карта", "10000"), ("Копилка", "0")]:
            self.assertEqual(self.post("/accounts", action="account", name=name, opening=opening).status_code, 303)
        for kind, name in [("income", "Зарплата"), ("expense", "Продукты")]:
            self.assertEqual(self.post("/accounts", action="category", name=name, kind=kind).status_code, 303)

    def post(self, url, **fields):
        return self.client.post(url, data={"csrf_token": self.token, **fields})

    def operation(self, kind, amount, url="/operations/new", **fields):
        data = {
            "day": today().isoformat(),
            "account_id": "1",
            "category_id": "1" if kind == "income" else "2",
            "destination_id": "2",
            "note": "",
        }
        data.update(fields)
        return self.post(url, kind=kind, amount=amount, **data)

    def balance_values(self):
        with self.app.app_context():
            return {row["id"]: row["balance"] for row in balances()}

    def test_income_expense_transfer_edit_and_delete(self):
        self.assertEqual(self.operation("income", "5000").status_code, 303)
        self.assertEqual(self.operation("expense", "2000").status_code, 303)
        self.assertEqual(self.balance_values(), {1: 1300000, 2: 0})

        self.assertEqual(self.operation("transfer", "3000").status_code, 303)
        self.assertEqual(self.balance_values(), {1: 1000000, 2: 300000})
        overview = self.client.get("/").get_data(as_text=True)
        for value in ["13 000,00\u00a0₽", "5 000,00\u00a0₽", "2 000,00\u00a0₽"]:
            self.assertIn(value, overview)
        self.assertEqual(self.operation("transfer", "3000,01", url="/operations/3/edit").status_code, 303)
        self.assertEqual(self.balance_values(), {1: 999999, 2: 300001})
        self.assertEqual(self.post("/operations/2/delete").status_code, 303)
        self.assertEqual(self.balance_values(), {1: 1199999, 2: 300001})

    def test_validation_preserves_existing_data(self):
        self.assertEqual(self.operation("transfer", "10", destination_id="1").status_code, 422)
        self.assertEqual(self.operation("expense", "10.015").status_code, 422)
        self.assertEqual(self.operation("income", "10", category_id="2").status_code, 422)
        self.assertEqual(self.operation("expense", "10", day="2026-02-31").status_code, 422)
        self.assertEqual(self.balance_values(), {1: 1000000, 2: 0})
        with self.app.app_context():
            self.assertEqual(connection().execute("SELECT COUNT(*) FROM operations").fetchone()[0], 0)

    def test_archive_and_recipient_filter(self):
        self.assertEqual(self.operation("transfer", "300", note="Входящий перевод").status_code, 303)
        self.assertEqual(self.post("/accounts/2/archive").status_code, 303)
        self.assertEqual(self.operation("transfer", "100").status_code, 422)
        self.assertEqual(self.operation("transfer", "400", url="/operations/1/edit", note="Исправление").status_code, 303)
        self.assertEqual(self.balance_values(), {1: 960000, 2: 40000})
        self.assertIn("Исправление", self.client.get("/journal?account=2").get_data(as_text=True))

    def test_date_category_filters(self):
        self.operation("expense", "10", day="2026-01-02", note="Первый день")
        self.operation("expense", "20", day="2026-01-03", note="Последний день")
        self.operation("income", "30", day="2026-01-03", note="Другая категория")
        self.operation("expense", "40", day="2026-01-04", note="За периодом")
        result = self.client.get("/journal?from=2026-01-02&to=2026-01-03&account=1&category=2").get_data(as_text=True)
        self.assertIn("Первый день", result)
        self.assertIn("Последний день", result)
        self.assertNotIn("Другая категория", result)
        self.assertNotIn("За периодом", result)
        self.assertEqual(self.client.get("/journal?from=2026-01-10&to=2026-01-01").status_code, 422)

    def test_goal_progress_and_persistence(self):
        self.assertEqual(self.post("/goals/new", name="Поездка", target="10000", saved="2500",
                                   deadline="2027-01-15").status_code, 303)
        self.assertIn("25,00%", self.client.get("/goals").get_data(as_text=True))
        self.assertEqual(self.post("/goals/1/edit", name="Поездка", target="10000", saved="12000",
                                   deadline="2027-01-15").status_code, 303)
        restarted = create_app(self.config)
        result = restarted.test_client().get("/goals").get_data(as_text=True)
        self.assertIn("120,00%", result)
        self.assertIn("Достигнута", result)
        self.assertEqual(self.balance_values(), {1: 1000000, 2: 0})

    def test_demo_can_be_repeated(self):
        runner = self.app.test_cli_runner()
        for _ in range(2):
            result = runner.invoke(args=["seed-demo"])
            self.assertEqual(result.exit_code, 0, repr(result.exception))
        with self.app.app_context():
            database = connection()
            self.assertEqual(database.execute("SELECT COUNT(*) FROM operations").fetchone()[0], 20)
            self.assertEqual(database.execute("SELECT COUNT(*) FROM goals").fetchone()[0], 2)
            self.assertEqual(database.execute("SELECT COUNT(*) FROM accounts").fetchone()[0], 4)
            self.assertEqual(database.execute("SELECT COUNT(*) FROM categories").fetchone()[0], 8)
            self.assertEqual(database.execute("SELECT COUNT(DISTINCT substr(day, 1, 7)) FROM operations").fetchone()[0], 2)

    def test_csrf_escaping_and_screen_routes(self):
        self.assertEqual(self.client.post("/accounts/1/archive").status_code, 400)
        self.assertEqual(self.client.post("/accounts/1/archive", data={"csrf_token": "ошибка"}).status_code, 400)
        self.assertEqual(self.operation("expense", "1", note="<script>alert(1)</script>").status_code, 303)
        result = self.client.get("/journal").get_data(as_text=True)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", result)
        for path in ["/", "/accounts", "/goals", "/goals/new", "/operations/new", "/operations/1/edit"]:
            self.assertEqual(self.client.get(path).status_code, 200)
        self.assertEqual(self.client.get("/operations/999/edit").status_code, 404)

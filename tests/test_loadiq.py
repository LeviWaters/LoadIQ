"""
Automated tests for LoadIQ.

Run from the LoadIQ folder:   python -m unittest -v

These tests never call the real EIA API. `requests.get` is replaced with a
fake ("mock") so the tests are fast, free, and work without internet. Each
test uses its own temporary database, so your real loadiq.db is not touched.
"""
import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import requests

import database as db
import diesel_api
from app import app
from calculator import calculate_load, profit_chart, summarize, target_rate, with_results
from validation import validate_load_form

FAKE_KEY = "TEST-KEY-1234567890"
FAKE_PRICES = {"NUS": 5.474, "R10": 5.449, "R20": 5.388, "R30": 5.104, "R40": 5.528, "R50": 6.501}


def fake_eia_success(url, params, timeout):
    """Pretend to be the EIA API: return this week's price for the requested region."""
    series = params["facets[series][]"]           # e.g. EMD_EPD2D_PTE_R30_DPG
    region = series.split("_")[3]
    response = requests.Response()
    response.status_code = 200
    response._content = (
        '{"response": {"data": [{"period": "2026-11-30", "value": %s}]}}' % FAKE_PRICES[region]
    ).encode()
    return response


def fake_eia_forbidden(url, params, timeout):
    """Pretend EIA rejected the key. The URL contains the key, like a real error would."""
    response = requests.Response()
    response.status_code = 403
    response.url = f"{url}?api_key={params['api_key']}"
    response.reason = "Forbidden"
    return response


def make_load(**changes):
    """A simple load whose costs are easy to check by hand."""
    load = {
        "revenue": 1000.0, "loaded_miles": 300.0, "empty_miles": 0.0, "mpg": 6.0,
        "fuel_price": 5.0, "driver_pay_rate": 0.5, "overhead_per_mile": 0.5,
        "tolls": 0.0, "other_expenses": 0.0,
    }
    load.update(changes)
    return load


def load_with_expenses(revenue, expenses):
    """A load where all expenses are in 'other' so the total is exact."""
    return make_load(revenue=revenue, fuel_price=0.0, driver_pay_rate=0.0,
                     overhead_per_mile=0.0, other_expenses=expenses)


def valid_form(**changes):
    form = {
        "load_number": "T-1", "customer": "Test Co", "origin": "A, ST", "destination": "B, ST",
        "revenue": "1500", "loaded_miles": "400", "empty_miles": "50", "mpg": "6.5",
        "fuel_price": "5.474", "fuel_region": "NUS", "driver_pay_rate": "0.65",
        "overhead_per_mile": "0.75", "tolls": "0", "other_expenses": "0",
    }
    form.update(changes)
    return form


class CalculatorTests(unittest.TestCase):
    def test_known_load(self):
        # 300 miles / 6 MPG = 50 gal x $5 = $250 fuel; $150 driver; $150 truck
        result = calculate_load(make_load())
        self.assertEqual(result["fuel_cost"], 250.00)
        self.assertEqual(result["driver_cost"], 150.00)
        self.assertEqual(result["overhead_cost"], 150.00)
        self.assertEqual(result["total_expenses"], 550.00)
        self.assertEqual(result["net_profit"], 450.00)
        self.assertEqual(result["profit_margin"], 45.0)
        self.assertEqual(result["profit_per_mile"], 1.50)
        self.assertEqual(result["status"], "Profitable")

    def test_empty_miles_add_cost(self):
        with_deadhead = calculate_load(make_load(empty_miles=60.0))
        self.assertEqual(with_deadhead["total_miles"], 360.0)
        self.assertEqual(with_deadhead["total_expenses"], 660.00)

    def test_status_boundaries(self):
        # $900 of expenses: margin is exactly 10% at a $1,000 rate.
        cases = [
            (1000.00, "Profitable"),    # 10.0%  -> Profitable (10% counts)
            (999.00, "Low Margin"),     # 9.9%   -> Low Margin
            (900.00, "Low Margin"),     # 0%     -> Low Margin (breaks even)
            (899.99, "Unprofitable"),   # loses 1 cent
        ]
        for revenue, expected in cases:
            with self.subTest(revenue=revenue):
                self.assertEqual(calculate_load(load_with_expenses(revenue, 900.0))["status"], expected)

    def test_target_rate_formula(self):
        self.assertEqual(target_rate(900.00), 1000.00)
        self.assertEqual(target_rate(1422.57), 1580.64)  # 1580.633... rounds UP

    def test_target_rate_always_reaches_target(self):
        for expenses in [0.01, 1.0, 2.5, 333.33, 550.0, 899.99, 1422.57, 9999.99]:
            with self.subTest(expenses=expenses):
                rate = target_rate(expenses)
                result = calculate_load(load_with_expenses(rate, expenses))
                self.assertGreaterEqual(result["profit_margin"], 10.0)
                self.assertEqual(result["status"], "Profitable")
                self.assertEqual(result["rate_gap"], 0.0)

    def test_rate_gap(self):
        result = calculate_load(load_with_expenses(800.0, 900.0))
        self.assertEqual(result["break_even_rate"], 900.00)
        self.assertEqual(result["target_rate"], 1000.00)
        self.assertEqual(result["rate_gap"], 200.00)  # ask for $200 more

    def test_summary_and_chart(self):
        loads = [dict(with_results(load_with_expenses(1000.0, 800.0)), id=1, load_number="A"),
                 dict(with_results(load_with_expenses(500.0, 600.0)), id=2, load_number="B")]
        summary = summarize(loads)
        self.assertEqual(summary["total_profit"], 100.0)              # 200 - 100
        self.assertAlmostEqual(summary["overall_margin"], 100 / 1500 * 100)
        counts = {row["status"]: row["count"] for row in summary["distribution"]}
        self.assertEqual(counts, {"Profitable": 1, "Low Margin": 0, "Unprofitable": 1})

        chart = profit_chart(loads)
        self.assertEqual(chart["zero_at"], 50)                         # a loss exists
        self.assertEqual(chart["rows"][0]["width"], 50)                # biggest bar = half
        self.assertEqual(chart["rows"][1]["width"], 25)                # -100 is half of 200

    def test_empty_summary(self):
        self.assertIsNone(summarize([]))
        self.assertIsNone(profit_chart([]))


class ValidationTests(unittest.TestCase):
    def test_valid_form(self):
        data, errors = validate_load_form(valid_form(revenue="$1,500", tolls=""))
        self.assertEqual(errors, {})
        self.assertEqual(data["revenue"], 1500.0)
        self.assertEqual(data["tolls"], 0.0)   # blank optional field -> 0

    def test_bad_numbers(self):
        cases = {
            "abc": "Load revenue must be a number.",
            "1e3": "Load revenue must be a number.",
            "nan": "Load revenue must be a number.",
            "Infinity": "Load revenue must be a number.",
            "1_000": "Load revenue must be a number.",
            "0": "Load revenue must be greater than 0.",
            "-5": "Load revenue must be greater than 0.",
            "1000000.01": "Load revenue must be between 0 and 1,000,000.",
            "": "Load revenue is required.",
        }
        for raw, message in cases.items():
            with self.subTest(raw=raw):
                errors = validate_load_form(valid_form(revenue=raw))[1]
                self.assertEqual(errors.get("revenue"), message)

    def test_range_edges_allowed(self):
        _, errors = validate_load_form(valid_form(mpg="2", fuel_price="10", revenue="1000000"))
        self.assertEqual(errors, {})
        _, errors = validate_load_form(valid_form(mpg="1.99"))
        self.assertIn("mpg", errors)

    def test_text_fields(self):
        _, errors = validate_load_form(valid_form(load_number="   ", customer="x" * 61))
        self.assertEqual(errors["load_number"], "Load number is required.")
        self.assertEqual(errors["customer"], "Customer must be 60 characters or less.")

    def test_unknown_region_becomes_us_average(self):
        data, _ = validate_load_form(valid_form(fuel_region="MARS"))
        self.assertEqual(data["fuel_region"], "NUS")


class DieselApiTests(unittest.TestCase):
    def setUp(self):
        diesel_api._cache.clear()

    @patch.dict(os.environ, {"EIA_API_KEY": FAKE_KEY})
    @patch("diesel_api.requests.get", side_effect=fake_eia_success)
    def test_live_price(self, mock_get):
        price = diesel_api.get_diesel_price("R30")
        self.assertEqual(price["price"], 5.104)
        self.assertTrue(price["live"])
        self.assertEqual(price["period"], "2026-11-30")

    @patch.dict(os.environ, {"EIA_API_KEY": FAKE_KEY})
    @patch("diesel_api.requests.get", side_effect=fake_eia_success)
    def test_cache_avoids_second_call(self, mock_get):
        diesel_api.get_diesel_price("NUS")
        diesel_api.get_diesel_price("NUS")
        self.assertEqual(mock_get.call_count, 1)

    @patch.dict(os.environ, {"EIA_API_KEY": FAKE_KEY, "DEFAULT_DIESEL_PRICE": "5.50"})
    @patch("diesel_api.requests.get", side_effect=fake_eia_forbidden)
    def test_http_error_falls_back_and_hides_key(self, mock_get):
        output = io.StringIO()
        with redirect_stdout(output):
            price = diesel_api.get_diesel_price("NUS")
        self.assertFalse(price["live"])
        self.assertEqual(price["price"], 5.50)
        self.assertIn("HTTPError (status 403)", output.getvalue())
        self.assertNotIn(FAKE_KEY, output.getvalue())

    @patch.dict(os.environ, {"EIA_API_KEY": FAKE_KEY})
    @patch("diesel_api.requests.get",
           side_effect=requests.ConnectionError(f"Failed: https://api.eia.gov/?api_key={FAKE_KEY}"))
    def test_network_error_hides_key(self, mock_get):
        output = io.StringIO()
        with redirect_stdout(output):
            price = diesel_api.get_diesel_price("NUS")
        self.assertFalse(price["live"])
        self.assertNotIn(FAKE_KEY, output.getvalue())

    @patch.dict(os.environ, {"EIA_API_KEY": ""})
    def test_missing_key_falls_back(self):
        with redirect_stdout(io.StringIO()):
            price = diesel_api.get_diesel_price("NUS")
        self.assertFalse(price["live"])


@patch.dict(os.environ, {"EIA_API_KEY": FAKE_KEY})
@patch("diesel_api.requests.get", side_effect=fake_eia_success)
class RouteAndDatabaseTests(unittest.TestCase):
    def setUp(self):
        diesel_api._cache.clear()
        self.db_file = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.db_file.close()
        app.config["DATABASE"] = self.db_file.name
        app.config["TESTING"] = True
        with app.app_context():
            db.init_db()
        self.client = app.test_client()

    def tearDown(self):
        os.remove(self.db_file.name)

    def saved_load(self, load_id):
        with app.app_context():
            return db.get_load(load_id)

    def test_create_read_update_delete(self, mock_get):
        # CREATE
        response = self.client.post("/loads/new", data=valid_form())
        self.assertEqual(response.status_code, 302)
        load = self.saved_load(1)
        self.assertEqual(load["customer"], "Test Co")
        self.assertEqual(load["fuel_price_source"], "EIA weekly - U.S. Average - week of 2026-11-30")

        # READ
        page = self.client.get("/loads/1")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Target Rate Calculator", page.data)

        # UPDATE
        self.client.post("/loads/1/edit", data=valid_form(revenue="2000"))
        self.assertEqual(self.saved_load(1)["revenue"], 2000.0)

        # DELETE
        self.client.post("/loads/1/delete")
        self.assertIsNone(self.saved_load(1))
        self.assertEqual(self.client.get("/loads/1").status_code, 404)

    def test_price_source_decided_by_server(self, mock_get):
        # Region and price match EIA -> labeled EIA for that region
        self.client.post("/loads/new", data=valid_form(fuel_region="R30", fuel_price="5.104"))
        self.assertIn("Gulf Coast", self.saved_load(1)["fuel_price_source"])
        # Region says West Coast but price is the Gulf Coast price -> manual entry
        self.client.post("/loads/new", data=valid_form(fuel_region="R50", fuel_price="5.104"))
        self.assertEqual(self.saved_load(2)["fuel_price_source"], "Manual entry")
        # A fake source sent by the browser is ignored
        self.client.post("/loads/new", data=valid_form(fuel_price="4.00", fuel_price_source="EIA weekly"))
        self.assertEqual(self.saved_load(3)["fuel_price_source"], "Manual entry")

    def test_edit_keeps_source_when_price_unchanged(self, mock_get):
        self.client.post("/loads/new", data=valid_form())
        with app.app_context():  # pretend it was saved from an older EIA week
            db.get_db().execute("UPDATE loads SET fuel_price_source = 'EIA weekly - old week' WHERE id = 1")
            db.get_db().commit()
        self.client.post("/loads/1/edit", data=valid_form(revenue="1600"))
        self.assertEqual(self.saved_load(1)["fuel_price_source"], "EIA weekly - old week")

    def test_invalid_post_is_not_saved(self, mock_get):
        response = self.client.post("/loads/new", data=valid_form(revenue="abc"))
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Load revenue must be a number.", response.data)
        with app.app_context():
            self.assertEqual(db.get_all_loads(), [])

    def test_pages_and_compare(self, mock_get):
        for _ in range(2):
            self.client.post("/loads/new", data=valid_form())
        for url in ["/", "/loads", "/loads/new", "/loads/1/edit", "/compare?ids=1&ids=2"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
        dashboard = self.client.get("/").data
        self.assertIn(b"Overall profit margin", dashboard)
        self.assertIn(b"Estimated Net Profit by Load", dashboard)
        self.assertEqual(self.client.get("/compare?ids=1").status_code, 302)  # needs 2-4

    def test_api_route(self, mock_get):
        response = self.client.get("/api/diesel-price?region=R50")
        self.assertEqual(response.get_json()["price"], 6.501)
        self.assertNotIn(FAKE_KEY.encode(), response.data)  # key never sent to browser
        self.assertEqual(self.client.get("/api/diesel-price?region=MARS").status_code, 400)


if __name__ == "__main__":
    unittest.main()

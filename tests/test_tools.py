"""Unit tests for each tool implementation."""

import pytest

from travelagent.tools.flight_search import FlightSearchTool
from travelagent.tools.hotel_search import HotelSearchTool
from travelagent.tools.attractions import AttractionsTool
from travelagent.tools.budget_calculator import BudgetCalculatorTool


class TestFlightSearchTool:
    def setup_method(self):
        self.tool = FlightSearchTool()

    def test_name_and_description(self):
        assert self.tool.name == "search_flights"
        assert "flight" in self.tool.description.lower()

    def test_known_city_pair(self):
        result = self.tool.execute(
            origin="Singapore", destination="Tokyo", date="2026-06-01"
        )
        assert result["origin"] == "Singapore"
        assert result["destination"] == "Tokyo"
        assert len(result["results"]) > 0

    def test_results_sorted_by_price(self):
        result = self.tool.execute(
            origin="Singapore", destination="Tokyo", date="2026-06-01"
        )
        prices = [r["price"] for r in result["results"]]
        assert prices == sorted(prices)

    def test_max_5_results(self):
        result = self.tool.execute(
            origin="Singapore", destination="Tokyo", date="2026-06-01"
        )
        assert len(result["results"]) <= 5

    def test_budget_filter(self):
        result = self.tool.execute(
            origin="Singapore", destination="Tokyo", date="2026-06-01", max_budget=300.0
        )
        for r in result["results"]:
            assert r["price"] <= 300.0

    def test_unknown_city_pair_returns_fallback(self):
        result = self.tool.execute(
            origin="Unknown City A", destination="Unknown City B", date="2026-06-01"
        )
        assert len(result["results"]) > 0

    def test_date_injected_into_departure(self):
        result = self.tool.execute(
            origin="Singapore", destination="Tokyo", date="2026-09-15"
        )
        for r in result["results"]:
            assert r["departure"].startswith("2026-09-15")

    def test_litellm_schema(self):
        schema = self.tool.to_litellm_schema()
        assert schema["type"] == "function"
        assert schema["function"]["name"] == "search_flights"
        assert "parameters" in schema["function"]


class TestHotelSearchTool:
    def setup_method(self):
        self.tool = HotelSearchTool()

    def test_name(self):
        assert self.tool.name == "search_hotels"

    def test_known_city(self):
        result = self.tool.execute(
            city="Tokyo", check_in="2026-06-01", check_out="2026-06-06"
        )
        assert result["city"] == "Tokyo"
        assert result["nights"] == 5
        assert len(result["results"]) > 0

    def test_total_price_calculated(self):
        result = self.tool.execute(
            city="Tokyo", check_in="2026-06-01", check_out="2026-06-03"
        )
        for h in result["results"]:
            expected = round(h["price_per_night"] * 2, 2)
            assert h["total_price"] == expected

    def test_max_price_filter(self):
        result = self.tool.execute(
            city="Tokyo", check_in="2026-06-01", check_out="2026-06-06",
            max_price_per_night=100.0
        )
        for h in result["results"]:
            assert h["price_per_night"] <= 100.0

    def test_results_sorted_by_price(self):
        result = self.tool.execute(
            city="Paris", check_in="2026-06-01", check_out="2026-06-04"
        )
        prices = [h["price_per_night"] for h in result["results"]]
        assert prices == sorted(prices)

    def test_single_night(self):
        result = self.tool.execute(
            city="Tokyo", check_in="2026-06-01", check_out="2026-06-02"
        )
        assert result["nights"] == 1

    def test_schema_has_required_fields(self):
        schema = self.tool.to_litellm_schema()
        required = schema["function"]["parameters"]["required"]
        assert "city" in required
        assert "check_in" in required
        assert "check_out" in required


class TestAttractionsTool:
    def setup_method(self):
        self.tool = AttractionsTool()

    def test_name(self):
        assert self.tool.name == "search_attractions"

    def test_known_city(self):
        result = self.tool.execute(city="Tokyo")
        assert result["city"] == "Tokyo"
        assert len(result["results"]) > 0

    def test_category_filter(self):
        result = self.tool.execute(city="Tokyo", category="food")
        for a in result["results"]:
            assert a["category"] == "food"

    def test_limit(self):
        result = self.tool.execute(city="Tokyo", limit=3)
        assert len(result["results"]) <= 3

    def test_sorted_by_rating(self):
        result = self.tool.execute(city="Tokyo")
        ratings = [a["rating"] for a in result["results"]]
        assert ratings == sorted(ratings, reverse=True)

    def test_all_five_cities_present(self):
        for city in ["Tokyo", "Paris", "Los Angeles", "Bali", "Istanbul"]:
            result = self.tool.execute(city=city)
            assert len(result["results"]) > 0, f"No attractions for {city}"

    def test_default_limit_is_10(self):
        result = self.tool.execute(city="Tokyo")
        assert len(result["results"]) <= 10


class TestBudgetCalculatorTool:
    def setup_method(self):
        self.tool = BudgetCalculatorTool()

    def test_name(self):
        assert self.tool.name == "calculate_budget"

    def test_basic_calculation(self):
        result = self.tool.execute(
            total_budget=2000.0,
            transport_cost=480.0,
            hotel_total=750.0,
            num_days=5,
        )
        assert result["remaining"] == pytest.approx(770.0)
        assert result["is_over_budget"] is False

    def test_over_budget(self):
        result = self.tool.execute(
            total_budget=500.0,
            transport_cost=480.0,
            hotel_total=750.0,
            num_days=5,
        )
        assert result["is_over_budget"] is True
        assert result["remaining"] < 0

    def test_daily_budgets_sum_to_remaining(self):
        result = self.tool.execute(
            total_budget=2000.0,
            transport_cost=400.0,
            hotel_total=600.0,
            num_days=4,
        )
        daily_total = (
            result["daily_activity_budget"] + result["daily_meal_budget"]
        ) * 4
        assert daily_total == pytest.approx(result["remaining"], rel=0.01)

    def test_single_day_trip(self):
        result = self.tool.execute(
            total_budget=500.0,
            transport_cost=100.0,
            hotel_total=100.0,
            num_days=1,
        )
        assert result["daily_activity_budget"] > 0
        assert result["daily_meal_budget"] > 0

    def test_zero_budget_edge_case(self):
        result = self.tool.execute(
            total_budget=0.0,
            transport_cost=0.0,
            hotel_total=0.0,
            num_days=3,
        )
        assert result["remaining"] == 0.0

    def test_currency_passed_through(self):
        result = self.tool.execute(
            total_budget=1500.0,
            transport_cost=89.0,
            hotel_total=360.0,
            num_days=3,
            currency="EUR",
        )
        assert result["currency"] == "EUR"

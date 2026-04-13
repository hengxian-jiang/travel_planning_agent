"""Tests for report generation."""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from travelagent.models.trip import (
    TravelPlan,
    TripRequest,
    TransportOption,
    HotelOption,
    Attraction,
    DayPlan,
    BudgetBreakdown,
)
from travelagent.report.generator import ReportGenerator


def _sample_plan() -> TravelPlan:
    return TravelPlan(
        request=TripRequest(
            origin="Singapore",
            destination="Tokyo",
            num_days=2,
            total_budget=1500.0,
            currency="USD",
            departure_date="2026-06-01",
        ),
        transport=TransportOption(
            provider="Test Airline",
            type="flight",
            departure="2026-06-01T08:00:00",
            arrival="2026-06-01T15:30:00",
            duration_hours=7.5,
            price=210.0,
            currency="USD",
            booking_url="https://example.com",
        ),
        hotel=HotelOption(
            name="Test Hotel",
            stars=3,
            price_per_night=95.0,
            total_price=190.0,
            currency="USD",
            address="123 Tokyo St",
            rating=4.1,
            amenities=["WiFi", "Breakfast"],
            booking_url="https://example.com/hotel",
        ),
        itinerary=[
            DayPlan(
                day_number=1,
                date="2026-06-01",
                activities=[
                    Attraction(
                        name="Senso-ji Temple",
                        category="culture",
                        description="Ancient Buddhist temple.",
                        rating=4.7,
                        estimated_cost=0.0,
                        duration_hours=2.0,
                        address="Asakusa, Tokyo",
                        opening_hours="24 hours",
                    )
                ],
                meals_budget=60.0,
                notes="Arrival day — take it easy.",
            ),
            DayPlan(
                day_number=2,
                date="2026-06-02",
                activities=[
                    Attraction(
                        name="Shibuya Crossing",
                        category="sightseeing",
                        description="The world's busiest crossing.",
                        rating=4.5,
                        estimated_cost=0.0,
                        duration_hours=1.5,
                        address="Shibuya, Tokyo",
                    )
                ],
                meals_budget=70.0,
                notes="",
            ),
        ],
        budget=BudgetBreakdown(
            total=1500.0,
            transport=210.0,
            hotel=190.0,
            activities=150.0,
            meals=130.0,
            remaining=820.0,
        ),
    )


class TestReportGenerator:
    def setup_method(self):
        self.generator = ReportGenerator()
        self.plan = _sample_plan()

    def test_render_markdown_returns_string(self):
        md = self.generator.render_markdown(self.plan)
        assert isinstance(md, str)
        assert len(md) > 0

    def test_markdown_contains_key_sections(self):
        md = self.generator.render_markdown(self.plan)
        assert "Singapore" in md
        assert "Tokyo" in md
        assert "Test Hotel" in md
        assert "Test Airline" in md
        assert "Senso-ji Temple" in md
        assert "Budget Breakdown" in md

    def test_markdown_contains_all_days(self):
        md = self.generator.render_markdown(self.plan)
        assert "Day 1" in md
        assert "Day 2" in md
        assert "Arrival day" in md

    def test_save_markdown_writes_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            output = Path(tmpdir) / "report.md"
            result_path = self.generator.save_markdown(self.plan, output)
            assert result_path.exists()
            content = result_path.read_text()
            assert "Tokyo" in content

    def test_save_markdown_creates_parent_dirs(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            nested = Path(tmpdir) / "subdir" / "deep" / "report.md"
            result_path = self.generator.save_markdown(self.plan, nested)
            assert result_path.exists()

    def test_pdf_raises_import_error_without_weasyprint(self):
        """PDF generation should raise ImportError when weasyprint is not installed."""
        import sys
        # Temporarily hide weasyprint if it's somehow installed
        original = sys.modules.get("weasyprint")
        sys.modules["weasyprint"] = None  # type: ignore
        try:
            with pytest.raises((ImportError, TypeError)):
                self.generator.save_pdf(self.plan, "/tmp/test.pdf")
        finally:
            if original is None:
                del sys.modules["weasyprint"]
            else:
                sys.modules["weasyprint"] = original

    def test_budget_figures_in_report(self):
        md = self.generator.render_markdown(self.plan)
        assert "210.00" in md   # transport cost
        assert "190.00" in md   # hotel total
        assert "820.00" in md   # remaining

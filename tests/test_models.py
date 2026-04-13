"""Unit tests for Pydantic data models."""

import pytest
from pydantic import ValidationError

from travelagent.models.trip import (
    TripRequest,
    TransportOption,
    HotelOption,
    Attraction,
    DayPlan,
    BudgetBreakdown,
    TravelPlan,
)


def make_trip_request(**overrides):
    defaults = dict(
        origin="Singapore",
        destination="Tokyo",
        num_days=5,
        total_budget=2000.0,
        currency="USD",
        departure_date="2026-06-01",
    )
    defaults.update(overrides)
    return TripRequest(**defaults)


def make_transport(**overrides):
    defaults = dict(
        provider="Test Airline",
        type="flight",
        departure="2026-06-01T08:00:00",
        arrival="2026-06-01T15:30:00",
        duration_hours=7.5,
        price=480.0,
        currency="USD",
        booking_url="https://example.com",
    )
    defaults.update(overrides)
    return TransportOption(**defaults)


def make_hotel(**overrides):
    defaults = dict(
        name="Test Hotel",
        stars=4,
        price_per_night=150.0,
        total_price=750.0,
        currency="USD",
        address="123 Test St",
        rating=4.2,
        amenities=["WiFi", "Pool"],
        booking_url="https://example.com/hotel",
    )
    defaults.update(overrides)
    return HotelOption(**defaults)


def make_attraction(**overrides):
    defaults = dict(
        name="Test Attraction",
        category="sightseeing",
        description="A great place to visit.",
        rating=4.5,
        estimated_cost=10.0,
        duration_hours=2.0,
        address="456 Attraction Ave",
    )
    defaults.update(overrides)
    return Attraction(**defaults)


class TestTripRequest:
    def test_valid_creation(self):
        r = make_trip_request()
        assert r.origin == "Singapore"
        assert r.currency == "USD"

    def test_default_currency(self):
        r = TripRequest(
            origin="A", destination="B",
            num_days=3, total_budget=1000.0,
            departure_date="2026-01-01",
        )
        assert r.currency == "USD"

    def test_missing_field_raises(self):
        with pytest.raises(ValidationError):
            TripRequest(origin="Singapore")  # missing required fields

    def test_serialization(self):
        r = make_trip_request()
        data = r.model_dump()
        assert data["origin"] == "Singapore"
        restored = TripRequest.model_validate(data)
        assert restored == r


class TestTransportOption:
    def test_valid(self):
        t = make_transport()
        assert t.type == "flight"
        assert t.price == 480.0

    def test_train_type(self):
        t = make_transport(type="train")
        assert t.type == "train"


class TestHotelOption:
    def test_valid(self):
        h = make_hotel()
        assert h.stars == 4
        assert "WiFi" in h.amenities

    def test_serialization_roundtrip(self):
        h = make_hotel()
        restored = HotelOption.model_validate(h.model_dump())
        assert restored == h


class TestAttraction:
    def test_valid(self):
        a = make_attraction()
        assert a.category == "sightseeing"

    def test_optional_opening_hours(self):
        a = make_attraction()
        assert a.opening_hours is None
        a2 = make_attraction(opening_hours="09:00-17:00")
        assert a2.opening_hours == "09:00-17:00"


class TestDayPlan:
    def test_valid(self):
        dp = DayPlan(
            day_number=1,
            date="2026-06-01",
            activities=[make_attraction()],
            meals_budget=60.0,
        )
        assert dp.day_number == 1
        assert len(dp.activities) == 1
        assert dp.notes == ""


class TestBudgetBreakdown:
    def test_valid(self):
        b = BudgetBreakdown(
            total=2000.0,
            transport=480.0,
            hotel=750.0,
            activities=200.0,
            meals=300.0,
            remaining=270.0,
        )
        assert b.remaining == 270.0


class TestTravelPlan:
    def test_full_plan_roundtrip(self):
        plan = TravelPlan(
            request=make_trip_request(),
            transport=make_transport(),
            hotel=make_hotel(),
            itinerary=[
                DayPlan(
                    day_number=1,
                    date="2026-06-01",
                    activities=[make_attraction()],
                    meals_budget=60.0,
                )
            ],
            budget=BudgetBreakdown(
                total=2000.0,
                transport=480.0,
                hotel=750.0,
                activities=200.0,
                meals=300.0,
                remaining=270.0,
            ),
        )
        data = plan.model_dump()
        restored = TravelPlan.model_validate(data)
        assert restored.request.origin == "Singapore"
        assert restored.hotel.name == "Test Hotel"

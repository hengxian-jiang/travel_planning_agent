"""Pydantic data models for TravelAgent AI."""

from typing import Optional
from pydantic import BaseModel, Field


class TripRequest(BaseModel):
    origin: str
    destination: str
    num_days: int
    total_budget: float
    currency: str = "USD"
    departure_date: str  # YYYY-MM-DD


class TransportOption(BaseModel):
    provider: str
    type: str  # flight | train | bus
    departure: str  # ISO datetime
    arrival: str
    return_date: Optional[str] = None  # YYYY-MM-DD, for round-trip pricing
    duration_hours: float
    price: float  # round-trip total price
    currency: str
    booking_url: str


class HotelOption(BaseModel):
    name: str
    stars: int
    price_per_night: float
    total_price: float
    currency: str
    address: str
    rating: float
    amenities: list[str]
    booking_url: str


class Attraction(BaseModel):
    name: str
    category: str
    description: str
    rating: float
    estimated_cost: float
    duration_hours: float
    address: str
    opening_hours: Optional[str] = None


class DayPlan(BaseModel):
    day_number: int
    date: str  # YYYY-MM-DD
    activities: list[Attraction]
    meals_budget: float
    notes: str = ""


class BudgetBreakdown(BaseModel):
    total: float
    transport: float
    hotel: float
    activities: float
    meals: float
    remaining: float


class TravelPlan(BaseModel):
    request: TripRequest
    transport: TransportOption
    hotel: HotelOption
    itinerary: list[DayPlan]
    budget: BudgetBreakdown

"""Hotel/accommodation search tool.

Uses the SerpAPI Google Hotels engine when SERPAPI_API_KEY is set.
Falls back to mock data automatically when the key is absent.
"""

from __future__ import annotations

import json
import logging
import traceback
from datetime import date as dt_date
from pathlib import Path
from typing import Any

from rich.console import Console

from travelagent.tools.base import BaseTool

logger = logging.getLogger(__name__)
console = Console(stderr=True)

_DATA_FILE = Path(__file__).parent.parent.parent / "data" / "mock_hotels.json"


def _serpapi_key() -> str:
    from travelagent.config import config
    return config.serpapi_api_key


class HotelSearchTool(BaseTool):
    @property
    def name(self) -> str:
        return "search_hotels"

    @property
    def description(self) -> str:
        return (
            "Search for hotels in a city for given check-in/check-out dates "
            "within a nightly budget. Returns up to 5 options sorted by price."
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "Destination city name (e.g. 'Tokyo', 'Bali').",
                },
                "check_in": {
                    "type": "string",
                    "description": "Check-in date in YYYY-MM-DD format.",
                },
                "check_out": {
                    "type": "string",
                    "description": "Check-out date in YYYY-MM-DD format.",
                },
                "max_price_per_night": {
                    "type": "number",
                    "description": "Maximum price per night in USD (optional).",
                },
                "guests": {
                    "type": "integer",
                    "description": "Number of adult guests (default 1).",
                },
            },
            "required": ["city", "check_in", "check_out"],
        }

    def execute(
        self,
        city: str,
        check_in: str,
        check_out: str,
        max_price_per_night: float | None = None,
        guests: int = 1,
    ) -> dict[str, Any]:
        nights = (
            dt_date.fromisoformat(check_out) - dt_date.fromisoformat(check_in)
        ).days
        if nights <= 0:
            nights = 1

        api_key = _serpapi_key()
        if api_key:
            try:
                return self._search_live(
                    city=city,
                    check_in=check_in,
                    check_out=check_out,
                    nights=nights,
                    guests=guests,
                    max_price_per_night=max_price_per_night,
                    api_key=api_key,
                )
            except Exception as exc:
                logger.warning("SerpAPI hotel search failed. Falling back to mock data.")
                console.print("[yellow bold]⚠ SerpAPI hotel search failed — using mock data[/yellow bold]")
                console.print(f"[yellow]  Error type:[/yellow] {type(exc).__name__}")
                console.print(f"[yellow]  Message:   [/yellow] {exc}")
                console.print("[dim]" + traceback.format_exc() + "[/dim]")

        return self._search_mock(
            city=city,
            check_in=check_in,
            check_out=check_out,
            nights=nights,
            guests=guests,
            max_price_per_night=max_price_per_night,
        )

    # ── Live API ──────────────────────────────────────────────────────────────

    def _search_live(
        self,
        city: str,
        check_in: str,
        check_out: str,
        nights: int,
        guests: int,
        max_price_per_night: float | None,
        api_key: str,
    ) -> dict[str, Any]:
        import serpapi

        client = serpapi.Client(api_key=api_key)
        params: dict[str, Any] = {
            "engine": "google_hotels",
            "q": city,
            "check_in_date": check_in,
            "check_out_date": check_out,
            "adults": guests,
            "currency": "USD",
            "hl": "en",
            "gl": "us",
        }
        if max_price_per_night is not None:
            params["max_price"] = int(max_price_per_night)

        response = client.search(params)
        raw_properties = response.get("properties", [])

        results = []
        for prop in raw_properties[:5]:
            price_per_night = _extract_price(prop)
            results.append({
                "name": prop.get("name", "Unknown Hotel"),
                "stars": _extract_stars(prop),
                "price_per_night": price_per_night,
                "total_price": round(price_per_night * nights, 2) if price_per_night else None,
                "currency": "USD",
                "address": prop.get("address", ""),
                "rating": prop.get("overall_rating"),
                "amenities": _extract_amenities(prop),
                "booking_url": prop.get("link", ""),
                "thumbnail": prop.get("thumbnail", ""),
                "check_in": check_in,
                "check_out": check_out,
                "nights": nights,
                "guests": guests,
                "source": "google_hotels",
            })

        return {
            "city": city,
            "check_in": check_in,
            "check_out": check_out,
            "nights": nights,
            "source": "live",
            "results": results,
        }

    # ── Mock fallback ─────────────────────────────────────────────────────────

    def _search_mock(
        self,
        city: str,
        check_in: str,
        check_out: str,
        nights: int,
        guests: int,
        max_price_per_night: float | None,
    ) -> dict[str, Any]:
        data = json.loads(_DATA_FILE.read_text())
        city_key = city.lower()
        hotels = data.get("cities", {}).get(city_key, [])

        results = []
        for h in hotels:
            hotel = dict(h)
            hotel["total_price"] = round(hotel["price_per_night"] * nights, 2)
            hotel["check_in"] = check_in
            hotel["check_out"] = check_out
            hotel["nights"] = nights
            hotel["guests"] = guests
            hotel["source"] = "mock"
            results.append(hotel)

        if max_price_per_night is not None:
            filtered = [r for r in results if r["price_per_night"] <= max_price_per_night]
            results = filtered if filtered else results

        results = sorted(results, key=lambda x: x["price_per_night"])[:5]

        return {
            "city": city,
            "check_in": check_in,
            "check_out": check_out,
            "nights": nights,
            "source": "mock",
            "results": results,
        }


# ── Helpers ───────────────────────────────────────────────────────────────────

def _extract_price(prop: dict) -> float:
    """Pull the lowest nightly rate from a Google Hotels property dict."""
    # Rate info lives under rate_per_night.lowest or prices[].rate_per_night
    rate = prop.get("rate_per_night", {})
    if rate:
        raw = rate.get("lowest", rate.get("before_taxes_fees", ""))
        return _parse_price_string(raw)

    prices = prop.get("prices", [])
    if prices:
        raw = prices[0].get("rate_per_night", {}).get("lowest", "")
        return _parse_price_string(raw)

    return 0.0


def _parse_price_string(value: Any) -> float:
    """Convert '$123' or 123 or '123' to a float."""
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        cleaned = value.replace("$", "").replace(",", "").strip()
        try:
            return float(cleaned)
        except ValueError:
            return 0.0
    return 0.0


def _extract_stars(prop: dict) -> int:
    """Return star rating (1-5) from a property dict."""
    stars = prop.get("hotel_class", "")
    if isinstance(stars, str):
        # e.g. "4-star hotel"
        try:
            return int(stars.split("-")[0])
        except (ValueError, IndexError):
            pass
    if isinstance(stars, (int, float)):
        return int(stars)
    return 0


def _extract_amenities(prop: dict) -> list[str]:
    """Flatten amenities from the SerpAPI property structure."""
    raw = prop.get("amenities", [])
    if isinstance(raw, list):
        return [a if isinstance(a, str) else a.get("name", "") for a in raw[:10]]
    return []

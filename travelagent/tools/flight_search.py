"""Flight search tool.

Uses the SerpAPI Google Flights engine when SERPAPI_API_KEY is set.
Falls back to mock data automatically when the key is absent.
"""

from __future__ import annotations

import json
import logging
import random
import traceback
from datetime import date as dt_date, timedelta
from pathlib import Path
from typing import Any

from rich.console import Console

from travelagent.tools.base import BaseTool

logger = logging.getLogger(__name__)
console = Console(stderr=True)

_DATA_FILE = Path(__file__).parent.parent.parent / "data" / "mock_flights.json"

# ── City → IATA lookup ────────────────────────────────────────────────────────
# Maps common city names (lowercase) to their primary airport IATA code.
# The agent passes city names; the SerpAPI requires IATA codes or kgmids.
_CITY_TO_IATA: dict[str, str] = {
    # Asia
    "singapore": "SIN",
    "tokyo": "TYO",
    "osaka": "KIX",
    "bangkok": "BKK",
    "bali": "DPS",
    "denpasar": "DPS",
    "kuala lumpur": "KUL",
    "hong kong": "HKG",
    "seoul": "ICN",
    "beijing": "PEK",
    "shanghai": "PVG",
    "taipei": "TPE",
    "jakarta": "CGK",
    "manila": "MNL",
    "delhi": "DEL",
    "mumbai": "BOM",
    "dubai": "DXB",
    "doha": "DOH",
    "abu dhabi": "AUH",
    "riyadh": "RUH",
    # Europe
    "london": "LON",
    "paris": "PAR",
    "amsterdam": "AMS",
    "frankfurt": "FRA",
    "munich": "MUC",
    "zurich": "ZRH",
    "madrid": "MAD",
    "barcelona": "BCN",
    "rome": "FCO",
    "milan": "MXP",
    "istanbul": "IST",
    "athens": "ATH",
    "vienna": "VIE",
    "prague": "PRG",
    "warsaw": "WAW",
    "stockholm": "ARN",
    "copenhagen": "CPH",
    "oslo": "OSL",
    "helsinki": "HEL",
    "brussels": "BRU",
    "lisbon": "LIS",
    # Americas
    "new york": "JFK",
    "los angeles": "LAX",
    "chicago": "ORD",
    "miami": "MIA",
    "san francisco": "SFO",
    "seattle": "SEA",
    "boston": "BOS",
    "toronto": "YYZ",
    "vancouver": "YVR",
    "mexico city": "MEX",
    "sao paulo": "GRU",
    "buenos aires": "EZE",
    "bogota": "BOG",
    "lima": "LIM",
    # Africa / Oceania
    "sydney": "SYD",
    "melbourne": "MEL",
    "auckland": "AKL",
    "johannesburg": "JNB",
    "cape town": "CPT",
    "nairobi": "NBO",
    "cairo": "CAI",
    "casablanca": "CMN",
}


def _city_to_iata(city: str) -> str:
    """Return IATA code for a city name, or the input as-is if already a code / unknown."""
    key = city.strip().lower()
    if code := _CITY_TO_IATA.get(key):
        return code
    # If it looks like a 3-letter IATA code already, return it uppercased
    if len(city) == 3 and city.isalpha():
        return city.upper()
    # Last resort: pass the city name directly — SerpAPI may handle it
    return city


def _serpapi_key() -> str:
    from travelagent.config import config
    return config.serpapi_api_key


class FlightSearchTool(BaseTool):
    @property
    def name(self) -> str:
        return "search_flights"

    @property
    def description(self) -> str:
        return (
            "Search for round-trip flights between two cities. "
            "Provide both outbound and return dates to get accurate round-trip pricing. "
            "Returns up to 5 options sorted by price."
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "origin": {
                    "type": "string",
                    "description": "Departure city name or IATA airport code (e.g. 'London' or 'LHR').",
                },
                "destination": {
                    "type": "string",
                    "description": "Arrival city name or IATA airport code (e.g. 'Tokyo' or 'TYO').",
                },
                "date": {
                    "type": "string",
                    "description": "Outbound departure date in YYYY-MM-DD format.",
                },
                "return_date": {
                    "type": "string",
                    "description": "Return departure date in YYYY-MM-DD format (required for round-trip).",
                },
                "max_budget": {
                    "type": "number",
                    "description": "Maximum acceptable round-trip price in USD (optional).",
                },
            },
            "required": ["origin", "destination", "date", "return_date"],
        }

    def execute(
        self,
        origin: str,
        destination: str,
        date: str,
        return_date: str | None = None,
        max_budget: float | None = None,
    ) -> dict[str, Any]:
        api_key = _serpapi_key()
        if api_key:
            try:
                return self._search_live(
                    origin=origin,
                    destination=destination,
                    date=date,
                    return_date=return_date,
                    max_budget=max_budget,
                    api_key=api_key,
                )
            except Exception as exc:
                logger.warning("SerpAPI flight search failed. Falling back to mock data.")
                console.print("[yellow bold]⚠ SerpAPI flight search failed — using mock data[/yellow bold]")
                console.print(f"[yellow]  Error type:[/yellow] {type(exc).__name__}")
                console.print(f"[yellow]  Message:   [/yellow] {exc}")
                console.print("[dim]" + traceback.format_exc() + "[/dim]")

        return self._search_mock(
            origin=origin,
            destination=destination,
            date=date,
            return_date=return_date,
            max_budget=max_budget,
        )

    # ── Live API ──────────────────────────────────────────────────────────────

    def _search_live(
        self,
        origin: str,
        destination: str,
        date: str,
        return_date: str | None,
        max_budget: float | None,
        api_key: str,
    ) -> dict[str, Any]:
        import serpapi

        departure_id = _city_to_iata(origin)
        arrival_id = _city_to_iata(destination)

        trip_type = "1" if return_date else "2"  # 1=round-trip, 2=one-way
        type_label = f"round-trip, return {return_date}" if return_date else "one-way"
        console.print(
            f"[dim]  → Google Flights: {departure_id} → {arrival_id} on {date} ({type_label})[/dim]"
        )

        client = serpapi.Client(api_key=api_key)
        params: dict[str, Any] = {
            "engine": "google_flights",
            "departure_id": departure_id,
            "arrival_id": arrival_id,
            "outbound_date": date,
            "currency": "USD",
            "hl": "en",
            "gl": "us",
            "type": trip_type,
        }
        if return_date:
            params["return_date"] = return_date

        response = client.search(params)

        # Combine best_flights + other_flights, prefer best first
        raw_flights: list[dict] = response.get("best_flights", []) + response.get("other_flights", [])

        results = []
        for option in raw_flights:
            parsed = _parse_flight_option(option, date)
            if parsed is None:
                continue
            if max_budget is not None and parsed["price"] > max_budget:
                continue
            results.append(parsed)

        # Sort by price, cap at 5
        results = sorted(results, key=lambda x: x["price"])[:5]

        return {
            "origin": origin,
            "destination": destination,
            "departure_id": departure_id,
            "arrival_id": arrival_id,
            "date": date,
            "return_date": return_date,
            "trip_type": "round-trip" if return_date else "one-way",
            "source": "live",
            "results": results,
        }

    # ── Mock fallback ─────────────────────────────────────────────────────────

    def _search_mock(
        self,
        origin: str,
        destination: str,
        date: str,
        return_date: str | None,
        max_budget: float | None,
    ) -> dict[str, Any]:
        data = json.loads(_DATA_FILE.read_text())

        def _key(a: str, b: str) -> str:
            return f"{a.lower().replace(' ', '_')}_{b.lower().replace(' ', '_')}"

        pairs = data.get("city_pairs", {})
        options = (
            pairs.get(_key(origin, destination), {}).get("options")
            or pairs.get(_key(destination, origin), {}).get("options")
        )

        if not options:
            options = []
            for fallback in data.get("generic_fallback", []):
                opt = dict(fallback)
                opt["departure"] = fallback["departure"].replace("{date}", date)
                opt["arrival"] = fallback["arrival"].replace("{date}", date)
                opt["price"] = round(fallback["price"] * random.uniform(0.85, 1.15), 2)
                options.append(opt)

        result = []
        for opt in options:
            o = dict(opt)
            if "T" in o.get("departure", ""):
                time_part = o["departure"].split("T")[1]
                o["departure"] = f"{date}T{time_part}"
            if "T" in o.get("arrival", ""):
                arr_time = o["arrival"].split("T")[1]
                original_dep_date = opt["departure"].split("T")[0]
                original_arr_date = opt["arrival"].split("T")[0]
                if original_arr_date > original_dep_date:
                    arr_date = (dt_date.fromisoformat(date) + timedelta(days=1)).isoformat()
                    o["arrival"] = f"{arr_date}T{arr_time}"
                else:
                    o["arrival"] = f"{date}T{arr_time}"
            o["source"] = "mock"
            o["return_date"] = return_date
            # Double the price for round-trip mock data
            if return_date:
                o["price"] = round(o["price"] * 2, 2)
            result.append(o)

        if max_budget is not None:
            result = [o for o in result if o["price"] <= max_budget] or result

        result = sorted(result, key=lambda x: x["price"])[:5]

        return {
            "origin": origin,
            "destination": destination,
            "date": date,
            "return_date": return_date,
            "trip_type": "round-trip" if return_date else "one-way",
            "source": "mock",
            "results": result,
        }


# ── Response parser ───────────────────────────────────────────────────────────

def _parse_flight_option(option: dict, date: str) -> dict[str, Any] | None:
    """Normalise a single Google Flights result into our standard dict shape."""
    legs: list[dict] = option.get("flights", [])
    if not legs:
        return None

    first_leg = legs[0]
    last_leg = legs[-1]

    dep_airport = first_leg.get("departure_airport", {})
    arr_airport = last_leg.get("arrival_airport", {})

    # SerpAPI returns times like "2026-06-01 08:35" — normalise to ISO
    departure = _normalise_time(dep_airport.get("time", ""), date)
    arrival = _normalise_time(arr_airport.get("time", ""), date)

    duration_min: int = option.get("total_duration", 0)
    duration_hours = round(duration_min / 60, 2) if duration_min else 0.0

    price: float = float(option.get("price", 0))

    # Build provider string: first airline, or list if multi-carrier
    airlines = list({leg.get("airline", "") for leg in legs if leg.get("airline")})
    provider = " / ".join(airlines) if airlines else "Unknown"

    stops = len(legs) - 1

    return {
        "provider": provider,
        "type": "flight",
        "departure": departure,
        "arrival": arrival,
        "duration_hours": duration_hours,
        "price": price,
        "currency": "USD",
        "stops": stops,
        "booking_url": option.get("booking_token", ""),
        "departure_airport": dep_airport.get("id", ""),
        "arrival_airport": arr_airport.get("id", ""),
        "source": "live",
    }


def _normalise_time(raw: str, fallback_date: str) -> str:
    """Convert 'YYYY-MM-DD HH:MM' or 'HH:MM' to 'YYYY-MM-DDTHH:MM:00'."""
    raw = raw.strip()
    if not raw:
        return f"{fallback_date}T00:00:00"
    if "T" in raw:
        return raw
    if " " in raw:
        date_part, time_part = raw.split(" ", 1)
        return f"{date_part}T{time_part}:00" if len(time_part) == 5 else f"{date_part}T{time_part}"
    # Only time given — attach fallback date
    return f"{fallback_date}T{raw}:00" if len(raw) == 5 else f"{fallback_date}T{raw}"

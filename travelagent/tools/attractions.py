"""Points of interest / activities search tool — mock implementation."""

import json
from pathlib import Path
from typing import Any

from travelagent.tools.base import BaseTool

_DATA_FILE = Path(__file__).parent.parent.parent / "data" / "mock_attractions.json"

VALID_CATEGORIES = {"sightseeing", "food", "nightlife", "adventure", "culture", "shopping"}


class AttractionsTool(BaseTool):
    @property
    def name(self) -> str:
        return "search_attractions"

    @property
    def description(self) -> str:
        return (
            "Find top-rated attractions, restaurants, and activities in a city. "
            "Optionally filter by category."
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "City to search attractions in.",
                },
                "category": {
                    "type": "string",
                    "description": (
                        "Optional filter: sightseeing, food, nightlife, "
                        "adventure, culture, or shopping."
                    ),
                    "enum": list(VALID_CATEGORIES),
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of results to return (default 10).",
                },
            },
            "required": ["city"],
        }

    def execute(
        self,
        city: str,
        category: str | None = None,
        limit: int = 10,
    ) -> dict[str, Any]:
        data = json.loads(_DATA_FILE.read_text())
        city_key = city.lower()
        attractions = data.get("cities", {}).get(city_key, [])

        if category:
            category = category.lower()
            attractions = [a for a in attractions if a.get("category") == category]

        # Sort by rating descending, apply limit
        attractions = sorted(attractions, key=lambda x: x.get("rating", 0), reverse=True)
        attractions = attractions[:limit]

        return {
            "city": city,
            "category": category,
            "results": attractions,
        }

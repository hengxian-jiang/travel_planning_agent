"""Integration tests for the agent loop — LLM calls are mocked."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest

from travelagent.agent import TravelAgent, _extract_json_block, _parse_travel_plan
from travelagent.models.trip import TripRequest


# ── Helpers ──────────────────────────────────────────────────────────────────

def _make_request():
    return TripRequest(
        origin="Singapore",
        destination="Tokyo",
        num_days=3,
        total_budget=1500.0,
        currency="USD",
        departure_date="2026-06-01",
    )


SAMPLE_PLAN = {
    "request": {
        "origin": "Singapore",
        "destination": "Tokyo",
        "num_days": 3,
        "total_budget": 1500.0,
        "currency": "USD",
        "departure_date": "2026-06-01",
    },
    "transport": {
        "provider": "Test Airline",
        "type": "flight",
        "departure": "2026-06-01T08:00:00",
        "arrival": "2026-06-01T15:30:00",
        "duration_hours": 7.5,
        "price": 210.0,
        "currency": "USD",
        "booking_url": "https://example.com",
    },
    "hotel": {
        "name": "Test Hotel",
        "stars": 3,
        "price_per_night": 95.0,
        "total_price": 285.0,
        "currency": "USD",
        "address": "123 Tokyo St",
        "rating": 4.1,
        "amenities": ["WiFi"],
        "booking_url": "https://example.com/hotel",
    },
    "itinerary": [
        {
            "day_number": 1,
            "date": "2026-06-01",
            "activities": [
                {
                    "name": "Senso-ji Temple",
                    "category": "culture",
                    "description": "Ancient temple.",
                    "rating": 4.7,
                    "estimated_cost": 0.0,
                    "duration_hours": 2.0,
                    "address": "Asakusa, Tokyo",
                    "opening_hours": "24h",
                }
            ],
            "meals_budget": 60.0,
            "notes": "",
        }
    ],
    "budget": {
        "total": 1500.0,
        "transport": 210.0,
        "hotel": 285.0,
        "activities": 100.0,
        "meals": 180.0,
        "remaining": 725.0,
    },
}


def _mock_final_response(plan_dict: dict) -> MagicMock:
    """Create a mock LiteLLM completion response containing a final plan."""
    msg = MagicMock()
    msg.content = f"Here is your plan:\n```json\n{json.dumps(plan_dict)}\n```"
    msg.tool_calls = None
    choice = MagicMock()
    choice.message = msg
    response = MagicMock()
    response.choices = [choice]
    return response


def _mock_tool_call_response(tool_name: str, arguments: dict) -> MagicMock:
    """Create a mock LiteLLM response with a single tool call."""
    tool_call = MagicMock()
    tool_call.id = "call_001"
    tool_call.function.name = tool_name
    tool_call.function.arguments = json.dumps(arguments)

    msg = MagicMock()
    msg.content = None
    msg.tool_calls = [tool_call]
    msg.model_dump.return_value = {"role": "assistant", "tool_calls": []}

    choice = MagicMock()
    choice.message = msg
    response = MagicMock()
    response.choices = [choice]
    return response


# ── Tests ─────────────────────────────────────────────────────────────────────

class TestExtractJsonBlock:
    def test_fenced_json(self):
        text = 'Some text\n```json\n{"key": "value"}\n```'
        result = _extract_json_block(text)
        assert result is not None
        assert json.loads(result) == {"key": "value"}

    def test_raw_json_fallback(self):
        text = 'Here you go: {"key": "value"}'
        result = _extract_json_block(text)
        assert result is not None

    def test_no_json_returns_none(self):
        result = _extract_json_block("no json here at all")
        assert result is None


class TestParseTravelPlan:
    def test_valid_plan(self):
        text = f"```json\n{json.dumps(SAMPLE_PLAN)}\n```"
        plan = _parse_travel_plan(text)
        assert plan is not None
        assert plan.request.origin == "Singapore"

    def test_invalid_json_returns_none(self):
        plan = _parse_travel_plan("```json\n{broken json\n```")
        assert plan is None

    def test_empty_text_returns_none(self):
        assert _parse_travel_plan("") is None


class TestTravelAgentLoop:
    @patch("travelagent.agent.litellm.completion")
    def test_direct_final_response(self, mock_completion):
        """Agent returns plan on first call without any tool calls."""
        mock_completion.return_value = _mock_final_response(SAMPLE_PLAN)

        agent = TravelAgent()
        plan, history = agent.plan(_make_request())

        assert plan is not None
        assert plan.request.origin == "Singapore"
        mock_completion.assert_called_once()

    @patch("travelagent.agent.litellm.completion")
    def test_tool_call_then_final(self, mock_completion):
        """Agent makes one tool call, then returns final plan."""
        mock_completion.side_effect = [
            _mock_tool_call_response(
                "search_flights",
                {"origin": "Singapore", "destination": "Tokyo", "date": "2026-06-01"},
            ),
            _mock_final_response(SAMPLE_PLAN),
        ]

        agent = TravelAgent()
        plan, history = agent.plan(_make_request())

        assert plan is not None
        assert mock_completion.call_count == 2
        # Tool result should be in history
        tool_msgs = [m for m in history if isinstance(m, dict) and m.get("role") == "tool"]
        assert len(tool_msgs) == 1
        assert tool_msgs[0]["name"] == "search_flights"

    @patch("travelagent.agent.litellm.completion")
    def test_max_iterations_respected(self, mock_completion):
        """Agent stops after max_iterations even with ongoing tool calls."""
        mock_completion.return_value = _mock_tool_call_response(
            "search_flights",
            {"origin": "Singapore", "destination": "Tokyo", "date": "2026-06-01"},
        )

        agent = TravelAgent()
        agent.max_iterations = 3
        plan, history = agent.plan(_make_request())

        assert mock_completion.call_count == 3
        # No valid plan was returned
        assert plan is None

    @patch("travelagent.agent.litellm.completion")
    def test_llm_error_handled_gracefully(self, mock_completion):
        """LLM errors should not crash the agent."""
        mock_completion.side_effect = Exception("Network error")

        agent = TravelAgent()
        agent.max_iterations = 2
        plan, history = agent.plan(_make_request())

        assert plan is None  # Graceful degradation

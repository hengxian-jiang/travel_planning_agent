"""Unit tests for the tool registry."""

import json
import pytest

from travelagent.tools.base import BaseTool
from travelagent.tools.registry import ToolRegistry
from travelagent.tools.flight_search import FlightSearchTool
from travelagent.tools.hotel_search import HotelSearchTool
from travelagent.tools.attractions import AttractionsTool
from travelagent.tools.budget_calculator import BudgetCalculatorTool


class EchoTool(BaseTool):
    """Minimal tool that echoes its input — used only in tests."""

    @property
    def name(self) -> str:
        return "echo"

    @property
    def description(self) -> str:
        return "Echo back the input."

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "message": {"type": "string"},
            },
            "required": ["message"],
        }

    def execute(self, message: str, **kwargs) -> dict:
        return {"echo": message}


class TestToolRegistry:
    def test_register_and_get(self):
        reg = ToolRegistry()
        reg.register(EchoTool())
        tool = reg.get("echo")
        assert tool.name == "echo"

    def test_duplicate_registration_raises(self):
        reg = ToolRegistry()
        reg.register(EchoTool())
        with pytest.raises(ValueError, match="already registered"):
            reg.register(EchoTool())

    def test_get_missing_raises(self):
        reg = ToolRegistry()
        with pytest.raises(KeyError):
            reg.get("nonexistent")

    def test_dispatch_with_dict(self):
        reg = ToolRegistry()
        reg.register(EchoTool())
        result = reg.dispatch("echo", {"message": "hello"})
        assert result == {"echo": "hello"}

    def test_dispatch_with_json_string(self):
        reg = ToolRegistry()
        reg.register(EchoTool())
        result = reg.dispatch("echo", json.dumps({"message": "world"}))
        assert result == {"echo": "world"}

    def test_dispatch_unknown_tool_raises(self):
        reg = ToolRegistry()
        with pytest.raises(KeyError):
            reg.dispatch("ghost", {})

    def test_schemas_returns_list(self):
        reg = ToolRegistry()
        reg.register(EchoTool())
        schemas = reg.schemas()
        assert len(schemas) == 1
        assert schemas[0]["type"] == "function"
        assert schemas[0]["function"]["name"] == "echo"

    def test_names(self):
        reg = ToolRegistry()
        reg.register(EchoTool())
        assert reg.names() == ["echo"]

    def test_all_travel_tools_registered(self):
        reg = ToolRegistry()
        reg.register(FlightSearchTool())
        reg.register(HotelSearchTool())
        reg.register(AttractionsTool())
        reg.register(BudgetCalculatorTool())

        assert set(reg.names()) == {
            "search_flights",
            "search_hotels",
            "search_attractions",
            "calculate_budget",
        }
        assert len(reg.schemas()) == 4

    def test_all_schemas_valid_format(self):
        reg = ToolRegistry()
        for tool_cls in [FlightSearchTool, HotelSearchTool, AttractionsTool, BudgetCalculatorTool]:
            reg.register(tool_cls())

        for schema in reg.schemas():
            assert "type" in schema
            assert schema["type"] == "function"
            fn = schema["function"]
            assert "name" in fn
            assert "description" in fn
            assert "parameters" in fn
            assert fn["parameters"]["type"] == "object"

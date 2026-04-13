"""Tool registry — registers, looks up, and dispatches tool calls."""

import json
from typing import Any

from travelagent.tools.base import BaseTool


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        """Register a tool instance."""
        if tool.name in self._tools:
            raise ValueError(f"Tool '{tool.name}' is already registered.")
        self._tools[tool.name] = tool

    def get(self, name: str) -> BaseTool:
        """Return a tool by name, raising KeyError if not found."""
        if name not in self._tools:
            raise KeyError(f"Tool '{name}' is not registered.")
        return self._tools[name]

    def dispatch(self, name: str, arguments: str | dict) -> dict[str, Any]:
        """Execute a tool by name with JSON-encoded or dict arguments."""
        tool = self.get(name)
        if isinstance(arguments, str):
            kwargs = json.loads(arguments)
        else:
            kwargs = arguments
        return tool.execute(**kwargs)

    def schemas(self) -> list[dict]:
        """Return all tool schemas in LiteLLM / OpenAI function-calling format."""
        return [tool.to_litellm_schema() for tool in self._tools.values()]

    def names(self) -> list[str]:
        return list(self._tools.keys())

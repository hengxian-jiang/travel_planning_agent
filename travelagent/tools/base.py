"""BaseTool abstract class — all tools must implement this interface."""

from abc import ABC, abstractmethod
from typing import Any


class BaseTool(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        """Unique string identifier used in tool_call."""

    @property
    @abstractmethod
    def description(self) -> str:
        """Natural language description for the LLM."""

    @property
    @abstractmethod
    def parameters(self) -> dict:
        """JSON Schema defining the tool's input parameters."""

    @abstractmethod
    def execute(self, **kwargs) -> dict[str, Any]:
        """Execute the tool and return a JSON-serializable dict."""

    def to_litellm_schema(self) -> dict:
        """Return the tool definition in OpenAI function-calling format for LiteLLM."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

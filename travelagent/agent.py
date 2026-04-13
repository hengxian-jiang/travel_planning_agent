"""ReAct agent loop for TravelAgent AI."""

from __future__ import annotations

import json
import re
from datetime import date
from typing import Any

import litellm
from rich.console import Console

from travelagent.config import config
from travelagent.models.trip import TravelPlan, TripRequest
from travelagent.prompts.system import build_system_prompt
from travelagent.tools.registry import ToolRegistry
from travelagent.tools.flight_search import FlightSearchTool
from travelagent.tools.hotel_search import HotelSearchTool
from travelagent.tools.attractions import AttractionsTool
from travelagent.tools.budget_calculator import BudgetCalculatorTool

console = Console()


def _build_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(FlightSearchTool())
    registry.register(HotelSearchTool())
    registry.register(AttractionsTool())
    registry.register(BudgetCalculatorTool())
    return registry


def _extract_json_block(text: str) -> str | None:
    """Extract the first ```json ... ``` block from a string."""
    match = re.search(r"```json\s*([\s\S]+?)\s*```", text)
    if match:
        return match.group(1)
    # Fallback: try to find a raw JSON object
    match = re.search(r"\{[\s\S]+\}", text)
    if match:
        return match.group(0)
    return None


def _parse_travel_plan(text: str) -> TravelPlan | None:
    """Parse the agent's final text response into a TravelPlan model."""
    raw = _extract_json_block(text)
    if not raw:
        return None
    try:
        data = json.loads(raw)
        return TravelPlan.model_validate(data)
    except Exception as exc:
        console.print(f"[yellow]Warning: could not parse travel plan: {exc}[/yellow]")
        return None


class TravelAgent:
    """ReAct agent that plans a complete trip using tool calls."""

    def __init__(self) -> None:
        self.registry = _build_registry()
        self.max_iterations = config.max_iterations
        self.model = config.model
        self.temperature = config.temperature

    def plan(self, request: TripRequest) -> tuple[TravelPlan | None, list[dict]]:
        """
        Run the agent loop for a trip request.

        Returns:
            (TravelPlan, message_history) — TravelPlan is None if parsing failed.
        """
        system_prompt = build_system_prompt(
            origin=request.origin,
            destination=request.destination,
            num_days=request.num_days,
            total_budget=request.total_budget,
            currency=request.currency,
            departure_date=request.departure_date,
            current_date=date.today().isoformat(),
        )

        messages: list[dict] = [
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": (
                    f"Plan a {request.num_days}-day trip from {request.origin} to "
                    f"{request.destination}, departing {request.departure_date}, "
                    f"with a total budget of {request.total_budget} {request.currency}."
                ),
            },
        ]

        tools = self.registry.schemas()

        for iteration in range(1, self.max_iterations + 1):
            console.print(f"[dim]Agent iteration {iteration}/{self.max_iterations}[/dim]")

            try:
                response = litellm.completion(
                    model=self.model,
                    messages=messages,
                    tools=tools,
                    temperature=self.temperature,
                )
            except litellm.RateLimitError:
                console.print("[red]Rate limit hit — pausing before retry.[/red]")
                import time
                time.sleep(5)
                continue
            except Exception as exc:
                console.print(f"[red]LLM error: {exc}[/red]")
                break

            message = response.choices[0].message

            # Append assistant message to history
            messages.append(message.model_dump(exclude_none=True))

            # Print the LLM's reasoning text (if any) before it makes tool calls
            if message.content:
                console.print(f"  [dim white]💭 {message.content.strip()[:300]}[/dim white]")

            # Check for tool calls
            if message.tool_calls:
                for tool_call in message.tool_calls:
                    fn_name = tool_call.function.name
                    fn_args = tool_call.function.arguments
                    args_preview = fn_args[:120] + "..." if len(fn_args) > 120 else fn_args
                    console.print(f"  [cyan]→ Tool call:[/cyan] {fn_name}({args_preview})")

                    try:
                        result = self.registry.dispatch(fn_name, fn_args)
                        result_json = json.dumps(result)
                        # Show a summary of what the tool returned
                        items = result.get("results", [])
                        source = result.get("source", "")
                        source_tag = f"[dim]({source})[/dim] " if source else ""
                        if items:
                            console.print(
                                f"  [green]✓ Tool result:[/green] {source_tag}"
                                f"{len(items)} result(s) returned"
                            )
                            for i, item in enumerate(items[:3], 1):
                                name = item.get("name") or item.get("provider") or f"option {i}"
                                price = item.get("price") or item.get("price_per_night")
                                price_str = f" — ${price}" if price is not None else ""
                                console.print(f"    [dim]{i}. {name}{price_str}[/dim]")
                            if len(items) > 3:
                                console.print(f"    [dim]... and {len(items) - 3} more[/dim]")
                        else:
                            # Non-list result (e.g. calculate_budget)
                            preview = result_json[:200] + ("..." if len(result_json) > 200 else "")
                            console.print(f"  [green]✓ Tool result:[/green] {source_tag}{preview}")
                    except Exception as exc:
                        result = {"error": str(exc)}
                        result_json = json.dumps(result)
                        console.print(f"  [red]✗ Tool error:[/red] {exc}")

                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "name": fn_name,
                            "content": result_json,
                        }
                    )
                # Continue loop — let the agent reason about the tool results
                continue

            # No tool calls → agent has produced its final response
            final_text = message.content or ""
            console.print(f"  [dim]📝 Final response length: {len(final_text)} chars[/dim]")
            travel_plan = _parse_travel_plan(final_text)
            if travel_plan is None:
                console.print(f"  [red]✗ Failed to parse travel plan from response:[/red]")
                console.print(f"  [dim]{final_text[:500]}[/dim]")
            return travel_plan, messages

        # Max iterations exceeded
        console.print(
            f"[yellow]Warning: max iterations ({self.max_iterations}) reached. "
            "Returning partial plan if available.[/yellow]"
        )
        # Try to parse any plan from the last assistant message
        for msg in reversed(messages):
            if msg.get("role") == "assistant" and msg.get("content"):
                travel_plan = _parse_travel_plan(msg["content"])
                if travel_plan:
                    return travel_plan, messages
        return None, messages

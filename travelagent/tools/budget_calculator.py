"""Budget allocation and tracking tool — pure computation, no API needed."""

from typing import Any

from travelagent.tools.base import BaseTool


class BudgetCalculatorTool(BaseTool):
    @property
    def name(self) -> str:
        return "calculate_budget"

    @property
    def description(self) -> str:
        return (
            "Given total budget and selected transport/hotel costs, calculate "
            "remaining budget for activities and meals. Provides per-day "
            "spending recommendations."
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "total_budget": {
                    "type": "number",
                    "description": "Total trip budget.",
                },
                "transport_cost": {
                    "type": "number",
                    "description": "Cost of chosen transport option (one-way or round-trip).",
                },
                "hotel_total": {
                    "type": "number",
                    "description": "Total hotel cost for all nights.",
                },
                "num_days": {
                    "type": "integer",
                    "description": "Number of travel days.",
                },
                "currency": {
                    "type": "string",
                    "description": "Currency code (default USD).",
                },
            },
            "required": ["total_budget", "transport_cost", "hotel_total", "num_days"],
        }

    def execute(
        self,
        total_budget: float,
        transport_cost: float,
        hotel_total: float,
        num_days: int,
        currency: str = "USD",
    ) -> dict[str, Any]:
        fixed_costs = transport_cost + hotel_total
        remaining = total_budget - fixed_costs

        if remaining < 0:
            # Over budget — still return breakdown, with negative remaining
            daily_activity_budget = 0.0
            daily_meal_budget = 0.0
        else:
            # Allocate remaining: 40% activities, 60% meals
            daily_activity_budget = round((remaining * 0.4) / max(num_days, 1), 2)
            daily_meal_budget = round((remaining * 0.6) / max(num_days, 1), 2)

        total_activities = round(daily_activity_budget * num_days, 2)
        total_meals = round(daily_meal_budget * num_days, 2)

        return {
            "currency": currency,
            "total_budget": total_budget,
            "transport_cost": transport_cost,
            "hotel_total": hotel_total,
            "fixed_costs": round(fixed_costs, 2),
            "remaining": round(remaining, 2),
            "daily_activity_budget": daily_activity_budget,
            "daily_meal_budget": daily_meal_budget,
            "total_activities_budget": total_activities,
            "total_meals_budget": total_meals,
            "is_over_budget": remaining < 0,
            "breakdown": {
                "transport": round(transport_cost, 2),
                "hotel": round(hotel_total, 2),
                "activities": total_activities,
                "meals": total_meals,
                "remaining": round(remaining - total_activities - total_meals, 2),
            },
        }

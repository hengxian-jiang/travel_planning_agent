# TravelAgent AI — Product Requirements Document (v1.0)

> **Status:** Draft | **Date:** April 2026 | **Target:** Phase 1 Skeleton with Mock Tools

---

## 1. Overview

### 1.1 Project Summary

TravelAgent AI is a CLI-based agentic application that plans end-to-end trips. Given a starting city, destination, number of travel days, and total budget, the agent autonomously researches transport options, finds accommodation, builds a day-by-day itinerary, and produces a downloadable travel report.

The project uses **LiteLLM** for LLM provider abstraction, allowing users to bring their own API keys for any supported provider (Anthropic, OpenAI, Google, Mistral, etc.).

### 1.2 Goals

1. Provide a complete travel plan (transport + hotels + itinerary) from a single CLI command.
2. Support multiple LLM providers via LiteLLM — user sets their model and API key in `.env`.
3. Use a clean tool interface where mock tools can be swapped for real API integrations without changing agent logic.
4. Generate a formatted Markdown travel report.

### 1.3 Non-Goals (Phase 1)

- No real-time booking or payment processing.
- No web UI or mobile app (CLI only).
- No WhatsApp delivery (deferred to Phase 3+).
- No multi-city / multi-leg trip planning (single origin → destination only).

---

## 2. System Architecture

### 2.1 High-Level Architecture

The system follows a **ReAct (Reasoning + Acting)** agent loop:

```
User Input → Agent Loop (reason → tool_call → observe → repeat) → Structured Travel Plan → Report
```

| Layer | Component | Responsibility | Key Tech |
|-------|-----------|----------------|----------|
| Interface | CLI | Collect user inputs, display progress | Click or Typer |
| Orchestration | Agent Loop | ReAct loop: reason → act → observe | LiteLLM + custom loop |
| Tools | Tool Registry | Register, validate, dispatch tool calls | Python dataclasses |
| Data | Tool Implementations | Mock or real API calls | httpx, JSON files |
| Output | Report Generator | Compile plan into Markdown/PDF | Jinja2, weasyprint |
| Delivery | Notification Service | Send report via email | SendGrid / Resend |

### 2.2 Agent Loop (ReAct Pattern)

1. User provides input (origin, destination, days, budget).
2. System prompt instructs the LLM on available tools and output format.
3. LLM returns either a `tool_call` (action) or a final text response (done).
4. If `tool_call`: execute the tool, append result to conversation history, loop back to step 3.
5. If final response: parse the structured travel plan, generate report, exit.

**Max iterations:** 15 (configurable via `TRAVELAGENT_MAX_ITERATIONS`). If exceeded, return partial plan with warning.

### 2.3 Directory Structure

Create all directories and files as shown:

```
travelagent/
├── __init__.py
├── main.py                    # CLI entry point and argument parsing
├── agent.py                   # Core agent loop (ReAct)
├── config.py                  # Configuration, env vars, LiteLLM setup
├── tools/
│   ├── __init__.py
│   ├── base.py                # BaseTool abstract class
│   ├── registry.py            # Tool registration and dispatch
│   ├── flight_search.py       # Flight/transport search tool
│   ├── hotel_search.py        # Hotel/accommodation search tool
│   ├── attractions.py         # Points of interest / activities tool
│   └── budget_calculator.py   # Budget allocation and tracking tool
├── prompts/
│   ├── __init__.py
│   └── system.py              # Main system prompt for the agent
├── report/
│   ├── __init__.py
│   ├── generator.py           # Markdown and PDF report builder
│   └── templates/
│       └── travel_report.md.j2  # Jinja2 template for the report
├── delivery/
│   ├── __init__.py
│   └── email_sender.py        # Email sending (Phase 2)
└── models/
    ├── __init__.py
    └── trip.py                 # Pydantic data models

data/
├── mock_flights.json          # Sample flight data (5+ city pairs)
├── mock_hotels.json           # Sample hotel data
└── mock_attractions.json      # Sample attraction data

tests/
├── __init__.py
├── test_tools.py              # Unit tests for each tool
├── test_registry.py           # Tool registry tests
├── test_models.py             # Data model tests
├── test_agent.py              # Agent loop tests (mocked LLM)
└── test_report.py             # Report generation tests

.env.example
pyproject.toml
README.md
```

---

## 3. Tool Specifications

Each tool implements the `BaseTool` interface and is registered in the tool registry. All tools return structured JSON. In Phase 1, all tools use mock data. The interface is designed so real APIs replace mocks by only changing the `execute()` method.

### 3.1 BaseTool Interface

```python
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
```

### 3.2 search_flights

| Field | Detail |
|-------|--------|
| **Name** | `search_flights` |
| **Description** | Search for available flights, trains, or buses between two cities on a given date. Returns up to 5 options sorted by price. |
| **Parameters** | `origin` (string, IATA or city name), `destination` (string), `date` (string, YYYY-MM-DD), `max_budget` (number, optional) |
| **Returns** | Array of objects: `{ provider, type (flight|train|bus), departure, arrival, duration_hours, price, currency, booking_url }` |
| **Mock Behavior** | Return 3–5 hardcoded options per city pair from `data/mock_flights.json`. If city pair unknown, return generic set with randomized prices. |
| **Future API** | Amadeus Flight Offers Search API or SerpAPI Google Flights |

### 3.3 search_hotels

| Field | Detail |
|-------|--------|
| **Name** | `search_hotels` |
| **Description** | Search for hotels in a city for given check-in/check-out dates within a nightly budget. |
| **Parameters** | `city` (string), `check_in` (string, YYYY-MM-DD), `check_out` (string, YYYY-MM-DD), `max_price_per_night` (number, optional), `guests` (integer, default 1) |
| **Returns** | Array of objects: `{ name, stars, price_per_night, total_price, currency, address, rating, amenities[], booking_url }` |
| **Mock Behavior** | Return 3–5 options per city from `data/mock_hotels.json` with budget-to-luxury price range. |
| **Future API** | Booking.com Affiliate API, Google Hotels via SerpAPI, or RapidAPI hotel aggregators |

### 3.4 search_attractions

| Field | Detail |
|-------|--------|
| **Name** | `search_attractions` |
| **Description** | Find top-rated attractions, restaurants, and activities in a city. Optionally filter by category. |
| **Parameters** | `city` (string), `category` (string, optional: sightseeing\|food\|nightlife\|adventure\|culture\|shopping), `limit` (integer, default 10) |
| **Returns** | Array of objects: `{ name, category, description, rating, estimated_cost, duration_hours, address, opening_hours }` |
| **Mock Behavior** | Return curated list per city from `data/mock_attractions.json`. |
| **Future API** | Google Places API, Foursquare Places API, or TripAdvisor API |

### 3.5 calculate_budget

| Field | Detail |
|-------|--------|
| **Name** | `calculate_budget` |
| **Description** | Given total budget and selected transport/hotel costs, calculate remaining budget for activities and meals. Provide per-day spending recommendation. |
| **Parameters** | `total_budget` (number), `transport_cost` (number), `hotel_total` (number), `num_days` (integer), `currency` (string, default "USD") |
| **Returns** | Object: `{ total_budget, transport_cost, hotel_total, remaining, daily_activity_budget, daily_meal_budget, breakdown }` |
| **Note** | Pure computation tool — no API needed. Agent uses it to validate plans fit within budget. |

---

## 4. LLM Integration via LiteLLM

### 4.1 Configuration

Users set their preferred model and API key via `.env`:

```env
# Required: choose your model
TRAVELAGENT_MODEL=anthropic/claude-sonnet-4-20250514

# Provide the API key for your chosen provider
ANTHROPIC_API_KEY=sk-ant-...
# OR
OPENAI_API_KEY=sk-...
# OR
GOOGLE_API_KEY=AIza...

# Optional
TRAVELAGENT_MAX_ITERATIONS=15
TRAVELAGENT_TEMPERATURE=0.2
```

### 4.2 LiteLLM Usage in Agent

- Call `litellm.completion()` with the model string from config.
- Pass tool definitions as the `tools` parameter in OpenAI function-calling format.
- LiteLLM handles provider-specific translation automatically.
- The agent must handle both `tool_calls` responses (continue loop) and regular `content` responses (agent is done).
- Track conversation history as a list of messages; append tool results as `tool` role messages.

### 4.3 Supported Models

- `anthropic/claude-sonnet-4-20250514` (recommended default)
- `openai/gpt-4o`
- `google/gemini-2.0-flash`
- `mistral/mistral-large-latest`

Any model supporting function calling via LiteLLM should work. Models without function calling are **not compatible**.

---

## 5. Data Models

Use **Pydantic v2** models. All models must be JSON-serializable.

```python
class TripRequest:
    origin: str
    destination: str
    num_days: int
    total_budget: float
    currency: str = "USD"
    departure_date: str  # YYYY-MM-DD

class TransportOption:
    provider: str
    type: str             # flight | train | bus
    departure: str        # ISO datetime
    arrival: str
    duration_hours: float
    price: float
    currency: str
    booking_url: str

class HotelOption:
    name: str
    stars: int
    price_per_night: float
    total_price: float
    currency: str
    address: str
    rating: float
    amenities: list[str]
    booking_url: str

class Attraction:
    name: str
    category: str
    description: str
    rating: float
    estimated_cost: float
    duration_hours: float
    address: str

class DayPlan:
    day_number: int
    date: str
    activities: list[Attraction]
    meals_budget: float
    notes: str

class BudgetBreakdown:
    total: float
    transport: float
    hotel: float
    activities: float
    meals: float
    remaining: float

class TravelPlan:
    request: TripRequest
    transport: TransportOption
    hotel: HotelOption
    itinerary: list[DayPlan]
    budget: BudgetBreakdown
```

---

## 6. System Prompt Design

Store in `travelagent/prompts/system.py` as a string template.

### 6.1 Prompt Structure

The system prompt must include:

1. **Role:** "You are TravelAgent AI, an expert travel planner. You help users plan complete trips within their budget."
2. **Instructions:** Use available tools to research transport, hotels, and attractions. Always verify budget feasibility before finalizing. Think step-by-step.
3. **Tool usage order:** Search transport first → hotels → attractions → calculate_budget to verify fit. If over budget, find cheaper alternatives and re-check.
4. **Output format:** When the plan is complete, respond with a structured JSON object matching the `TravelPlan` schema. Wrap it in ```json fences.

### 6.2 Template Variables

The system prompt accepts these runtime variables:
- `{origin}`, `{destination}`, `{num_days}`, `{total_budget}`, `{currency}`, `{departure_date}`, `{current_date}`

---

## 7. Report Generation

### 7.1 Report Sections

1. **Trip Summary** — origin, destination, dates, total budget
2. **Transport Details** — selected option with times, cost, provider
3. **Accommodation** — hotel name, address, nightly rate, total, rating, amenities
4. **Day-by-Day Itinerary** — each day's activities with times, costs, descriptions
5. **Budget Breakdown** — table: transport, hotel, activities, meals, remaining
6. **Useful Info** — currency tips, weather notes (placeholder), emergency contacts

### 7.2 Output Formats

- **Markdown (.md):** Primary format. Use Jinja2 template at `travelagent/report/templates/travel_report.md.j2`. Display in terminal with `rich`.
- **PDF:** Optional Phase 1. Generate from Markdown using `weasyprint`.

### 7.3 Delivery

- **Phase 1:** Save report to local file and display in terminal.
- **Phase 2:** Email via SendGrid or Resend (API key in `.env`).
- **Phase 3+:** WhatsApp via WhatsApp Business API.

---

## 8. CLI Interface

### 8.1 Commands

```bash
# Interactive mode — prompts for missing args
travelagent plan

# Non-interactive mode — all args provided
travelagent plan --origin "Singapore" --destination "Tokyo" --days 5 --budget 2000

# Optional flags
travelagent plan --origin "London" --destination "Paris" --days 3 --budget 1500 --currency EUR --departure 2026-06-01

# Configuration
travelagent config                     # Show current config
travelagent config --set-model openai/gpt-4o   # Change default model
```

### 8.2 Interactive Mode

If arguments are missing, prompt the user using `rich.prompt` or `click.prompt`. Show progress with a spinner during agent execution:

```
🔍 Searching flights from Singapore to Tokyo...
🏨 Finding hotels in Tokyo...
🎯 Discovering attractions...
💰 Calculating budget...
📄 Generating your travel report...
```

---

## 9. Testing Strategy

### 9.1 Unit Tests

- Test each tool independently with known inputs and expected outputs.
- Test tool registry: registration, lookup, parameter validation.
- Test Pydantic model serialization/deserialization.
- Test budget calculator edge cases: zero budget, over-budget, single-day trip.

### 9.2 Integration Tests

- Test full agent loop with mock tools and a **mocked** LLM response (use `unittest.mock`).
- Test report generation with sample `TravelPlan` data.
- Test CLI argument parsing.

### 9.3 Running Tests

```bash
pytest tests/ -v
```

Mock all LLM calls in unit tests to avoid API costs.

---

## 10. Development Phases

### Phase 1: Skeleton + Mock Tools ← THIS PRD

1. Create full directory structure (Section 2.3).
2. Set up `pyproject.toml` with all Phase 1 dependencies.
3. Implement Pydantic data models (`travelagent/models/trip.py`).
4. Implement `BaseTool` abstract class (`travelagent/tools/base.py`).
5. Implement tool registry (`travelagent/tools/registry.py`).
6. Implement all four tools with mock data.
7. Create mock data JSON files in `data/` — at least 5 city pairs.
8. Implement config module (`travelagent/config.py`).
9. Write system prompt (`travelagent/prompts/system.py`).
10. Implement ReAct agent loop (`travelagent/agent.py`).
11. Implement CLI (`travelagent/main.py`).
12. Implement Markdown report generation.
13. Write unit tests.
14. Create `.env.example` and `README.md`.

**Deliverable:** A working CLI agent that produces a travel plan using mock data with any LLM provider via LiteLLM.

### Phase 2: First Real API
- Integrate Amadeus API for real flight search.
- Add API key management and rate limiting.
- Error handling and retry logic.
- PDF report generation.

### Phase 3: Full Integration
- Real hotel search API.
- Google Places API for attractions.
- Email delivery.
- Multi-city trip support.

### Phase 4: Polish
- Web UI (Streamlit or FastAPI + React).
- WhatsApp delivery.
- User preferences and trip history.

---

## 11. Dependencies

```toml
[project]
name = "travelagent"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "litellm>=1.40",
    "click>=8.0",
    "rich>=13.0",
    "pydantic>=2.0",
    "jinja2>=3.1",
    "python-dotenv>=1.0",
    "httpx>=0.27",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-cov>=4.0",
]
pdf = [
    "weasyprint>=60.0",
]

[project.scripts]
travelagent = "travelagent.main:cli"
```

---

## 12. Critical Implementation Notes for Claude Code

1. **Tool interface is sacred.** The `BaseTool` interface must be clean. Swapping a mock for a real API should only require changing the `execute()` method — no changes to the agent or registry.
2. **LiteLLM tool format.** Tools must be defined in OpenAI function-calling format (name, description, parameters as JSON Schema). LiteLLM translates this to provider-specific formats.
3. **Conversation history management.** The agent loop must maintain a full message history list. After each tool call, append both the assistant's tool_call message and the tool result message before the next LLM call.
4. **Structured output parsing.** The agent's final response should contain a JSON block matching `TravelPlan`. Parse it robustly — handle ```json fences, partial JSON, and validation errors gracefully.
5. **Mock data realism.** Mock data should use real city names, realistic prices, and plausible timings. Include at least these city pairs: Singapore↔Tokyo, London↔Paris, New York↔Los Angeles, Bangkok↔Bali, Dubai↔Istanbul.
6. **Error handling.** Wrap all LLM calls in try/except. Handle rate limits, network errors, and malformed responses. The agent should never crash — degrade gracefully with a partial plan and error message.
7. **No hardcoded API keys.** All keys come from environment variables. The `.env.example` file shows what's needed but contains no real values.

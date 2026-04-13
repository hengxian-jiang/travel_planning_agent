"""Configuration module — loads env vars and sets up LiteLLM."""

import os
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv()


@dataclass
class Config:
    model: str = field(
        default_factory=lambda: os.getenv(
            "TRAVELAGENT_MODEL", "openai/gpt-4o"
        )
    )
    max_iterations: int = field(
        default_factory=lambda: int(os.getenv("TRAVELAGENT_MAX_ITERATIONS", "15"))
    )
    temperature: float = field(
        default_factory=lambda: float(os.getenv("TRAVELAGENT_TEMPERATURE", "0.2"))
    )

    # SerpAPI (hotel / flight search)
    serpapi_api_key: str = field(
        default_factory=lambda: os.getenv("SERPAPI_API_KEY", "")
    )

    # Email (Phase 2)
    sendgrid_api_key: str = field(
        default_factory=lambda: os.getenv("SENDGRID_API_KEY", "")
    )
    email_from: str = field(
        default_factory=lambda: os.getenv("EMAIL_FROM", "")
    )

    def validate(self) -> None:
        """Raise ValueError if required configuration is missing."""
        if not self.model:
            raise ValueError("TRAVELAGENT_MODEL must be set in .env")
        # Verify at least one provider API key is present
        providers = [
            "ANTHROPIC_API_KEY",
            "OPENAI_API_KEY",
            "GOOGLE_API_KEY",
            "MISTRAL_API_KEY",
            "COHERE_API_KEY",
        ]
        if not any(os.getenv(k) for k in providers):
            raise ValueError(
                "No LLM provider API key found. Set one of: "
                + ", ".join(providers)
            )


# Module-level singleton
config = Config()

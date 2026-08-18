"""Central configuration, loaded from environment."""

import os
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class Settings:
    anthropic_api_key: str
    fred_api_key: str
    retell_webhook_secret: str | None

    # Model
    summary_model: str = "claude-haiku-4-5-20251001"
    summary_max_tokens: int = 400

    # Simulation
    n_simulations: int = 10_000
    contribution_rate: float = 0.10
    employer_match_rate: float = 0.04
    withdrawal_rate: float = 0.04
    random_seed: int | None = None  # set for reproducible runs / tests

    # Market data
    fred_cache_ttl_seconds: int = 60 * 60 * 24  # refresh daily, not per call
    fred_timeout_seconds: float = 5.0

    # Voice latency budget: Retell will hang up on a slow tool call.
    # The n8n version used 120_000 ms, which is far longer than any
    # caller will wait. Fail fast instead.
    request_timeout_seconds: float = 8.0


@lru_cache
def get_settings() -> Settings:
    return Settings(
        anthropic_api_key=os.environ.get("ANTHROPIC_API_KEY", ""),
        fred_api_key=os.environ.get("FRED_API_KEY", ""),
        retell_webhook_secret=os.environ.get("RETELL_WEBHOOK_SECRET") or None,
        random_seed=(
            int(os.environ["RANDOM_SEED"]) if os.environ.get("RANDOM_SEED") else None
        ),
    )

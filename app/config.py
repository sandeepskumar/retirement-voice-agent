"""Central configuration, loaded from environment."""

import logging
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

log = logging.getLogger(__name__)

# Load .env from the project root explicitly. Bare load_dotenv() searches from
# the current working directory, so launching uvicorn from anywhere other than
# the repo root would silently find nothing and leave every key empty.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_ROOT / ".env"

if ENV_FILE.exists():
    load_dotenv(ENV_FILE)
else:
    log.warning(
        "no .env found at %s - falling back to shell environment. "
        "Run: cp .env.example .env",
        ENV_FILE,
    )


@dataclass(frozen=True)
class Settings:
    anthropic_api_key: str
    fred_api_key: str
    retell_webhook_secret: str | None

    summary_model: str = "claude-haiku-4-5-20251001"
    summary_max_tokens: int = 400

    n_simulations: int = 10_000
    contribution_rate: float = 0.10
    employer_match_rate: float = 0.04
    withdrawal_rate: float = 0.04
    random_seed: int | None = None

    fred_cache_ttl_seconds: int = 60 * 60 * 24
    fred_timeout_seconds: float = 5.0
    request_timeout_seconds: float = 8.0


PLACEHOLDERS = {"", "sk-ant-...", "your_fred_api_key", "your-fred-key"}


@lru_cache
def get_settings() -> Settings:
    settings = Settings(
        anthropic_api_key=os.environ.get("ANTHROPIC_API_KEY", ""),
        fred_api_key=os.environ.get("FRED_API_KEY", ""),
        retell_webhook_secret=os.environ.get("RETELL_WEBHOOK_SECRET") or None,
        random_seed=(
            int(os.environ["RANDOM_SEED"]) if os.environ.get("RANDOM_SEED") else None
        ),
    )

    if settings.anthropic_api_key in PLACEHOLDERS:
        log.warning("ANTHROPIC_API_KEY not set - summaries will use the fallback.")
    if settings.fred_api_key in PLACEHOLDERS:
        log.warning("FRED_API_KEY not set - market data will use fallback constants.")

    return settings

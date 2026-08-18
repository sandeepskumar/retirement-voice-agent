"""FRED market data with caching and a static fallback.

The n8n workflow fetched S&P 500 and CPI history from FRED on *every* call,
sequentially, in the middle of a live phone conversation. That is two network
round trips (~400-900 ms) the caller spends listening to silence, for data
that changes once a year.

Here it is cached in-process with a daily TTL, fetched concurrently, and backed
by a hardcoded long-run fallback so a FRED outage degrades the answer instead
of dropping the call.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass

import httpx

from .config import get_settings

log = logging.getLogger(__name__)

FRED_URL = "https://api.stlouisfed.org/fred/series/observations"

# Long-run annual figures used if FRED is unreachable.
# S&P 500 total return and CPI, roughly 1980-present.
FALLBACK_MARKET = (0.1150, 0.1650)  # (mean, stdev)
FALLBACK_INFLATION = (0.0310, 0.0180)


@dataclass(frozen=True)
class SeriesStats:
    mean: float
    stdev: float


@dataclass(frozen=True)
class MarketAssumptions:
    market: SeriesStats
    inflation: SeriesStats
    source: str  # "fred" or "fallback"


_cache: tuple[float, MarketAssumptions] | None = None


def _stats(values: list[float]) -> SeriesStats:
    """Percent-denominated annual observations -> decimal mean/stdev."""
    n = len(values)
    mean = sum(values) / n
    var = sum((v - mean) ** 2 for v in values) / n
    return SeriesStats(mean=mean / 100, stdev=(var**0.5) / 100)


async def _fetch_series(client: httpx.AsyncClient, series_id: str) -> list[float]:
    settings = get_settings()
    resp = await client.get(
        FRED_URL,
        params={
            "series_id": series_id,
            "units": "pc1",  # percent change from a year ago
            "frequency": "a",
            "observation_start": "1980-01-01",
            "file_type": "json",
            "api_key": settings.fred_api_key,
        },
        timeout=settings.fred_timeout_seconds,
    )
    resp.raise_for_status()
    observations = resp.json().get("observations", [])
    out: list[float] = []
    for obs in observations:
        try:
            out.append(float(obs["value"]))
        except (KeyError, TypeError, ValueError):
            continue  # FRED uses "." for missing periods
    if not out:
        raise ValueError(f"no usable observations for {series_id}")
    return out


async def get_market_assumptions(force_refresh: bool = False) -> MarketAssumptions:
    global _cache
    settings = get_settings()

    if not force_refresh and _cache is not None:
        cached_at, value = _cache
        if time.monotonic() - cached_at < settings.fred_cache_ttl_seconds:
            return value

    try:
        async with httpx.AsyncClient() as client:
            sp500, cpi = await asyncio.gather(
                _fetch_series(client, "SP500"),
                _fetch_series(client, "CPIAUCSL"),
            )
        result = MarketAssumptions(
            market=_stats(sp500), inflation=_stats(cpi), source="fred"
        )
    except Exception as exc:  # noqa: BLE001 - degrade, never drop the call
        log.warning("FRED fetch failed (%s); using fallback assumptions", exc)
        result = MarketAssumptions(
            market=SeriesStats(*FALLBACK_MARKET),
            inflation=SeriesStats(*FALLBACK_INFLATION),
            source="fallback",
        )

    _cache = (time.monotonic(), result)
    return result


def reset_cache() -> None:
    """Test helper."""
    global _cache
    _cache = None

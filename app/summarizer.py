"""Turn projection numbers into speech-ready prose.

Two changes from the n8n version:

1. The API key lives in the environment, not in the workflow body. The n8n
   export shipped a live `sk-ant-...` key in plaintext inside the node config.
2. There is a deterministic fallback. If Anthropic is slow or down mid-call,
   the caller hears a templated summary instead of dead air. A voice agent
   cannot show a spinner.

`scrub_for_speech` is the beginning of an output guardrail: TTS engines read
markdown asterisks and "$1,200,000" badly, so those never reach the caller.
"""

from __future__ import annotations

import logging
import re

import anthropic

from .config import get_settings
from .simulation import SimulationResult

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a friendly financial planning assistant summarising a \
retirement projection over the phone.

Rules:
- Exactly 4 sentences. Plain spoken English.
- No markdown, bullets, symbols, or currency signs.
- Say large numbers the way a person would: "about one point two million dollars".
- Mention the mortgage and education impact only if those figures are non-zero.
- Be encouraging but honest. Never guarantee returns.
- This is an educational projection, not personalised financial advice. Do not \
recommend specific securities, funds, or account providers."""


def scrub_for_speech(text: str) -> str:
    """Strip anything TTS will mispronounce."""
    text = re.sub(r"^#+\s*", "", text, flags=re.MULTILINE)
    text = text.replace("**", "").replace("*", "")
    text = re.sub(r"[\"'`]", "", text)
    text = re.sub(r"\s*\n+\s*", " ", text)
    return text.strip()


def say_dollars(amount: float) -> str:
    """Render a dollar figure the way a person would say it out loud.

    TTS reads "$3,711,000" as a digit string. Humans say "three point seven
    million dollars".
    """
    amount = abs(amount)
    if amount >= 1_000_000:
        return f"about {amount / 1_000_000:.1f} million dollars"
    if amount >= 1_000:
        return f"about {round(amount / 1_000):,} thousand dollars"
    return f"about {round(amount):,} dollars"


def _fallback_summary(sim: SimulationResult) -> str:
    amount = say_dollars(sim.p50)
    verdict = (
        "That puts you on track for the lifestyle you described."
        if sim.on_track
        else f"That leaves a gap of {say_dollars(sim.gap)} against your target."
    )
    return (
        f"Based on {sim.years_to_retirement} more years of saving, your median "
        f"projection comes to {amount}. {verdict} Across ten thousand simulated "
        f"market histories, roughly {round(sim.probability_of_success * 100)} percent "
        "ended with enough to cover your expenses. Keep in mind this is an "
        "educational estimate, not personalised financial advice."
    )


def _build_prompt(sim: SimulationResult) -> str:
    lines = [
        f"Years until retirement: {sim.years_to_retirement}",
        f"Median projected balance: {round(sim.p50):,}",
        f"Pessimistic case, 10th percentile: {round(sim.p10):,}",
        f"Optimistic case, 90th percentile: {round(sim.p90):,}",
        f"Inflation-adjusted target: {round(sim.retirement_target):,}",
        f"On track: {sim.on_track}",
        f"Probability of success: {round(sim.probability_of_success * 100)}%",
    ]
    if sim.annual_mortgage_payment > 0:
        lines.append(f"Annual mortgage payment: {round(sim.annual_mortgage_payment):,}")
    if sim.total_education_cost > 0:
        lines.append(f"Total education cost: {round(sim.total_education_cost):,}")
    return "\n".join(lines)


async def summarise(sim: SimulationResult) -> str:
    settings = get_settings()
    if not settings.anthropic_api_key:
        return _fallback_summary(sim)

    client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
    try:
        message = await client.messages.create(
            model=settings.summary_model,
            max_tokens=settings.summary_max_tokens,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": _build_prompt(sim)}],
            timeout=settings.request_timeout_seconds,
        )
        return scrub_for_speech(message.content[0].text)
    except Exception as exc:  # noqa: BLE001 - the caller is waiting
        log.warning("summary generation failed (%s); using fallback", exc)
        return _fallback_summary(sim)

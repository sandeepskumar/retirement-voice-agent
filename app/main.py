"""FastAPI service backing the Retell `calculate_retirement` custom function.

Replaces the n8n webhook. Same contract, so the Retell agent only needs its
API Endpoint URL swapped.
"""

from __future__ import annotations

import logging
import time

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from .market_data import get_market_assumptions
from .models import Projection, RetellToolCall, ToolResponse
from .simulation import run_simulation
from .summarizer import summarise

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

app = FastAPI(title="Retirement Voice Agent", version="1.0.0")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/webhook/calculate-retirement", response_model=ToolResponse)
async def calculate_retirement(request: Request) -> ToolResponse:
    started = time.perf_counter()
    payload = await request.json()

    try:
        call = RetellToolCall.model_validate(payload)
    except Exception as exc:  # noqa: BLE001
        # Hand the agent something it can say out loud and recover from,
        # rather than a 500 that ends the call.
        log.warning("invalid tool arguments: %s", exc)
        raise HTTPException(
            status_code=422,
            detail=(
                "I did not quite catch all of those numbers. "
                "Could we go through them one more time?"
            ),
        ) from exc

    inputs = call.args
    assumptions = await get_market_assumptions()
    sim = run_simulation(inputs, assumptions)
    summary = await summarise(sim)

    elapsed_ms = (time.perf_counter() - started) * 1000
    log.info(
        "projection complete: years=%d p50=%d on_track=%s source=%s latency_ms=%.0f",
        sim.years_to_retirement,
        round(sim.p50),
        sim.on_track,
        assumptions.source,
        elapsed_ms,
    )

    return ToolResponse(
        result=summary,
        projection=Projection(
            p10=round(sim.p10),
            p50=round(sim.p50),
            p90=round(sim.p90),
            retirement_target=round(sim.retirement_target),
            gap=round(sim.gap),
            on_track=sim.on_track,
            years_to_retirement=sim.years_to_retirement,
            annual_mortgage_payment=round(sim.annual_mortgage_payment),
            total_education_cost=round(sim.total_education_cost),
            probability_of_success=round(sim.probability_of_success, 3),
        ),
    )


@app.exception_handler(HTTPException)
async def speech_friendly_errors(request: Request, exc: HTTPException) -> JSONResponse:
    """Retell reads `result` aloud, so put the recovery line there."""
    return JSONResponse(status_code=exc.status_code, content={"result": exc.detail})

"""Monte Carlo retirement projection.

Port of the n8n `Code` node, with four corrections:

1. **Seedable RNG.** The original used `Math.random()`, so the same inputs gave
   different answers every call and nothing could be unit tested. numpy's
   Generator takes an explicit seed.
2. **Vectorised.** 10,000 paths in numpy costs less than 1,000 in a JS for-loop.
3. **Percentiles, not magic indices.** The original read `results[100]` /
   `results[500]` / `results[900]`, which only means p10/p50/p90 if exactly
   1,000 simulations run.
4. **Inflation-adjusted target.** The original compared a *future* nest egg
   against expenses in *today's* dollars, flattering every projection. The
   target is now grown by simulated inflation over the horizon.

The `mortgagePayoff: annualMortgage * 12` line in the original was also a
double-multiply (annualMortgage is already annual); it is reported correctly
here as `annual_mortgage_payment`.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .config import get_settings
from .market_data import MarketAssumptions
from .models import RetirementInputs

COLLEGE_YEARS = 4


@dataclass(frozen=True)
class SimulationResult:
    p10: float
    p50: float
    p90: float
    retirement_target: float
    gap: float
    on_track: bool
    years_to_retirement: int
    annual_mortgage_payment: float
    total_education_cost: float
    probability_of_success: float


def annual_mortgage_payment(balance: float, apr_percent: float, years_left: float) -> float:
    """Standard amortising payment, annualised. Zero if no mortgage."""
    if balance <= 0 or years_left <= 0:
        return 0.0
    monthly_rate = apr_percent / 100 / 12
    months = years_left * 12
    if monthly_rate == 0:
        return (balance / months) * 12
    payment = balance * monthly_rate / (1 - (1 + monthly_rate) ** -months)
    return payment * 12


def run_simulation(
    inputs: RetirementInputs,
    assumptions: MarketAssumptions,
    n_simulations: int | None = None,
    seed: int | None = None,
) -> SimulationResult:
    settings = get_settings()
    n = n_simulations or settings.n_simulations
    rng = np.random.default_rng(seed if seed is not None else settings.random_seed)

    years = inputs.years_to_retirement
    if years <= 0:
        raise ValueError("retirementAge must be greater than age")

    annual_contribution = inputs.salary * (
        settings.contribution_rate + settings.employer_match_rate
    )
    mortgage_annual = annual_mortgage_payment(
        inputs.mortgageBalance, inputs.mortgageRate, inputs.mortgageYearsLeft
    )
    total_education = inputs.numKids * inputs.educationCostPerKid

    # Per-year cash outflows, identical across paths.
    outflows = np.zeros(years)
    for y in range(years):
        if y < inputs.mortgageYearsLeft:
            outflows[y] += mortgage_annual
        if inputs.educationStartYear <= y < inputs.educationStartYear + COLLEGE_YEARS:
            outflows[y] += total_education / COLLEGE_YEARS

    # (n_simulations, years) matrix of annual returns and inflation.
    returns = rng.normal(assumptions.market.mean, assumptions.market.stdev, (n, years))
    inflation = rng.normal(
        assumptions.inflation.mean, assumptions.inflation.stdev, (n, years)
    )

    portfolio = np.full(n, float(inputs.balance))
    for y in range(years):
        portfolio = portfolio * (1 + returns[:, y]) + annual_contribution - outflows[y]
        portfolio = np.maximum(portfolio, 0.0)  # can't go negative

    # Target: 25x expenses (the 4% rule), in retirement-year dollars.
    annual_expenses_today = inputs.monthlyExpenses * 12
    cumulative_inflation = np.prod(1 + inflation, axis=1)
    targets = annual_expenses_today / settings.withdrawal_rate * cumulative_inflation

    p10, p50, p90 = np.percentile(portfolio, [10, 50, 90])
    median_target = float(np.median(targets))
    gap = median_target - float(p50)
    success_rate = float(np.mean(portfolio >= targets))

    return SimulationResult(
        p10=float(p10),
        p50=float(p50),
        p90=float(p90),
        retirement_target=median_target,
        gap=gap,
        on_track=gap <= 0,
        years_to_retirement=years,
        annual_mortgage_payment=mortgage_annual,
        total_education_cost=total_education,
        probability_of_success=success_rate,
    )

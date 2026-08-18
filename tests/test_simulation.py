"""Tests the n8n version could not have: the JS used unseeded Math.random()."""

import numpy as np
import pytest

from app.market_data import MarketAssumptions, SeriesStats
from app.models import RetirementInputs
from app.simulation import annual_mortgage_payment, run_simulation

ASSUMPTIONS = MarketAssumptions(
    market=SeriesStats(mean=0.10, stdev=0.15),
    inflation=SeriesStats(mean=0.03, stdev=0.02),
    source="test",
)


def make_inputs(**overrides) -> RetirementInputs:
    base = dict(
        age=35,
        salary=150_000,
        balance=200_000,
        retirementAge=65,
        monthlyExpenses=6_000,
    )
    base.update(overrides)
    return RetirementInputs(**base)


def test_simulation_is_reproducible_with_a_seed():
    a = run_simulation(make_inputs(), ASSUMPTIONS, n_simulations=2_000, seed=42)
    b = run_simulation(make_inputs(), ASSUMPTIONS, n_simulations=2_000, seed=42)
    assert a == b


def test_different_seeds_give_different_paths():
    a = run_simulation(make_inputs(), ASSUMPTIONS, n_simulations=2_000, seed=1)
    b = run_simulation(make_inputs(), ASSUMPTIONS, n_simulations=2_000, seed=2)
    assert a.p50 != b.p50


def test_percentiles_are_ordered():
    sim = run_simulation(make_inputs(), ASSUMPTIONS, n_simulations=5_000, seed=7)
    assert sim.p10 <= sim.p50 <= sim.p90


def test_more_savings_never_hurts():
    poor = run_simulation(make_inputs(balance=50_000), ASSUMPTIONS, 3_000, seed=11)
    rich = run_simulation(make_inputs(balance=500_000), ASSUMPTIONS, 3_000, seed=11)
    assert rich.p50 > poor.p50


def test_education_costs_reduce_the_projection():
    without = run_simulation(make_inputs(), ASSUMPTIONS, 3_000, seed=13)
    with_kids = run_simulation(
        make_inputs(numKids=2, educationCostPerKid=120_000, educationStartYear=10),
        ASSUMPTIONS,
        3_000,
        seed=13,
    )
    assert with_kids.p50 < without.p50
    assert with_kids.total_education_cost == 240_000


def test_mortgage_reduces_the_projection():
    without = run_simulation(make_inputs(), ASSUMPTIONS, 3_000, seed=17)
    with_mortgage = run_simulation(
        make_inputs(mortgageBalance=400_000, mortgageRate=6.5, mortgageYearsLeft=25),
        ASSUMPTIONS,
        3_000,
        seed=17,
    )
    assert with_mortgage.p50 < without.p50


def test_probability_of_success_is_a_probability():
    sim = run_simulation(make_inputs(), ASSUMPTIONS, 3_000, seed=19)
    assert 0.0 <= sim.probability_of_success <= 1.0


def test_portfolio_never_goes_negative():
    """Original JS let the balance run negative under heavy education costs."""
    sim = run_simulation(
        make_inputs(
            salary=40_000,
            balance=1_000,
            numKids=5,
            educationCostPerKid=300_000,
            educationStartYear=2,
        ),
        ASSUMPTIONS,
        2_000,
        seed=23,
    )
    assert sim.p10 >= 0


class TestMortgagePayment:
    def test_known_amortisation(self):
        # $300k at 6% over 30y -> ~$1,798.65/mo -> ~$21,584/yr
        annual = annual_mortgage_payment(300_000, 6.0, 30)
        assert annual == pytest.approx(21_583.8, rel=0.001)

    def test_zero_interest_is_straight_line(self):
        assert annual_mortgage_payment(120_000, 0.0, 10) == pytest.approx(12_000)

    def test_no_mortgage_is_zero(self):
        assert annual_mortgage_payment(0, 6.0, 30) == 0.0
        assert annual_mortgage_payment(300_000, 6.0, 0) == 0.0


def test_target_is_inflation_adjusted():
    """The n8n version compared future dollars to today's expenses."""
    sim = run_simulation(make_inputs(), ASSUMPTIONS, 3_000, seed=29)
    nominal_target = 6_000 * 12 * 25
    assert sim.retirement_target > nominal_target

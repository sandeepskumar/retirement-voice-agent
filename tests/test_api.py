"""Contract tests for the webhook Retell calls."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models import RetellToolCall
from app.summarizer import say_dollars, scrub_for_speech

client = TestClient(app)

VALID_ARGS = {
    "age": 35,
    "salary": 150_000,
    "balance": 200_000,
    "retirementAge": 65,
    "monthlyExpenses": 6_000,
    "mortgageBalance": 400_000,
    "mortgageRate": 6.5,
    "mortgageYearsLeft": 25,
    "numKids": 2,
    "educationCostPerKid": 120_000,
    "educationStartYear": 12,
}


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_accepts_retell_wrapped_args():
    parsed = RetellToolCall.model_validate({"args": VALID_ARGS})
    assert parsed.args.age == 35


def test_accepts_bare_args():
    """Some Retell configs post the arguments unwrapped."""
    parsed = RetellToolCall.model_validate(VALID_ARGS)
    assert parsed.args.age == 35


def test_happy_path_returns_speakable_result():
    resp = client.post("/webhook/calculate-retirement", json={"args": VALID_ARGS})
    assert resp.status_code == 200
    body = resp.json()
    assert isinstance(body["result"], str) and body["result"]
    assert body["projection"]["years_to_retirement"] == 30


@pytest.mark.parametrize(
    "bad",
    [
        {**VALID_ARGS, "age": 200},
        {**VALID_ARGS, "retirementAge": 30},  # before current age
        {**VALID_ARGS, "salary": -5},
        {k: v for k, v in VALID_ARGS.items() if k != "age"},  # missing required
    ],
)
def test_invalid_input_returns_a_recoverable_line(bad):
    resp = client.post("/webhook/calculate-retirement", json={"args": bad})
    assert resp.status_code == 422
    # The agent must have something to say, not a stack trace.
    assert "one more time" in resp.json()["result"]


class TestSpeechScrubbing:
    def test_removes_markdown(self):
        assert scrub_for_speech("**Bold** and *italic*") == "Bold and italic"

    def test_removes_headings(self):
        assert scrub_for_speech("## Summary\nYou are on track.") == (
            "Summary You are on track."
        )

    def test_collapses_newlines(self):
        assert scrub_for_speech("One.\n\nTwo.") == "One. Two."

    def test_removes_quotes(self):
        assert scrub_for_speech('He said "hello"') == "He said hello"


class TestSpokenDollars:
    """Regression: the fallback once said '3,711 thousand dollars'."""

    def test_millions_are_spoken_as_millions(self):
        assert say_dollars(3_711_000) == "about 3.7 million dollars"

    def test_thousands_stay_thousands(self):
        assert say_dollars(762_009) == "about 762 thousand dollars"

    def test_small_amounts(self):
        assert say_dollars(450) == "about 450 dollars"

    def test_never_says_thousand_above_a_million(self):
        for amount in (999_999, 1_000_000, 4_472_587, 25_000_000):
            spoken = say_dollars(amount)
            assert not (amount >= 1_000_000 and "thousand" in spoken)

    def test_handles_negative_gap(self):
        assert say_dollars(-2_500_000) == "about 2.5 million dollars"

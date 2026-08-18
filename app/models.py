"""Request/response schemas.

The n8n version did `parseFloat(form.salary)` with no validation, so a caller
saying "I dunno" produced NaN and silently poisoned the whole Monte Carlo.
Pydantic turns that into an explicit 422 the agent can recover from.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, model_validator


class RetirementInputs(BaseModel):
    """Arguments Retell sends from the `calculate_retirement` custom function."""

    age: float = Field(..., ge=18, le=90, description="Current age")
    salary: float = Field(..., ge=0, le=10_000_000, description="Gross annual salary")
    balance: float = Field(..., ge=0, description="Current retirement balance")
    retirementAge: float = Field(..., ge=30, le=95)
    monthlyExpenses: float = Field(..., ge=0)

    # Optional: mortgage
    mortgageBalance: float = Field(default=0, ge=0)
    mortgageRate: float = Field(default=0, ge=0, le=30, description="Annual APR percent")
    mortgageYearsLeft: float = Field(default=0, ge=0, le=50)

    # Optional: education
    numKids: int = Field(default=0, ge=0, le=15)
    educationCostPerKid: float = Field(default=0, ge=0)
    educationStartYear: float = Field(
        default=0, ge=0, le=60, description="Years from today when college starts"
    )

    @model_validator(mode="after")
    def retirement_age_after_current_age(self) -> "RetirementInputs":
        if self.retirementAge <= self.age:
            raise ValueError("retirementAge must be greater than age")
        return self

    @property
    def years_to_retirement(self) -> int:
        return int(self.retirementAge - self.age)


class RetellToolCall(BaseModel):
    """Retell posts {"call": {...}, "name": "...", "args": {...}}.

    Older/simpler configurations post the args at the top level, so accept both.
    """

    args: RetirementInputs

    @model_validator(mode="before")
    @classmethod
    def unwrap(cls, data: Any) -> Any:
        if isinstance(data, dict) and "args" not in data:
            return {"args": data}
        return data


class Projection(BaseModel):
    p10: int
    p50: int
    p90: int
    retirement_target: int
    gap: int
    on_track: bool
    years_to_retirement: int
    annual_mortgage_payment: int
    total_education_cost: int
    probability_of_success: float


class ToolResponse(BaseModel):
    """What the voice agent reads aloud, plus structured data for logging."""

    result: str
    projection: Projection | None = None

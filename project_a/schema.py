"""Inputs and outputs shared by all three tax implementations."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

FY = Literal["2024-25", "2025-26"]
Regime = Literal["old", "new"]


class TaxInput(BaseModel):
    """One salaried resident's yearly figures, in whole rupees."""

    model_config = ConfigDict(extra="forbid")

    fy: FY = "2024-25"
    age: int = Field(ge=18, le=120)
    gross_salary: int = Field(ge=0, description="Yearly salary including HRA received")
    basic_da: int = Field(0, ge=0, description="Yearly basic pay plus DA")
    hra_received: int = Field(0, ge=0)
    rent_paid: int = Field(0, ge=0)
    metro: bool = Field(False, description="Rented home is in Delhi, Mumbai, Kolkata or Chennai")
    sec80c: int = Field(0, ge=0)
    nps_80ccd1b: int = Field(0, ge=0)
    health_self: int = Field(0, ge=0)
    health_parents: int = Field(0, ge=0)
    parents_senior: bool = False
    home_loan_interest: int = Field(0, ge=0, description="Self-occupied house")

    @model_validator(mode="after")
    def _consistent(self) -> "TaxInput":
        if self.basic_da + self.hra_received > self.gross_salary:
            raise ValueError("basic_da + hra_received cannot exceed gross_salary")
        return self


class Line(BaseModel):
    """One step of the working: what it is, the amount, and the clause behind it."""

    label: str
    amount: float
    clause: str


class RegimeResult(BaseModel):
    regime: Regime
    taxable_income: int
    slab_tax: int
    rebate: int
    surcharge: int
    cess: int
    total_tax: int          # rupee-exact, comparable with the official calculator
    tax_payable: int        # after the s.288A / s.288B rounding to the nearest ten
    lines: list[Line] = []


class TaxResult(BaseModel):
    fy: FY
    old: RegimeResult
    new: RegimeResult

    @property
    def recommended(self) -> Regime:
        """The cheaper regime. On a tie, the new regime, because it is the legal default."""
        return "old" if self.old.total_tax < self.new.total_tax else "new"

    @property
    def saving(self) -> int:
        return abs(self.old.total_tax - self.new.total_tax)

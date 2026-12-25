"""Implementation (a): hand-coded rules.

The numbers live in rules/fy*.yaml. This file holds only the order of the steps, so a
Budget that changes rates, limits or caps needs a new YAML file and no code change.
All arithmetic uses Decimal. Floats would lose paise and break rupee-exact results.
"""
from __future__ import annotations

from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from functools import lru_cache
from pathlib import Path

import yaml

from project_a.schema import Line, RegimeResult, TaxInput, TaxResult

RULES_DIR = Path(__file__).resolve().parents[1] / "rules"
HUNDRED = Decimal(100)


@lru_cache
def load_rules(fy: str) -> dict:
    path = RULES_DIR / f"fy{fy.replace('-', '_')}.yaml"
    if not path.exists():
        # Refuse, rather than silently applying another year's law.
        raise ValueError(f"No rules on file for FY {fy}")
    rules = yaml.safe_load(path.read_text(encoding="utf-8"))
    if rules["fy"] != fy:
        raise ValueError(f"{path.name} says it is for FY {rules['fy']}, not {fy}")
    return rules


def rupees(value: Decimal) -> int:
    """Drop paise, which is what the official calculator does on every line."""
    return int(value.quantize(Decimal(1), rounding=ROUND_DOWN))


def nearest_ten(value: int) -> int:
    """s.288A and s.288B: a last digit of 5 or more rounds up, otherwise down."""
    return int((Decimal(value) / 10).quantize(Decimal(1), rounding=ROUND_HALF_UP) * 10)


def hra_exemption(inp: TaxInput, rules: dict) -> int:
    """Least of HRA received, rent above 10% of salary, and 50% / 40% of salary."""
    if not inp.hra_received or not inp.rent_paid:
        return 0
    r = rules["hra"]
    salary = Decimal(inp.basic_da)
    rent_part = inp.rent_paid - salary * r["rent_less_percent_of_salary"] / HUNDRED
    city_percent = r["metro_percent"] if inp.metro else r["non_metro_percent"]
    return rupees(max(Decimal(0), min(Decimal(inp.hra_received), rent_part, salary * city_percent / HUNDRED)))


def slab_tax(income: Decimal, slabs: list[list[int]]) -> Decimal:
    tax = Decimal(0)
    for i, (lower, rate) in enumerate(slabs):
        upper = slabs[i + 1][0] if i + 1 < len(slabs) else None
        if income > lower:
            top = income if upper is None else min(income, Decimal(upper))
            tax += (top - lower) * rate / HUNDRED
    return tax


def surcharge_rate(income: Decimal, bands: list[list[int]]) -> int:
    return max((rate for limit, rate in bands if income > limit), default=0)


def surcharge_with_relief(income: Decimal, tax: Decimal, slabs: list, bands: list) -> tuple[Decimal, Decimal]:
    """Return (surcharge after relief, relief given).

    Tax plus surcharge may not exceed the tax plus surcharge due exactly at the threshold
    by more than the income above it. The surcharge due at the threshold itself counts:
    it is nil at 50 lakh, but 10% at 1 crore, 15% at 2 crore and 25% at 5 crore.
    """
    rate = surcharge_rate(income, bands)
    if not rate:
        return Decimal(0), Decimal(0)
    full = tax * rate / HUNDRED
    threshold = Decimal(max(limit for limit, _ in bands if income > limit))
    tax_there = slab_tax(threshold, slabs)
    due_there = tax_there * (1 + Decimal(surcharge_rate(threshold, bands)) / HUNDRED)
    ceiling = due_there + (income - threshold)
    relief = max(Decimal(0), tax + full - ceiling)
    return full - relief, relief


def rebate_87a(income: Decimal, tax: Decimal, rule: dict) -> Decimal:
    limit = rule["income_limit"]
    if income <= limit:
        return min(tax, Decimal(rule["max_rebate"]))
    if rule["marginal_relief"] and tax > income - limit:
        return tax - (income - limit)
    return Decimal(0)


def age_group(age: int, slabs: dict) -> str:
    if "all_ages" in slabs:
        return "all_ages"
    return "super_senior" if age >= 80 else "senior" if age >= 60 else "below_60"


def compute_regime(inp: TaxInput, regime: str) -> RegimeResult:
    rules = load_rules(inp.fy)
    reg = rules["regimes"][regime]
    lines: list[Line] = []

    def add(label: str, amount, clause: str) -> None:
        if amount:
            lines.append(Line(label=label, amount=float(amount), clause=clause))

    add("Gross salary", inp.gross_salary, "s.17(1)")
    income = inp.gross_salary

    if reg["allows_exemptions_and_deductions"]:
        hra = hra_exemption(inp, rules)
        add("Less: HRA exemption", -hra, rules["hra"]["clause"])
        income -= hra

    std = min(reg["standard_deduction"]["amount"], income)
    add("Less: standard deduction", -std, reg["standard_deduction"]["clause"])
    income -= std

    if reg["allows_exemptions_and_deductions"]:
        # Only salary is in scope, so interest can use up the salary but not go below zero.
        loan = min(inp.home_loan_interest, rules["home_loan_interest"]["cap"], income)
        add("Less: home-loan interest", -loan, rules["home_loan_interest"]["clause"])
        income -= loan
        ded = rules["deductions"]
        claims = [
            ("80C", inp.sec80c, ded["sec80c"]["cap"], ded["sec80c"]["clause"]),
            ("80CCD(1B)", inp.nps_80ccd1b, ded["nps_80ccd1b"]["cap"], ded["nps_80ccd1b"]["clause"]),
            ("80D self and family", inp.health_self,
             ded["health_self"]["senior_cap" if inp.age >= 60 else "cap"], ded["health_self"]["clause"]),
            ("80D parents", inp.health_parents,
             ded["health_parents"]["senior_cap" if inp.parents_senior else "cap"], ded["health_parents"]["clause"]),
        ]
        for name, claimed, cap, clause in claims:
            allowed = min(claimed, cap, income)  # Chapter VI-A cannot take income below zero
            add(f"Less: {name}", -allowed, clause)
            income -= allowed

    total, payable, parts = _tax_on(Decimal(income), inp.age, reg, rules)
    add("Tax at slab rates", parts["slab_tax"], reg["slabs_clause"])
    add("Less: rebate", -parts["rebate"], reg["rebate"]["clause"])
    add("Surcharge after marginal relief", parts["surcharge"], reg["surcharge"]["clause"])
    add("Health and education cess", parts["cess"], rules["cess"]["clause"])

    return RegimeResult(regime=regime, taxable_income=income, total_tax=total, tax_payable=payable,
                        lines=lines, **parts)


def _tax_on(income: Decimal, age: int, reg: dict, rules: dict) -> tuple[int, int, dict]:
    exact = _exact(income, age, reg, rules)
    parts = {k: rupees(v) for k, v in exact.items()}
    # Add up the figures after dropping paise from each, as the official calculator does.
    # Dropping paise once, from the grand total, differs by Re 1 in 10 of the 464 checks.
    total = parts["slab_tax"] - parts["rebate"] + parts["surcharge"] + parts["cess"]
    # Statutory rounding: income to the nearest ten first, then the tax on it.
    rounded = _exact(Decimal(nearest_ten(int(income))), age, reg, rules)
    payable = nearest_ten(rupees(rounded["slab_tax"] - rounded["rebate"] + rounded["surcharge"] + rounded["cess"]))
    return total, payable, parts


def _exact(income: Decimal, age: int, reg: dict, rules: dict) -> dict[str, Decimal]:
    slabs = reg["slabs"][age_group(age, reg["slabs"])]
    tax = slab_tax(income, slabs)
    rebate = rebate_87a(income, tax, reg["rebate"])
    after = tax - rebate
    surcharge, _ = surcharge_with_relief(income, after, slabs, reg["surcharge"]["bands"])
    cess = (after + surcharge) * rules["cess"]["rate"] / HUNDRED
    return {"slab_tax": tax, "rebate": rebate, "surcharge": surcharge, "cess": cess}


def compute(inp: TaxInput) -> TaxResult:
    return TaxResult(fy=inp.fy, old=compute_regime(inp, "old"), new=compute_regime(inp, "new"))

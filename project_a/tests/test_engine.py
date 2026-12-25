"""The hand-coded engine against the Income Tax Department's calculators, plus properties."""
import json
from pathlib import Path

import pytest

from project_a.engine.rules_engine import compute, compute_regime, hra_exemption, load_rules
from project_a.schema import TaxInput
from project_a.tests.official_io import hra_by_hand

DATA = Path(__file__).resolve().parents[1] / "data"
CASES = json.loads((DATA / "cases.json").read_text(encoding="utf-8"))
YEARS = [fy for fy in ("2024-25", "2025-26") if (DATA / f"official_{fy.replace('-', '_')}.json").exists()]


@pytest.mark.parametrize("fy", YEARS)
@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_matches_official_calculator(fy, case):
    official = json.loads((DATA / f"official_{fy.replace('-', '_')}.json").read_text(encoding="utf-8"))[case["id"]]
    result = compute(TaxInput(**{**case["input"], "fy": fy}))
    assert (result.old.total_tax, result.new.total_tax) == (official["old"], official["new"])


@pytest.mark.parametrize("fy", YEARS)
@pytest.mark.parametrize("regime", ["old", "new"])
@pytest.mark.parametrize("age", [35, 65, 82])
def test_extra_income_never_costs_more_than_itself(fy, regime, age):
    """Marginal relief means Rs 100 more income never adds more than Rs 100 of tax before cess.

    The old-regime rebate is the one legal exception: it has a real cliff at 5 lakh.
    """
    cliff = load_rules(fy)["regimes"]["old"]["rebate"]["income_limit"]
    for edge in (700_000, 1_200_000, 5_000_000, 10_000_000, 20_000_000, 50_000_000):
        previous = None
        for salary in range(edge + 40_000, edge + 90_000, 100):
            r = compute_regime(TaxInput(fy=fy, age=age, gross_salary=salary), regime)
            before_cess = r.total_tax - r.cess
            if previous is not None and not (regime == "old" and abs(r.taxable_income - cliff) <= 100):
                assert before_cess - previous <= 101, (salary, regime)
            previous = before_cess


def test_every_rupee_has_a_clause():
    for case in CASES:
        result = compute(TaxInput(**case["input"]))
        for r in (result.old, result.new):
            assert all(line.clause for line in r.lines)
            tax_lines = {"Tax at slab rates", "Less: rebate", "Surcharge after marginal relief", "Health and education cess"}
            assert sum(l.amount for l in r.lines if l.label not in tax_lines) == r.taxable_income
            assert sum(l.amount for l in r.lines if l.label in tax_lines) == r.total_tax


def test_unknown_year_is_refused_not_guessed():
    with pytest.raises(ValueError):
        load_rules("2023-24")


HRA = json.loads((DATA / "official_hra.json").read_text(encoding="utf-8"))["rows"]


@pytest.mark.parametrize("basic, received, rent, metro, exempt", HRA)
def test_hra_matches_official_hra_calculator(basic, received, rent, metro, exempt):
    """The main calculator takes salary after HRA, so the HRA formula is checked on the department's HRA page."""
    fields = {"basic_da": basic, "hra_received": received, "rent_paid": rent, "metro": bool(metro)}
    assert hra_exemption(TaxInput(age=30, gross_salary=basic + received, **fields), load_rules("2024-25")) == exempt
    assert hra_by_hand(fields) == exempt  # the figure that was typed into the main calculator


def test_every_hra_case_was_checked_officially():
    checked = {tuple(r[:4]) for r in HRA}
    for c in CASES:
        i = c["input"]
        if i.get("hra_received") or i.get("rent_paid"):
            assert (i["basic_da"], i["hra_received"], i["rent_paid"], int(i["metro"])) in checked, c["id"]


@pytest.mark.parametrize("fy", YEARS)
def test_caps_are_where_the_official_calculator_puts_them(fy):
    official, rules = json.loads((DATA / "official_caps.json").read_text(encoding="utf-8")), load_rules(fy)
    ded = rules["deductions"]
    assert ded["sec80c"]["cap"] == official["sec80c"]["cap"]
    assert ded["nps_80ccd1b"]["cap"] == official["nps_80ccd1b"]["cap"]
    assert rules["home_loan_interest"]["cap"] == official["home_loan_interest"]["cap"]
    assert ded["health_self"]["senior_cap"] + ded["health_parents"]["senior_cap"] == official["sec80d_total"]["cap"]


def test_citations_belong_to_the_year():
    """Right numbers with last year's citation would pass every other test. Ours once did."""
    a, b = load_rules("2024-25")["regimes"], load_rules("2025-26")["regimes"]
    assert "115BAC(1A)(ii)" in a["new"]["slabs_clause"] and "115BAC(1A)(iii)" in b["new"]["slabs_clause"]
    assert "Finance Act 2025, First Schedule, Part I," in a["old"]["slabs_clause"]    # sets the rates for AY 2025-26
    assert "Finance Act 2026, First Schedule, Part I-A" in b["old"]["slabs_clause"]   # sets the rates for AY 2026-27
    assert "Taxation Laws (Amendment) Act 2025" in b["new"]["standard_deduction"]["clause"]
